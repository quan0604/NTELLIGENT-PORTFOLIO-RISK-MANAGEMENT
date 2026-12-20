"""Unit tests for password reset config, audit actions, and helpers."""

from __future__ import annotations

from types import SimpleNamespace
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.audit import AUDIT_ACTIONS
from app.services.auth import has_usable_password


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
