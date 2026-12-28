"""Adapter nguồn lịch kinh tế chuẩn hóa (T2).

Không ghi API key vào log; tuyệt đối không cào Forex Factory.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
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
    # True khi bản tin đến mà không có mốc LastUpdate để xếp thứ tự so với snapshot.
    # Dữ liệu này không được coi là đã xác nhận: xem `economic_sync` (cách ly + đối soát snapshot).
    ordering_uncertain: bool = False
    # Đơn vị gốc của `revised_actual` (nếu payload có ghi kèm) để quy đổi an toàn theo đơn vị lưu.
    revised_unit: str | None = None
    release_time_estimated: bool | None = None


_SCALE_FACTORS: dict[str, Decimal] = {
    "k": Decimal("1000"),
    "m": Decimal("1000000"),
    "b": Decimal("1000000000"),
}


def convert_metric_unit(value: Decimal, from_unit: str, to_unit: str) -> Decimal | None:
    """Quy đổi an toàn `value` từ `from_unit` sang `to_unit` (cùng đơn vị hoặc hệ số K/M/B).

    Trả `None` khi thiếu đơn vị hoặc hai đơn vị không cùng hệ quy đổi (vd. `%` vs `K`).
    """
    src = from_unit.strip().lower()
    dst = to_unit.strip().lower()
    if not src or not dst:
        return None
    if src == dst:
        return value
    if src in _SCALE_FACTORS and dst in _SCALE_FACTORS:
        return (value * _SCALE_FACTORS[src]) / _SCALE_FACTORS[dst]
    return None


class EconomicCalendarProvider(Protocol):
    def parse_snapshot(self, rows: Sequence[dict[str, Any]]) -> list[NormalizedEconomicEvent]: ...
    def parse_ws_message(
        self,
        raw: str | dict[str, Any] | Sequence[dict[str, Any]],
        *,
        existing_by_id: Mapping[str, NormalizedEconomicEvent] | None = None,
    ) -> list[NormalizedEconomicEvent]: ...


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


def _get_ci(row: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in row:
            return row[key]
    lowered = {str(k).lower(): v for k, v in row.items()}
    for key in keys:
        lk = key.lower()
        if lk in lowered:
            return lowered[lk]
    return None


def _release_time_estimated(row: Mapping[str, Any]) -> bool | None:
    raw = str(_get_ci(row, "DateSpan")).strip()
    return {"0": False, "1": True}.get(raw)


def _source_url(row: Mapping[str, Any]) -> str | None:
    return _normalize_url(_get_ci(row, "SourceURL")) or _normalize_url(_get_ci(row, "URL"))


def _is_us_country(raw: Any) -> bool:
    return str(raw or "").strip().lower() in {"united states", "us", "usa"}


def _parse_importance(raw: Any) -> int | None:
    try:
        importance = int(raw or 0)
    except (TypeError, ValueError):
        return None
    if importance < 2 or importance > 3:
        return None
    return importance


def _resolve_units(
    previous: Decimal | None,
    unit_prev: str,
    forecast: Decimal | None,
    unit_fc: str,
    actual: Decimal | None,
    unit_act: str,
    fallback_unit: Any,
) -> tuple[Decimal | None, Decimal | None, str]:
    # Tránh so chênh sai khi provider trả lệch đơn vị (ví dụ Actual="200K", Forecast="0.2M")
    if unit_act and unit_fc and unit_act.lower() != unit_fc.lower():
        forecast = None
        unit_fc = ""
    if unit_act and unit_prev and unit_act.lower() != unit_prev.lower():
        previous = None
        unit_prev = ""
    unit = unit_act or unit_fc or unit_prev or str(fallback_unit or "").strip()
    return previous, forecast, unit


class TradingEconomicsAdapter:
    """Chuyển payload snapshot/WebSocket của Trading Economics sang `NormalizedEconomicEvent` (chỉ US, importance >= 2)."""

    provider = "trading_economics"

    def __init__(self, *, base_url: str = "https://api.tradingeconomics.com") -> None:
        self._base_url = base_url.rstrip("/")

    def parse_snapshot(self, rows: Sequence[dict[str, Any]]) -> list[NormalizedEconomicEvent]:
        out: list[NormalizedEconomicEvent] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            if not _is_us_country(_get_ci(row, "Country")):
                continue
            importance = _parse_importance(_get_ci(row, "Importance"))
            if importance is None:
                continue
            event_id = str(_get_ci(row, "CalendarId", "Id") or "").strip()
            title = str(_get_ci(row, "Event") or "").strip()
            release_at = _parse_utc(_get_ci(row, "Date"))
            if not event_id or not title or release_at is None:
                continue

            previous, unit_prev = _parse_metric(_get_ci(row, "Previous"))
            forecast, unit_fc = _parse_metric(_get_ci(row, "Forecast"))
            actual, unit_act = _parse_metric(_get_ci(row, "Actual"))
            revised, unit_rev = _parse_metric(_get_ci(row, "Revised"))
            previous, forecast, unit = _resolve_units(
                previous, unit_prev, forecast, unit_fc, actual, unit_act, _get_ci(row, "Unit")
            )
            revised_unit = unit_rev or None
            if revised is not None and unit_rev and unit:
                converted_rev = convert_metric_unit(revised, unit_rev, unit)
                if converted_rev is not None:
                    revised = converted_rev
                    revised_unit = unit
            period_raw = _get_ci(row, "Reference")
            period = str(period_raw).strip() if isinstance(period_raw, str) and period_raw.strip() else None
            cancelled = bool(
                _get_ci(row, "Cancelled") is True
                or str(_get_ci(row, "Status") or "").strip().lower() == "cancelled"
            )

            out.append(
                NormalizedEconomicEvent(
                    provider=self.provider,
                    provider_event_id=event_id,
                    code=_event_code(
                        {"Category": _get_ci(row, "Category"), "Event": title},
                        event_id,
                    ),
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
                    source_url=_source_url(row),
                    release_time_estimated=_release_time_estimated(row),
                    source_updated_at=_parse_utc(_get_ci(row, "LastUpdate", "Last_Update")),
                    revised_unit=revised_unit,
                )
            )
        return out

    def parse_ws_message(
        self,
        raw: str | dict[str, Any] | Sequence[dict[str, Any]],
        *,
        existing_by_id: Mapping[str, NormalizedEconomicEvent] | None = None,
        allow_missing_timestamp: bool = False,
    ) -> list[NormalizedEconomicEvent]:
        """Phân tích bản tin WebSocket của Trading Economics (chữ thường: `calendarId`, `country`, `actual`...).

        - Ghép với snapshot đã có theo `calendarId` để giữ nguyên trường không có trong frame WS.
        - Bỏ qua frame heartbeat/keepalive và bản tin cũ hơn snapshot (`lastUpdate` nhỏ hơn).
        - Hợp đồng streaming của Trading Economics không có trường `LastUpdate` trong frame
          (xem docs.tradingeconomics.com/economic_calendar/streaming/). Frame thiếu `lastUpdate`
          mà khác dữ liệu đã lưu được trả về với `ordering_uncertain=True` để tầng đồng bộ cách ly
          và đối soát bằng snapshot có mốc thời gian, thay vì âm thầm bỏ qua hay ghi đè số đã
          công bố. Frame thiếu mốc nhưng trùng hoàn toàn dữ liệu đã lưu là bản trùng nên bị bỏ qua.
        - `allow_missing_timestamp` giữ để tương thích chữ ký cũ; không còn dùng để bỏ qua
          việc đánh dấu không chắc thứ tự (an toàn mặc định).
        """
        if isinstance(raw, str):
            try:
                payload = json.loads(raw)
            except ValueError:
                return []
        else:
            payload = raw

        if isinstance(payload, dict):
            rows: list[Any] = [payload]
        elif isinstance(payload, Sequence) and not isinstance(payload, (str, bytes)):
            rows = list(payload)
        else:
            return []

        out: list[NormalizedEconomicEvent] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            topic = str(_get_ci(row, "topic") or "").strip().lower()
            if topic == "keepalive":
                continue

            event_id = str(_get_ci(row, "calendarId", "CalendarId", "id") or "").strip()
            if not event_id:
                continue

            existing = existing_by_id.get(event_id) if existing_by_id else None
            ws_updated_at = _parse_utc(_get_ci(row, "lastUpdate", "LastUpdate", "last_update"))

            if existing is not None and existing.source_updated_at is not None:
                if ws_updated_at is not None and ws_updated_at < existing.source_updated_at:
                    continue

            raw_country = _get_ci(row, "country", "Country")
            if raw_country is not None:
                if not _is_us_country(raw_country):
                    continue
            elif existing is None:
                continue

            raw_importance = _get_ci(row, "importance", "Importance")
            if raw_importance is not None:
                importance = _parse_importance(raw_importance)
                if importance is None:
                    continue
            elif existing is not None:
                importance = existing.importance
            else:
                continue

            title_raw = _get_ci(row, "event", "Event")
            title = str(title_raw).strip() if title_raw is not None and str(title_raw).strip() else (existing.title if existing else "")
            release_at = _parse_utc(_get_ci(row, "date", "Date")) or (existing.release_at if existing else None)
            if not title or release_at is None:
                continue

            prev_val, unit_prev = _parse_metric(_get_ci(row, "previous", "Previous"))
            fc_val, unit_fc = _parse_metric(_get_ci(row, "forecast", "Forecast"))
            act_val, unit_act = _parse_metric(_get_ci(row, "actual", "Actual"))
            rev_val, unit_rev = _parse_metric(_get_ci(row, "revised", "Revised"))

            if existing is not None:
                period_raw = _get_ci(row, "reference", "Reference")
                incoming_period = str(period_raw).strip() if isinstance(period_raw, str) and period_raw.strip() else None
                preserving_existing_actual = act_val is None and existing.actual is not None
                period_mismatch = bool(
                    incoming_period
                    and existing.period
                    and incoming_period.lower() != existing.period.strip().lower()
                )
                if preserving_existing_actual and period_mismatch:
                    # Không gắn Actual của kỳ cũ vào Reference kỳ mới hay tính chênh với Forecast kỳ mới.
                    period = existing.period
                    actual = existing.actual
                    unit = existing.unit
                    forecast = existing.forecast
                    previous = existing.previous
                    revised = existing.revised_actual
                    revised_unit = existing.unit or None
                else:
                    actual = act_val if act_val is not None else existing.actual
                    effective_unit_act = unit_act or (existing.unit if act_val is None else "")
                    effective_prev_in = prev_val if prev_val is not None else existing.previous
                    effective_fc_in = fc_val if fc_val is not None else existing.forecast
                    base_unit = _get_ci(row, "unit", "Unit") or existing.unit
                    previous, forecast, unit = _resolve_units(
                        effective_prev_in,
                        unit_prev or existing.unit,
                        effective_fc_in,
                        unit_fc or existing.unit,
                        actual,
                        effective_unit_act,
                        base_unit,
                    )
                    # Nếu đang giữ actual cũ (WS không gửi actual mới) và forecast/previous đến lệch đơn vị:
                    # giữ nguyên giá trị cùng đơn vị của bản lưu thay vì xóa hay đổi đơn vị của actual cũ.
                    if preserving_existing_actual and existing.unit:
                        if unit_fc and unit_fc.lower() != existing.unit.lower():
                            forecast = existing.forecast
                        if unit_prev and unit_prev.lower() != existing.unit.lower():
                            previous = existing.previous
                        unit = existing.unit
                    if rev_val is not None:
                        if unit_rev and unit:
                            converted_rev = convert_metric_unit(rev_val, unit_rev, unit)
                            if converted_rev is not None:
                                revised = converted_rev
                                revised_unit = unit
                            else:
                                revised = existing.revised_actual
                                revised_unit = existing.unit or None
                        else:
                            revised = rev_val
                            revised_unit = unit_rev or None
                    else:
                        revised = existing.revised_actual
                        revised_unit = existing.unit or None
                    period = incoming_period or existing.period
                raw_cancelled = _get_ci(row, "cancelled", "Cancelled")
                raw_status = str(_get_ci(row, "status", "Status") or "").strip().lower()
                is_strictly_newer = ws_updated_at is not None and (
                    existing.source_updated_at is None or ws_updated_at > existing.source_updated_at
                )
                if raw_cancelled is True or raw_status == "cancelled":
                    cancelled = True if (is_strictly_newer or existing.actual is None) else existing.cancelled
                elif is_strictly_newer and raw_cancelled is False:
                    cancelled = False
                else:
                    cancelled = existing.cancelled
                source_url = _source_url(row) or existing.source_url
                estimated = _release_time_estimated(row)
                effective_updated_at = ws_updated_at if ws_updated_at is not None else existing.source_updated_at
                merged = replace(
                    existing,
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
                    source_url=source_url,
                    source_updated_at=effective_updated_at,
                    release_time_estimated=existing.release_time_estimated if estimated is None else estimated,
                    ordering_uncertain=ws_updated_at is None,
                    revised_unit=revised_unit,
                )
                if ws_updated_at is None and existing.source_updated_at is not None:
                    # Frame thiếu mốc nhưng trùng mọi trường đã lưu: bản trùng, bỏ qua an toàn
                    # (không mất cập nhật vì nội dung y hệt bản đã có). Khác dữ liệu -> uncertain.
                    key_fields = (
                        merged.title, merged.importance, merged.release_at, merged.period, merged.unit,
                        merged.previous, merged.forecast, merged.actual, merged.revised_actual,
                        merged.cancelled, merged.source_url, merged.release_time_estimated,
                    )
                    existing_fields = (
                        existing.title, existing.importance, existing.release_at, existing.period,
                        existing.unit, existing.previous, existing.forecast, existing.actual,
                        existing.revised_actual, existing.cancelled, existing.source_url, existing.release_time_estimated,
                    )
                    if key_fields == existing_fields:
                        continue
                out.append(merged)
                continue

            previous, forecast, unit = _resolve_units(
                prev_val, unit_prev, fc_val, unit_fc, act_val, unit_act, _get_ci(row, "unit", "Unit")
            )
            period_raw = _get_ci(row, "reference", "Reference")
            period = str(period_raw).strip() if isinstance(period_raw, str) and period_raw.strip() else None
            cancelled = bool(
                _get_ci(row, "cancelled", "Cancelled") is True
                or str(_get_ci(row, "status", "Status") or "").strip().lower() == "cancelled"
            )
            out.append(
                NormalizedEconomicEvent(
                    provider=self.provider,
                    provider_event_id=event_id,
                    code=_event_code(
                        {"Category": _get_ci(row, "category", "Category"), "Event": title},
                        event_id,
                    ),
                    country="US",
                    title=title,
                    importance=importance,
                    release_at=release_at,
                    period=period,
                    unit=unit,
                    previous=previous,
                    forecast=forecast,
                    actual=act_val,
                    revised_actual=rev_val,
                    cancelled=cancelled,
                    source_url=_source_url(row),
                    release_time_estimated=_release_time_estimated(row),
                    source_updated_at=ws_updated_at,
                    ordering_uncertain=ws_updated_at is None,
                    revised_unit=unit_rev or None,
                )
            )
        return out
