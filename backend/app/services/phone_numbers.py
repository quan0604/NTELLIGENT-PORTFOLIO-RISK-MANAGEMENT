"""Chuẩn hóa và kiểm tra số di động Việt Nam (E.164)."""

from __future__ import annotations

import re

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType

INVALID_PHONE_MESSAGE = "Số điện thoại di động Việt Nam không hợp lệ (ví dụ: 0912345678 hoặc +84912345678)."
_ALLOWED_INPUT_RE = re.compile(r"^(?:0|\+84)[0-9 \-]*[0-9]$")


class InvalidPhoneNumberError(ValueError):
    """Số điện thoại không phải số di động Việt Nam hợp lệ."""


def normalize_vn_mobile(value: str) -> str:
    """Chuẩn hóa số di động Việt Nam dạng `0...` hoặc `+84...` về E.164 (`+84...`).

    Cho phép dấu cách và dấu gạch nối phân tách hợp lệ. Từ chối số bàn, số quốc gia khác,
    số cũ sai độ dài, phần mở rộng và ký tự lạ.
    """
    if not isinstance(value, str):
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE)

    cleaned = value.strip()
    if not cleaned or not _ALLOWED_INPUT_RE.match(cleaned):
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE)

    try:
        parsed = phonenumbers.parse(cleaned, "VN")
    except NumberParseException as exc:
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE) from exc

    if parsed.extension:
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE)
    if parsed.country_code != 84:
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE)
    if not phonenumbers.is_valid_number_for_region(parsed, "VN"):
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE)
    if phonenumbers.number_type(parsed) != PhoneNumberType.MOBILE:
        raise InvalidPhoneNumberError(INVALID_PHONE_MESSAGE)

    return phonenumbers.format_number(parsed, PhoneNumberFormat.E164)


def mask_phone(phone_e164: str) -> str:
    """Che phần giữa số điện thoại để an toàn khi ghi log hoặc hiển thị nội bộ."""
    if not phone_e164 or len(phone_e164) < 6:
        return "***"
    return f"{phone_e164[:3]}***{phone_e164[-3:]}"
