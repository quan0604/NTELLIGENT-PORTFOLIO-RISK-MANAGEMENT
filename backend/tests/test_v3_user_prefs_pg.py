"""Tùy chọn thông báo và thông tin phiên của v3 trên PostgreSQL thật."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Instrument, Notification, PriceAlert, User, UserSession
from app.market_data.instruments import sync_catalog
from app.services.price_alert_mail import send_pending
from app.services.price_alerts import evaluate_price
from tests.conftest import PASSWORD_A, PASSWORD_B, START, _alembic_config
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres


def _user_id(db: Session, email: str) -> uuid.UUID:
    user_id = db.scalar(select(User.id).where(func.lower(User.email) == email.lower()))
    assert user_id is not None
    return user_id


def _instruments(db: Session) -> dict[str, int]:
    sync_catalog(db)
    db.commit()
    return dict(db.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]


def _alert(db: Session, *, user_id: uuid.UUID, instrument_id: int) -> PriceAlert:
    alert = PriceAlert(
        user_id=user_id,
        instrument_id=instrument_id,
        source="binance_spot",
        target_price=Decimal("105"),
        direction="cross_up",
        status="active",
        email_attempts=0,
    )
    db.add(alert)
    db.commit()
    return alert


class RecordingSender:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(self, **kwargs: Any) -> int:
        self.calls.append(kwargs)
        return 1


def _fire(db: Session, *, instrument_id: int, alert: PriceAlert) -> None:
    fired = evaluate_price(
        db,
        instrument_id=instrument_id,
        source="binance_spot",
        prev=Decimal("100"),
        price=Decimal("110"),
        now=START,
    )
    db.commit()
    assert fired == [alert.id]


def _settings(settings_factory: Callable[..., Settings]) -> Settings:
    return settings_factory(smtp_url="smtp://mailpit:1025", smtp_from="iprm-test@example.com")


def test_profile_partial_updates_are_private_and_keep_legacy_assistant_calls(
    new_client: Callable[..., TestClient],
) -> None:
    anonymous = new_client()
    assert anonymous.get("/api/v1/profile").status_code == 401
    assert anonymous.patch("/api/v1/profile", json={"notify_email": False}).status_code == 401

    client_a, client_b = new_client(), new_client()
    csrf_a = register_and_login(client_a, "prefs.a@example.com", PASSWORD_A)
    csrf_b = register_and_login(client_b, "prefs.b@example.com", PASSWORD_B)
    initial = client_a.get("/api/v1/profile")
    assert initial.status_code == 200
    assert initial.json() == {
        "assistant_enabled": False,
        "assistant_enabled_at": None,
        "notify_email": True,
        "notify_in_app": True,
    }
    assert client_a.patch("/api/v1/profile", json={"notify_email": False}).status_code == 403

    email_off = client_a.patch(
        "/api/v1/profile", json={"notify_email": False}, headers=csrf_headers(csrf_a)
    )
    assert email_off.status_code == 200
    assert email_off.json() == {
        "assistant_enabled": False,
        "assistant_enabled_at": None,
        "notify_email": False,
        "notify_in_app": True,
    }
    app_off = client_a.patch(
        "/api/v1/profile", json={"notify_in_app": False}, headers=csrf_headers(csrf_a)
    )
    assert app_off.status_code == 200
    assert app_off.json()["notify_email"] is False
    assert app_off.json()["notify_in_app"] is False
    assert app_off.json()["assistant_enabled"] is False

    enabled = client_a.patch(
        "/api/v1/profile", json={"assistant_enabled": True}, headers=csrf_headers(csrf_a)
    )
    assert enabled.status_code == 200
    enabled_at = enabled.json()["assistant_enabled_at"]
    assert enabled.json()["assistant_enabled"] is True
    assert datetime.fromisoformat(enabled_at.replace("Z", "+00:00")) == START

    email_on = client_a.patch(
        "/api/v1/profile", json={"notify_email": True}, headers=csrf_headers(csrf_a)
    )
    assert email_on.status_code == 200
    assert email_on.json()["assistant_enabled"] is True
    assert email_on.json()["assistant_enabled_at"] == enabled_at
    assert email_on.json()["notify_in_app"] is False

    disabled = client_a.patch(
        "/api/v1/profile", json={"assistant_enabled": False}, headers=csrf_headers(csrf_a)
    )
    assert disabled.status_code == 200
    assert disabled.json()["assistant_enabled_at"] is None
    assert disabled.json()["notify_email"] is True
    assert disabled.json()["notify_in_app"] is False

    assert client_a.patch(
        "/api/v1/profile", json={"notify_email": "false"}, headers=csrf_headers(csrf_a)
    ).status_code == 422
    assert client_b.get("/api/v1/profile").json() == {
        "assistant_enabled": False,
        "assistant_enabled_at": None,
        "notify_email": True,
        "notify_in_app": True,
    }
    assert client_b.patch(
        "/api/v1/profile", json={"notify_email": False}, headers=csrf_headers(csrf_b)
    ).json()["notify_email"] is False
    assert client_a.get("/api/v1/profile").json()["notify_email"] is True


def test_auth_me_adds_current_session_time_and_google_link_status_without_changing_login_response(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client = new_client()
    register_and_login(client, "session.prefs@example.com", PASSWORD_A)
    user_id = _user_id(db_session, "session.prefs@example.com")
    login_response = client.post(
        "/api/v1/auth/login", json={"email": "session.prefs@example.com", "password": PASSWORD_A}
    )
    assert login_response.status_code == 200
    assert set(login_response.json()) == {"user", "csrf_token", "session_expires_at"}

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert datetime.fromisoformat(me.json()["session_created_at"].replace("Z", "+00:00")) == START
    assert me.json()["google_linked"] is False
    assert "google_sub" not in me.json()["user"]
    assert "google_sub" not in me.json()
    created_at = db_session.scalar(
        select(UserSession.created_at).where(UserSession.user_id == user_id).order_by(UserSession.created_at.desc())
    )
    assert created_at == START

    user = db_session.get(User, user_id)
    assert user is not None
    user.google_sub = "linked-google-sub-fixture"
    db_session.commit()
    linked = client.get("/api/v1/auth/me").json()
    assert linked["google_linked"] is True
    assert linked["user"].get("google_sub") is None


@pytest.mark.parametrize(
    ("notify_email", "notify_in_app", "expected_status", "expected_notifications", "expected_sends"),
    [
        (True, True, "sent", 1, 1),
        (False, True, "skipped", 1, 0),
        (True, False, "sent", 0, 1),
        (False, False, "skipped", 0, 0),
    ],
)
def test_alert_channels_follow_owner_preferences_and_stay_in_triggered_log(
    new_client: Callable[..., TestClient],
    db_session: Session,
    settings_factory: Callable[..., Settings],
    notify_email: bool,
    notify_in_app: bool,
    expected_status: str,
    expected_notifications: int,
    expected_sends: int,
) -> None:
    instrument_ids = _instruments(db_session)
    client = new_client()
    csrf = register_and_login(client, f"delivery.{notify_email}.{notify_in_app}@example.com", PASSWORD_A)
    email = f"delivery.{notify_email}.{notify_in_app}@example.com"
    user_id = _user_id(db_session, email)
    settings_response = client.patch(
        "/api/v1/profile",
        json={"notify_email": notify_email, "notify_in_app": notify_in_app},
        headers=csrf_headers(csrf),
    )
    assert settings_response.status_code == 200
    alert = _alert(db_session, user_id=user_id, instrument_id=instrument_ids["BTCUSDT"])

    _fire(db_session, instrument_id=instrument_ids["BTCUSDT"], alert=alert)
    db_session.refresh(alert)
    assert alert.status == "triggered"
    assert alert.email_status == ("pending" if notify_email else "skipped")
    assert db_session.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
    ) == expected_notifications

    log = client.get("/api/v1/price-alerts/log")
    assert log.status_code == 200
    assert [item["id"] for item in log.json()["items"]] == [alert.id]

    sender = RecordingSender()
    processed = send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)
    assert len(sender.calls) == expected_sends
    assert processed == expected_sends
    db_session.refresh(alert)
    assert alert.email_status == expected_status
    assert alert.email_attempts == expected_sends


def test_pending_email_is_skipped_if_owner_turns_email_off_before_worker_runs(
    new_client: Callable[..., TestClient],
    db_session: Session,
    settings_factory: Callable[..., Settings],
) -> None:
    instrument_ids = _instruments(db_session)
    client = new_client()
    csrf = register_and_login(client, "pending.off@example.com", PASSWORD_A)
    user_id = _user_id(db_session, "pending.off@example.com")
    alert = _alert(db_session, user_id=user_id, instrument_id=instrument_ids["BTCUSDT"])
    _fire(db_session, instrument_id=instrument_ids["BTCUSDT"], alert=alert)
    db_session.refresh(alert)
    assert alert.email_status == "pending"

    updated = client.patch(
        "/api/v1/profile", json={"notify_email": False}, headers=csrf_headers(csrf)
    )
    assert updated.status_code == 200
    sender = RecordingSender()
    processed = send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender)

    db_session.refresh(alert)
    assert processed == 1
    assert sender.calls == []
    assert (alert.email_status, alert.email_attempts) == ("skipped", 0)
    assert db_session.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
    ) == 1
    assert client.get("/api/v1/price-alerts/log").json()["items"][0]["email_status"] == "skipped"
    assert send_pending(db_session, now=START, settings=_settings(settings_factory), send=sender) == 0
    assert sender.calls == []


def test_0019_defaults_existing_accounts_and_preserves_google_and_chart_data_on_downgrade_upgrade(
    pg_schema: tuple[Any, str],
) -> None:
    engine, _schema = pg_schema
    user_id = uuid.uuid4()
    drawing_doc = {"drawings": [{"id": "line-1", "tool": "trend"}]}
    catalog = Session(bind=engine)
    _instruments(catalog)
    catalog.close()

    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0018_chart_drawings")
        conn.commit()
        columns = {column["name"] for column in inspect(conn).get_columns("users")}
        assert "notify_email" not in columns and "notify_in_app" not in columns
        conn.execute(
            text(
                "INSERT INTO users (id, email, password_hash, display_name, google_sub) "
                "VALUES (:id, :email, :password_hash, :display_name, :google_sub)"
            ),
            {
                "id": user_id,
                "email": "legacy.user@example.test",
                "password_hash": "fixture-only",
                "display_name": "Legacy",
                "google_sub": "legacy-google-sub",
            },
        )
        instrument_id = conn.execute(text("SELECT id FROM instruments WHERE symbol='BTCUSDT'")).scalar_one_or_none()
        if instrument_id is None:
            pytest.fail("BTCUSDT catalog fixture must exist before inserting the chart drawing")
        conn.execute(
            text(
                "INSERT INTO chart_drawings (user_id, instrument_id, document, version) "
                "VALUES (:user_id, :instrument_id, CAST(:document AS jsonb), 3)"
            ),
            {"user_id": user_id, "instrument_id": instrument_id, "document": '{"drawings":[{"id":"line-1","tool":"trend"}]}'},
        )
        conn.commit()
        command.upgrade(cfg, "0019_user_prefs")
        conn.commit()
        prefs = conn.execute(
            text("SELECT notify_email, notify_in_app FROM users WHERE id=:id"), {"id": user_id}
        ).one()
        assert tuple(prefs) == (True, True)
        assert conn.execute(text("SELECT google_sub FROM users WHERE id=:id"), {"id": user_id}).scalar_one() == "legacy-google-sub"
        assert conn.execute(
            text("SELECT document FROM chart_drawings WHERE user_id=:id"), {"id": user_id}
        ).scalar_one() == drawing_doc
        command.downgrade(cfg, "0018_chart_drawings")
        conn.commit()
        assert conn.execute(text("SELECT google_sub FROM users WHERE id=:id"), {"id": user_id}).scalar_one() == "legacy-google-sub"
        assert conn.execute(
            text("SELECT version FROM chart_drawings WHERE user_id=:id"), {"id": user_id}
        ).scalar_one() == 3
        command.upgrade(cfg, "0019_user_prefs")
        conn.commit()
        assert ScriptDirectory.from_config(cfg).get_heads() == ["0025_merge_chatbot_fx_heads"]
        assert tuple(
            conn.execute(text("SELECT notify_email, notify_in_app FROM users WHERE id=:id"), {"id": user_id}).one()
        ) == (True, True)
