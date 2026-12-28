"""Worker/client đồng bộ lịch kinh tế USD (snapshot REST + cập nhật WebSocket).

- Mặc định tắt khi `settings.usd_calendar_live` là `False`.
- Không ghi API key vào log hay ngoại lệ.
- Dùng `http_get` / `ws_connect` / `adapter` tiêm vào khi kiểm thử bằng mock/fixture.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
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
from app.market_data.fred_provider import fetch_fred_events
from app.services.economic_calendar import (
    TRADING_ECONOMICS_POLL_SECONDS,
    record_snapshot,
    upsert_provider_events,
)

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
        release_time_estimated=row.release_time_estimated,
    )


def build_snapshot_url(settings: Settings, *, now: datetime) -> str | None:
    """Dựng URL snapshot Trading Economics. Trả None nếu thiếu API key. Không ghi log URL này."""
    key = settings.trading_economics_api_key.get_secret_value().strip()
    if not key:
        return None
    base = settings.trading_economics_base_url.rstrip("/")
    query = urllib.parse.urlencode({"c": key, "f": "json"})
    today = now.astimezone(UTC).date()
    first_day = today - timedelta(days=30)
    last_day = today + timedelta(days=15)
    return f"{base}/calendar/country/united%20states/{first_day}/{last_day}?{query}"


def build_ws_url(settings: Settings) -> str | None:
    """Dựng URL WebSocket Trading Economics. Trả None nếu thiếu API key. Không ghi log URL này.

    Hợp đồng nhà cung cấp: `wss://stream.tradingeconomics.com/?client=<key>`; khối client/secret
    (`client=key:secret`) được giữ nguyên dấu `:` (quote với safe=":") thay vì mã hóa thành %3A.
    """
    key = settings.trading_economics_api_key.get_secret_value().strip()
    if not key:
        return None
    base = settings.trading_economics_ws_url.rstrip("/")
    return f"{base}/?client={urllib.parse.quote(key, safe=':')}"


def build_ws_subscribe_message() -> str:
    """Thông điệp đăng ký kênh lịch theo hợp đồng streaming Trading Economics.

    Nhà cung cấp yêu cầu `{"topic": "subscribe", "to": "calendar"}` (không phải
    `{"topic": "calendar"}`): sau khi nối, client gửi đúng một thông điệp này rồi server đẩy
    các frame lịch `topic="calendar"` về cùng kết nối.
    """
    return json.dumps({"topic": "subscribe", "to": "calendar"})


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
    now = received_at or datetime.now(UTC)
    provider = adapter or TradingEconomicsAdapter(base_url=settings.trading_economics_base_url)
    events = _fetch_snapshot_events(settings, provider, http_get, now)
    if not events:
        return 0
    count = upsert_provider_events(db, events, received_at=now)
    record_snapshot(db, provider=provider.provider, received_at=now)
    return count


def _fetch_snapshot_events(
    settings: Settings,
    provider: TradingEconomicsAdapter,
    http_get: Callable[[str], str] | None,
    now: datetime,
) -> list[NormalizedEconomicEvent] | None:
    """Lấy+phân tích snapshot REST. None = không đối soát được (thiếu key/lỗi/không phải list)."""
    url = build_snapshot_url(settings, now=now)
    if url is None:
        logger.warning("IPRM_USD_CALENDAR_LIVE=true nhưng thiếu IPRM_TRADING_ECONOMICS_API_KEY; bỏ qua đồng bộ.")
        return None
    fetcher = http_get or _default_http_get
    try:
        rows = json.loads(fetcher(url))
    except Exception as exc:  # noqa: BLE001 - không log URL vì chứa API key
        logger.warning("Đồng bộ snapshot lịch USD lỗi (%s).", exc.__class__.__name__)
        return None
    if not isinstance(rows, list):
        return None
    return provider.parse_snapshot(rows)


def _snapshot_confirms_candidate(
    snapshot_ev: NormalizedEconomicEvent, row: EconomicEvent | None
) -> bool:
    """Snapshot chỉ đủ bằng chứng xác nhận/thay thế ứng viên WS thiếu mốc khi thỏa mọi điều kiện:

    - có `source_updated_at` (snapshot thiếu mốc không xếp được thứ tự -> không xác nhận);
    - có `actual` (snapshot actual rỗng không xác nhận actual tạm; `actual=0` là có giá trị,
      kiểm tra bằng `is not None`, không dùng truthiness);
    - không cũ hơn mốc của bản lưu hiện tại; mốc bằng nhau chỉ xác nhận khi tái khẳng định
      đúng `actual` đã lưu (upsert cũng không áp giá khác ở mốc bằng nhau).
    Snapshot khớp hoặc khác giá trị đều xác nhận theo nghĩa snapshot (có mốc + có actual) là
    thẩm quyền cuối: khớp -> xác nhận ứng viên, khác -> thay thế ứng viên.
    """
    if snapshot_ev.source_updated_at is None or snapshot_ev.actual is None:
        return False
    if row is None or row.source_updated_at is None:
        return True
    if snapshot_ev.source_updated_at < row.source_updated_at:
        return False
    if snapshot_ev.source_updated_at == row.source_updated_at:
        return snapshot_ev.actual == row.actual
    return True


def _sync_snapshot_detailed(
    db: Session,
    settings: Settings,
    provider: TradingEconomicsAdapter,
    http_get: Callable[[str], str] | None,
    received_at: datetime,
) -> tuple[int, set[str], bool]:
    """Upsert snapshot, trả (số bản ghi xử lý, tập event_id đủ điều kiện xác nhận, có snapshot hay không).

    Tập đủ điều kiện được tính TRƯỚC upsert theo bản lưu hiện tại (xem `_snapshot_confirms_candidate`);
    chỉ sự kiện trong tập này mới được xóa khỏi danh sách chờ — và chỉ sau khi caller commit thành công.
    """
    events = _fetch_snapshot_events(settings, provider, http_get, received_at)
    if not events:
        return 0, set(), False
    eligible: set[str] = set()
    for ev in events:
        row = _load_event_row(db, provider.provider, ev.provider_event_id)
        if _snapshot_confirms_candidate(ev, row):
            eligible.add(ev.provider_event_id)
    count = upsert_provider_events(db, events, received_at=received_at)
    record_snapshot(db, provider=provider.provider, received_at=received_at)
    return count, eligible, True


@dataclass(frozen=True, slots=True)
class CalendarWsApplyResult:
    """Kết quả áp dụng một bản tin WS: đã ghi bao nhiêu, còn bao nhiêu chưa xác định được thứ tự.

    `resolved_uncertain_ids`/`reconciled` mới là đủ điều kiện xóa chờ; caller sở hữu giao dịch
    PHẢI commit thành công trước khi xóa chờ (`snapshot_synced` cho biết snapshot đối soát đã
    thay đổi DB trong giao dịch này kể cả khi `applied=0`, để caller commit phần đó).
    """

    applied: int
    uncertain: tuple[NormalizedEconomicEvent, ...] = ()
    resolved_uncertain_ids: tuple[str, ...] = ()
    reconciled: bool = False
    snapshot_synced: bool = False
    candidates: tuple[NormalizedEconomicEvent, ...] = ()


def _load_event_row(db: Session, provider_name: str, event_id: str) -> EconomicEvent | None:
    return db.scalar(
        select(EconomicEvent).where(
            EconomicEvent.provider == provider_name,
            EconomicEvent.provider_event_id == event_id,
        )
    )


def apply_calendar_ws_message_detailed(
    db: Session,
    settings: Settings,
    raw: str | dict[str, Any] | list[dict[str, Any]],
    *,
    adapter: TradingEconomicsAdapter | None = None,
    http_get: Callable[[str], str] | None = None,
    received_at: datetime | None = None,
    allow_missing_timestamp: bool = False,
    reconcile_snapshot: bool = True,
) -> CalendarWsApplyResult:
    """Ghép bản tin WebSocket với snapshot hiện có trong DB rồi upsert, kèm đối soát khi thiếu mốc.

    Xử lý frame thiếu `LastUpdate` (hợp đồng WS của Trading Economics không có trường này):
    - Không có bản ghi nào trong DB: lưu tạm (`awaiting_release`, API ẩn `actual`) để không mất
      cập nhật, đồng thời đưa vào danh sách chờ xác nhận và đối soát snapshot ngay.
    - Đã có bản ghi có mốc thời gian hoặc đã công bố `actual`: KHÔNG ghi đè. Đưa vào danh sách
      chờ, đối soát snapshot. Snapshot chỉ là bằng chứng xác nhận khi có mốc, có `actual`
      (`0` tính là có) và không cũ hơn bản lưu (xem `_snapshot_confirms_candidate`): khớp ->
      xác nhận, khác -> thay thế. Snapshot actual rỗng/thiếu mốc/cũ hơn KHÔNG xác nhận actual
      tạm (và không biến bản tạm thành `released`); với bản đã công bố thật, snapshot rỗng vẫn
      bảo toàn actual đã công bố như trước. Snapshot rỗng/lỗi -> giữ trạng thái chờ + log; worker
      thử lại ở mỗi vòng polling. Hàm này chỉ flush: caller phải commit (kể cả khi `applied=0`
      nhưng `snapshot_synced`) và chỉ xóa chờ SAU commit thành công.
    - Giả định: chỉ snapshot REST (có `LastUpdate`) mới xác định được thứ tự; thứ tự đến của frame
      WS một mình không đủ tin cậy (frame có thể bị phát lại sau reconnect). Giới hạn: ứng viên
      xung đột chỉ nằm trong bộ nhớ tiến trình chờ xác nhận (bản lưu tạm của sự kiện mới được giữ
      bền trong DB); khởi động lại tiến trình sẽ đối soát lại bằng snapshot ở vòng polling đầu.
    """
    if not settings.usd_calendar_live:
        return CalendarWsApplyResult(applied=0)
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
        return CalendarWsApplyResult(applied=0)
    received = received_at or datetime.now(UTC)
    certain = [ev for ev in events if not ev.ordering_uncertain]
    uncertain_all = [ev for ev in events if ev.ordering_uncertain]
    provisional: list[NormalizedEconomicEvent] = []
    pending: list[NormalizedEconomicEvent] = []
    for ev in uncertain_all:
        row = _load_event_row(db, provider.provider, ev.provider_event_id)
        if row is None or (row.source_updated_at is None and row.actual is None and row.status != "released"):
            provisional.append(ev)
        else:
            pending.append(ev)
    applicable = certain + provisional
    applied = upsert_provider_events(db, applicable, received_at=received) if applicable else 0
    remaining = list(pending) + list(provisional)
    resolved_ids: list[str] = []
    snapshot_synced = False
    if remaining and reconcile_snapshot:
        _synced, eligible_ids, snapshot_synced = _sync_snapshot_detailed(
            db, settings, provider, http_get, received
        )
        still_pending: list[NormalizedEconomicEvent] = []
        for ev in remaining:
            if ev.provider_event_id in eligible_ids:
                resolved_ids.append(ev.provider_event_id)
            else:
                still_pending.append(ev)
        remaining = still_pending
    if remaining:
        logger.warning(
            "Lịch USD: %d bản tin WS thiếu LastUpdate chưa xác định được thứ tự (event_id=%s); "
            "giữ trạng thái chờ đối soát snapshot, không ghi đè dữ liệu đã công bố.",
            len(remaining),
            ",".join(ev.provider_event_id for ev in remaining),
        )
    return CalendarWsApplyResult(
        applied=applied,
        uncertain=tuple(remaining),
        resolved_uncertain_ids=tuple(resolved_ids),
        reconciled=bool(resolved_ids),
        snapshot_synced=snapshot_synced,
        candidates=tuple(uncertain_all),
    )


def apply_calendar_ws_message(
    db: Session,
    settings: Settings,
    raw: str | dict[str, Any] | list[dict[str, Any]],
    *,
    adapter: TradingEconomicsAdapter | None = None,
    http_get: Callable[[str], str] | None = None,
    received_at: datetime | None = None,
    allow_missing_timestamp: bool = False,
    reconcile_snapshot: bool = True,
) -> int:
    """Ghép bản tin WebSocket với snapshot hiện có trong DB rồi upsert (trả số bản ghi đã áp dụng).

    Mặc định từ chối chạy khi `settings.usd_calendar_live=False`.
    """
    result = apply_calendar_ws_message_detailed(
        db,
        settings,
        raw,
        adapter=adapter,
        http_get=http_get,
        received_at=received_at,
        allow_missing_timestamp=allow_missing_timestamp,
        reconcile_snapshot=reconcile_snapshot,
    )
    return result.applied


class CalendarSyncWorker:
    """Worker đồng bộ lịch USD: snapshot REST định kỳ + luồng WebSocket (ghép theo `calendarId`).

    An toàn mặc định: khi `settings.usd_calendar_live` là `False`, mọi vòng lặp đều thoát ngay
    mà không gọi mạng hay ghi cơ sở dữ liệu.

    Trạng thái chờ xác nhận: các ứng viên WS thiếu `LastUpdate` chưa đối soát được nằm trong
    `pending_uncertain` (theo event_id) cho tới khi snapshot REST có mốc xác nhận/thay thế.
    Mọi vòng lặp đều tôn trọng `stop`: chờ nhận frame, chờ reconnect và chờ polling đều bị cắt
    ngay khi `stop` được đặt, kết nối WS được đóng bởi `async with`, và không để lại tác vụ nền.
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
        poll_seconds: float = TRADING_ECONOMICS_POLL_SECONDS,
    ) -> None:
        self._settings = settings
        self._factory = session_factory
        self._clock = clock
        self._adapter = adapter or TradingEconomicsAdapter(base_url=settings.trading_economics_base_url)
        self._http_get = http_get
        self._ws_connect = ws_connect or _default_ws_connect
        self._sleep = sleep or asyncio.sleep
        self._poll_seconds = poll_seconds
        self._pending_uncertain: dict[str, NormalizedEconomicEvent] = {}

    @property
    def pending_uncertain(self) -> dict[str, NormalizedEconomicEvent]:
        """Ứng viên WS thiếu mốc thứ tự đang chờ snapshot đối soát, theo event_id."""
        return dict(self._pending_uncertain)

    def _resolve_pending(self, snapshot_ids: set[str]) -> None:
        """Snapshot có mốc là thẩm quyền cuối: chỉ ứng viên có trong snapshot vừa lấy mới được xóa chờ.

        Hàng cũ đã có `source_updated_at` từ trước không đủ chứng cứ xác nhận (snapshot rỗng
        không được xóa chờ).
        """
        if not self._pending_uncertain:
            return
        resolved = [event_id for event_id in list(self._pending_uncertain) if event_id in snapshot_ids]
        for event_id in resolved:
            del self._pending_uncertain[event_id]
            logger.info("Lịch USD: sự kiện %s đã được snapshot xác nhận/thay thế; xóa khỏi danh sách chờ.", event_id)
        if self._pending_uncertain:
            logger.warning(
                "Lịch USD: %d ứng viên WS thiếu LastUpdate vẫn chưa đối soát được (event_id=%s).",
                len(self._pending_uncertain),
                ",".join(sorted(self._pending_uncertain)),
            )

    def sync_once(self) -> int:
        if not self._settings.usd_calendar_live:
            return 0
        with self._factory() as db:
            try:
                count, eligible_ids, snapshot_synced = _sync_snapshot_detailed(
                    db, self._settings, self._adapter, self._http_get, self._clock()
                )
                # Commit mọi thay đổi snapshot (kể cả khi chỉ cập nhật trường khác actual) TRƯỚC khi xóa chờ;
                # lỗi commit/ghi DB rollback sạch và danh sách chờ giữ nguyên.
                if count or snapshot_synced:
                    db.commit()
            except Exception as exc:  # noqa: BLE001 - không log URL chứa API key
                db.rollback()
                logger.warning("Lịch USD: đồng bộ snapshot lỗi (%s); đã rollback và giữ trạng thái chờ.", exc.__class__.__name__)
                raise
            self._resolve_pending(eligible_ids)
            return count

    def apply_ws_once(self, raw: str | dict[str, Any] | list[dict[str, Any]]) -> int:
        if not self._settings.usd_calendar_live:
            return 0
        with self._factory() as db:
            result: CalendarWsApplyResult | None = None
            try:
                result = apply_calendar_ws_message_detailed(
                    db,
                    self._settings,
                    raw,
                    adapter=self._adapter,
                    http_get=self._http_get,
                    received_at=self._clock(),
                )
                # Dựng danh sách chờ mới NHƯNG chỉ áp dụng sau khi commit thành công: lỗi DB
                # rollback và giữ ứng viên (kể cả ứng viên vừa đủ điều kiện đối soát) ở trạng
                # thái chờ để thử lại, không bao giờ báo đã xác nhận khi dữ liệu chưa được lưu.
                new_pending = dict(self._pending_uncertain)
                for event_id in result.resolved_uncertain_ids:
                    new_pending.pop(event_id, None)
                for ev in result.uncertain:
                    new_pending[ev.provider_event_id] = ev
                if result.applied or result.snapshot_synced:
                    db.commit()
            except Exception as exc:  # noqa: BLE001 - rollback + giữ chờ, lỗi lan ra vòng lặp WS
                db.rollback()
                if result is not None:
                    for ev in result.candidates:
                        self._pending_uncertain[ev.provider_event_id] = ev
                logger.warning(
                    "Lịch USD: xử lý/commit bản tin WS lỗi (%s); đã rollback và giữ trạng thái chờ để thử lại.",
                    exc.__class__.__name__,
                )
                raise
            self._pending_uncertain = new_pending
            return result.applied

    async def _wait_or_stop(self, stop: asyncio.Event, seconds: float) -> None:
        """Chờ tối đa `seconds` nhưng thoát ngay khi `stop` được đặt; không để tác vụ chờ còn chạy."""
        if stop.is_set():
            return
        if seconds <= 0:
            await self._await_sleep(seconds)
            return
        sleep_awaitable = self._sleep(seconds)
        sleep_task: asyncio.Task[Any] | None = (
            asyncio.ensure_future(sleep_awaitable) if inspect.isawaitable(sleep_awaitable) else None
        )
        if sleep_task is None:
            return
        stop_task = asyncio.ensure_future(stop.wait())
        try:
            await asyncio.wait({sleep_task, stop_task}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (sleep_task, stop_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(sleep_task, stop_task, return_exceptions=True)

    async def _await_sleep(self, seconds: float) -> None:
        result = self._sleep(seconds)
        if inspect.isawaitable(result):
            await result

    async def run_snapshot_loop(self, stop: asyncio.Event) -> None:
        if not self._settings.usd_calendar_live:
            return
        backoff_idx = 0
        while not stop.is_set():
            try:
                await asyncio.to_thread(self.sync_once)
                backoff_idx = 0
                wait_seconds = self._poll_seconds
            except Exception as exc:  # noqa: BLE001 - lỗi DB/mạng tạm thời không được làm thoát worker hay dừng feed giá
                raw_delay = float(_WS_BACKOFF_STEPS[min(backoff_idx, len(_WS_BACKOFF_STEPS) - 1)])
                backoff_idx += 1
                wait_seconds = min(self._poll_seconds, raw_delay) if self._poll_seconds > 0 else 0.0
                logger.warning(
                    "Lịch USD: vòng polling snapshot gặp lỗi (%s); thử lại sau %.1fs.",
                    exc.__class__.__name__,
                    wait_seconds,
                )
            if stop.is_set():
                break
            await self._wait_or_stop(stop, wait_seconds)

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
                        await send(build_ws_subscribe_message())
                    iterator = ws.__aiter__()
                    while not stop.is_set():
                        next_task = asyncio.ensure_future(iterator.__anext__())
                        stop_task = asyncio.ensure_future(stop.wait())
                        try:
                            done, _pending = await asyncio.wait(
                                {next_task, stop_task}, return_when=asyncio.FIRST_COMPLETED
                            )
                        except BaseException:
                            next_task.cancel()
                            stop_task.cancel()
                            await asyncio.gather(next_task, stop_task, return_exceptions=True)
                            raise
                        if stop_task in done:
                            next_task.cancel()
                            await asyncio.gather(next_task, return_exceptions=True)
                            break
                        stop_task.cancel()
                        await asyncio.gather(stop_task, return_exceptions=True)
                        try:
                            raw = next_task.result()
                        except StopAsyncIteration:
                            break
                        if self.apply_ws_once(raw):
                            backoff_idx = 0
                    # Thoát `async with` đóng kết nối kể cả khi dừng giữa lúc WS im lặng.
            except Exception as exc:  # noqa: BLE001 - không log URL vì chứa API key
                logger.warning("Luồng WebSocket lịch USD lỗi (%s); sẽ nối lại.", exc.__class__.__name__)
            if stop.is_set():
                break
            delay = _WS_BACKOFF_STEPS[min(backoff_idx, len(_WS_BACKOFF_STEPS) - 1)]
            backoff_idx += 1
            await self._wait_or_stop(stop, delay)

    def sync_fred_once(self) -> int:
        if not self._settings.usd_calendar_live:
            return 0
        events = fetch_fred_events(self._settings, http_get=self._http_get)
        if not events:
            return 0
        db = self._factory()
        try:
            received_at = self._clock().astimezone(UTC)
            count = upsert_provider_events(db, events, received_at=received_at)
            record_snapshot(db, provider="fred", received_at=received_at)
            db.commit()
            return count
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    async def run_fred_loop(self, stop: asyncio.Event) -> None:
        if not self._settings.usd_calendar_live:
            return
        poll = self._settings.fred_poll_seconds
        backoff_idx = 0
        while not stop.is_set():
            try:
                await asyncio.to_thread(self.sync_fred_once)
                backoff_idx = 0
                wait_seconds = poll
            except Exception as exc:  # noqa: BLE001 - lỗi DB/mạng tạm thời không được làm thoát worker hay dừng feed giá
                raw_delay = float(_WS_BACKOFF_STEPS[min(backoff_idx, len(_WS_BACKOFF_STEPS) - 1)])
                backoff_idx += 1
                wait_seconds = min(poll, raw_delay) if poll > 0 else 0.0
                logger.warning(
                    "Lịch USD (FRED): vòng đồng bộ lỗi (%s); thử lại sau %.1fs.",
                    exc.__class__.__name__,
                    wait_seconds,
                )
            if stop.is_set():
                break
            await self._wait_or_stop(stop, wait_seconds)

    async def run(self, stop: asyncio.Event) -> None:
        if not self._settings.usd_calendar_live:
            return
        if self._settings.usd_calendar_provider == "fred":
            if not self._settings.fred_api_key.get_secret_value().strip():
                logger.warning("IPRM_USD_CALENDAR_LIVE=true (fred) nhưng thiếu IPRM_FRED_API_KEY; bỏ qua worker lịch USD.")
                return
            await self.run_fred_loop(stop)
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
