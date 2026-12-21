"""Worker/client đồng bộ lịch kinh tế USD (snapshot REST + cập nhật WebSocket).

- Mặc định tắt khi `settings.usd_calendar_live` là `False`.
- Không ghi API key vào log hay ngoại lệ.
- Dùng `http_get` / `ws_connect` / `adapter` tiêm vào khi kiểm thử bằng mock/fixture.
"""

from __future__ import annotations

import asyncio
import json
import logging
import urllib.parse
import urllib.request
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import Any

import websockets
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import EconomicEvent
from app.market_data.economic_provider import (
    NormalizedEconomicEvent,
    TradingEconomicsAdapter,
)
from app.services.economic_calendar import upsert_provider_events

logger = logging.getLogger(__name__)
_HTTP_TIMEOUT_SECONDS = 10
_WS_BACKOFF_STEPS: tuple[int, ...] = (1, 2, 4, 8, 16, 30)


def _default_http_get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=_HTTP_TIMEOUT_SECONDS) as response:  # noqa: S310 - URL cấu hình
        return response.read().decode("utf-8")


def _default_ws_connect(url: str) -> AbstractAsyncContextManager[Any]:
    return websockets.connect(url, ping_interval=20, max_size=2**20)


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
    """Dựng URL snapshot Trading Economics. Trả None nếu thiếu API key. Không ghi log URL này."""
    key = settings.trading_economics_api_key.get_secret_value().strip()
    if not key:
        return None
    base = settings.trading_economics_base_url.rstrip("/")
    query = urllib.parse.urlencode({"c": key, "f": "json"})
    return f"{base}/calendar/country/united%20states?{query}"


def build_ws_url(settings: Settings) -> str | None:
    """Dựng URL WebSocket Trading Economics. Trả None nếu thiếu API key. Không ghi log URL này."""
    key = settings.trading_economics_api_key.get_secret_value().strip()
    if not key:
        return None
    base = settings.trading_economics_ws_url.rstrip("/")
    query = urllib.parse.urlencode({"client": key})
    return f"{base}/?{query}"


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


class CalendarSyncWorker:
    """Worker đồng bộ lịch USD: snapshot REST định kỳ + luồng WebSocket (ghép theo `calendarId`).

    An toàn mặc định: khi `settings.usd_calendar_live` là `False`, mọi vòng lặp đều thoát ngay
    mà không gọi mạng hay ghi cơ sở dữ liệu.
    """

    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        clock: Callable[[], datetime],
        *,
        adapter: TradingEconomicsAdapter | None = None,
        http_get: Callable[[str], str] | None = None,
        ws_connect: Callable[[str], AbstractAsyncContextManager[Any]] | None = None,
        sleep: Callable[[float], Any] | None = None,
        poll_seconds: float = 300.0,
    ) -> None:
        self._settings = settings
        self._factory = session_factory
        self._clock = clock
        self._adapter = adapter or TradingEconomicsAdapter(base_url=settings.trading_economics_base_url)
        self._http_get = http_get
        self._ws_connect = ws_connect or _default_ws_connect
        self._sleep = sleep or asyncio.sleep
        self._poll_seconds = poll_seconds

    def sync_once(self) -> int:
        if not self._settings.usd_calendar_live:
            return 0
        with self._factory() as db:
            count = sync_calendar_snapshot(
                db,
                self._settings,
                adapter=self._adapter,
                http_get=self._http_get,
                received_at=self._clock(),
            )
            if count:
                db.commit()
            return count

    def apply_ws_once(self, raw: str | dict[str, Any] | list[dict[str, Any]]) -> int:
        if not self._settings.usd_calendar_live:
            return 0
        with self._factory() as db:
            count = apply_calendar_ws_message(
                db,
                self._settings,
                raw,
                adapter=self._adapter,
                received_at=self._clock(),
            )
            if count:
                db.commit()
            return count

    async def run_snapshot_loop(self, stop: asyncio.Event) -> None:
        if not self._settings.usd_calendar_live:
            return
        while not stop.is_set():
            await asyncio.to_thread(self.sync_once)
            if stop.is_set():
                break
            await self._sleep(self._poll_seconds)

    async def run_ws_loop(self, stop: asyncio.Event) -> None:
        if not self._settings.usd_calendar_live:
            return
        url = build_ws_url(self._settings)
        if url is None:
            logger.warning("IPRM_USD_CALENDAR_LIVE=true nhưng thiếu IPRM_TRADING_ECONOMICS_API_KEY; bỏ qua WS lịch USD.")
            return
        backoff_idx = 0
        while not stop.is_set():
            try:
                async with self._ws_connect(url) as ws:
                    send = getattr(ws, "send", None)
                    if callable(send):
                        await send(json.dumps({"topic": "calendar"}))
                    async for raw in ws:
                        if stop.is_set():
                            break
                        if self.apply_ws_once(raw):
                            backoff_idx = 0
            except Exception as exc:  # noqa: BLE001 - không log URL vì chứa API key
                logger.warning("Luồng WebSocket lịch USD lỗi (%s); sẽ nối lại.", exc.__class__.__name__)
            if stop.is_set():
                break
            delay = _WS_BACKOFF_STEPS[min(backoff_idx, len(_WS_BACKOFF_STEPS) - 1)]
            backoff_idx += 1
            await self._sleep(delay)

    async def run(self, stop: asyncio.Event) -> None:
        if not self._settings.usd_calendar_live:
            return
        if not self._settings.trading_economics_api_key.get_secret_value().strip():
            logger.warning("IPRM_USD_CALENDAR_LIVE=true nhưng thiếu IPRM_TRADING_ECONOMICS_API_KEY; bỏ qua worker lịch USD.")
            return
        await asyncio.gather(self.run_snapshot_loop(stop), self.run_ws_loop(stop))


def main() -> None:
    """Chạy độc lập worker lịch USD: `python -m app.services.economic_sync`."""
    import signal

    from app.core.clock import get_now
    from app.core.config import get_settings
    from app.db.session import session_factory_for

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    if not settings.usd_calendar_live:
        logger.info("IPRM_USD_CALENDAR_LIVE=false; worker lịch USD không khởi chạy.")
        return
    if not settings.database_url:
        raise SystemExit("Thiếu DATABASE_URL: worker lịch USD cần PostgreSQL.")
    worker = CalendarSyncWorker(settings, session_factory_for(settings.database_url), get_now)

    async def _serve() -> None:
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop.set)
            except (NotImplementedError, RuntimeError):
                pass
        await worker.run(stop)

    asyncio.run(_serve())


if __name__ == "__main__":
    main()
