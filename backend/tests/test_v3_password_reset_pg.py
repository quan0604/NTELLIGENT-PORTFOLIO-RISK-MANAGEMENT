"""PostgreSQL tests for F05A password reset flow."""
from __future__ import annotations

import logging
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select, text

from app.core.security import hash_password
from app.db.models import AuditLog, PasswordResetToken, User, UserSession
from app.services import auth as auth_service
from tests.conftest import PASSWORD_A, PASSWORD_B, START, TEST_ORIGIN

pytestmark = pytest.mark.postgres

GENERIC_RESET_MESSAGE = "Nếu email tồn tại và đủ điều kiện, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu."


def _extract_reset_token(mail_body: str) -> str:
    match = re.search(r"/#/dang-nhap\?reset_token=([A-Za-z0-9_-]+)", mail_body)
    assert match is not None, f"Reset link missing in mail body: {mail_body!r}"
    return match.group(1)


def _create_user(db_session, *, email: str, password_hash: str, is_active: bool = True, google_sub: str | None = None) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=password_hash,
        google_sub=google_sub,
        display_name="Test User",
        role="user",
        is_active=is_active,
        failed_login_count=0,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_request_returns_generic_message_for_existing_unknown_and_google_only_accounts(new_client, db_session, monkeypatch):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))

    user = _create_user(db_session, email="co-mk@vidu.vn", password_hash=hash_password(PASSWORD_A))
    _create_user(db_session, email="google-only@vidu.vn", password_hash="!google", google_sub="sub-g-1")
    _create_user(db_session, email="inactive@vidu.vn", password_hash=hash_password(PASSWORD_A), is_active=False)

    client = new_client(smtp_url="smtp://mailpit:1025", public_base_url="https://localhost:9443")
    for email in ("khong-ton-tai@vidu.vn", "google-only@vidu.vn", "inactive@vidu.vn", "co-mk@vidu.vn"):
        resp = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": email},
            headers={"Origin": TEST_ORIGIN},
        )
        assert resp.status_code == 200
        assert resp.json() == {"message": GENERIC_RESET_MESSAGE}

    assert len(sent) == 1
    assert sent[0]["recipient"] == "co-mk@vidu.vn"
    raw_token = _extract_reset_token(sent[0]["body"])
    assert sent[0]["body"].find("https://localhost:9443/#/dang-nhap?reset_token=") != -1

    row = db_session.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    assert row is not None
    assert row.token_hash != raw_token
    assert len(row.token_hash) == 64
    assert row.used_at is None
    assert row.expires_at == START + timedelta(minutes=15)


def test_request_rate_limit_stops_sending_without_exposing_account(new_client, db_session, monkeypatch):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))
    _create_user(db_session, email="gioi-han@vidu.vn", password_hash=hash_password(PASSWORD_A))

    client = new_client(smtp_url="smtp://mailpit:1025")
    for _ in range(5):
        resp = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "gioi-han@vidu.vn"},
            headers={"Origin": TEST_ORIGIN},
        )
        assert resp.status_code == 200
        assert resp.json() == {"message": GENERIC_RESET_MESSAGE}

    assert len(sent) == 3


def test_confirm_updates_password_revokes_all_sessions_and_allows_new_login(new_client, db_session, monkeypatch):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))
    _create_user(db_session, email="doi-mk@vidu.vn", password_hash=hash_password(PASSWORD_A))

    client = new_client(smtp_url="smtp://mailpit:1025")
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "doi-mk@vidu.vn", "password": PASSWORD_A},
        headers={"Origin": TEST_ORIGIN},
    )
    assert login_resp.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200

    req_resp = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "doi-mk@vidu.vn"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert req_resp.status_code == 200
    raw_token = _extract_reset_token(sent[0]["body"])

    confirm_resp = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "password": PASSWORD_B},
        headers={"Origin": TEST_ORIGIN},
    )
    assert confirm_resp.status_code == 200

    # SEC-02: đổi mật khẩu ghi sự kiện thu hồi phiên hàng loạt và xoay credential, có kết quả rõ ràng.
    events = db_session.execute(
        select(AuditLog.action, AuditLog.details)
        .where(AuditLog.action.in_(["auth.sessions_revoked", "auth.password_reset_completed"]))
    ).all()
    by_action = {action: details for action, details in events}
    assert by_action["auth.sessions_revoked"]["result"] == "revoked"
    assert by_action["auth.sessions_revoked"]["count"] >= 1
    assert by_action["auth.sessions_revoked"]["reason"] == "password_reset"
    assert by_action["auth.password_reset_completed"] == {"credential": "password", "result": "rotated"}

    # Phiên cũ bị thu hồi ngay
    me_after = client.get("/api/v1/auth/me")
    assert me_after.status_code == 401
    assert me_after.json()["error"]["code"] == "session_expired"

    # Mật khẩu cũ không dùng được nữa, mật khẩu mới đăng nhập thành công
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "doi-mk@vidu.vn", "password": PASSWORD_A},
        headers={"Origin": TEST_ORIGIN},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "doi-mk@vidu.vn", "password": PASSWORD_B},
        headers={"Origin": TEST_ORIGIN},
    )
    assert new_login.status_code == 200


def test_confirm_rejects_expired_and_reused_token(new_client, db_session, clock, monkeypatch):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))
    _create_user(db_session, email="het-han@vidu.vn", password_hash=hash_password(PASSWORD_A))

    client = new_client(smtp_url="smtp://mailpit:1025")
    client.post("/api/v1/auth/password-reset/request", json={"email": "het-han@vidu.vn"}, headers={"Origin": TEST_ORIGIN})
    first_token = _extract_reset_token(sent[0]["body"])

    # Dùng lần 1 thành công
    ok = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": first_token, "password": PASSWORD_B},
        headers={"Origin": TEST_ORIGIN},
    )
    assert ok.status_code == 200

    # Dùng lại cùng token bị từ chối
    reuse = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": first_token, "password": "mat-khau-moi-nua-10"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert reuse.status_code == 400
    assert reuse.json()["error"]["code"] == "invalid_or_expired_reset_token"

    # Yêu cầu token mới, cho quá 15 phút -> hết hạn
    client.post("/api/v1/auth/password-reset/request", json={"email": "het-han@vidu.vn"}, headers={"Origin": TEST_ORIGIN})
    second_token = _extract_reset_token(sent[1]["body"])
    clock.advance(minutes=16)

    expired = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": second_token, "password": "mat-khau-moi-nua-10"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert expired.status_code == 400
    assert expired.json()["error"]["code"] == "invalid_or_expired_reset_token"


def test_confirm_weak_password_does_not_consume_token(new_client, db_session, monkeypatch):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))
    _create_user(db_session, email="policy@vidu.vn", password_hash=hash_password(PASSWORD_A))

    client = new_client(smtp_url="smtp://mailpit:1025")
    client.post("/api/v1/auth/password-reset/request", json={"email": "policy@vidu.vn"}, headers={"Origin": TEST_ORIGIN})
    raw_token = _extract_reset_token(sent[0]["body"])

    same_email = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "password": "policy@vidu.vn"},
        headers={"Origin": TEST_ORIGIN},
    )
    assert same_email.status_code == 422

    # Token vẫn dùng được sau khi sửa mật khẩu hợp lệ
    valid = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "password": PASSWORD_B},
        headers={"Origin": TEST_ORIGIN},
    )
    assert valid.status_code == 200


def test_concurrent_confirm_same_token_allows_only_one(new_client, db_session, monkeypatch):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))
    _create_user(db_session, email="dong-thoi@vidu.vn", password_hash=hash_password(PASSWORD_A))

    c1 = new_client(smtp_url="smtp://mailpit:1025")
    c2 = new_client(smtp_url="smtp://mailpit:1025")
    c1.post("/api/v1/auth/password-reset/request", json={"email": "dong-thoi@vidu.vn"}, headers={"Origin": TEST_ORIGIN})
    raw_token = _extract_reset_token(sent[0]["body"])

    def submit(client, pwd):
        return client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": raw_token, "password": pwd},
            headers={"Origin": TEST_ORIGIN},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(submit, c1, PASSWORD_B)
        f2 = pool.submit(submit, c2, "mat-khau-khac-1234")
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [200, 400]


def test_password_reset_never_logs_raw_token(new_client, db_session, monkeypatch, caplog):
    sent: list[dict[str, str]] = []
    monkeypatch.setattr(auth_service, "send_password_reset_mail", lambda **kw: sent.append(kw))
    _create_user(db_session, email="log-sach@vidu.vn", password_hash=hash_password(PASSWORD_A))

    caplog.set_level(logging.INFO)
    client = new_client(smtp_url="smtp://mailpit:1025")
    client.post("/api/v1/auth/password-reset/request", json={"email": "log-sach@vidu.vn"}, headers={"Origin": TEST_ORIGIN})
    raw_token = _extract_reset_token(sent[0]["body"])
    client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "password": PASSWORD_B},
        headers={"Origin": TEST_ORIGIN},
    )
    assert raw_token not in caplog.text
