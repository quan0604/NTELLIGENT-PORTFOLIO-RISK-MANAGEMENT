"""Unit tests for email verification config, audit actions, and token service helpers."""

from __future__ import annotations

from app.core.config import Settings
from app.services.audit import AUDIT_ACTIONS


def test_settings_email_verification_defaults_and_aliases() -> None:
    defaults = Settings(_env_file=None)
    assert defaults.email_verification_required is False
    assert defaults.email_verification_ttl_hours == 24
    assert defaults.email_verification_resend_cooldown_seconds == 60

    configured = Settings(
        _env_file=None,
        IPRM_EMAIL_VERIFICATION_REQUIRED=True,
        IPRM_EMAIL_VERIFICATION_TTL_HOURS=48,
        IPRM_EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS=120,
    )
    assert configured.email_verification_required is True
    assert configured.email_verification_ttl_hours == 48
    assert configured.email_verification_resend_cooldown_seconds == 120


def test_audit_actions_include_email_verification() -> None:
    assert "auth.email_verified" in AUDIT_ACTIONS
    assert "auth.verification_email_resent" in AUDIT_ACTIONS


def test_generate_token_hashes_with_sha256() -> None:
    import hashlib

    from app.services.email_verification import generate_token, hash_token

    raw, digest = generate_token()
    assert len(raw) >= 32
    assert len(digest) == 64
    assert digest == hashlib.sha256(raw.encode("utf-8")).hexdigest()
    assert hash_token(raw) == digest


def test_build_verification_url_strips_trailing_slash() -> None:
    from app.services.email_verification import build_verification_url

    settings = Settings(_env_file=None, IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173/")
    url = build_verification_url(settings, "abc+123")
    assert url == "http://127.0.0.1:5173/#/xac-thuc-email?token=abc%2B123"


def test_require_smtp_ready_rejects_missing_or_invalid_config() -> None:
    import pytest

    from app.core.errors import ApiError
    from app.services.email_verification import require_smtp_ready

    missing = Settings(_env_file=None, IPRM_SMTP_URL="")
    with pytest.raises(ApiError) as exc_info:
        require_smtp_ready(missing)
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "email_provider_not_configured"

    invalid = Settings(
        _env_file=None,
        IPRM_SMTP_URL="smtp://mail.example.com:587",
        IPRM_SMTP_USER="user",
        IPRM_SMTP_PASSWORD="secret",
        IPRM_SMTP_STARTTLS=False,
    )
    with pytest.raises(ApiError) as exc_info2:
        require_smtp_ready(invalid)
    assert exc_info2.value.status_code == 503
    assert exc_info2.value.code == "email_provider_not_configured"

    valid = Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025")
    require_smtp_ready(valid)


def test_verify_token_rejects_blank_and_whitespace() -> None:
    from datetime import UTC, datetime
    from unittest.mock import MagicMock

    import pytest

    from app.core.errors import ApiError
    from app.services.email_verification import verify_token

    db = MagicMock()
    now = datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC)
    for bad in ("", "   ", "\t\n"):
        with pytest.raises(ApiError) as exc_info:
            verify_token(db, raw_token=bad, now=now, ip_address=None, request_id=None)
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == "invalid_or_expired_token"
    db.scalar.assert_not_called()


def test_issue_and_send_uses_max_attempts_one_and_maps_mail_error() -> None:
    import uuid
    from datetime import UTC, datetime
    from unittest.mock import MagicMock

    import pytest

    from app.core.errors import ApiError
    from app.db.models import User
    from app.services.email_verification import issue_and_send
    from app.services.mailer import MailError

    user = User(
        id=uuid.uuid4(),
        email="alice@example.com",
        password_hash="!test",
        display_name="Alice",
        role="user",
        is_active=True,
        failed_login_count=0,
    )
    settings = Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025", IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173")
    now = datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC)
    db = MagicMock()
    captured: list[dict] = []

    def fake_send(**kwargs):
        captured.append(kwargs)
        return 1

    token_row = issue_and_send(db, user=user, settings=settings, now=now, send=fake_send)
    assert len(token_row.token_hash) == 64
    assert captured[0]["max_attempts"] == 1
    assert captured[0]["recipient"] == "alice@example.com"
    assert "#/xac-thuc-email?token=" in captured[0]["body"]
    # Đảm bảo không lưu token gốc vào token_hash
    raw_token = captured[0]["body"].split("token=", 1)[1].split()[0]
    assert token_row.token_hash != raw_token

    def failing_send(**kwargs):
        raise MailError("smtp_unreachable", 1)

    with pytest.raises(ApiError) as exc_info:
        issue_and_send(db, user=user, settings=settings, now=now, send=failing_send)
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "email_delivery_failed"


def test_register_response_and_auth_me_verification_fields() -> None:
    from datetime import UTC, datetime

    from app.schemas.auth import (
        AuthMeOut,
        RegisterResponse,
        ResendVerificationRequest,
        ResendVerificationResponse,
        UserOut,
        VerifyEmailRequest,
        VerifyEmailResponse,
    )

    user = UserOut(id="u1", email="a@example.com", display_name="A", role="user")
    reg_default = RegisterResponse(user=user)
    assert reg_default.verification_required is False
    reg_req = RegisterResponse(user=user, verification_required=True)
    assert reg_req.verification_required is True

    me = AuthMeOut(
        user=user,
        csrf_token="c",
        session_expires_at=datetime(2026, 12, 21, 9, 0, 0, tzinfo=UTC),
        session_created_at=datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC),
        google_linked=False,
        email_verified=True,
    )
    assert me.email_verified is True

    assert VerifyEmailRequest(token="  abc123  ").token == "abc123"
    assert VerifyEmailResponse(verified=True).verified is True
    assert ResendVerificationRequest(email="  USER@Example.COM ").email == "user@example.com"
    assert ResendVerificationResponse(message="ok").message == "ok"


def test_issue_and_send_uses_monkeypatched_send_mail(monkeypatch) -> None:
    import uuid
    from datetime import UTC, datetime
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services import email_verification

    calls: list[str] = []
    monkeypatch.setattr(email_verification, "send_mail", lambda **kw: (calls.append(kw["recipient"]), 1)[1])

    user = User(
        id=uuid.uuid4(),
        email="patch@example.com",
        password_hash="!test",
        display_name="Patch",
        role="user",
        is_active=True,
        failed_login_count=0,
    )
    settings = Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025", IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173")
    email_verification.issue_and_send(MagicMock(), user=user, settings=settings, now=datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC))
    assert calls == ["patch@example.com"]


def test_resend_for_email_hides_smtp_errors_and_rolls_back(monkeypatch) -> None:
    import uuid
    from datetime import UTC, datetime
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services import email_verification
    from app.services.mailer import MailError

    user = User(
        id=uuid.uuid4(),
        email="unverified@example.com",
        password_hash="!test",
        display_name="Unv",
        role="user",
        is_active=True,
        failed_login_count=0,
        email_verified_at=None,
    )
    db = MagicMock()
    db.scalar.side_effect = [user, None]

    # Trường hợp 1: thiếu cấu hình SMTP — phải im lặng, không ném 503 làm lộ email.
    no_smtp = Settings(_env_file=None, IPRM_SMTP_URL="")
    email_verification.resend_for_email(
        db,
        email="unverified@example.com",
        settings=no_smtp,
        now=datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC),
        ip_address=None,
        request_id="r1",
    )

    # Trường hợp 2: lỗi gửi SMTP giữa chừng — phải rollback và im lặng.
    db.scalar.side_effect = [user, None]
    monkeypatch.setattr(email_verification, "send_mail", lambda **_kw: (_ for _ in ()).throw(MailError("smtp_unreachable", 1)))
    with_smtp = Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025")
    email_verification.resend_for_email(
        db,
        email="unverified@example.com",
        settings=with_smtp,
        now=datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC),
        ip_address=None,
        request_id="r2",
    )
    assert db.rollback.call_count == 2
    assert db.commit.call_count == 0


def test_verify_token_rejects_expired_token() -> None:
    import uuid
    from datetime import UTC, datetime, timedelta
    from unittest.mock import MagicMock

    import pytest

    from app.core.errors import ApiError
    from app.db.models import EmailVerificationToken
    from app.services.email_verification import verify_token

    now = datetime(2026, 12, 20, 9, 0, 0, tzinfo=UTC)
    expired_row = EmailVerificationToken(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        token_hash="b" * 64,
        expires_at=now - timedelta(seconds=1),
        used_at=None,
        created_at=now - timedelta(hours=25),
    )
    db = MagicMock()
    db.scalar.return_value = expired_row

    with pytest.raises(ApiError) as exc_info:
        verify_token(db, raw_token="some-expired-token", now=now, ip_address=None, request_id=None)
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "invalid_or_expired_token"
