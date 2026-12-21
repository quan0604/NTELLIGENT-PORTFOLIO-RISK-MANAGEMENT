"""Adapter nguồn lịch kinh tế chuẩn hóa (T2).

Không ghi API key vào log; tuyệt đối không cào Forex Factory.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

_VALUE_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(.*?)\s*$")
_TRADING_ECONOMICS_SITE = "https://tradingeconomics.com"


@dataclass(frozen=True, slots=True)
class NormalizedEconomicEvent:
    provider: str
    provider_event_id: str
    code: str
    country: str
    title: str
    importance: int
    release_at: datetime
    period: str | None
    unit: str
    previous: Decimal | None
    forecast: Decimal | None
    actual: Decimal | None
    revised_actual: Decimal | None
    cancelled: bool
    source_url: str | None
    source_updated_at: datetime | None


class EconomicCalendarProvider(Protocol):
    def parse_snapshot(self, rows: Sequence[dict[str, Any]]) -> list[NormalizedEconomicEvent]: ...


def _parse_utc(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _parse_metric(raw: Any) -> tuple[Decimal | None, str]:
    if raw is None:
        return None, ""
    if isinstance(raw, (int, float, Decimal)) and not isinstance(raw, bool):
        return Decimal(str(raw)), ""
    if not isinstance(raw, str):
        return None, ""
    text = raw.strip()
    if not text or text in {"-", "—", "N/A"}:
        return None, ""
    match = _VALUE_RE.match(text.replace(",", ""))
    if match is None:
        return None, ""
    try:
        return Decimal(match.group(1)), match.group(2)
    except InvalidOperation:
        return None, ""


def _normalize_url(raw: Any, *, site_prefix: str = _TRADING_ECONOMICS_SITE) -> str | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    url = raw.strip()
    if url.startswith("/"):
        return f"{site_prefix.rstrip('/')}{url}"
    if url.startswith("https://") or url.startswith("http://"):
        return url
    return None


def _event_code(row: dict[str, Any], event_id: str) -> str:
    raw = str(row.get("Category") or row.get("Event") or event_id).strip().upper()
    cleaned = re.sub(r"[^A-Z0-9]+", "_", raw).strip("_")
    return f"US_{cleaned[:48]}" if cleaned else f"US_{event_id[:48]}"


class TradingEconomicsAdapter:
    """Chuyển payload snapshot/stream của Trading Economics sang `NormalizedEconomicEvent` (chỉ US, importance >= 2)."""

    provider = "trading_economics"

    def __init__(self, *, base_url: str = "https://api.tradingeconomics.com") -> None:
        self._base_url = base_url.rstrip("/")

    def parse_snapshot(self, rows: Sequence[dict[str, Any]]) -> list[NormalizedEconomicEvent]:
        out: list[NormalizedEconomicEvent] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            country_raw = str(row.get("Country") or "").strip().lower()
            if country_raw not in {"united states", "us", "usa"}:
                continue
            try:
                importance = int(row.get("Importance") or 0)
            except (TypeError, ValueError):
                continue
            if importance < 2 or importance > 3:
                continue
            event_id = str(row.get("CalendarId") or "").strip()
            title = str(row.get("Event") or "").strip()
            release_at = _parse_utc(row.get("Date"))
            if not event_id or not title or release_at is None:
                continue

            previous, unit_prev = _parse_metric(row.get("Previous"))
            forecast, unit_fc = _parse_metric(row.get("Forecast"))
            actual, unit_act = _parse_metric(row.get("Actual"))
            revised, _ = _parse_metric(row.get("Revised"))
            # Tránh so chênh sai khi provider trả lệch đơn vị (ví dụ Actual="200K", Forecast="0.2M")
            if unit_act and unit_fc and unit_act.lower() != unit_fc.lower():
                forecast = None
                unit_fc = ""
            if unit_act and unit_prev and unit_act.lower() != unit_prev.lower():
                previous = None
                unit_prev = ""
            unit = unit_act or unit_fc or unit_prev or str(row.get("Unit") or "").strip()
            period_raw = row.get("Reference")
            period = str(period_raw).strip() if isinstance(period_raw, str) and period_raw.strip() else None
            cancelled = bool(row.get("Cancelled") is True or str(row.get("Status") or "").strip().lower() == "cancelled")

            out.append(
                NormalizedEconomicEvent(
                    provider=self.provider,
                    provider_event_id=event_id,
                    code=_event_code(row, event_id),
                    country="US",
                    title=title,
                    importance=importance,
                    release_at=release_at,
                    period=period,
                    unit=unit,
                    previous=previous,
                    forecast=forecast,
                    actual=actual,
                    revised_actual=revised,
                    cancelled=cancelled,
                    source_url=_normalize_url(row.get("URL")),
                    source_updated_at=_parse_utc(row.get("LastUpdate")),
                )
            )
        return out
