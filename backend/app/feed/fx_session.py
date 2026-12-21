"""Lịch phiên giao dịch Forex bán lẻ chuẩn: Chủ nhật 17:05 → Thứ sáu 16:59, nghỉ hằng ngày 16:59–17:05 America/New_York.

Lưu ý: Đây là lịch phiên chuẩn dùng để tạm dừng chốt REST khi thị trường FX đóng cửa (tiết kiệm
credit Twelve Data) và gắn nhãn `market_closed` trên UI. Lịch nghỉ lễ chi tiết ngoài Giáng sinh
(25/12) và Tết Dương lịch (01/01) vẫn cần đối chiếu với hành vi feed thật theo từng kỳ lễ.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

NY_TZ = ZoneInfo("America/New_York")
_DAILY_BREAK_START = time(16, 59)
_DAILY_BREAK_END = time(17, 5)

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
    if weekday == 4 and clock >= _DAILY_BREAK_START:
        return "closed"
    if weekday == 6 and clock < _DAILY_BREAK_END:
        return "closed"
    if weekday in (0, 1, 2, 3) and _DAILY_BREAK_START <= clock < _DAILY_BREAK_END:
        return "closed"
    return "open"
