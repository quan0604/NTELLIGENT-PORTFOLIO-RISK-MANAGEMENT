"""Worker/client đồng bộ lịch kinh tế USD (snapshot REST + cập nhật WebSocket).

- Mặc định tắt khi `settings.usd_calendar_live` là `False`.
- Không ghi API key vào log hay ngoại lệ.
- Dùng `http_get` / `adapter` tiêm vào khi kiểm thử bằng mock/fixture.
"""

from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import EconomicEvent
from app.market_data.economic_provider import (
    NormalizedEconomicEvent,
    TradingEconomicsAdapter,
)
from app.services.economic_calendar import upsert_provider_events

logger = logging.getLogger(__name__)
_HTTP_TIMEOUT_SECONDS = 10


def _default_http_get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=_HTTP_TIMEOUT_SECONDS) as response:  # noqa: S310 - URL cấu hình
        return response.read().decode("utf-8")


def _row_to_normalized(row: EconomicEvent) -> NormalizedEconomicEvent:
    return NormalizedEconomicEvent(
        provider=row.provider or "trading_economics",
        provider_event_id=row.provider_event_id or str(row.id),
        code=row.code,
        country=row.country,
        title=row.title,
        importance=row.importance,
        release_at=row.release_at,
        period=row.period,
        unit=row.unit,
        previous=row.previous,
        forecast=row.forecast,
        actual=row.actual,
        revised_actual=row.revised_actual,
        cancelled=row.status == "cancelled",
        source_url=row.source_url,
        source_updated_at=row.source_updated_at,
    )


def build_snapshot_url(settings: Settings) -> str | None:
    """Dựng URL snapshot Trading Economics. Trả None nếu thiếu API key."""
    key = settings.trading_economics_api_key.get_secret_value().strip()
    if not key:
        return None
    base = settings.trading_economics_base_url.rstrip("/")
    query = urllib.parse.urlencode({"c": key, "f": "json"})
    return f"{base}/calendar/country/united%20states?{query}"


def sync_calendar_snapshot(
    db: Session,
    settings: Settings,
    *,
    adapter: TradingEconomicsAdapter | None = None,
    http_get: Callable[[str], str] | None = None,
    received_at: datetime | None = None,
) -> int:
    """Lấy snapshot REST từ Trading Economics và upsert vào DB.

    An toàn mặc định: khi `settings.usd_calendar_live=False` trả ngay 0 mà không gọi mạng.
    """
    if not settings.usd_calendar_live:
        return 0
    url = build_snapshot_url(settings)
    if url is None:
        logger.warning("IPRM_USD_CALENDAR_LIVE=true nhưng thiếu IPRM_TRADING_ECONOMICS_API_KEY; bỏ qua đồng bộ.")
        return 0
    fetcher = http_get or _default_http_get
    provider = adapter or TradingEconomicsAdapter(base_url=settings.trading_economics_base_url)
    try:
        raw = fetcher(url)
        rows = json.loads(raw)
    except Exception as exc:  # noqa: BLE001 - không log URL vì chứa API key
        logger.warning("Đồng bộ snapshot lịch USD lỗi (%s).", exc.__class__.__name__)
        return 0
    if not isinstance(rows, list):
        return 0
    events = provider.parse_snapshot(rows)
    if not events:
        return 0
    return upsert_provider_events(db, events, received_at=received_at or datetime.now(UTC))


def apply_calendar_ws_message(
    db: Session,
    settings: Settings,
    raw: str | dict[str, Any] | list[dict[str, Any]],
    *,
    adapter: TradingEconomicsAdapter | None = None,
    received_at: datetime | None = None,
    allow_missing_timestamp: bool = False,
) -> int:
    """Ghép bản tin WebSocket với snapshot hiện có trong DB rồi upsert.

    Mặc định từ chối chạy khi `settings.usd_calendar_live=False`.
    """
    if not settings.usd_calendar_live:
        return 0
    provider = adapter or TradingEconomicsAdapter(base_url=settings.trading_economics_base_url)
    existing_rows = db.scalars(
        select(EconomicEvent).where(
            EconomicEvent.is_simulated.is_(False),
            EconomicEvent.provider == provider.provider,
            EconomicEvent.provider_event_id.is_not(None),
        )
    ).all()
    existing_by_id = {row.provider_event_id: _row_to_normalized(row) for row in existing_rows if row.provider_event_id}
    events = provider.parse_ws_message(
        raw,
        existing_by_id=existing_by_id,
        allow_missing_timestamp=allow_missing_timestamp,
    )
    if not events:
        return 0
    return upsert_provider_events(db, events, received_at=received_at or datetime.now(UTC))
