"""Render US calendar answers with the same confirmed records the UI reads."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

from app.schemas.economic import EconomicEventListOut, EconomicEventOut

VN = timezone(timedelta(hours=7))
_WORDS = {
    "CPI": r"\b(?:cpi|consumer prices?|inflation rate|chi so gia tieu dung)\b",
    "NFP": r"\b(?:nfp|non[ -]?farm(?: payrolls?)?|bang luong phi nong nghiep)\b",
    "GDP": r"\b(?:gdp|tong san pham quoc noi)\b",
    "PCE": r"\b(?:pce|personal consumption expenditures)\b",
    "FOMC": r"\b(?:fomc|fed interest rate decision|quyet dinh lai suat fed)\b",
}
_CALENDAR = re.compile(
    r"\b(?:lich kinh te|lich tin|tin kinh te|lich cong bo|economic calendar|"
    r"economic releases?|su kien kinh te|tin vi mo|cong bo vi mo|tin usd|tin my)\b"
)
_RELEASE = re.compile(
    r"\b(?:cap nhat|cong bo|vua ra|ra bao nhieu|ket qua|hom nay|hom qua|ngay mai|"
    r"moi nhat|may gio|bao gio|khi nao|tuan nay|tuan toi|latest|release[ds]?|today|tomorrow|actual)\b"
)
_STATUS = {
    "scheduled": "Sắp công bố",
    "awaiting_release": "Đang chờ công bố",
    "released": "Đã công bố",
    "cancelled": "Đã hủy",
}


@dataclass(frozen=True, slots=True)
class CalendarQuery:
    start: date
    end: date
    indicators: tuple[str, ...]
    latest: bool = False
    upcoming: bool = False
    unavailable_reason: str | None = None


def _fold(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
        if not unicodedata.combining(ch)
    )


def is_calendar_followup(message: str) -> bool:
    return bool(re.fullmatch(
        r"(?:cap nhat(?: moi nhat| lai)?|(?:da |co )?cong bo chua|"
        r"(?:da |co )?(?:so lieu|so thuc te|ket qua) chua|(?:so )?thuc te (?:la )?bao nhieu)[?.!]*",
        _fold(message).strip(),
    ))


def calendar_query(message: str, now: datetime) -> CalendarQuery | None:
    text = _fold(message)
    indicators = tuple(indicator for indicator, pattern in _WORDS.items() if re.search(pattern, text))
    daily_news = re.search(r"\b(?:co|cap nhat) tin gi\b", text) and re.search(
        r"\b(?:hom nay|hom qua|ngay mai|tuan nay|tuan sau)\b", text
    )
    if not (_CALENDAR.search(text) or daily_news or (indicators and _RELEASE.search(text))):
        return None

    today = now.astimezone(VN).date()
    if re.search(r"\b(?:ecb|boj|boe|eurozone|chau au|nhat ban|trung quoc|canada|toan cau)\b", text):
        return CalendarQuery(today, today, indicators, unavailable_reason="Lịch này hiện chỉ có các sự kiện Mỹ.")
    explicit_date = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b|\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", text)
    if explicit_date:
        year, month, day, vi_day, vi_month, vi_year = explicit_date.groups()
        try:
            selected = date(int(year or vi_year or today.year), int(month or vi_month), int(day or vi_day))
        except ValueError:
            return CalendarQuery(today, today, indicators, unavailable_reason="Ngày được hỏi chưa hợp lệ.")
        if not today - timedelta(days=29) <= selected <= today + timedelta(days=14):
            return CalendarQuery(
                today, today, indicators,
                unavailable_reason="Ngày được hỏi nằm ngoài khoảng tra cứu 29 ngày trước đến 14 ngày tới.",
            )
        return CalendarQuery(selected, selected + timedelta(days=1), indicators)
    monday = today - timedelta(days=today.weekday())
    if re.search(r"\b(?:tuan toi|tuan sau|next week)\b", text):
        return CalendarQuery(monday + timedelta(days=7), monday + timedelta(days=14), indicators, False)
    if re.search(r"\b(?:tuan nay|this week)\b", text):
        return CalendarQuery(monday, monday + timedelta(days=7), indicators, False)
    if re.search(r"\b(?:ngay mai|tomorrow)\b", text):
        today += timedelta(days=1)
    elif re.search(r"\b(?:hom qua|yesterday)\b", text):
        today -= timedelta(days=1)
    elif indicators and not re.search(r"\b(?:hom nay|today)\b", text):
        if re.search(r"\b(?:may gio|bao gio|khi nao|sap toi|next)\b", text):
            return CalendarQuery(today, today + timedelta(days=14), indicators, upcoming=True)
        return CalendarQuery(today - timedelta(days=29), today + timedelta(days=1), indicators, latest=True)
    return CalendarQuery(today, today + timedelta(days=1), indicators, False)


def _time(value: datetime) -> str:
    return value.astimezone(VN).strftime("%H:%M %d/%m/%Y")


def _value(raw: str, unit: str) -> str:
    return raw + ("%" if unit == "%" else f" {unit}".rstrip())


def _render(event: EconomicEventOut) -> str:
    period = f" (kỳ {event.period})" if event.period else ""
    fields = [_STATUS.get(event.status, "Chưa xác nhận")]
    if event.status == "released" and event.released and event.actual is not None:
        fields.append(f'Thực tế {_value(event.actual, event.unit)}')
    for label, value in (
        ("Dự báo", event.forecast), ("Kỳ trước", event.previous),
        ("Số kỳ trước ban đầu", event.revised_actual if event.status == "released" else None),
    ):
        if value is not None and event.status != "cancelled":
            fields.append(f"{label} {_value(value, event.unit)}")
    if event.source_url and not re.search(r"[\s<>]", event.source_url):
        try:
            source = urlsplit(event.source_url)
        except ValueError:
            source = None
        if source and source.scheme in {"http", "https"} and source.hostname and not source.username:
            fields.append(f"Nguồn {event.source_url}")
    time = _time(event.release_at)
    if event.release_time_estimated:
        time = f"Dự kiến {time}"
    return f"- **{time}** — {event.title}{period} · " + " · ".join(fields)


def calendar_answer(query: CalendarQuery, calendar: EconomicEventListOut) -> str:
    if query.unavailable_reason:
        return query.unavailable_reason
    if calendar.freshness in {"disabled", "unavailable"}:
        return "Chưa có dữ liệu lịch kinh tế Mỹ đã đồng bộ để xác nhận."

    stamp = f" Đồng bộ gần nhất {_time(calendar.last_synced_at)}." if calendar.last_synced_at else ""
    if calendar.freshness == "stale":
        prefix = "Nguồn lịch kinh tế Mỹ đang chậm cập nhật." + stamp
    else:
        prefix = "Lịch kinh tế Mỹ (giờ Việt Nam)." + stamp
    matches = [
        event for event in calendar.items
        if not event.is_simulated and event.country == "US"
        and query.start <= event.release_at.astimezone(VN).date() < query.end
        and (not query.upcoming or event.status == "scheduled")
        and (not query.indicators or any(re.search(_WORDS[key], _fold(event.title)) for key in query.indicators))
    ]
    if query.latest:
        # Latest observations are selected per series, so YoY and MoM remain separate.
        latest = {event.title: event for event in matches if event.status in {"released", "awaiting_release"}}
        matches = sorted(latest.values(), key=lambda event: event.release_at, reverse=True)
    if not matches:
        if calendar.freshness == "stale":
            return prefix + " Hiện chưa thể xác nhận có sự kiện phù hợp hay không."
        return prefix + " Không có sự kiện phù hợp trong khoảng thời gian được hỏi."

    rows = [_render(event) for event in matches[:30]]
    if len(matches) > len(rows):
        rows.append(f"Còn {len(matches) - len(rows)} sự kiện phù hợp trên trang Lịch kinh tế.")
    return prefix + "\n\n" + "\n".join(rows)
