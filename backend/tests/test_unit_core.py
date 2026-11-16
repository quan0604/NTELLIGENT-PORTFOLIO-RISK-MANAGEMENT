"""Kiểm thử không cần PostgreSQL: mật khẩu, CSRF, mã phiên, risk_category, chính sách, cấu hình."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest

from app.core.config import ConfigurationError, Settings
from app.core.request_id import new_request_id
from app.core.security import (
    csrf_matches,
    csrf_token_for,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.services.auth import default_display_name, password_policy_details
from app.services.risk_profile import compute_risk_category
from app.schemas.profile import RiskProfileInput
from pydantic import ValidationError

SECRET = "unit-test-secret-key-0123456789"


def test_password_hash_is_argon2id_and_verifies() -> None:
    hashed = hash_password("mat-khau-du-dai-10")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "mat-khau-du-dai-10") is True
    assert verify_password(hashed, "sai-mat-khau-hoan-toan") is False


def test_verify_returns_false_for_malformed_hash() -> None:
    assert verify_password("khong-phai-hash", "bat-ky-mat-khau") is False


def test_csrf_token_is_deterministic_per_session_and_secret() -> None:
    token = csrf_token_for(SECRET, "session-a")
    assert token == csrf_token_for(SECRET, "session-a")
    assert token != csrf_token_for(SECRET, "session-b")
    assert token != csrf_token_for("another-secret-key-0123456789", "session-a")
    assert "=" not in token  # base64 không đệm


def test_csrf_matches_only_the_same_session() -> None:
    token_a = csrf_token_for(SECRET, "session-a")
    assert csrf_matches(SECRET, "session-a", token_a) is True
    assert csrf_matches(SECRET, "session-b", token_a) is False  # token của phiên A không dùng cho B
    assert csrf_matches(SECRET, "session-a", None) is False
    assert csrf_matches(SECRET, "session-a", "") is False


def test_session_token_hash_is_sha256_hex_64_chars() -> None:
    digest = hash_session_token("ma-phien-mau")
    assert len(digest) == 64
    assert re.fullmatch(r"[0-9a-f]{64}", digest)
    assert "ma-phien-mau" not in digest


@pytest.mark.parametrize(
    ("volatility", "loss", "horizon", "expected"),
    [
        ("low", Decimal("5.00"), 2, "conservative"),  # 0 + 0 + 0 = 0
        ("medium", Decimal("9.99"), 2, "conservative"),  # 1 + 0 + 0 = 1
        ("low", Decimal("10.00"), 3, "conservative"),  # 0 + 1 + 1 = 2
        ("low", Decimal("10.00"), 10, "balanced"),  # 0 + 1 + 2 = 3, ngưỡng dưới của balanced
        ("medium", Decimal("20.00"), 10, "balanced"),  # 1 + 1 + 2 = 4
        ("high", Decimal("25.00"), 10, "aggressive"),  # 2 + 2 + 2 = 6
        ("high", Decimal("24.99"), 9, "balanced"),  # 2 + 1 + 1 = 4
        ("high", Decimal("30.00"), 2, "balanced"),  # 2 + 2 + 0 = 4
        ("high", Decimal("30.00"), 9, "aggressive"),  # 2 + 2 + 1 = 5
    ],
)
def test_risk_category_thresholds(volatility: str, loss: Decimal, horizon: int, expected: str) -> None:
    assert compute_risk_category(volatility_tolerance=volatility, loss_tolerance_pct=loss, horizon_years=horizon) == expected


def test_risk_category_boundary_mau_example_is_balanced() -> None:
    # Ví dụ trong docs/hop-dong/mau/ho-so-rui-ro.json: medium, 20.00, 10 năm -> balanced.
    assert (
        compute_risk_category(volatility_tolerance="medium", loss_tolerance_pct=Decimal("20.00"), horizon_years=10)
        == "balanced"
    )


def test_password_policy_reports_too_short_and_same_as_email() -> None:
    details = password_policy_details("ngan", "a@x.com")
    assert {(d["field"], d["code"]) for d in details} == {("password", "too_short")}
    details = password_policy_details("a@x.com", "a@x.com")
    assert ("password", "same_as_email") in {(d["field"], d["code"]) for d in details}


def test_password_policy_accepts_ten_chars_and_rejects_129() -> None:
    assert password_policy_details("x" * 10, "a@x.com") == []
    too_long = password_policy_details("x" * 129, "a@x.com")
    assert [(d["field"], d["code"]) for d in too_long] == [("password", "too_long")]


def test_default_display_name_is_local_part_lowercased() -> None:
    assert default_display_name("An.Nguyen@Example.com") == "an.nguyen"


def test_request_id_format() -> None:
    rid = new_request_id()
    assert re.fullmatch(r"req_[a-z0-9]{12}", rid)


def test_settings_require_secret_key_and_database_url_with_clear_messages() -> None:
    empty = Settings(_env_file=None, secret_key=None, database_url=None)
    with pytest.raises(ConfigurationError, match="SECRET_KEY"):
        empty.require_secret_key()
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        empty.require_database_url()


def test_allowed_origins_parsed_from_comma_list() -> None:
    settings = Settings(
        _env_file=None,
        allowed_origins="http://127.0.0.1:5173/, https://demo.example.com",
    )
    assert settings.allowed_origin_set == frozenset({"http://127.0.0.1:5173", "https://demo.example.com"})


def test_secure_cookie_rejects_short_secret_key_without_echoing_it() -> None:
    weak = "khoa-yeu-18-ky-tu-xyz"
    settings = Settings(_env_file=None, secret_key=weak, cookie_secure=True)
    with pytest.raises(ConfigurationError, match="SECRET_KEY") as info:
        settings.require_secret_key()
    assert weak not in str(info.value)


def test_secure_cookie_rejects_dev_only_key_even_when_long() -> None:
    dev_key = "dev-only-" + "a" * 40
    settings = Settings(_env_file=None, secret_key=dev_key, cookie_secure=True)
    with pytest.raises(ConfigurationError, match="dev-only") as info:
        settings.require_secret_key()
    assert dev_key not in str(info.value)


def test_secure_cookie_accepts_strong_key_and_insecure_mode_accepts_dev_key() -> None:
    strong = Settings(_env_file=None, secret_key="a" * 32, cookie_secure=True)
    assert strong.require_secret_key() == "a" * 32
    dev = Settings(_env_file=None, secret_key="dev-only-change-me", cookie_secure=False)
    assert dev.require_secret_key() == "dev-only-change-me"


# ---------------------------------------------------------------- chữ số Unicode không được coi là số (QA-104)



_BASE_RISK = {
    "goal": "balanced_growth",
    "horizon_years": 10,
    "volatility_tolerance": "medium",
    "liquidity_need": "low",
    "investment_style": "passive",
}


@pytest.mark.parametrize("loss", ["١٠", "１０", "１٠.５"])
def test_loss_tolerance_rejects_unicode_digits(loss: str) -> None:
    with pytest.raises(ValidationError) as info:
        RiskProfileInput(**_BASE_RISK, loss_tolerance_pct=loss)
    assert any(err["loc"] == ("loss_tolerance_pct",) for err in info.value.errors()), info.value.errors()


@pytest.mark.parametrize("loss", ["10", "10.50", "0", "100"])
def test_loss_tolerance_accepts_ascii_numbers(loss: str) -> None:
    profile = RiskProfileInput(**_BASE_RISK, loss_tolerance_pct=loss)
    assert profile.loss_tolerance_pct == loss
