"""Lịch phiên XNYS và ngày theo giờ New York cho T08. Bọc exchange_calendars (ghim 4.13.3).

Chỉ module này được import exchange_calendars. Test thay đồng hồ qua get_now, không đổi lịch.
"""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import exchange_calendars as xcals

NEW_YORK = ZoneInfo("America/New_York")
# Ngày giao dịch sớm nhất được nhận (openapi: TransactionCreate.trade_date, HoldingsAsOf).
EARLIEST_TRADE_DATE = date(2015, 1, 1)


@lru_cache(maxsize=1)
def _xnys() -> xcals.ExchangeCalendar:
    return xcals.get_calendar("XNYS")


def new_york_today(now: datetime) -> date:
    """Ngày hiện tại theo giờ New York, tính từ một thời điểm bất kỳ (có múi giờ)."""
    return now.astimezone(NEW_YORK).date()


def is_xnys_session(day: date) -> bool:
    return bool(_xnys().is_session(day.isoformat()))


def xnys_sessions_through(end: date) -> list[date]:
    """Mọi phiên XNYS từ EARLIEST_TRADE_DATE đến end (đã cắt theo phạm vi lịch có sẵn)."""
    cal = _xnys()
    last = cal.last_session.date()
    stop = min(end, last)
    if stop < EARLIEST_TRADE_DATE:
        return []
    return [stamp.date() for stamp in cal.sessions_in_range(EARLIEST_TRADE_DATE.isoformat(), stop.isoformat())]
