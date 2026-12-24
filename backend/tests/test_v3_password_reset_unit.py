"""Unit tests for password reset config, audit actions, and helpers."""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import ApiError
from app.services.audit import AUDIT_ACTIONS
from app.services.auth import has_usable_password
from app.services.password_reset import (
    build_reset_url,
    generate_token,
    require_smtp_ready,
    reset_password,
)
from tests.conftest import START


def test_settings_password_reset_defaults_aliases_and_bounds() -> None:
    defaults = Settings(_env_file=None)
    assert defaults.password_reset_ttl_minutes == 30
    assert defaults.password_reset_cooldown_seconds == 60

    configured = Settings(
        _env_file=None,
        IPRM_PASSWORD_RESET_TTL_MINUTES=45,
        IPRM_PASSWORD_RESET_COOLDOWN_SECONDS=90,
    )
    assert configured.password_reset_ttl_minutes == 45
    assert configured.password_reset_cooldown_seconds == 90

    with pytest.raises(ValidationError):
        Settings(_env_file=None, IPRM_PASSWORD_RESET_TTL_MINUTES=4)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, IPRM_PASSWORD_RESET_COOLDOWN_SECONDS=5)


def test_audit_actions_include_password_events() -> None:
    assert "auth.password_reset_requested" in AUDIT_ACTIONS
    assert "auth.password_reset_completed" in AUDIT_ACTIONS
    assert "auth.password_changed" in AUDIT_ACTIONS


def test_has_usable_password_distinguishes_google_sentinel() -> None:
    assert has_usable_password(SimpleNamespace(password_hash="$argon2id$v=19$m=65536$abc")) is True
    assert has_usable_password(SimpleNamespace(password_hash="!google")) is False
    assert has_usable_password(SimpleNamespace(password_hash="")) is False


def test_generate_token_and_build_reset_url() -> None:
    raw, digest = generate_token()
    assert len(raw) >= 32
    assert digest == hashlib.sha256(raw.encode("utf-8")).hexdigest()

    settings = Settings(_env_file=None, IPRM_PUBLIC_BASE_URL="http://127.0.0.1:5173/")
    assert (
        build_reset_url(settings, "tok+1")
        == "http://127.0.0.1:5173/#/dat-lai-mat-khau?token=tok%2B1"
    )


def test_require_smtp_ready_rejects_missing_or_invalid() -> None:
    with pytest.raises(ApiError) as missing_exc:
        require_smtp_ready(Settings(_env_file=None, IPRM_SMTP_URL=""))
    assert missing_exc.value.status_code == 503
    assert missing_exc.value.code == "email_provider_not_configured"

    with pytest.raises(ApiError) as auth_no_tls_exc:
        require_smtp_ready(
            Settings(
                _env_file=None,
                IPRM_SMTP_URL="smtp://mail.example.com:587",
                IPRM_SMTP_USER="alice",
                IPRM_SMTP_PASSWORD="secret",
                IPRM_SMTP_STARTTLS=False,
            )
        )
    assert auth_no_tls_exc.value.status_code == 503
    assert auth_no_tls_exc.value.code == "email_provider_not_configured"

    require_smtp_ready(Settings(_env_file=None, IPRM_SMTP_URL="smtp://mailpit:1025"))


@pytest.mark.parametrize("raw_token", ["", "   ", "\n"])
def test_reset_password_rejects_blank_token_without_querying_db(raw_token: str) -> None:
    db = MagicMock()
    with pytest.raises(ApiError) as exc:
        reset_password(
            db,
            raw_token=raw_token,
            new_password="mat-khau-moi-1234",
            now=START,
            ip_address="127.0.0.1",
            request_id="req-blank",
        )
    assert exc.value.status_code == 400
    assert exc.value.code == "invalid_or_expired_token"
    db.scalar.assert_not_called()


def test_change_password_request_enforces_current_password_bounds() -> None:
    from app.schemas.auth import ChangePasswordRequest

    ok = ChangePasswordRequest(current_password="x", new_password="mat-khau-moi-1234")
    assert ok.current_password == "x"

    with pytest.raises(ValidationError):
        ChangePasswordRequest(current_password="", new_password="mat-khau-moi-1234")
    with pytest.raises(ValidationError):
        ChangePasswordRequest(current_password="a" * 129, new_password="mat-khau-moi-1234")
