"""Kiểu dùng chung cho schema: thời điểm RFC 3339 UTC không có phần lẻ, ví dụ 2026-10-15T09:00:00Z."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import PlainSerializer
from pydantic_core import PydanticCustomError


def format_rfc3339(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


Rfc3339 = Annotated[datetime, PlainSerializer(format_rfc3339, return_type=str)]

# Ký tự bị từ chối trong mọi chuỗi người dùng nhập (QA-201, QA-203). Surrogate không mã hóa được cho psycopg.
_LAYOUT_CHARACTERS = frozenset("\t\n\r")
_BIDI_RANGES = ((0x202A, 0x202E), (0x2066, 0x2069))


def _is_forbidden(char: str, *, allow_layout: bool) -> bool:
    if allow_layout and char in _LAYOUT_CHARACTERS:
        return False
    code = ord(char)
    if code <= 0x1F or 0x7F <= code <= 0x9F:
        return True
    if 0xD800 <= code <= 0xDFFF:
        return True
    return any(low <= code <= high for low, high in _BIDI_RANGES)


def check_text_characters(value: Any, *, allow_layout: bool = False) -> Any:
    """Từ chối C0, C1, ký tự đảo chiều U+202A..U+202E và U+2066..U+2069, surrogate.

    allow_layout=True chỉ cho phép \\t \\n \\r (dùng cho description của danh mục). Giá trị không phải chuỗi
    được trả nguyên để kiểu dữ liệu tự kiểm tra. Thông báo không in giá trị đầu vào.
    """
    if isinstance(value, str) and any(_is_forbidden(c, allow_layout=allow_layout) for c in value):
        raise PydanticCustomError("invalid_characters", "Giá trị chứa ký tự không hợp lệ.")
    return value
