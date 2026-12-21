"""Lịch phiên giao dịch Forex (OANDA): Chủ nhật 17:00 → Thứ sáu 17:00 theo giờ America/New_York."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

NY_TZ = ZoneInfo("America/New_York")
_SESSION_BOUNDARY = time(17, 0)

# Ngày nghỉ toàn phần mặc định của thị trường FX bán lẻ (Giáng sinh và Tết Dương lịch).
DEFAULT_FX_HOLIDAYS: frozenset[tuple[int, int]] = frozenset({(12, 25), (1, 1)})


def fx_market_state(
    moment: datetime,
    *,
    holidays: frozenset[date] | None = None,
) -> Literal["open", "closed"]:
    """Xác định phiên FX đang mở hay đóng cửa tại `moment`, tự xử lý EST/EDT qua zoneinfo."""
    aware = moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
    local = aware.astimezone(NY_TZ)
    local_date = local.date()

    if holidays is not None:
        if local_date in holidays:
            return "closed"
    elif (local_date.month, local_date.day) in DEFAULT_FX_HOLIDAYS:
        return "closed"

    weekday = local.weekday()  # Thứ 2 = 0 ... Thứ 6 = 4, Thứ 7 = 5, Chủ nhật = 6
    clock = local.timetz().replace(tzinfo=None)
    if weekday == 5:
        return "closed"
    if weekday == 4 and clock >= _SESSION_BOUNDARY:
        return "closed"
    if weekday == 6 and clock < _SESSION_BOUNDARY:
        return "closed"
    return "open"
