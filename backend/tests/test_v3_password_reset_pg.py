"""PostgreSQL integration tests for password reset and change password."""

from __future__ import annotations

import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.security import hash_password, hash_session_token, verify_password
from app.db.models import AuditLog, PasswordResetToken, User, UserSession
from app.services.mailer import MailError
from app.services.password_reset import (
    GOOGLE_ONLY_EMAIL_SUBJECT,
    RESET_EMAIL_SUBJECT,
    hash_token,
    request_reset,
    reset_password,
)
from tests.conftest import PASSWORD_A, START


def _smtp_settings(**overrides: object) -> Settings:
    data: dict[str, object] = {
        "_env_file": None,
        "IPRM_SMTP_URL": "smtp://mailpit:1025",
        "IPRM_SMTP_FROM": "no-reply@iprm.local",
        "IPRM_PUBLIC_BASE_URL": "http://127.0.0.1:5173",
        "IPRM_PASSWORD_RESET_TTL_MINUTES": 30,
        "IPRM_PASSWORD_RESET_COOLDOWN_SECONDS": 60,
    }
    data.update(overrides)
    return Settings(**data)


def _extract_token_from_body(body: str) -> str:
    for token in body.split():
        if "#/dat-lai-mat-khau?token=" in token:
            fragment = urlparse(token).fragment
            query = fragment.split("?", 1)[1]
            return parse_qs(query)["token"][0]
    raise AssertionError(f"Reset URL not found in email body: {body!r}")


def _make_user(
    db: Session,
    *,
    email: str,
    password_hash: str | None = None,
    google_sub: str | None = None,
    role: str = "user",
    is_active: bool = True,
    failed_login_count: int = 0,
    locked_until=None,
    email_verified_at=START,
) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=password_hash if password_hash is not None else hash_password(PASSWORD_A),
        google_sub=google_sub,
        display_name=email.split("@", 1)[0],
        role=role,
        is_active=is_active,
        failed_login_count=failed_login_count,
        locked_until=locked_until,
        email_verified_at=email_verified_at,
        created_at=START,
        updated_at=START,
    )
    db.add(user)
    db.commit()
    return user


def _make_session(db: Session, *, user_id: uuid.UUID, seed: str) -> UserSession:
    row = UserSession(
        id=uuid.uuid4(),
        user_id=user_id,
        token_hash=hash_session_token(seed),
        created_at=START,
        last_seen_at=START,
        expires_at=START + timedelta(hours=24),
        revoked_at=None,
        user_agent="pytest",
        ip_address="127.0.0.1",
    )
    db.add(row)
    db.commit()
    return row


@pytest.mark.postgres
def test_password_reset_tokens_schema_and_unique_hash(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    cols = {col["name"]: col for col in inspector.get_columns("password_reset_tokens")}
    assert {"id", "user_id", "token_hash", "expires_at", "used_at", "created_at"} <= cols.keys()
    indexes = {idx["name"] for idx in inspector.get_indexes("password_reset_tokens")}
    assert "ix_password_reset_tokens_user_id" in indexes

    user = User(
        id=uuid.uuid4(),
        email="reset-schema@example.com",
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

    same_hash = "b" * 64
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(minutes=30),
            created_at=START,
        )
    )
    db_session.flush()

    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(minutes=30),
            created_at=START,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.postgres
def test_request_reset_checks_smtp_before_user_lookup(db_session: Session) -> None:
    sent: list[dict[str, object]] = []
    with pytest.raises(ApiError) as exc:
        request_reset(
            db_session,
            email="unknown@example.com",
            settings=_smtp_settings(IPRM_SMTP_URL=""),
            now=START,
            ip_address="127.0.0.1",
            request_id="req-smtp-missing",
            send=lambda **kwargs: sent.append(kwargs) or 1,
        )
    assert exc.value.status_code == 503
    assert exc.value.code == "email_provider_not_configured"
    assert sent == []


@pytest.mark.postgres
def test_request_reset_silent_for_unknown_inactive_and_admin(db_session: Session) -> None:
    _make_user(db_session, email="inactive@example.com", is_active=False)
    _make_user(db_session, email="admin@example.com", role="admin")

    sent: list[dict[str, object]] = []
    settings = _smtp_settings()

    for email in ("nobody@example.com", "inactive@example.com", "admin@example.com"):
        request_reset(
            db_session,
            email=email,
            settings=settings,
            now=START,
            ip_address="127.0.0.1",
            request_id=f"req-{email}",
            send=lambda **kwargs: sent.append(kwargs) or 1,
        )

    assert sent == []
    assert db_session.scalars(select(PasswordResetToken)).all() == []


@pytest.mark.postgres
def test_request_reset_google_only_sends_reminder_with_cooldown(db_session: Session) -> None:
    user = _make_user(
        db_session,
        email="google-only@example.com",
        password_hash="!google",
        google_sub="sub-1",
    )
    sent: list[dict[str, object]] = []
    settings = _smtp_settings()

    def fake_send(**kwargs: object) -> int:
        sent.append(kwargs)
        return 1

    request_reset(
        db_session,
        email=user.email,
        settings=settings,
        now=START,
        ip_address="127.0.0.1",
        request_id="req-g1",
        send=fake_send,
    )
    assert len(sent) == 1
    assert sent[0]["subject"] == GOOGLE_ONLY_EMAIL_SUBJECT
    assert "#/dang-nhap" in str(sent[0]["body"])
    assert sent[0]["max_attempts"] == 1
    assert db_session.scalars(select(PasswordResetToken)).all() == []
    audits = db_session.scalars(
        select(AuditLog).where(
            AuditLog.actor_user_id == user.id,
            AuditLog.action == "auth.password_reset_requested",
        )
    ).all()
    assert len(audits) == 1
    assert audits[0].details == {"delivery": "google_only_reminder"}

    # Within 60s cooldown -> ignored
    request_reset(
        db_session,
        email=user.email,
        settings=settings,
        now=START + timedelta(seconds=30),
        ip_address="127.0.0.1",
        request_id="req-g2",
        send=fake_send,
    )
    assert len(sent) == 1

    # After cooldown -> sends a 2nd email
    request_reset(
        db_session,
        email=user.email,
        settings=settings,
        now=START + timedelta(seconds=61),
        ip_address="127.0.0.1",
        request_id="req-g3",
        send=fake_send,
    )
    assert len(sent) == 2


@pytest.mark.postgres
def test_request_reset_password_and_google_linked_user_normalizes_email_and_rotates_token(
    db_session: Session,
) -> None:
    user = _make_user(
        db_session,
        email="linkeduser@example.com",
        password_hash=hash_password(PASSWORD_A),
        google_sub="sub-linked",
    )
    sent: list[dict[str, object]] = []
    settings = _smtp_settings()

    def fake_send(**kwargs: object) -> int:
        sent.append(kwargs)
        return 1

    request_reset(
        db_session,
        email="  LinkedUser@Example.COM  ",
        settings=settings,
        now=START,
        ip_address="127.0.0.1",
        request_id="req-l1",
        send=fake_send,
    )
    assert len(sent) == 1
    assert sent[0]["recipient"] == "linkeduser@example.com"
    assert sent[0]["subject"] == RESET_EMAIL_SUBJECT
    assert sent[0]["max_attempts"] == 1
    raw_token_1 = _extract_token_from_body(str(sent[0]["body"]))

    rows = db_session.scalars(
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(PasswordResetToken.created_at)
    ).all()
    assert len(rows) == 1
    assert rows[0].token_hash == hash_token(raw_token_1)
    assert rows[0].token_hash != raw_token_1
    assert rows[0].used_at is None
    assert rows[0].expires_at == START + timedelta(minutes=30)

    # Within 60s cooldown -> ignored
    request_reset(
        db_session,
        email="linkeduser@example.com",
        settings=settings,
        now=START + timedelta(seconds=30),
        ip_address="127.0.0.1",
        request_id="req-l2",
        send=fake_send,
    )
    assert len(sent) == 1

    # After cooldown -> rotates token (first invalidated)
    t_rotate = START + timedelta(seconds=61)
    request_reset(
        db_session,
        email="linkeduser@example.com",
        settings=settings,
        now=t_rotate,
        ip_address="127.0.0.1",
        request_id="req-l3",
        send=fake_send,
    )
    assert len(sent) == 2
    raw_token_2 = _extract_token_from_body(str(sent[1]["body"]))
    assert raw_token_2 != raw_token_1

    rows = db_session.scalars(
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(PasswordResetToken.created_at)
    ).all()
    assert len(rows) == 2
    assert rows[0].used_at == t_rotate
    assert rows[1].used_at is None
    assert rows[1].token_hash == hash_token(raw_token_2)

    # MailError during send rolls back new token row and returns without raising
    t_fail = START + timedelta(seconds=130)

    def failing_send(**kwargs: object) -> int:
        raise MailError("smtp_down", 1)

    request_reset(
        db_session,
        email="linkeduser@example.com",
        settings=settings,
        now=t_fail,
        ip_address="127.0.0.1",
        request_id="req-l4",
        send=failing_send,
    )
    rows_after_fail = db_session.scalars(
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(PasswordResetToken.created_at)
    ).all()
    assert len(rows_after_fail) == 2
    assert rows_after_fail[1].used_at is None


@pytest.mark.postgres
def test_reset_password_updates_hash_unlocks_verifies_revokes_sessions_and_rejects_reuse(
    db_session: Session,
) -> None:
    user = _make_user(
        db_session,
        email="reset-ok@example.com",
        failed_login_count=5,
        locked_until=START + timedelta(minutes=15),
        email_verified_at=None,
    )
    s1 = _make_session(db_session, user_id=user.id, seed="session-token-1")
    s2 = _make_session(db_session, user_id=user.id, seed="session-token-2")

    sent: list[dict[str, object]] = []
    request_reset(
        db_session,
        email=user.email,
        settings=_smtp_settings(),
        now=START,
        ip_address="127.0.0.1",
        request_id="req-r1",
        send=lambda **kwargs: sent.append(kwargs) or 1,
    )
    raw_token = _extract_token_from_body(str(sent[0]["body"]))
    t_reset = START + timedelta(minutes=5)

    # 1. Invalid password (short / same as email) must NOT consume valid token
    for bad_password in ("short", user.email):
        with pytest.raises(ApiError) as bad_exc:
            reset_password(
                db_session,
                raw_token=raw_token,
                new_password=bad_password,
                now=t_reset,
                ip_address="127.0.0.1",
                request_id="req-bad-pw",
            )
        assert bad_exc.value.status_code == 422
        assert bad_exc.value.code == "validation_error"
        assert bad_exc.value.details[0]["field"] == "new_password"

        token_row = db_session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw_token))
        )
        assert token_row is not None
        assert token_row.used_at is None

    # 2. Valid password updates hash, unlocks, verifies email, revokes sessions, audits
    updated_user = reset_password(
        db_session,
        raw_token=raw_token,
        new_password="mat-khau-moi-1234",
        now=t_reset,
        ip_address="127.0.0.1",
        request_id="req-ok-pw",
    )
    db_session.refresh(updated_user)
    assert verify_password(updated_user.password_hash, "mat-khau-moi-1234") is True
    assert updated_user.failed_login_count == 0
    assert updated_user.locked_until is None
    assert updated_user.email_verified_at == t_reset

    db_session.refresh(s1)
    db_session.refresh(s2)
    assert s1.revoked_at == t_reset
    assert s2.revoked_at == t_reset

    token_row = db_session.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw_token))
    )
    assert token_row is not None
    assert token_row.used_at == t_reset

    audit_row = db_session.scalar(
        select(AuditLog).where(
            AuditLog.actor_user_id == user.id,
            AuditLog.action == "auth.password_reset_completed",
        )
    )
    assert audit_row is not None

    # 3. Reuse rejected
    with pytest.raises(ApiError) as reuse_exc:
        reset_password(
            db_session,
            raw_token=raw_token,
            new_password="mat-khau-moi-5678",
            now=t_reset + timedelta(seconds=10),
            ip_address="127.0.0.1",
            request_id="req-reuse",
        )
    assert reuse_exc.value.status_code == 400
    assert reuse_exc.value.code == "invalid_or_expired_token"


@pytest.mark.postgres
@pytest.mark.parametrize(
    "case",
    ["expired", "inactive", "admin", "google_only"],
)
def test_reset_password_rejects_expired_inactive_admin_and_google_only_tokens(
    db_session: Session,
    case: str,
) -> None:
    kwargs: dict[str, object] = {"email": f"{case}@example.com"}
    expires_at = START + timedelta(minutes=30)
    if case == "expired":
        expires_at = START - timedelta(seconds=1)
    elif case == "inactive":
        kwargs["is_active"] = False
    elif case == "admin":
        kwargs["role"] = "admin"
    elif case == "google_only":
        kwargs["password_hash"] = "!google"
        kwargs["google_sub"] = "sub-only"

    user = _make_user(db_session, **kwargs)  # type: ignore[arg-type]
    raw_token = f"raw-token-{case}-{uuid.uuid4().hex}"
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=expires_at,
            created_at=START - timedelta(minutes=5),
        )
    )
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        reset_password(
            db_session,
            raw_token=raw_token,
            new_password="mat-khau-moi-1234",
            now=START,
            ip_address="127.0.0.1",
            request_id=f"req-{case}",
        )
    assert exc.value.status_code == 400
    assert exc.value.code == "invalid_or_expired_token"


@pytest.mark.postgres
def test_api_forgot_and_reset_password_end_to_end_clears_cookie_and_revokes_sessions(
    new_client,
    monkeypatch,
) -> None:
    from app.services import password_reset
    from tests.helpers import login, register

    sent: list[dict[str, object]] = []
    monkeypatch.setattr(password_reset, "send_mail", lambda **kw: (sent.append(kw), 1)[1])

    client_a = new_client(
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
    )
    client_b = new_client(
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
    )

    email = "resetflow@example.com"
    assert register(client_a, email, PASSWORD_A).status_code == 201
    assert login(client_a, email, PASSWORD_A).status_code == 200
    assert login(client_b, email, PASSWORD_A).status_code == 200

    forgot = client_a.post(
        "/api/v1/auth/forgot-password",
        json={"email": "  ResetFlow@Example.COM  "},
    )
    assert forgot.status_code == 200
    assert forgot.json()["message"] == password_reset.FORGOT_PASSWORD_MESSAGE
    assert len(sent) == 1
    assert sent[0]["recipient"] == email
    raw_token = _extract_token_from_body(str(sent[0]["body"]))

    same_email = client_a.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": email},
    )
    assert same_email.status_code == 422
    assert same_email.json()["error"]["code"] == "validation_error"
    assert same_email.json()["error"]["details"][0]["field"] == "new_password"

    reset = client_a.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "mat-khau-moi-999"},
    )
    assert reset.status_code == 200
    assert reset.json() == {"reset": True}
    set_cookie = reset.headers.get("set-cookie", "").lower()
    assert "ipr_session=" in set_cookie
    assert ("max-age=0" in set_cookie) or ('ipr_session=""' in set_cookie)

    assert client_a.get("/api/v1/auth/me").status_code == 401
    assert client_b.get("/api/v1/auth/me").status_code == 401

    assert login(client_a, email, PASSWORD_A).status_code == 401
    assert login(client_a, email, "mat-khau-moi-999").status_code == 200


@pytest.mark.postgres
def test_api_auth_me_reports_has_password_for_password_google_linked_and_google_only(
    new_client,
    db_session: Session,
) -> None:
    from app.api.deps import SESSION_COOKIE_NAME
    from app.core.security import new_session_token
    from tests.helpers import csrf_headers, login, register

    client = new_client()

    # Password-only user
    assert register(client, "pw-only@example.com", PASSWORD_A).status_code == 201
    assert login(client, "pw-only@example.com", PASSWORD_A).status_code == 200
    me_pw = client.get("/api/v1/auth/me")
    assert me_pw.status_code == 200
    assert me_pw.json()["has_password"] is True

    # Password + Google-linked user
    linked = _make_user(
        db_session,
        email="pw-google@example.com",
        password_hash=hash_password(PASSWORD_A),
        google_sub="sub-linked-api",
    )
    client_linked = new_client()
    assert login(client_linked, linked.email, PASSWORD_A).status_code == 200
    me_linked = client_linked.get("/api/v1/auth/me")
    assert me_linked.status_code == 200
    assert me_linked.json()["has_password"] is True

    # Google-only user (password_hash="!google")
    google_only = _make_user(
        db_session,
        email="g-only-api@example.com",
        password_hash="!google",
        google_sub="sub-only-api",
    )
    raw_session_token = new_session_token()
    _make_session(db_session, user_id=google_only.id, seed=raw_session_token)
    client_google = new_client()
    client_google.cookies.set(SESSION_COOKIE_NAME, raw_session_token)

    me_google = client_google.get("/api/v1/auth/me")
    assert me_google.status_code == 200
    assert me_google.json()["has_password"] is False
    csrf = me_google.json()["csrf_token"]

    change_resp = client_google.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_A, "new_password": "mat-khau-moi-999"},
        headers=csrf_headers(csrf),
    )
    assert change_resp.status_code == 400
    assert change_resp.json()["error"]["code"] == "password_not_set"


@pytest.mark.postgres
def test_api_change_password_keeps_current_session_revokes_others_and_invalidates_reset_tokens(
    new_client,
    db_session: Session,
    monkeypatch,
) -> None:
    from app.services import password_reset
    from tests.helpers import csrf_headers, login, register

    sent: list[dict[str, object]] = []
    monkeypatch.setattr(password_reset, "send_mail", lambda **kw: (sent.append(kw), 1)[1])

    client_a = new_client(
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
    )
    client_b = new_client(
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
    )

    email = "changeflow@example.com"
    assert register(client_a, email, PASSWORD_A).status_code == 201
    login_a = login(client_a, email, PASSWORD_A)
    assert login_a.status_code == 200
    csrf_a = login_a.json()["csrf_token"]
    assert login(client_b, email, PASSWORD_A).status_code == 200

    # Request a forgot-password token that stays unused
    forgot = client_a.post("/api/v1/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200
    assert len(sent) == 1
    unused_reset_token = _extract_token_from_body(str(sent[0]["body"]))

    # Missing CSRF -> 403 csrf_failed
    no_csrf = client_a.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_A, "new_password": "mat-khau-moi-999"},
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "csrf_failed"

    # Wrong current_password -> 400 invalid_current_password, both sessions remain valid
    wrong_cur = client_a.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong-current-password", "new_password": "mat-khau-moi-999"},
        headers=csrf_headers(csrf_a),
    )
    assert wrong_cur.status_code == 400
    assert wrong_cur.json()["error"]["code"] == "invalid_current_password"
    assert client_a.get("/api/v1/auth/me").status_code == 200
    assert client_b.get("/api/v1/auth/me").status_code == 200

    # new_password == current_password -> 422 same_as_current
    same_cur = client_a.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_A, "new_password": PASSWORD_A},
        headers=csrf_headers(csrf_a),
    )
    assert same_cur.status_code == 422
    assert same_cur.json()["error"]["code"] == "validation_error"
    assert any(
        d["field"] == "new_password" and d["code"] == "same_as_current"
        for d in same_cur.json()["error"]["details"]
    )

    # new_password == email -> 422 same_as_email
    same_email = client_a.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_A, "new_password": email},
        headers=csrf_headers(csrf_a),
    )
    assert same_email.status_code == 422
    assert same_email.json()["error"]["code"] == "validation_error"
    assert any(
        d["field"] == "new_password" and d["code"] == "same_as_email"
        for d in same_email.json()["error"]["details"]
    )

    # Valid change -> 200, keeps session A, revokes session B, invalidates reset token, audits
    ok = client_a.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_A, "new_password": "mat-khau-moi-999"},
        headers=csrf_headers(csrf_a),
    )
    assert ok.status_code == 200
    assert ok.json() == {"changed": True, "revoked_other_sessions": 1}

    assert client_a.get("/api/v1/auth/me").status_code == 200
    assert client_b.get("/api/v1/auth/me").status_code == 401

    stale_reset = client_a.post(
        "/api/v1/auth/reset-password",
        json={"token": unused_reset_token, "new_password": "mat-khau-moi-777"},
    )
    assert stale_reset.status_code == 400
    assert stale_reset.json()["error"]["code"] == "invalid_or_expired_token"

    user = db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    audit_row = db_session.scalar(
        select(AuditLog).where(
            AuditLog.actor_user_id == user.id,
            AuditLog.action == "auth.password_changed",
        )
    )
    assert audit_row is not None
    assert audit_row.details == {"revoked_other_sessions": 1}


@pytest.mark.postgres
def test_api_admin_can_change_password_but_cannot_reset_via_email(
    new_client,
    db_session: Session,
    monkeypatch,
) -> None:
    from app.services import password_reset
    from tests.helpers import csrf_headers, login

    sent: list[dict[str, object]] = []
    monkeypatch.setattr(password_reset, "send_mail", lambda **kw: (sent.append(kw), 1)[1])

    admin = _make_user(db_session, email="admin-api@example.com", role="admin")
    client = new_client(
        IPRM_SMTP_URL="smtp://mailpit:1025",
        IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173",
    )

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": admin.email})
    assert forgot.status_code == 200
    assert forgot.json()["message"] == password_reset.FORGOT_PASSWORD_MESSAGE
    assert sent == []

    login_resp = login(client, admin.email, PASSWORD_A)
    assert login_resp.status_code == 200
    csrf = login_resp.json()["csrf_token"]

    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD_A, "new_password": "admin-mat-khau-moi-999"},
        headers=csrf_headers(csrf),
    )
    assert changed.status_code == 200
    assert changed.json() == {"changed": True, "revoked_other_sessions": 0}
