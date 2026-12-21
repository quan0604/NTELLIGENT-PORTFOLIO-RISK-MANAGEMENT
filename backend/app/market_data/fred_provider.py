"""Adapter lịch kinh tế Mỹ chính thức từ FRED API (Federal Reserve Bank of St. Louis).

Đặc điểm hợp đồng (đã kiểm chứng thật tại Gate B `gate-b-fred-redacted.json`):
- Miễn phí 100%, nguồn chính thức `.gov`/Fed → gắn `source_url` cơ quan công bố thật.
- KHÔNG có `forecast` đồng thuận thị trường → luôn đặt `forecast=None` (`surprise=None`).
- Bỏ qua giá trị thiếu `"."` trong mảng `observations`.
- Không bao giờ ghi log URL hay `api_key`.
"""

from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.config import Settings
from app.market_data.economic_provider import NormalizedEconomicEvent

logger = logging.getLogger(__name__)
_HTTP_TIMEOUT_SECONDS = 15


@dataclass(frozen=True, slots=True)
class FredSeriesSpec:
    series_id: str
    code: str
    title: str
    unit: str
    importance: int
    source_url: str
    monthly_period: bool = True


FLAGSHIP_US_SERIES: tuple[FredSeriesSpec, ...] = (
    FredSeriesSpec(
        series_id="CPIAUCSL",
        code="US_CPI",
        title="US CPI (All Urban Consumers)",
        unit="Index",
        importance=3,
        source_url="https://www.bls.gov/cpi/",
        monthly_period=True,
    ),
    FredSeriesSpec(
        series_id="PAYEMS",
        code="US_NFP",
        title="US Nonfarm Payrolls",
        unit="K",
        importance=3,
        source_url="https://www.bls.gov/news.release/empsit.toc.htm",
        monthly_period=True,
    ),
    FredSeriesSpec(
        series_id="UNRATE",
        code="US_UNEMPLOYMENT",
        title="US Unemployment Rate",
        unit="%",
        importance=3,
        source_url="https://www.bls.gov/news.release/empsit.toc.htm",
        monthly_period=True,
    ),
    FredSeriesSpec(
        series_id="DFEDTARU",
        code="US_FED_FUNDS",
        title="Fed Funds Target Rate (Upper)",
        unit="%",
        importance=3,
        source_url="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
        monthly_period=False,
    ),
)


def _parse_decimal(raw: Any) -> Decimal | None:
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip()
    if not text or text == ".":
        return None
    try:
        val = Decimal(text)
    except InvalidOperation:
        return None
    return val if val.is_finite() else None


def _parse_date_utc(raw: Any, *, hour: int = 12, minute: int = 0) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        d = date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None
    return datetime.combine(d, time(hour, minute), tzinfo=UTC)


def _format_period(obs_date: str, *, monthly: bool) -> str:
    text = obs_date.strip()[:10]
    if monthly and len(text) >= 7:
        return text[:7]
    return text


def build_fred_observations_url(settings: Settings, series_id: str, *, limit: int = 5) -> str | None:
    """Dựng URL `/fred/series/observations`. Trả None nếu thiếu khóa. KHÔNG ghi log URL này."""
    key = settings.fred_api_key.get_secret_value().strip()
    if not key:
        return None
    base = settings.fred_base_url.rstrip("/")
    query = urllib.parse.urlencode(
        {
            "series_id": series_id,
            "sort_order": "desc",
            "limit": str(max(2, limit)),
            "file_type": "json",
            "api_key": key,
        }
    )
    return f"{base}/series/observations?{query}"


def parse_fred_observations(
    spec: FredSeriesSpec,
    payload: dict[str, Any],
) -> NormalizedEconomicEvent | None:
    """Chuyển response JSON `/fred/series/observations` sang `NormalizedEconomicEvent`."""
    rows = payload.get("observations")
    if not isinstance(rows, list):
        return None
    valid: list[tuple[str, Decimal, str | None]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        obs_date = row.get("date")
        value = _parse_decimal(row.get("value"))
        if not isinstance(obs_date, str) or value is None:
            continue
        rt = row.get("realtime_start")
        valid.append((obs_date.strip()[:10], value, rt if isinstance(rt, str) else None))
    if not valid:
        return None

    latest_date, actual, rt_start = valid[0]
    previous = valid[1][1] if len(valid) > 1 else None
    updated_at = _parse_date_utc(rt_start, hour=0, minute=0) or _parse_date_utc(latest_date, hour=0, minute=0)
    if updated_at is None:
        return None
    release_at = updated_at
    period = _format_period(latest_date, monthly=spec.monthly_period)

    return NormalizedEconomicEvent(
        provider="fred",
        provider_event_id=f"fred:{spec.series_id}:{latest_date}",
        code=spec.code,
        country="US",
        title=spec.title,
        importance=spec.importance,
        release_at=release_at,
        period=period,
        unit=spec.unit,
        previous=previous,
        forecast=None,
        actual=actual,
        revised_actual=None,
        cancelled=False,
        source_url=spec.source_url,
        source_updated_at=updated_at,
        ordering_uncertain=False,
    )


def _default_http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "iprm-fred-sync/1.0"})
    with urllib.request.urlopen(req, timeout=_HTTP_TIMEOUT_SECONDS) as response:  # noqa: S310 - URL cấu hình
        return response.read().decode("utf-8")


def fetch_fred_events(
    settings: Settings,
    *,
    http_get: Callable[[str], str] | None = None,
    series: tuple[FredSeriesSpec, ...] = FLAGSHIP_US_SERIES,
) -> list[NormalizedEconomicEvent]:
    """Lấy các chỉ số Mỹ chính thức mới nhất từ FRED API. Bỏ qua từng chuỗi lỗi, không log key."""
    if not settings.usd_calendar_live:
        return []
    if not settings.fred_api_key.get_secret_value().strip():
        logger.warning("IPRM_USD_CALENDAR_LIVE=true (fred) nhưng thiếu IPRM_FRED_API_KEY; bỏ qua đồng bộ.")
        return []
    fetcher = http_get or _default_http_get
    events: list[NormalizedEconomicEvent] = []
    for spec in series:
        url = build_fred_observations_url(settings, spec.series_id)
        if url is None:
            continue
        try:
            payload = json.loads(fetcher(url))
        except Exception as exc:  # noqa: BLE001 - không log URL chứa api_key
            logger.warning("FRED sync chuỗi %s lỗi (%s); giữ nguyên dữ liệu đã lưu.", spec.series_id, exc.__class__.__name__)
            continue
        if not isinstance(payload, dict):
            continue
        ev = parse_fred_observations(spec, payload)
        if ev is not None:
            events.append(ev)
    return events
