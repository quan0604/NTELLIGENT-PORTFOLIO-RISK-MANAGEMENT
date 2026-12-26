from __future__ import annotations

import pytest

from app.services.phone_numbers import InvalidPhoneNumberError, normalize_vn_mobile


@pytest.mark.parametrize(
    "raw",
    [
        "0912345678",
        "+84 912 345 678",
        "+84912345678",
        "0912-345-678",
        "  0912 345 678  ",
        "+84-912-345-678",
    ],
)
def test_normalize_vn_mobile(raw: str) -> None:
    assert normalize_vn_mobile(raw) == "+84912345678"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "02838234567",       # landline HCMC
        "+842438234567",     # landline Hanoi
        "+14155552671",      # US number
        "+447911123456",     # UK mobile
        "84912345678",       # missing leading +
        "091234567",         # too short
        "09123456789",       # too long
        "01621234567",       # legacy 11-digit prefix
        "0912abc678",        # non-digits
        "0912 345 678 ext 1",
    ],
)
def test_normalize_vn_mobile_rejects_invalid(raw: str) -> None:
    with pytest.raises(InvalidPhoneNumberError):
        normalize_vn_mobile(raw)
