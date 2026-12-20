"""PostgreSQL integration tests for email verification (migration 0021 + service + API)."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import EmailVerificationToken, User
from tests.conftest import START


@pytest.mark.postgres
def test_email_verification_schema_and_user_column(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    user_cols = {col["name"]: col for col in inspector.get_columns("users")}
    assert "email_verified_at" in user_cols
    assert user_cols["email_verified_at"]["nullable"] is True

    token_cols = {col["name"]: col for col in inspector.get_columns("email_verification_tokens")}
    assert {"id", "user_id", "token_hash", "expires_at", "used_at", "created_at"} <= token_cols.keys()

    user = User(
        id=uuid.uuid4(),
        email="schema-check@example.com",
        password_hash="!test",
        display_name="Schema",
        role="user",
        is_active=True,
        failed_login_count=0,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.flush()

    same_hash = "a" * 64
    db_session.add(
        EmailVerificationToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(hours=24),
            created_at=START,
        )
    )
    db_session.flush()

    db_session.add(
        EmailVerificationToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(hours=24),
            created_at=START,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.postgres
def test_verify_token_marks_user_verified_and_rejects_reuse(db_session: Session) -> None:
    from sqlalchemy import select

    from app.core.config import Settings
    from app.core.errors import ApiError
    from app.services.email_verification import issue_and_send, verify_token

    user = User(
        id=uuid.uuid4(),
        email="verify-me@example.com",
        password_hash="!test",
        display_name="Verify",
        role="user",
        is_active=True,
        failed_login_count=0,
        email_verified_at=None,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.flush()

    settings = Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025", IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173")
    bodies: list[str] = []
    issue_and_send(db_session, user=user, settings=settings, now=START, send=lambda **kw: (bodies.append(kw["body"]), 1)[1])
    db_session.commit()

    raw_token = bodies[0].split("token=", 1)[1].split()[0]
    verified_user = verify_token(db_session, raw_token=raw_token, now=START + timedelta(minutes=5), ip_address=None, request_id="r1")
    assert verified_user.email_verified_at == START + timedelta(minutes=5)

    stored = db_session.scalar(select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id))
    assert stored is not None and stored.used_at is not None

    with pytest.raises(ApiError) as exc_info:
        verify_token(db_session, raw_token=raw_token, now=START + timedelta(minutes=6), ip_address=None, request_id="r2")
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "invalid_or_expired_token"


@pytest.mark.postgres
def test_issue_and_send_invalidates_prior_unused_tokens(db_session: Session) -> None:
    from sqlalchemy import select

    from app.core.config import Settings
    from app.core.errors import ApiError
    from app.services.email_verification import issue_and_send, verify_token

    user = User(
        id=uuid.uuid4(),
        email="multi-token@example.com",
        password_hash="!test",
        display_name="Multi",
        role="user",
        is_active=True,
        failed_login_count=0,
        email_verified_at=None,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.flush()

    settings = Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025", IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173")
    bodies: list[str] = []
    issue_and_send(db_session, user=user, settings=settings, now=START, send=lambda **kw: (bodies.append(kw["body"]), 1)[1])
    issue_and_send(db_session, user=user, settings=settings, now=START + timedelta(minutes=2), send=lambda **kw: (bodies.append(kw["body"]), 1)[1])
    db_session.commit()

    first_raw = bodies[0].split("token=", 1)[1].split()[0]
    second_raw = bodies[1].split("token=", 1)[1].split()[0]

    with pytest.raises(ApiError) as exc_info:
        verify_token(db_session, raw_token=first_raw, now=START + timedelta(minutes=3), ip_address=None, request_id="r1")
    assert exc_info.value.code == "invalid_or_expired_token"

    verified = verify_token(db_session, raw_token=second_raw, now=START + timedelta(minutes=3), ip_address=None, request_id="r2")
    assert verified.email_verified_at is not None

    rows = db_session.scalars(select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id)).all()
    assert len(rows) == 2
    assert all(r.used_at is not None for r in rows)


@pytest.mark.postgres
def test_resend_is_silent_for_unknown_verified_and_cooldown(db_session: Session) -> None:
    from app.core.config import Settings
    from app.services.email_verification import resend_for_email

    settings = Settings(
        _env_file=None,
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
        IPRM_EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS=60,
    )
    sent: list[str] = []
    fake_send = lambda **kw: (sent.append(kw["recipient"]), 1)[1]

    # Email lạ: không gửi
    resend_for_email(db_session, email="ghost@example.com", settings=settings, now=START, ip_address=None, request_id="r1", send=fake_send)
    assert sent == []

    # Tài khoản chưa xác thực: lần 1 gửi, trong cooldown không gửi, hết cooldown gửi lại
    user = User(
        id=uuid.uuid4(),
        email="resend-me@example.com",
        password_hash="!test",
        display_name="Resend",
        role="user",
        is_active=True,
        failed_login_count=0,
        email_verified_at=None,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.commit()

    resend_for_email(db_session, email="resend-me@example.com", settings=settings, now=START, ip_address=None, request_id="r2", send=fake_send)
    assert len(sent) == 1

    resend_for_email(db_session, email="resend-me@example.com", settings=settings, now=START + timedelta(seconds=30), ip_address=None, request_id="r3", send=fake_send)
    assert len(sent) == 1

    resend_for_email(db_session, email="resend-me@example.com", settings=settings, now=START + timedelta(seconds=61), ip_address=None, request_id="r4", send=fake_send)
    assert len(sent) == 2

    # Tài khoản đã xác thực: không gửi
    user.email_verified_at = START + timedelta(seconds=62)
    db_session.commit()
    resend_for_email(db_session, email="resend-me@example.com", settings=settings, now=START + timedelta(minutes=5), ip_address=None, request_id="r5", send=fake_send)
    assert len(sent) == 2


@pytest.mark.postgres
def test_register_missing_smtp_returns_503_and_creates_no_user(new_client, db_session: Session) -> None:
    from sqlalchemy import select

    client = new_client(IPRM_EMAIL_VERIFICATION_REQUIRED=True, IPRM_SMTP_URL="")
    resp = client.post("/api/v1/auth/register", json={"email": "nosmtp@example.com", "password": "mat-khau-test-a-10"})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "email_provider_not_configured"
    assert db_session.scalar(select(User).where(User.email == "nosmtp@example.com")) is None


@pytest.mark.postgres
def test_register_smtp_failure_rolls_back_user_and_returns_503(new_client, db_session: Session, monkeypatch) -> None:
    from sqlalchemy import select

    from app.services import email_verification
    from app.services.mailer import MailError

    def boom(**_kwargs):
        raise MailError("smtp_unreachable", 1)

    monkeypatch.setattr(email_verification, "send_mail", boom)
    client = new_client(IPRM_EMAIL_VERIFICATION_REQUIRED=True, IPRM_SMTP_URL="smtp://mailpit:1025")
    resp = client.post("/api/v1/auth/register", json={"email": "rollback@example.com", "password": "mat-khau-test-a-10"})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "email_delivery_failed"
    assert db_session.scalar(select(User).where(User.email == "rollback@example.com")) is None


@pytest.mark.postgres
def test_register_verify_login_and_resend_api_flow(new_client, db_session: Session, monkeypatch) -> None:
    from app.services import email_verification

    sent: list[dict] = []
    monkeypatch.setattr(email_verification, "send_mail", lambda **kw: (sent.append(kw), 1)[1])

    client = new_client(
        IPRM_EMAIL_VERIFICATION_REQUIRED=True,
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
    )

    reg = client.post("/api/v1/auth/register", json={"email": "flow@example.com", "password": "mat-khau-test-a-10"})
    assert reg.status_code == 201
    assert reg.json()["verification_required"] is True
    assert len(sent) == 1

    # Sai mật khẩu vẫn trả 401 (không lộ trạng thái chưa xác thực).
    bad_pw = client.post("/api/v1/auth/login", json={"email": "flow@example.com", "password": "wrong-password-123"})
    assert bad_pw.status_code == 401
    assert bad_pw.json()["error"]["code"] == "invalid_credentials"

    # Đúng mật khẩu nhưng chưa xác thực → 403 email_not_verified.
    unverified = client.post("/api/v1/auth/login", json={"email": "flow@example.com", "password": "mat-khau-test-a-10"})
    assert unverified.status_code == 403
    assert unverified.json()["error"]["code"] == "email_not_verified"

    raw_token = sent[0]["body"].split("token=", 1)[1].split()[0]
    verified = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert verified.status_code == 200
    assert verified.json() == {"verified": True}

    ok_login = client.post("/api/v1/auth/login", json={"email": "flow@example.com", "password": "mat-khau-test-a-10"})
    assert ok_login.status_code == 200
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email_verified"] is True

    resend = client.post("/api/v1/auth/resend-verification", json={"email": "flow@example.com"})
    assert resend.status_code == 200
    assert "Nếu email tồn tại" in resend.json()["message"]
    assert len(sent) == 1


@pytest.mark.postgres
def test_login_unverified_admin_is_exempt(new_client, db_session: Session) -> None:
    from app.core.security import hash_password

    admin = User(
        id=uuid.uuid4(),
        email="admin-exempt@example.com",
        password_hash=hash_password("mat-khau-test-a-10"),
        display_name="Admin",
        role="admin",
        is_active=True,
        failed_login_count=0,
        email_verified_at=None,
        created_at=START,
        updated_at=START,
    )
    db_session.add(admin)
    db_session.commit()

    client = new_client(IPRM_EMAIL_VERIFICATION_REQUIRED=True, IPRM_SMTP_URL="smtp://mailpit:1025")
    resp = client.post("/api/v1/auth/login", json={"email": "admin-exempt@example.com", "password": "mat-khau-test-a-10"})
    assert resp.status_code == 200


@pytest.mark.postgres
def test_google_login_creates_user_with_email_verified_at(db_session: Session) -> None:
    from types import SimpleNamespace

    from app.core.config import Settings
    from app.services import auth as auth_service

    identity = SimpleNamespace(sub="google-sub-123", email="guser@example.com", name="G User")
    settings = Settings(_env_file=None, SECRET_KEY="x" * 40)
    outcome = auth_service.login_with_google(
        db_session,
        identity,
        settings=settings,
        now=START,
        ip_address=None,
        user_agent=None,
        request_id="g1",
    )
    assert outcome.user.email_verified_at == START
