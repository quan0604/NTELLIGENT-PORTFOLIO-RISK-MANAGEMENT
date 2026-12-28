"""Vòng lặp feed (v3 Task 20): nối WebSocket Binance, bù REST, giám sát độ tươi, bộ giả lập.

- Hai nguồn độc lập: "spot" và "futures". Một nguồn rớt không làm nguồn kia dừng.
- Giá mới nhất chỉ đến từ luồng 1m đã nhận. REST bù và gói trễ không ghi giá, không gọi hook.
- Mã nguồn "simulated" chạy bộ giả lập trong cả hai chế độ.
- Trạng thái tổng: live khi cả hai nguồn live; down khi cả hai cùng rớt; còn lại là stale.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import math
import urllib.parse
import urllib.request
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import websockets
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import Instrument, InstrumentCandle
from app.feed.binance import (
    BASE_INTERVALS,
    INTERVAL_SECONDS,
    KlineEvent,
    parse_kline_message,
    parse_rest_klines,
    stream_url,
)
from app.feed.fx_session import fx_market_state
from app.feed.simulator import SimInstrument, SimulatedFeed
from app.feed.store import mark_quotes_state, set_feed_status, upsert_candle, write_quote
from app.feed.twelvedata_fx import (
    TWELVEDATA_SYMBOL_MAP,
    TwelveDataCandleBuilder,
    parse_twelvedata_m1_candles,
    parse_twelvedata_ws_message,
)
from app.market_data.instruments import INSTRUMENT_CATALOG, sync_catalog
from app.market_data.intraday_synthetic import Candle
from app.services.economic_sync import CalendarSyncWorker
from app.services.mailer import send_mail
from app.services.price_alert_mail import send_pending
from app.services.price_alerts import evaluate_price

SOURCE_BY_NAME: dict[str, str] = {
    "spot": "binance_spot",
    "futures": "binance_futures",
    "twelvedata": "twelvedata",
}
TWELVE_DATA_EURUSD_SYMBOL = "EUR/USD"
_TD_MAX_OUTPUTSIZE = 5000
_TD_MIN_OUTPUTSIZE = 20
_TD_BOOTSTRAP_MIN_BARS = 1000
_UNSET = object()
REST_MAX_LIMIT: dict[str, int] = {"1m": 1000, "1h": 720, "1d": 730}
_BACKOFF_STEPS: tuple[int, ...] = (1, 2, 4, 8, 16, 30)
_REST_TIMEOUT_SECONDS = 10

Clock = Callable[[], datetime]
SessionFactory = sessionmaker[Session]

logger = logging.getLogger(__name__)


class Backoff:
    """Chờ trước khi nối lại: 1, 2, 4, 8, 16, rồi giữ 30 giây. reset() khi nhận được tin hợp lệ."""

    def __init__(self) -> None:
        self._index = 0

    def next(self) -> int:
        value = _BACKOFF_STEPS[min(self._index, len(_BACKOFF_STEPS) - 1)]
        self._index += 1
        return value

    def reset(self) -> None:
        self._index = 0


def backfill_limits(gap_seconds: float | None) -> dict[str, int]:
    """Số nến REST cần lấy. Không rõ khoảng trống (lần đầu) thì lấy trần; có khoảng trống thì chỉ lấy phần đó cộng đệm."""
    if gap_seconds is None:
        return dict(REST_MAX_LIMIT)
    gap = max(gap_seconds, 0.0)
    return {
        interval: min(cap, math.ceil(gap / INTERVAL_SECONDS[interval]) + 2)
        for interval, cap in REST_MAX_LIMIT.items()
    }


def overall_state(states: list[str]) -> str:
    if states and all(state == "live" for state in states):
        return "live"
    if all(state in ("down", "connecting") for state in states):
        return "down"
    return "stale"


@dataclass
class SourceHealth:
    state: str = "connecting"  # connecting | live | stale | down
    last_seen: datetime | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class HistoryResult:
    events: list[tuple[Registered, str, KlineEvent]]
    error: str | None


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _at_ms(epoch_ms: int) -> datetime:
    """Đổi mili giây sang thời điểm không qua số thực, nên hai gói trong cùng một giây vẫn phân biệt được."""
    return _EPOCH + timedelta(milliseconds=epoch_ms)


@dataclass(frozen=True, slots=True)
class Registered:
    instrument_id: int
    symbol: str
    source: str  # binance_spot | binance_futures | simulated
    source_symbol: str | None


def _default_connect(url: str) -> AbstractAsyncContextManager[Any]:
    return websockets.connect(url, ping_interval=20, max_size=2**20)


def _default_rest_get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=_REST_TIMEOUT_SECONDS) as response:  # noqa: S310 - URL cấu hình
        return response.read().decode("utf-8")


def _default_fx_rest_get(url: str, headers: dict[str, str]) -> str:
    req = urllib.request.Request(url, headers=headers)  # noqa: S310 - URL cấu hình
    with urllib.request.urlopen(req, timeout=_REST_TIMEOUT_SECONDS) as response:  # noqa: S310 - URL cấu hình
        return response.read().decode("utf-8")


@asynccontextmanager
async def _default_fx_ws_connect(url: str, subscribe_payload: dict[str, Any]):
    """Mở WebSocket Twelve Data và gửi subscribe `EUR/USD` (không ghi log URL chứa apikey)."""
    async with websockets.connect(url, ping_interval=20, max_size=2**20) as ws:
        await ws.send(json.dumps(subscribe_payload))
        yield ws


class FeedRunner:
    def __init__(
        self,
        settings: Settings,
        session_factory: SessionFactory,
        clock: Clock,
        *,
        connect: Callable[[str], AbstractAsyncContextManager[Any]] | None = None,
        rest_get: Callable[[str], str] | None = None,
        sleep: Callable[[float], Any] | None = None,
        tick_seconds: float = 1.0,
        rng_seed: int = 1,
        mail_send: Callable[..., int] | None = None,
        mail_sleep: Callable[[float], Any] | None = None,
        mail_seconds: float = 5.0,
        fx_connect: Callable[[str, dict[str, Any]], AbstractAsyncContextManager[Any]] | None = None,
        fx_rest_get: Callable[[str, dict[str, str]], str] | None = None,
        fx_reconcile_seconds: float | None = None,
        fx_rest_stagger_seconds: float = 8.5,
        calendar_worker: CalendarSyncWorker | None = None,
    ) -> None:
        self._settings = settings
        self._factory = session_factory
        self._clock = clock
        self._connect = connect or _default_connect
        self._rest_get = rest_get or _default_rest_get
        self._fx_connect = fx_connect or _default_fx_ws_connect
        self._fx_rest_get = fx_rest_get or _default_fx_rest_get
        self._fx_reconcile_seconds = (
            settings.fx_rest_reconcile_seconds if fx_reconcile_seconds is None else fx_reconcile_seconds
        )
        self._fx_rest_stagger_seconds = max(0.0, fx_rest_stagger_seconds)
        self._sleep = sleep or asyncio.sleep
        self._calendar_worker = calendar_worker or CalendarSyncWorker(
            settings, session_factory, clock, sleep=self._sleep
        )
        self._tick_seconds = tick_seconds
        self._rng_seed = rng_seed
        self._mail_send: Callable[..., int] = mail_send or send_mail
        self._mail_sleep: Callable[[float], Any] = mail_sleep or self._sleep
        self._mail_seconds = mail_seconds
        self._mail_wake: asyncio.Event | None = None
        self._mail_loop: asyncio.AbstractEventLoop | None = None
        self._health: dict[str, SourceHealth] = {"spot": SourceHealth(), "futures": SourceHealth()}
        self._registry: dict[str, Registered] = {}
        self._by_source: dict[tuple[str, str], Registered] = {}
        self._prices: dict[str, Decimal] = {}
        self._accepted: dict[str, int] = {"spot": 0, "futures": 0}  # số gói hợp lệ đã nhận, theo nguồn
        self._series_last_ms: dict[tuple[int, str, str], int] = {}  # (mã, khung, nguồn) -> event_time mới nhất đã nhận
        self._alert_prev: dict[tuple[int, str], Decimal] = {}  # (mã, nguồn) -> giá tick trước, chỉ trong tiến trình này
        self._fx_builder = TwelveDataCandleBuilder()
        self._fx_builders: dict[str, TwelveDataCandleBuilder] = {}
        self._fx_last_bucket: datetime | None = None
        self._fx_last_recv: datetime | None = None
        self._fx_last_recv_by_sym: dict[str, datetime] = {}
        self._fx_backfill_gap: tuple[datetime, datetime] | None = None
        self._published_fx_backfill_gap: tuple[datetime, datetime] | None = None
        self._sim: SimulatedFeed | None = None
        self._prepared = False

    # ---------- chuẩn bị và truy vấn cho kiểm thử ----------

    @property
    def mode(self) -> str:
        return self._settings.feed_mode

    def prepare(self) -> None:
        """Nạp danh mục và dựng bộ giả lập. Gọi nhiều lần không sao."""
        if self._prepared:
            return
        with self._factory() as db:
            sync_catalog(db)
            db.commit()
            rows = db.execute(
                select(Instrument.id, Instrument.symbol, Instrument.source, Instrument.source_symbol).where(
                    Instrument.is_active.is_(True)
                )
            ).all()
        anchors = {spec.symbol: spec.anchor for spec in INSTRUMENT_CATALOG}
        td_live_set = set(self._settings.effective_twelvedata_symbols())
        sim_instruments: list[SimInstrument] = []
        for row in rows:
            reg = Registered(row.id, row.symbol, row.source, row.source_symbol)
            self._registry[reg.symbol] = reg
            if self.mode == "live" and reg.symbol in td_live_set and reg.symbol in TWELVEDATA_SYMBOL_MAP:
                # Khi bật Twelve Data live: tách khỏi simulator và đăng ký vào luồng Twelve Data.
                td_sym = TWELVEDATA_SYMBOL_MAP[reg.symbol]
                self._by_source[("twelvedata", td_sym)] = reg
                self._health.setdefault("twelvedata", SourceHealth())
                self._accepted.setdefault("twelvedata", 0)
                continue
            if reg.source in ("binance_spot", "binance_futures"):
                self._by_source[(reg.source, reg.source_symbol or reg.symbol)] = reg
            if self.mode == "simulated" or reg.source == "simulated":
                sim_instruments.append(SimInstrument(reg.instrument_id, reg.symbol, anchors[reg.symbol]))
        self._sim = SimulatedFeed(sim_instruments, rng_seed=self._rng_seed)
        self._prepared = True

    def registered(self, symbol: str) -> Registered:
        return self._registry[symbol]

    def health(self, name: str) -> SourceHealth:
        return self._health[name]

    def latest_price_of(self, symbol: str) -> Decimal | None:
        return self._prices.get(symbol)

    def on_price(self, instrument_id: int, prev: Decimal | None, price: Decimal, ts: datetime) -> None:
        """Điểm mở rộng khi giá đổi (ví dụ cảnh báo). Mặc định không làm gì."""

    def _notify_mailer(self) -> None:
        """Đánh thức vòng gửi email ngay lập tức khi vừa có cảnh báo kích hoạt."""
        wake = self._mail_wake
        loop = self._mail_loop
        if wake is None or loop is None or loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            wake.set()
        else:
            loop.call_soon_threadsafe(wake.set)

    def on_alert_tick(self, instrument_id: int, source: str, prev: Decimal, price: Decimal, ts: datetime) -> None:
        """Đánh giá cảnh báo giá cho một tick đã ghi vào quote. Dùng phiên DB ngắn; kiểm thử có thể thay."""
        with self._factory() as db:
            fired = evaluate_price(db, instrument_id=instrument_id, source=source, prev=prev, price=price, now=ts)
            db.commit()
        if fired:
            self._notify_mailer()

    def _evaluate_alerts(self, instrument_id: int, source: str, price: Decimal, ts: datetime) -> None:
        """Theo dõi giá trước theo (mã, nguồn). Tick đầu của mỗi nguồn trong tiến trình chỉ đặt mốc, không đánh giá.

        Lỗi DB khi đánh giá chỉ được ghi log: quote đã ghi nên giá không lùi, nhưng lượt đánh giá đó bị bỏ.
        """
        key = (instrument_id, source)
        prev = self._alert_prev.get(key)
        self._alert_prev[key] = price
        if prev is None:
            return
        try:
            self.on_alert_tick(instrument_id, source, prev, price, ts)
        except SQLAlchemyError as exc:
            logger.warning("Đánh giá cảnh báo giá lỗi (%s); tick này không được đánh giá.", exc.__class__.__name__)

    # ---------- xử lý thông điệp và trạng thái ----------

    def handle_message(self, name: str, raw: str) -> bool:
        """Xử lý một thông điệp của nguồn `name`. Trả True khi nến được ghi."""
        self.prepare()
        event = parse_kline_message(raw)
        if event is None:
            return False
        binance_source = SOURCE_BY_NAME[name]
        reg = self._by_source.get((binance_source, event.source_symbol))
        if reg is None:
            return False

        now = self._clock()
        health = self._health[name]
        recovered = health.state != "live"
        health.state = "live"
        health.last_seen = now
        health.error = None
        self._accepted[name] += 1

        # Thứ tự theo từng chuỗi (mã, khung, nguồn): gói có event_time cũ hơn gói đã nhận thì bỏ qua cả nến lẫn quote.
        series = (reg.instrument_id, event.interval, binance_source)
        last_ms = self._series_last_ms.get(series)
        in_order = last_ms is None or event.event_time >= last_ms
        if in_order:
            self._series_last_ms[series] = event.event_time

        quote_ts = _at_ms(event.event_time)
        wrote_quote = False
        if in_order:
            with self._factory() as db:
                upsert_candle(db, reg.instrument_id, event.interval, event, source=binance_source,
                              final=event.is_final)
                if event.interval == "1m":
                    wrote_quote = write_quote(
                        db, reg.instrument_id, event.close, quote_ts, "live", source=binance_source
                    )
                db.commit()

        if wrote_quote:
            prev = self._prices.get(reg.symbol)
            self._prices[reg.symbol] = event.close
            if prev != event.close:
                self.on_price(reg.instrument_id, prev, event.close, quote_ts)
            self._evaluate_alerts(reg.instrument_id, binance_source, event.close, quote_ts)
        if recovered:
            self._publish()
        return in_order

    def note_down(self, name: str, error: str) -> None:
        health = self._health[name]
        health.state = "down"
        health.error = error
        with self._factory() as db:
            mark_quotes_state(
                db,
                self._ids_for(SOURCE_BY_NAME[name]),
                "down",
                only_from=("live", "stale"),
                source=SOURCE_BY_NAME[name],
            )
            db.commit()
        self._publish()

    def watchdog_once(self) -> list[str]:
        """Đánh dấu stale cho nguồn đang live nhưng im lặng quá ngưỡng. Trả danh sách nguồn vừa chuyển sang stale."""
        now = self._clock()
        threshold = self._settings.feed_stale_seconds
        stale: list[str] = []
        for name, health in self._health.items():
            if health.state != "live" or health.last_seen is None:
                continue
            if (now - health.last_seen).total_seconds() > threshold:
                health.state = "stale"
                stale.append(name)
                with self._factory() as db:
                    mark_quotes_state(
                        db,
                        self._ids_for(SOURCE_BY_NAME[name]),
                        "stale",
                        only_from=("live",),
                        source=SOURCE_BY_NAME[name],
                    )
                    db.commit()
        if stale:
            self._publish()
        return stale

    def fetch_history(self, name: str, gap_seconds: float | None) -> HistoryResult:
        """Chạy trong worker thread: chỉ gọi REST và phân tích, không ghi DB, không đổi trạng thái."""
        base = self._settings.feed_spot_rest if name == "spot" else self._settings.feed_futures_rest
        limits = backfill_limits(gap_seconds)
        now_ms = int(self._clock().timestamp() * 1000)
        binance_source = SOURCE_BY_NAME[name]
        events: list[tuple[Registered, str, KlineEvent]] = []
        try:
            for reg in list(self._registry.values()):
                if reg.source != binance_source:
                    continue
                symbol = reg.source_symbol or reg.symbol
                for interval in BASE_INTERVALS:
                    url = f"{base}?symbol={symbol}&interval={interval}&limit={limits[interval]}"
                    rows = parse_rest_klines(self._rest_get(url), source_symbol=symbol, interval=interval,
                                             now_ms=now_ms)
                    events.extend((reg, interval, row) for row in rows)
        except Exception as exc:  # noqa: BLE001 - mọi lỗi REST chỉ được báo về luồng chính để xử lý
            return HistoryResult([], f"REST bù dữ liệu lỗi: {exc.__class__.__name__}")
        return HistoryResult(events, None)

    def apply_history(self, name: str, result: HistoryResult, accepted_at_start: int) -> int:
        """Chạy trên luồng chính, nơi duy nhất đổi trạng thái do REST.

        Lỗi chỉ hạ nguồn xuống down khi nguồn không nhận gói nào kể từ lúc lượt bù bắt đầu. Nếu gói
        mới đã đến, kết quả lỗi là cũ và bị bỏ qua. Nến REST là nến đã đóng nên ghi thẳng, không qua thứ tự chuỗi.
        """
        if result.error is not None:
            if self._accepted[name] == accepted_at_start:
                self._health[name].state = "down"
                self._health[name].error = result.error
                self._publish()
            return 0

        binance_source = SOURCE_BY_NAME[name]
        with self._factory() as db:
            for reg, interval, event in result.events:
                upsert_candle(db, reg.instrument_id, interval, event, source=binance_source, final=True)
            db.commit()
        return len(result.events)

    def backfill(self, name: str, gap_seconds: float | None) -> int:
        """Bản đồng bộ: lấy và áp dụng ngay. Dùng trong kiểm thử và khi gọi ngoài vòng lặp."""
        self.prepare()
        return self.apply_history(name, self.fetch_history(name, gap_seconds), self._accepted[name])

    async def backfill_async(self, name: str, gap_seconds: float | None) -> int:
        """Lấy REST trong worker thread, rồi áp dụng trên luồng chính. Trạng thái của nguồn không bị đổi trong lúc chờ."""
        self.prepare()
        accepted_at_start = self._accepted[name]
        result = await asyncio.to_thread(self.fetch_history, name, gap_seconds)
        return self.apply_history(name, result, accepted_at_start)

    # ---------- vòng lặp ----------

    async def run_source(self, name: str, stop: asyncio.Event) -> None:
        self.prepare()
        backoff = Backoff()
        url = self._stream_url(name)
        while not stop.is_set():
            try:
                async with self._connect(url) as stream:
                    await self.backfill_async(name, self._gap_seconds(name))
                    async for raw in stream:
                        if stop.is_set():
                            break
                        if self.handle_message(name, raw):
                            backoff.reset()
                    self.note_down(name, "luồng đã đóng")
            except Exception as exc:  # noqa: BLE001 - lỗi mạng hoặc phân tích đều dẫn tới nối lại có lùi nhịp
                self.note_down(name, exc.__class__.__name__)
            if stop.is_set():
                break
            await self._sleep(backoff.next())

    async def run_watchdog(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            self.watchdog_once()
            await self._sleep(self._tick_seconds)

    async def run_simulator(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            self.simulate_step()
            await self._sleep(self._tick_seconds)

    def simulate_step(self) -> None:
        self.prepare()
        if self._sim is None:
            return
        ticks = self._sim.tick(self._clock())
        bars = self._sim.bar_events()
        written: list[Any] = []
        protect = ("twelvedata",) if (self.mode == "live" and self._twelvedata_enabled()) else ()
        with self._factory() as db:
            for bar in bars:
                upsert_candle(db, bar.instrument_id, bar.interval, bar.candle, source="simulated", final=bar.closed)
            for tick in ticks:
                if write_quote(
                    db,
                    tick.instrument_id,
                    tick.price,
                    tick.ts,
                    "simulated",
                    source="simulated",
                    protect_sources=protect,
                ):
                    written.append(tick)
            db.commit()
        for tick in written:
            prev = self._prices.get(tick.symbol)
            self._prices[tick.symbol] = tick.price
            if prev != tick.price:
                self.on_price(tick.instrument_id, prev, tick.price, tick.ts)
            self._evaluate_alerts(tick.instrument_id, "simulated", tick.price, tick.ts)

    async def run_mailer(self, stop: asyncio.Event) -> None:
        """Vòng gửi email cảnh báo: đánh thức ngay khi có cảnh báo kích hoạt, hoặc theo chu kỳ retry mặc định."""
        self._mail_loop = asyncio.get_running_loop()
        wake = asyncio.Event()
        self._mail_wake = wake
        try:
            while not stop.is_set():
                wake.clear()
                await asyncio.to_thread(self._send_mail_once)
                if stop.is_set() or wake.is_set():
                    continue
                sleep_task = asyncio.ensure_future(self._mail_sleep(self._mail_seconds))
                wake_task = asyncio.create_task(wake.wait())
                stop_task = asyncio.create_task(stop.wait())
                try:
                    _done, pending = await asyncio.wait(
                        {sleep_task, wake_task, stop_task},
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                finally:
                    for pending_task in (sleep_task, wake_task, stop_task):
                        if not pending_task.done():
                            pending_task.cancel()
                    await asyncio.gather(sleep_task, wake_task, stop_task, return_exceptions=True)
        finally:
            self._mail_wake = None
            self._mail_loop = None

    # ---------- Twelve Data đa mã (IPRM_EURUSD_LIVE / IPRM_TWELVEDATA_LIVE_SYMBOLS) ----------

    def _twelvedata_enabled(self) -> bool:
        return bool(self._settings.effective_twelvedata_symbols())

    def _twelvedata_symbols(self) -> list[str]:
        return [
            TWELVEDATA_SYMBOL_MAP[sym]
            for sym in self._settings.effective_twelvedata_symbols()
            if sym in TWELVEDATA_SYMBOL_MAP
        ]

    def _effective_fx_reconcile_seconds(self) -> float:
        count = max(1, len(self._twelvedata_symbols()))
        if count <= 1:
            return self._fx_reconcile_seconds
        return max(self._fx_reconcile_seconds, count * 180.0)

    def _fx_headers(self) -> dict[str, str]:
        api_key = self._settings.twelve_data_fx_api_key.get_secret_value().strip()
        if not api_key:
            return {}
        return {"Authorization": f"apikey {api_key}", "Accept": "application/json"}

    def _fx_ws_url(self) -> str:
        base = self._settings.twelve_data_ws_url.rstrip("/")
        api_key = urllib.parse.quote(self._settings.twelve_data_fx_api_key.get_secret_value().strip(), safe="")
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}apikey={api_key}"

    def _fx_subscribe_payload(self) -> dict[str, Any]:
        symbols = self._twelvedata_symbols() or [TWELVE_DATA_EURUSD_SYMBOL]
        return {"action": "subscribe", "params": {"symbols": ",".join(symbols)}}

    def _fx_candles_url(self, outputsize: int, td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL) -> str:
        base = self._settings.twelve_data_rest_url.rstrip("/")
        params = urllib.parse.urlencode(
            {
                "symbol": td_symbol,
                "interval": "1min",
                "outputsize": str(max(1, min(_TD_MAX_OUTPUTSIZE, outputsize))),
                "timezone": "UTC",
                "order": "asc",
            }
        )
        return f"{base}/time_series?{params}"

    def _fx_latest_final_open_time(self, td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL) -> datetime | None:
        reg = self._by_source.get(("twelvedata", td_symbol))
        if reg is None:
            return None
        with self._factory() as db:
            return db.scalar(
                select(func.max(InstrumentCandle.open_time)).where(
                    InstrumentCandle.instrument_id == reg.instrument_id,
                    InstrumentCandle.interval == "1m",
                    InstrumentCandle.source == "twelvedata",
                    InstrumentCandle.is_final.is_(True),
                )
            )

    def _fx_history_needs_bootstrap(self, td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL) -> bool:
        reg = self._by_source.get(("twelvedata", td_symbol))
        if reg is None:
            return False
        with self._factory() as db:
            count = db.scalar(select(func.count()).select_from(InstrumentCandle).where(
                InstrumentCandle.instrument_id == reg.instrument_id,
                InstrumentCandle.interval == "1m",
                InstrumentCandle.source == "twelvedata",
                InstrumentCandle.is_final.is_(True),
            ))
        return (count or 0) < _TD_BOOTSTRAP_MIN_BARS

    @property
    def fx_backfill_gap(self) -> tuple[datetime, datetime] | None:
        """Khoảng thời gian chưa bù hết sau lượt backfill Twelve Data gần nhất (nếu vượt trần outputsize=5000)."""
        return self._fx_backfill_gap

    def handle_twelvedata_message(self, raw: str) -> bool:
        """Xử lý một frame JSON từ Twelve Data WS (`event=price`).

        `timestamp` từ Twelve Data làm tròn về đầu phút UTC, nên:
        - Nến tạm gộp theo bucket phút UTC (tick từ phút cũ bị bỏ qua).
        - `LiveQuote.ts` dùng thời điểm nhận gói (`received_at`) để watchdog/SSE không báo stale giả
          ở giây 11–59 của mỗi phút.
        """
        self.prepare()
        if not self._twelvedata_enabled():
            return False
        now = self._clock().astimezone(UTC)
        quote = parse_twelvedata_ws_message(raw, received_at=now)
        if quote is None:
            return False
        reg = self._by_source.get(("twelvedata", quote.symbol))
        if reg is None:
            return False

        health = self._health.setdefault("twelvedata", SourceHealth())
        recovered = health.state != "live"
        health.state = "live"
        health.last_seen = now
        health.error = None
        self._accepted["twelvedata"] = self._accepted.get("twelvedata", 0) + 1

        builder = (
            self._fx_builder
            if quote.symbol == TWELVE_DATA_EURUSD_SYMBOL
            else self._fx_builders.setdefault(quote.symbol, TwelveDataCandleBuilder())
        )
        provisional = builder.update(quote)
        if provisional is None:
            # Tick thuộc phút CŨ hơn phút đang mở -> bỏ qua, không ghi lùi quote hay nến.
            return False
        closed_prev = builder.pop_closed()
        self._fx_last_bucket = quote.time
        prev_recv = self._fx_last_recv_by_sym.get(quote.symbol)
        quote_ts = now if prev_recv is None or now >= prev_recv else prev_recv
        self._fx_last_recv_by_sym[quote.symbol] = quote_ts
        self._fx_last_recv = quote_ts

        with self._factory() as db:
            # Nến phút vừa khép từ tick WS vẫn là nến tạm (final=False) cho tới khi REST chốt chuẩn.
            if closed_prev is not None:
                upsert_candle(db, reg.instrument_id, "1m", closed_prev, source="twelvedata", final=False)
            upsert_candle(db, reg.instrument_id, "1m", provisional, source="twelvedata", final=False)
            wrote_quote = write_quote(
                db, reg.instrument_id, quote.price, quote_ts, "live", source="twelvedata"
            )
            db.commit()

        if wrote_quote:
            prev = self._prices.get(reg.symbol)
            self._prices[reg.symbol] = quote.price
            if prev != quote.price:
                self.on_price(reg.instrument_id, prev, quote.price, quote_ts)
        if recovered:
            self._publish()
        return True

    def _fetch_twelvedata_history_with_gap(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL,
    ) -> tuple[list[Candle], str | None, tuple[datetime, datetime] | None]:
        """Lấy nến M1 đã khép hẳn từ Twelve Data REST (1 credit/lượt bất kể outputsize <= 5000)."""
        if not self._twelvedata_enabled() or self._fx_rest_get is None:
            return [], None, self._fx_backfill_gap
        if not self._settings.twelve_data_fx_api_key.get_secret_value().strip():
            return [], "Thiếu IPRM_TWELVE_DATA_FX_API_KEY", self._fx_backfill_gap

        now = self._clock().astimezone(UTC)
        gap: tuple[datetime, datetime] | None = None
        if since_open_time is not None:
            delta_minutes = max(1, math.ceil((now - since_open_time.astimezone(UTC)).total_seconds() / 60) + 5)
            outputsize = min(_TD_MAX_OUTPUTSIZE, max(_TD_MIN_OUTPUTSIZE, delta_minutes))
            if delta_minutes > _TD_MAX_OUTPUTSIZE:
                uncovered_end = now - timedelta(minutes=_TD_MAX_OUTPUTSIZE)
                gap = (since_open_time.astimezone(UTC), uncovered_end)
        elif gap_seconds is not None:
            delta_minutes = max(1, math.ceil(gap_seconds / 60) + 5)
            outputsize = min(_TD_MAX_OUTPUTSIZE, max(_TD_MIN_OUTPUTSIZE, delta_minutes))
            if delta_minutes > _TD_MAX_OUTPUTSIZE:
                gap = (now - timedelta(minutes=delta_minutes), now - timedelta(minutes=_TD_MAX_OUTPUTSIZE))
        else:
            outputsize = max(_TD_MIN_OUTPUTSIZE, math.ceil(self._effective_fx_reconcile_seconds() / 60) + 10)

        url = self._fx_candles_url(outputsize, td_symbol=td_symbol)
        try:
            payload = json.loads(self._fx_rest_get(url, self._fx_headers()))
        except Exception as exc:  # noqa: BLE001 - không log headers chứa API key
            return [], f"REST Twelve Data lỗi: {exc.__class__.__name__}", self._fx_backfill_gap
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            return [], "REST Twelve Data trả dữ liệu không hợp lệ", self._fx_backfill_gap
        candles = parse_twelvedata_m1_candles(payload, now_utc=now)
        if gap is not None:
            logger.warning(
                "Backfill Twelve Data chạm trần outputsize=%d; còn khoảng thiếu từ %s đến %s.",
                _TD_MAX_OUTPUTSIZE,
                gap[0].isoformat(),
                gap[1].isoformat(),
            )
        return candles, None, gap

    def fetch_twelvedata_history(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL,
    ) -> tuple[list[Candle], str | None]:
        candles, error, gap = self._fetch_twelvedata_history_with_gap(
            gap_seconds, since_open_time=since_open_time, td_symbol=td_symbol
        )
        if error is None:
            self._fx_backfill_gap = gap
        return candles, error

    def apply_twelvedata_history(
        self,
        candles: list[Candle],
        error: str | None,
        accepted_at_start: int,
        *,
        backfill_gap: Any = _UNSET,
        td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL,
        mark_down_on_error: bool = True,
    ) -> int:
        if error is not None:
            if mark_down_on_error and self._accepted.get("twelvedata", 0) == accepted_at_start:
                health = self._health.setdefault("twelvedata", SourceHealth())
                health.state = "down"
                health.error = error
                self._publish()
            return 0
        reg = self._by_source.get(("twelvedata", td_symbol))
        written = 0
        if reg is not None and candles:
            with self._factory() as db:
                for bar in candles:
                    upsert_candle(db, reg.instrument_id, "1m", bar, source="twelvedata", final=True, replace_final=True)
                db.commit()
            written = len(candles)
        if backfill_gap is not _UNSET:
            gap_changed = backfill_gap != self._published_fx_backfill_gap
            self._fx_backfill_gap = backfill_gap
            if gap_changed:
                self._publish()
                self._published_fx_backfill_gap = backfill_gap
        return written

    def backfill_twelvedata(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        td_symbol: str = TWELVE_DATA_EURUSD_SYMBOL,
    ) -> int:
        self.prepare()
        accepted_at_start = self._accepted.get("twelvedata", 0)
        watermark = (
            since_open_time if since_open_time is not None else self._fx_latest_final_open_time(td_symbol=td_symbol)
        )
        candles, error, gap = self._fetch_twelvedata_history_with_gap(
            gap_seconds, since_open_time=watermark, td_symbol=td_symbol
        )
        return self.apply_twelvedata_history(
            candles, error, accepted_at_start, backfill_gap=gap, td_symbol=td_symbol
        )

    async def backfill_twelvedata_async(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        bootstrap: bool = False,
        stop: asyncio.Event | None = None,
    ) -> int:
        self.prepare()
        td_symbols = self._twelvedata_symbols()
        if not td_symbols:
            return 0
        accepted_at_start = self._accepted.get("twelvedata", 0)
        total_written = 0
        last_error: str | None = None
        any_ok = False
        for index, td_symbol in enumerate(td_symbols):
            if stop is not None and stop.is_set():
                break
            if index > 0 and self._fx_rest_stagger_seconds > 0:
                if stop is not None:
                    await self._sleep_or_stop(stop, self._fx_rest_stagger_seconds)
                    if stop.is_set():
                        break
                else:
                    sleep_res = self._sleep(self._fx_rest_stagger_seconds)
                    if inspect.isawaitable(sleep_res):
                        await sleep_res
            watermark = (
                since_open_time
                if since_open_time is not None
                else self._fx_latest_final_open_time(td_symbol=td_symbol)
            )
            if bootstrap and self._fx_history_needs_bootstrap(td_symbol=td_symbol):
                initial_start = self._clock().astimezone(UTC) - timedelta(minutes=_TD_MAX_OUTPUTSIZE - 5)
                watermark = min(watermark, initial_start) if watermark is not None else initial_start
            candles, error, gap = await asyncio.to_thread(
                self._fetch_twelvedata_history_with_gap,
                gap_seconds,
                since_open_time=watermark,
                td_symbol=td_symbol,
            )
            if error is not None:
                last_error = error
                logger.warning("Backfill Twelve Data cho %s gặp lỗi (%s); tiếp tục các mã khác.", td_symbol, error)
                continue
            any_ok = True
            total_written += self.apply_twelvedata_history(
                candles,
                None,
                accepted_at_start,
                backfill_gap=gap,
                td_symbol=td_symbol,
                mark_down_on_error=False,
            )
        if not any_ok and last_error is not None:
            self.apply_twelvedata_history([], last_error, accepted_at_start, mark_down_on_error=True)
        return total_written

    async def run_twelvedata_finalizer(self, stop: asyncio.Event) -> None:
        """Định kỳ chốt nến M1 qua REST Twelve Data, tự giãn nhịp theo số mã để giữ dưới 800 credit/ngày."""
        backoff = Backoff()
        base_reconcile = self._effective_fx_reconcile_seconds()
        wait_seconds = base_reconcile
        while not stop.is_set():
            await self._sleep_or_stop(stop, wait_seconds)
            if stop.is_set():
                break
            if fx_market_state(self._clock()) == "closed":
                wait_seconds = base_reconcile
                continue
            try:
                lookback = max(1200.0, base_reconcile * 2)
                await self.backfill_twelvedata_async(lookback, stop=stop)
                backoff.reset()
                wait_seconds = base_reconcile
            except Exception as exc:  # noqa: BLE001 - không log URL/header chứa API key
                raw_delay = float(backoff.next())
                wait_seconds = min(base_reconcile, raw_delay) if base_reconcile > 0 else 0.0
                logger.warning(
                    "Lượt chốt nến Twelve Data định kỳ lỗi (%s); sẽ thử lại sau %.2fs.",
                    exc.__class__.__name__,
                    wait_seconds,
                )

    async def run_twelvedata(self, stop: asyncio.Event) -> None:
        """Vòng lặp WebSocket Twelve Data đa mã (chỉ chạy khi có mã live và đủ API key)."""
        self.prepare()
        if not self._twelvedata_enabled():
            return
        if not self._settings.twelve_data_fx_api_key.get_secret_value().strip():
            self.note_down("twelvedata", "Thiếu IPRM_TWELVE_DATA_FX_API_KEY")
            return
        backoff = Backoff()
        url = self._fx_ws_url()
        sub = self._fx_subscribe_payload()
        bootstrap_attempted = False
        while not stop.is_set():
            finalizer: asyncio.Task[None] | None = None
            try:
                async with self._fx_connect(url, sub) as stream:
                    await self.backfill_twelvedata_async(
                        self._gap_seconds("twelvedata"),
                        bootstrap=not bootstrap_attempted,
                        stop=stop,
                    )
                    bootstrap_attempted = True
                    finalizer = asyncio.create_task(self.run_twelvedata_finalizer(stop))
                    iterator = stream.__aiter__()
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
                        if self.handle_twelvedata_message(raw):
                            backoff.reset()
                    self.note_down("twelvedata", "luồng đã đóng")
            except Exception as exc:  # noqa: BLE001 - không log URL chứa API key
                self.note_down("twelvedata", exc.__class__.__name__)
            finally:
                if finalizer is not None:
                    finalizer.cancel()
                    try:
                        await finalizer
                    except asyncio.CancelledError:
                        pass
                    except Exception as exc:  # noqa: BLE001 - cô lập lỗi finalizer khỏi vòng reconnect
                        logger.warning(
                            "Tác vụ chốt nến Twelve Data kết thúc với lỗi (%s); vẫn tiếp tục nối lại nếu chưa dừng.",
                            exc.__class__.__name__,
                        )
            if stop.is_set():
                break
            await self._sleep_or_stop(stop, backoff.next())

    async def _sleep_or_stop(self, stop: asyncio.Event, seconds: float) -> None:
        """Chờ tối đa `seconds` nhưng thoát ngay khi `stop` đặt; không để tác vụ chờ còn chạy."""
        if stop.is_set():
            return
        sleep_awaitable = self._sleep(seconds)
        if not inspect.isawaitable(sleep_awaitable):
            return
        sleep_task = asyncio.ensure_future(sleep_awaitable)
        stop_task = asyncio.ensure_future(stop.wait())
        try:
            await asyncio.wait({sleep_task, stop_task}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (sleep_task, stop_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(sleep_task, stop_task, return_exceptions=True)

    async def run_calendar(self, stop: asyncio.Event) -> None:
        """Đồng bộ lịch USD khi `settings.usd_calendar_live=True`. Lỗi lịch không được làm dừng feed giá."""
        if not self._settings.usd_calendar_live:
            return
        try:
            await self._calendar_worker.run(stop)
        except Exception as exc:  # noqa: BLE001 - cô lập lỗi worker lịch khỏi tiến trình giá
            logger.warning("Worker lịch USD dừng bất thường (%s); feed giá vẫn tiếp tục.", exc.__class__.__name__)

    async def run_live(self, stop: asyncio.Event) -> None:
        self.prepare()
        self._publish()
        tasks = [
            self.run_source("spot", stop),
            self.run_source("futures", stop),
            self.run_watchdog(stop),
            self.run_simulator(stop),
            self.run_mailer(stop),
        ]
        if self._twelvedata_enabled():
            tasks.append(self.run_twelvedata(stop))
        if self._settings.usd_calendar_live:
            tasks.append(self.run_calendar(stop))
        await asyncio.gather(*tasks)

    async def run_simulated(self, stop: asyncio.Event) -> None:
        self.prepare()
        self._publish()
        tasks = [self.run_simulator(stop), self.run_mailer(stop)]
        if self._settings.usd_calendar_live:
            tasks.append(self.run_calendar(stop))
        await asyncio.gather(*tasks)

    # ---------- nội bộ ----------

    def _send_mail_once(self) -> None:
        """Một lượt gửi email trong phiên DB riêng. Lỗi chỉ ghi log tên lớp ngoại lệ; không bao giờ làm dừng feed."""
        db = self._factory()
        try:
            send_pending(db, now=self._clock(), settings=self._settings, send=self._mail_send)
        except SQLAlchemyError as exc:
            db.rollback()
            logger.warning("Lượt gửi email cảnh báo lỗi cơ sở dữ liệu (%s); lượt sau sẽ thử lại.", exc.__class__.__name__)
        except Exception as exc:  # noqa: BLE001 - lỗi lạ trong lượt gửi không được làm dừng luồng nhận giá
            db.rollback()
            logger.warning("Lượt gửi email cảnh báo lỗi (%s); lượt sau sẽ thử lại.", exc.__class__.__name__)
        finally:
            db.close()

    def _ids_for(self, source_name: str) -> list[int]:
        if source_name == "twelvedata":
            return [reg.instrument_id for (src, _), reg in self._by_source.items() if src == "twelvedata"]
        return [reg.instrument_id for reg in self._registry.values() if reg.source == source_name]

    def _stream_url(self, name: str) -> str:
        binance_source = SOURCE_BY_NAME[name]
        symbols = [reg.source_symbol or reg.symbol for reg in self._registry.values() if reg.source == binance_source]
        base = self._settings.feed_spot_ws if name == "spot" else self._settings.feed_futures_ws
        return stream_url(base, symbols, BASE_INTERVALS)

    def _gap_seconds(self, name: str) -> float | None:
        last = self._health[name].last_seen
        if last is None:
            return None
        return (self._clock() - last).total_seconds()

    def _publish(self) -> None:
        now = self._clock()
        if self.mode == "simulated":
            with self._factory() as db:
                set_feed_status(db, "simulated", "simulated", {}, now=now)
                db.commit()
            return
        detail: dict[str, dict[str, Any]] = {
            name: {
                "state": health.state,
                "last_seen": health.last_seen.isoformat() if health.last_seen else None,
                "error": health.error,
            }
            for name, health in self._health.items()
        }
        if "twelvedata" in detail and self._fx_backfill_gap is not None:
            detail["twelvedata"]["backfill_gap"] = {
                "from": self._fx_backfill_gap[0].isoformat(),
                "to": self._fx_backfill_gap[1].isoformat(),
            }
        state = overall_state([health.state for health in self._health.values()])
        with self._factory() as db:
            set_feed_status(db, "live", state, detail, now=now)
            db.commit()
