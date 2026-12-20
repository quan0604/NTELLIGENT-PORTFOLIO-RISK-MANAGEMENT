"""F12-SMTP-ALERT-FIX: kiểm truyền SMTP username/password/STARTTLS qua evaluate_alerts, worker và admin API.

Không mở kết nối SMTP ngoài: dùng FakeSMTP giả lập máy chủ bắt buộc STARTTLS + AUTH (như Mailtrap 587)
và chế độ không xác thực (như Mailpit 1025). Không dùng credential thật.
"""

from __future__ import annotations

import smtplib
import ssl
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import worker
from app.api.v1 import alerts as alerts_api
from app.core.config import Settings
from app.db.models import AlertEvent, AlertRule, Asset, JobRun, Notification, User
from app.market_data.synthetic import seed_market_history
from app.services import alert_evaluation, mailer
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, PASSWORD_B, START
from tests.helpers import csrf_headers, register_and_login

TEST_SMTP_URL = "smtp://smtp-sandbox.example.invalid:587"
MAILPIT_URL = "smtp://mailpit.example.invalid:1025"
TEST_FROM = "staging@example.invalid"
TEST_USER = "fake-smtp-user"
TEST_PASS = "fake-smtp-secret-canary-9876"
ADMIN_EVALUATE = "/api/v1/admin/alerts/evaluate"


class FakeSMTP:
    """Ghi nhận thứ tự gọi và bắt buộc STARTTLS + login khi require_tls_auth=True."""

    instances: list["FakeSMTP"] = []
    require_tls_auth: bool = True
    login_error: BaseException | None = None
    starttls_error: BaseException | None = None

    def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
        self.host = host
        self.port = port
        self.calls: list[str] = []
        self.contexts: list[Any] = []
        self.logins: list[tuple[str, str]] = []
        self.sent_messages: list[Any] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def starttls(self, *, context: Any = None) -> None:
        self.calls.append("starttls")
        self.contexts.append(context)
        if FakeSMTP.starttls_error is not None:
            raise FakeSMTP.starttls_error

    def login(self, user: str, password: str) -> None:
        if "starttls" not in self.calls:
            raise AssertionError("login called before STARTTLS")
        self.calls.append("login")
        self.logins.append((user, password))
        if FakeSMTP.login_error is not None:
            raise FakeSMTP.login_error

    def send_message(self, message: Any) -> None:
        if FakeSMTP.require_tls_auth and ("starttls" not in self.calls or "login" not in self.calls):
            raise smtplib.SMTPSenderRefused(530, b"5.7.0 Must issue a STARTTLS command first", TEST_FROM)
        self.calls.append("send")
        self.sent_messages.append(message)


@pytest.fixture(autouse=True)
def _reset_fake_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSMTP.instances = []
    FakeSMTP.require_tls_auth = True
    FakeSMTP.login_error = None
    FakeSMTP.starttls_error = None
    orig_send_mail = mailer.send_mail

    def _patched_send_mail(*args: Any, **kwargs: Any) -> int:
        kwargs.setdefault("smtp_factory", FakeSMTP)
        kwargs.setdefault("sleep", lambda _s: None)
        return orig_send_mail(*args, **kwargs)

    monkeypatch.setattr(alert_evaluation, "send_mail", _patched_send_mail)


def _fake_db() -> tuple[Any, list[Any]]:
    added: list[Any] = []
    db = MagicMock()
    db.add.side_effect = added.append
    return db, added


def _fake_rule(channels: list[str]) -> Any:
    return AlertRule(
        id=1,
        kind="sync_failed",
        threshold=Decimal("0"),
        channels=channels,
        is_active=True,
        cooldown_hours=24,
        armed=True,
    )


def _fake_user() -> Any:
    return User(id="00000000-0000-0000-0000-000000000001", email="nguoi-nhan@example.invalid")


def _settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "IPRM_SMTP_URL": TEST_SMTP_URL,
        "IPRM_SMTP_FROM": TEST_FROM,
        "IPRM_SMTP_USER": TEST_USER,
        "IPRM_SMTP_PASSWORD": TEST_PASS,
        "IPRM_SMTP_STARTTLS": True,
    }
    values.update(overrides)
    return Settings(**values)


# --- Unit tests (không cần PostgreSQL) ---------------------------------------------------------


def test_notify_and_deliver_uses_starttls_and_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alert_evaluation, "_alert_message", lambda *_a, **_kw: "Nội dung cảnh báo thử")
    db, added = _fake_db()

    delivery = alert_evaluation._notify_and_deliver(
        db,
        rule=_fake_rule(["in_app", "email"]),
        event_session=date(2026, 12, 20),
        value="failed",
        user=_fake_user(),
        now=START,
        smtp_url=TEST_SMTP_URL,
        smtp_from=TEST_FROM,
        smtp_username=TEST_USER,
        smtp_password=TEST_PASS,
        smtp_starttls=True,
    )

    assert delivery == "email"
    assert len(FakeSMTP.instances) == 1
    conn = FakeSMTP.instances[0]
    assert conn.calls == ["starttls", "login", "send"]
    assert conn.logins == [(TEST_USER, TEST_PASS)]
    ctx = conn.contexts[0]
    assert isinstance(ctx, ssl.SSLContext)
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True
    assert len(added) == 1


def test_notify_and_deliver_keeps_mailpit_unauthenticated_path(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSMTP.require_tls_auth = False
    monkeypatch.setattr(alert_evaluation, "_alert_message", lambda *_a, **_kw: "Nội dung Mailpit")
    db, _added = _fake_db()

    delivery = alert_evaluation._notify_and_deliver(
        db,
        rule=_fake_rule(["email"]),
        event_session=date(2026, 12, 20),
        value="failed",
        user=_fake_user(),
        now=START,
        smtp_url=MAILPIT_URL,
        smtp_from=TEST_FROM,
    )

    assert delivery == "email"
    assert len(FakeSMTP.instances) == 1
    conn = FakeSMTP.instances[0]
    assert conn.calls == ["send"]
    assert conn.logins == []


@pytest.mark.parametrize(
    ("username", "password", "starttls"),
    [
        (TEST_USER, TEST_PASS, False),  # có credentials nhưng thiếu STARTTLS
        (TEST_USER, None, True),        # thiếu mật khẩu
        (None, TEST_PASS, True),        # thiếu username
    ],
)
def test_notify_and_deliver_rejects_unsafe_or_incomplete_auth_without_connecting(
    monkeypatch: pytest.MonkeyPatch,
    username: str | None,
    password: str | None,
    starttls: bool,
) -> None:
    monkeypatch.setattr(alert_evaluation, "_alert_message", lambda *_a, **_kw: "Nội dung cảnh báo")
    db, added = _fake_db()

    delivery = alert_evaluation._notify_and_deliver(
        db,
        rule=_fake_rule(["in_app", "email"]),
        event_session=date(2026, 12, 20),
        value="failed",
        user=_fake_user(),
        now=START,
        smtp_url=TEST_SMTP_URL,
        smtp_from=TEST_FROM,
        smtp_username=username,
        smtp_password=password,
        smtp_starttls=starttls,
    )

    assert delivery == "email_failed"
    assert FakeSMTP.instances == []
    assert len(added) == 1


def test_notify_and_deliver_auth_535_and_tls_cert_error_return_email_failed_without_leak(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(alert_evaluation, "_alert_message", lambda *_a, **_kw: "Nội dung cảnh báo")
    db, added = _fake_db()

    FakeSMTP.login_error = smtplib.SMTPAuthenticationError(535, b"5.7.8 bad " + TEST_PASS.encode())
    delivery_535 = alert_evaluation._notify_and_deliver(
        db,
        rule=_fake_rule(["in_app", "email"]),
        event_session=date(2026, 12, 20),
        value="failed",
        user=_fake_user(),
        now=START,
        smtp_url=TEST_SMTP_URL,
        smtp_from=TEST_FROM,
        smtp_username=TEST_USER,
        smtp_password=TEST_PASS,
        smtp_starttls=True,
    )
    assert delivery_535 == "email_failed"
    assert len(FakeSMTP.instances) == 1  # 535 không retry
    assert TEST_PASS not in (added[0].body or "")
    assert TEST_PASS not in (added[0].title or "")

    FakeSMTP.instances = []
    FakeSMTP.login_error = None
    FakeSMTP.starttls_error = ssl.SSLCertVerificationError(1, "cert verify failed")
    delivery_tls = alert_evaluation._notify_and_deliver(
        db,
        rule=_fake_rule(["email"]),
        event_session=date(2026, 12, 20),
        value="failed",
        user=_fake_user(),
        now=START,
        smtp_url=TEST_SMTP_URL,
        smtp_from=TEST_FROM,
        smtp_username=TEST_USER,
        smtp_password=TEST_PASS,
        smtp_starttls=True,
    )
    assert delivery_tls == "email_failed"
    assert len(FakeSMTP.instances) == 1
    assert "login" not in FakeSMTP.instances[0].calls


def test_notify_and_deliver_empty_smtp_url_keeps_email_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alert_evaluation, "_alert_message", lambda *_a, **_kw: "Nội dung cảnh báo")
    db, added = _fake_db()

    delivery = alert_evaluation._notify_and_deliver(
        db,
        rule=_fake_rule(["in_app", "email"]),
        event_session=date(2026, 12, 20),
        value="failed",
        user=_fake_user(),
        now=START,
        smtp_url="",
        smtp_from=TEST_FROM,
    )
    assert delivery == "email_failed"
    assert FakeSMTP.instances == []
    assert len(added) == 1


def test_worker_run_product_job_forwards_smtp_auth_and_starttls(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(worker, "get_settings", lambda: _settings())
    monkeypatch.setattr(
        alert_evaluation,
        "evaluate_alerts",
        lambda *_a, **kwargs: (captured.append(kwargs), {"fired": 1})[1],
    )
    fake_session = MagicMock()
    fake_session.scalar.return_value = 42

    result = worker.run_product_job(fake_session, job="evaluate-alerts", as_of=date(2026, 12, 20), now=START)

    assert result["status"] == "success"
    assert len(captured) == 1
    assert captured[0]["smtp_url"] == TEST_SMTP_URL
    assert captured[0]["smtp_from"] == TEST_FROM
    assert captured[0]["smtp_username"] == TEST_USER
    assert captured[0]["smtp_password"] == TEST_PASS
    assert captured[0]["smtp_starttls"] is True


def test_worker_run_product_job_normalizes_empty_smtp_credentials_to_none(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(
        worker,
        "get_settings",
        lambda: _settings(IPRM_SMTP_URL=MAILPIT_URL, IPRM_SMTP_USER="", IPRM_SMTP_PASSWORD="", IPRM_SMTP_STARTTLS=False),
    )
    monkeypatch.setattr(
        alert_evaluation,
        "evaluate_alerts",
        lambda *_a, **kwargs: (captured.append(kwargs), {"fired": 0})[1],
    )
    fake_session = MagicMock()
    fake_session.scalar.return_value = 7

    worker.run_product_job(fake_session, job="evaluate-alerts", as_of=date(2026, 12, 20), now=START)

    assert captured[0]["smtp_url"] == MAILPIT_URL
    assert captured[0]["smtp_username"] is None
    assert captured[0]["smtp_password"] is None
    assert captured[0]["smtp_starttls"] is False


# --- PostgreSQL integration tests (cô lập bằng schema tạm qua pg_schema) ------------------------


def _seed_admin_and_rsi_rule(
    new_client: Callable[..., TestClient], db_session: Session, *, channels: list[str]
) -> tuple[TestClient, str, date]:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    asset_id = int(db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA")))
    latest = db_session.scalar(text("SELECT max(session_date) FROM price_history WHERE asset_id = :a"), {"a": asset_id})

    owner = new_client()
    owner_token = register_and_login(owner, "smtp.owner@example.com", PASSWORD_A)
    created = owner.post(
        "/api/v1/alert-rules",
        json={"kind": "rsi_above", "threshold": "0", "asset_id": str(asset_id), "channels": channels, "enabled": True, "cooldown_hours": 24},
        headers=csrf_headers(owner_token),
    )
    assert created.status_code == 201, created.text

    admin = new_client()
    admin_token = register_and_login(admin, "smtp.admin@example.com", PASSWORD_B)
    db_session.execute(text("UPDATE users SET role = 'admin' WHERE email = :e"), {"e": "smtp.admin@example.com"})
    db_session.commit()
    return admin, admin_token, latest


@pytest.mark.postgres
def test_admin_evaluate_endpoint_sends_with_starttls_and_auth(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, admin_token, latest = _seed_admin_and_rsi_rule(new_client, db_session, channels=["in_app", "email"])
    clock.now = datetime(latest.year, latest.month, latest.day, 18, 0, tzinfo=UTC)
    monkeypatch.setattr(alerts_api, "get_settings", lambda: _settings())

    response = admin.post(ADMIN_EVALUATE, headers=csrf_headers(admin_token))

    assert response.status_code == 202, response.text
    assert response.json()["fired"] == 1
    assert TEST_PASS not in response.text
    assert len(FakeSMTP.instances) == 1
    assert FakeSMTP.instances[0].calls == ["starttls", "login", "send"]
    assert FakeSMTP.instances[0].logins == [(TEST_USER, TEST_PASS)]
    event = db_session.scalars(select(AlertEvent)).one()
    assert (event.status, event.delivery) == ("sent", "email")
    assert len(db_session.scalars(select(Notification)).all()) == 1


@pytest.mark.postgres
def test_admin_evaluate_endpoint_marks_email_failed_on_535_without_leaking_secret(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, admin_token, latest = _seed_admin_and_rsi_rule(new_client, db_session, channels=["in_app", "email"])
    clock.now = datetime(latest.year, latest.month, latest.day, 18, 0, tzinfo=UTC)
    monkeypatch.setattr(alerts_api, "get_settings", lambda: _settings())
    FakeSMTP.login_error = smtplib.SMTPAuthenticationError(535, b"5.7.8 denied " + TEST_PASS.encode())

    response = admin.post(ADMIN_EVALUATE, headers=csrf_headers(admin_token))

    assert response.status_code == 202, response.text
    assert response.json()["fired"] == 1
    assert TEST_PASS not in response.text
    assert len(FakeSMTP.instances) == 1
    assert FakeSMTP.instances[0].calls == ["starttls", "login"]
    assert FakeSMTP.instances[0].logins == [(TEST_USER, TEST_PASS)]
    event = db_session.scalars(select(AlertEvent)).one()
    assert (event.status, event.delivery) == ("fired", "email_failed")
    notes = db_session.scalars(select(Notification)).all()
    assert len(notes) == 1
    assert TEST_PASS not in (notes[0].body or "")
    job_run = db_session.scalars(select(JobRun)).one()
    assert TEST_PASS not in str(job_run.detail)


@pytest.mark.postgres
def test_admin_evaluate_endpoint_keeps_mailpit_unauthenticated(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    FakeSMTP.require_tls_auth = False
    admin, admin_token, latest = _seed_admin_and_rsi_rule(new_client, db_session, channels=["email"])
    clock.now = datetime(latest.year, latest.month, latest.day, 18, 0, tzinfo=UTC)
    monkeypatch.setattr(
        alerts_api,
        "get_settings",
        lambda: _settings(IPRM_SMTP_URL=MAILPIT_URL, IPRM_SMTP_USER="", IPRM_SMTP_PASSWORD="", IPRM_SMTP_STARTTLS=False),
    )

    response = admin.post(ADMIN_EVALUATE, headers=csrf_headers(admin_token))

    assert response.status_code == 202, response.text
    assert FakeSMTP.instances[0].calls == ["send"]
    assert FakeSMTP.instances[0].logins == []
    event = db_session.scalars(select(AlertEvent)).one()
    assert (event.status, event.delivery) == ("sent", "email")
