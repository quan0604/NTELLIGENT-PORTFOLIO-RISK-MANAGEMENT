"""Kiểu dùng chung cho schema: thời điểm RFC 3339 UTC không có phần lẻ, ví dụ 2026-10-15T09:00:00Z."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from pydantic import PlainSerializer


def format_rfc3339(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


Rfc3339 = Annotated[datetime, PlainSerializer(format_rfc3339, return_type=str)]
