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
