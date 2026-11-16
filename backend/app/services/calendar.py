"""Lịch phiên XNYS và ngày theo giờ New York cho T08. Bọc exchange_calendars (ghim 4.13.3).

Chỉ module này được import exchange_calendars. Lịch dựng từ 2015-01-01 đến hôm nay theo giờ New York cộng
HORIZON_DAYS, lấy từ đồng hồ tiêm vào (get_now). Lịch được cache. Khi ngày yêu cầu vượt biên của bản cache, lịch
được dựng lại đúng một lần. Nếu vẫn vượt, CalendarRangeError được ném. Service đổi nó thành 422, không để 500.
"""

from __future__ import annotations

import threading
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
from exchange_calendars.errors import DateOutOfBounds

NEW_YORK = ZoneInfo("America/New_York")
# Ngày giao dịch sớm nhất được nhận (openapi: TransactionCreate.trade_date, HoldingsAsOf).
EARLIEST_TRADE_DATE = date(2015, 1, 1)
# Cửa sổ tương lai của lịch, tính từ ngày New York hiện tại theo đồng hồ tiêm vào.
HORIZON_DAYS = 365

_lock = threading.Lock()
# (phiên cuối có trong lịch, lịch). Biên là phiên cuối thật, vì exchange_calendars từ chối ngày sau phiên cuối.
_cache: tuple[date, xcals.ExchangeCalendar] | None = None


class CalendarRangeError(Exception):
    """Ngày nằm ngoài khoảng lịch dựng được, kể cả sau khi dựng lại."""


def new_york_today(now: datetime) -> date:
    """Ngày hiện tại theo giờ New York, tính từ một thời điểm bất kỳ (có múi giờ)."""
    return now.astimezone(NEW_YORK).date()


def _build(end: date) -> tuple[date, xcals.ExchangeCalendar]:
    cal = xcals.get_calendar("XNYS", start=EARLIEST_TRADE_DATE.isoformat(), end=end.isoformat())
    return cal.last_session.date(), cal


def _calendar_covering(day: date, now: datetime) -> xcals.ExchangeCalendar:
    """Lịch có phủ day. Dựng lại tối đa một lần. Không phủ được thì CalendarRangeError."""
    global _cache
    if day < EARLIEST_TRADE_DATE:
        raise CalendarRangeError(day.isoformat())
    with _lock:
        if _cache is None or day > _cache[0]:
            end = new_york_today(now) + timedelta(days=HORIZON_DAYS)
            if day > end:
                raise CalendarRangeError(day.isoformat())
            _cache = _build(end)
            if day > _cache[0]:
                raise CalendarRangeError(day.isoformat())
        return _cache[1]


def is_xnys_session(day: date, now: datetime) -> bool:
    """True nếu day là phiên XNYS. Ném CalendarRangeError nếu day nằm ngoài lịch."""
    cal = _calendar_covering(day, now)
    if day < cal.first_session.date():
        # Trước phiên đầu của lịch (ví dụ 2015-01-01 là ngày lễ): không phải phiên.
        return False
    try:
        return bool(cal.is_session(day.isoformat()))
    except DateOutOfBounds:
        raise CalendarRangeError(day.isoformat()) from None


def xnys_sessions_through(end: date, now: datetime) -> list[date]:
    """Mọi phiên XNYS từ EARLIEST_TRADE_DATE đến end. Ném CalendarRangeError nếu end nằm ngoài lịch."""
    if end < EARLIEST_TRADE_DATE:
        return []
    cal = _calendar_covering(end, now)
    stop = min(end, cal.last_session.date())
    try:
        start = max(EARLIEST_TRADE_DATE, cal.first_session.date())
        return [stamp.date() for stamp in cal.sessions_in_range(start.isoformat(), stop.isoformat())]
    except DateOutOfBounds:
        raise CalendarRangeError(end.isoformat()) from None
