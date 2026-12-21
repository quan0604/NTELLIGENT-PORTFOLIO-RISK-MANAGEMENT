"""Vòng lặp feed (v3 Task 20): nối WebSocket Binance, bù REST, giám sát độ tươi, bộ giả lập.

- Hai nguồn độc lập: "spot" và "futures". Một nguồn rớt không làm nguồn kia dừng.
- Giá mới nhất chỉ đến từ luồng 1m đã nhận. REST bù và gói trễ không ghi giá, không gọi hook.
- Mã nguồn "simulated" chạy bộ giả lập trong cả hai chế độ.
- Trạng thái tổng: live khi cả hai nguồn live; down khi cả hai cùng rớt; còn lại là stale.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import math
import threading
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
from app.feed.oanda import OandaCandleBuilder, parse_m1_candles, parse_price_line
from app.feed.simulator import SimInstrument, SimulatedFeed
from app.feed.store import mark_quotes_state, set_feed_status, upsert_candle, write_quote
from app.market_data.instruments import INSTRUMENT_CATALOG, sync_catalog
from app.market_data.intraday_synthetic import Candle
from app.services.economic_sync import CalendarSyncWorker
from app.services.mailer import send_mail
from app.services.price_alert_mail import send_pending
from app.services.price_alerts import evaluate_price

SOURCE_BY_NAME: dict[str, str] = {"spot": "binance_spot", "futures": "binance_futures", "oanda": "oanda"}
OANDA_EURUSD_SYMBOL = "EUR_USD"
_OANDA_MAX_COUNT = 500
_OANDA_MAX_BACKFILL_PAGES = 20
_OANDA_FINALIZE_SECONDS = 60.0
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


def _default_oanda_rest_get(url: str, headers: dict[str, str]) -> str:
    req = urllib.request.Request(url, headers=headers)  # noqa: S310 - URL cấu hình
    with urllib.request.urlopen(req, timeout=_REST_TIMEOUT_SECONDS) as response:  # noqa: S310 - URL cấu hình
        return response.read().decode("utf-8")


class _OandaHttpLineStream:
    """Chuyển HTTP chunked stream của OANDA v20 thành async iterator từng dòng JSON."""

    def __init__(self, loop: asyncio.AbstractEventLoop, response: Any, stop_flag: threading.Event) -> None:
        self._loop = loop
        self._response = response
        self._stop_flag = stop_flag
        self._queue: asyncio.Queue[str | None] = asyncio.Queue()
        self._thread = threading.Thread(target=self._reader, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _reader(self) -> None:
        try:
            for raw in self._response:
                if self._stop_flag.is_set():
                    break
                line = raw.decode("utf-8", errors="ignore").strip()
                if line:
                    self._loop.call_soon_threadsafe(self._queue.put_nowait, line)
        except Exception:  # noqa: BLE001 - lỗi đọc luồng báo EOF qua sentinel None
            pass
        finally:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, None)

    def __aiter__(self) -> _OandaHttpLineStream:
        return self

    async def __anext__(self) -> str:
        item = await self._queue.get()
        if item is None:
            raise StopAsyncIteration
        return item


@asynccontextmanager
async def _default_oanda_stream_connect(url: str, headers: dict[str, str]):
    """Mở HTTP pricing stream OANDA v20 (dùng stdlib, không ghi log URL hay Authorization header)."""
    req = urllib.request.Request(url, headers=headers)  # noqa: S310 - URL cấu hình
    response = await asyncio.to_thread(urllib.request.urlopen, req, timeout=30)
    stop_flag = threading.Event()
    stream = _OandaHttpLineStream(asyncio.get_running_loop(), response, stop_flag)
    stream.start()
    try:
        yield stream
    finally:
        stop_flag.set()
        try:
            response.close()
        except Exception:  # noqa: BLE001
            pass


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
        oanda_connect: Callable[[str, dict[str, str]], AbstractAsyncContextManager[Any]] | None = None,
        oanda_rest_get: Callable[[str, dict[str, str]], str] | None = None,
        oanda_finalize_seconds: float = _OANDA_FINALIZE_SECONDS,
        calendar_worker: CalendarSyncWorker | None = None,
    ) -> None:
        self._settings = settings
        self._factory = session_factory
        self._clock = clock
        self._connect = connect or _default_connect
        self._rest_get = rest_get or _default_rest_get
        self._oanda_connect = oanda_connect or _default_oanda_stream_connect
        self._oanda_rest_get = oanda_rest_get or _default_oanda_rest_get
        self._oanda_finalize_seconds = oanda_finalize_seconds
        self._sleep = sleep or asyncio.sleep
        self._calendar_worker = calendar_worker or CalendarSyncWorker(
            settings, session_factory, clock, sleep=self._sleep
        )
        self._tick_seconds = tick_seconds
        self._rng_seed = rng_seed
        self._mail_send: Callable[..., int] = mail_send or send_mail
        self._mail_sleep: Callable[[float], Any] = mail_sleep or self._sleep
        self._mail_seconds = mail_seconds
        self._health: dict[str, SourceHealth] = {"spot": SourceHealth(), "futures": SourceHealth()}
        self._registry: dict[str, Registered] = {}
        self._by_source: dict[tuple[str, str], Registered] = {}
        self._prices: dict[str, Decimal] = {}
        self._accepted: dict[str, int] = {"spot": 0, "futures": 0}  # số gói hợp lệ đã nhận, theo nguồn
        self._series_last_ms: dict[tuple[int, str, str], int] = {}  # (mã, khung, nguồn) -> event_time mới nhất đã nhận
        self._alert_prev: dict[tuple[int, str], Decimal] = {}  # (mã, nguồn) -> giá tick trước, chỉ trong tiến trình này
        self._oanda_builder = OandaCandleBuilder()
        self._oanda_last_ts: datetime | None = None
        self._oanda_backfill_gap: tuple[datetime, datetime] | None = None
        self._published_oanda_backfill_gap: tuple[datetime, datetime] | None = None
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
        sim_instruments: list[SimInstrument] = []
        for row in rows:
            reg = Registered(row.id, row.symbol, row.source, row.source_symbol)
            self._registry[reg.symbol] = reg
            if self.mode == "live" and self._settings.eurusd_live and reg.symbol == "EURUSD":
                # Khi bật EURUSD live: tách hẳn EURUSD khỏi simulator và đăng ký vào luồng OANDA.
                self._by_source[("oanda", reg.source_symbol or OANDA_EURUSD_SYMBOL)] = reg
                self._health.setdefault("oanda", SourceHealth())
                self._accepted.setdefault("oanda", 0)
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

    def on_alert_tick(self, instrument_id: int, source: str, prev: Decimal, price: Decimal, ts: datetime) -> None:
        """Đánh giá cảnh báo giá cho một tick đã ghi vào quote. Dùng phiên DB ngắn; kiểm thử có thể thay."""
        with self._factory() as db:
            evaluate_price(db, instrument_id=instrument_id, source=source, prev=prev, price=price, now=ts)
            db.commit()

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
        protect = ("oanda",) if (self.mode == "live" and self._settings.eurusd_live) else ()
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
        """Vòng gửi email cảnh báo: mỗi lượt chạy trong worker thread, chờ lượt trước xong rồi mới chờ và chạy lượt sau."""
        while not stop.is_set():
            await asyncio.to_thread(self._send_mail_once)
            await self._mail_sleep(self._mail_seconds)

    # ---------- OANDA EUR_USD (chỉ khi IPRM_EURUSD_LIVE=true) ----------

    def _oanda_headers(self) -> dict[str, str]:
        token = self._settings.oanda_api_token.get_secret_value().strip()
        if not token:
            return {}
        return {"Authorization": f"Bearer {token}"}

    def _oanda_stream_url(self) -> str:
        base = self._settings.oanda_stream_url.rstrip("/")
        account_id = self._settings.oanda_account_id.strip()
        return f"{base}/v3/accounts/{account_id}/pricing/stream?instruments={OANDA_EURUSD_SYMBOL}"

    def _oanda_candles_url(self, count: int) -> str:
        base = self._settings.oanda_rest_url.rstrip("/")
        return f"{base}/v3/instruments/{OANDA_EURUSD_SYMBOL}/candles?granularity=M1&price=M&count={count}"

    def _oanda_candles_from_url(self, from_ts: datetime, count: int) -> str:
        base = self._settings.oanda_rest_url.rstrip("/")
        stamp = from_ts.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        encoded = urllib.parse.quote(stamp, safe="")
        return (
            f"{base}/v3/instruments/{OANDA_EURUSD_SYMBOL}/candles"
            f"?granularity=M1&price=M&from={encoded}&includeFirst=true&count={count}"
        )

    def _oanda_latest_final_open_time(self) -> datetime | None:
        reg = self._by_source.get(("oanda", OANDA_EURUSD_SYMBOL))
        if reg is None:
            return None
        with self._factory() as db:
            return db.scalar(
                select(func.max(InstrumentCandle.open_time)).where(
                    InstrumentCandle.instrument_id == reg.instrument_id,
                    InstrumentCandle.interval == "1m",
                    InstrumentCandle.source == "oanda",
                    InstrumentCandle.is_final.is_(True),
                )
            )

    @property
    def oanda_backfill_gap(self) -> tuple[datetime, datetime] | None:
        """Khoảng thời gian chưa bù hết sau lượt backfill OANDA gần nhất (nếu chạm trần phân trang)."""
        return self._oanda_backfill_gap

    def handle_oanda_message(self, raw: str) -> bool:
        """Xử lý một dòng JSON từ luồng giá OANDA (`PRICE`). Không ghi lùi khi gói trễ đến."""
        self.prepare()
        if not self._settings.eurusd_live:
            return False
        quote = parse_price_line(raw)
        if quote is None:
            return False
        reg = self._by_source.get(("oanda", quote.instrument))
        if reg is None:
            return False

        now = self._clock()
        health = self._health.setdefault("oanda", SourceHealth())
        recovered = health.state != "live"
        health.state = "live"
        health.last_seen = now
        health.error = None
        self._accepted["oanda"] = self._accepted.get("oanda", 0) + 1

        provisional = self._oanda_builder.update(quote)
        closed_prev = self._oanda_builder.pop_closed()
        in_order = self._oanda_last_ts is None or quote.time >= self._oanda_last_ts
        if in_order:
            self._oanda_last_ts = quote.time

        with self._factory() as db:
            # Khi tick bước sang phút mới, nến phút vừa khép do tick tổng hợp vẫn là nến tạm:
            # `final=False` (chưa đối soát REST) để phân biệt với nến M1 REST hoàn tất
            # (`complete=True`, `final=True`) là nguồn chuẩn qua `replace_final=True`.
            # Tick đến muộn không ghi đè được nến REST đã chốt nhờ khóa `is_final` ở store.
            if closed_prev is not None:
                upsert_candle(db, reg.instrument_id, "1m", closed_prev, source="oanda", final=False)
            upsert_candle(db, reg.instrument_id, "1m", provisional, source="oanda", final=False)
            wrote_quote = False
            if in_order:
                wrote_quote = write_quote(
                    db, reg.instrument_id, quote.mid, quote.time, "live", source="oanda"
                )
            db.commit()

        if wrote_quote:
            prev = self._prices.get(reg.symbol)
            self._prices[reg.symbol] = quote.mid
            if prev != quote.mid:
                self.on_price(reg.instrument_id, prev, quote.mid, quote.time)
        if recovered:
            self._publish()
        return in_order

    def _fetch_oanda_history_with_gap(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        max_pages: int = _OANDA_MAX_BACKFILL_PAGES,
    ) -> tuple[list[Candle], str | None, tuple[datetime, datetime] | None]:
        """Lấy nến M1 đã hoàn tất (`complete=True`) kèm khoảng chưa bù; không đổi trạng thái trong tiến trình."""
        if not self._settings.eurusd_live or self._oanda_rest_get is None:
            return [], None, self._oanda_backfill_gap
        if not self._settings.oanda_api_token.get_secret_value().strip():
            return [], "Thiếu IPRM_OANDA_API_TOKEN", self._oanda_backfill_gap
        import json as _json

        if since_open_time is None:
            count = _OANDA_MAX_COUNT if gap_seconds is None else min(_OANDA_MAX_COUNT, max(5, math.ceil(gap_seconds / 60) + 2))
            url = self._oanda_candles_url(count)
            try:
                payload = _json.loads(self._oanda_rest_get(url, self._oanda_headers()))
            except Exception as exc:  # noqa: BLE001 - không log headers chứa token
                return [], f"REST OANDA lỗi: {exc.__class__.__name__}", self._oanda_backfill_gap
            if not isinstance(payload, dict):
                return [], "REST OANDA trả dữ liệu không hợp lệ", self._oanda_backfill_gap
            return parse_m1_candles(payload), None, None

        now = self._clock().astimezone(UTC)
        cursor = since_open_time.astimezone(UTC).replace(second=0, microsecond=0)
        by_open_time: dict[int, Candle] = {}
        pages = 0
        gap: tuple[datetime, datetime] | None = None
        while pages < max_pages:
            pages += 1
            url = self._oanda_candles_from_url(cursor, _OANDA_MAX_COUNT)
            try:
                payload = _json.loads(self._oanda_rest_get(url, self._oanda_headers()))
            except Exception as exc:  # noqa: BLE001 - không log headers chứa token
                if by_open_time:
                    gap = (cursor, now)
                    logger.warning(
                        "Backfill OANDA dừng giữa chừng (%s); còn khoảng thiếu từ %s đến %s.",
                        exc.__class__.__name__,
                        cursor.isoformat(),
                        now.isoformat(),
                    )
                    return sorted(by_open_time.values(), key=lambda bar: bar.open_time), None, gap
                return [], f"REST OANDA lỗi: {exc.__class__.__name__}", self._oanda_backfill_gap
            if not isinstance(payload, dict):
                if by_open_time:
                    gap = (cursor, now)
                    break
                return [], "REST OANDA trả dữ liệu không hợp lệ", self._oanda_backfill_gap
            page_bars = parse_m1_candles(payload)
            if not page_bars:
                break
            for bar in page_bars:
                by_open_time[bar.open_time] = bar
            last_open_time = datetime.fromtimestamp(page_bars[-1].open_time, UTC)
            next_cursor = last_open_time + timedelta(minutes=1)
            raw_rows = payload.get("candles")
            raw_count = len(raw_rows) if isinstance(raw_rows, list) else len(page_bars)
            if raw_count < _OANDA_MAX_COUNT or next_cursor >= now:
                break
            if next_cursor <= cursor:
                gap = (cursor, now)
                break
            cursor = next_cursor
        else:
            if cursor < now - timedelta(minutes=1):
                gap = (cursor, now)

        if gap is not None:
            logger.warning(
                "Backfill OANDA chạm giới hạn %d trang; còn khoảng chưa bù từ %s đến %s.",
                max_pages,
                gap[0].isoformat(),
                gap[1].isoformat(),
            )
        return sorted(by_open_time.values(), key=lambda bar: bar.open_time), None, gap

    def fetch_oanda_history(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        max_pages: int = _OANDA_MAX_BACKFILL_PAGES,
    ) -> tuple[list[Candle], str | None]:
        """Lấy nến M1 đã hoàn tất (`complete=True`) từ REST OANDA, phân trang từ mốc DB khi mất kết nối dài."""
        candles, error, gap = self._fetch_oanda_history_with_gap(
            gap_seconds, since_open_time=since_open_time, max_pages=max_pages
        )
        if error is None:
            self._oanda_backfill_gap = gap
        return candles, error

    def apply_oanda_history(
        self,
        candles: list[Candle],
        error: str | None,
        accepted_at_start: int,
        *,
        backfill_gap: Any = _UNSET,
    ) -> int:
        if error is not None:
            if self._accepted.get("oanda", 0) == accepted_at_start:
                health = self._health.setdefault("oanda", SourceHealth())
                health.state = "down"
                health.error = error
                self._publish()
            return 0
        reg = self._by_source.get(("oanda", OANDA_EURUSD_SYMBOL))
        written = 0
        if reg is not None and candles:
            with self._factory() as db:
                for bar in candles:
                    # Nến M1 REST `complete=True` là nguồn chuẩn: thay thế được cả nến đã chốt tạm khi qua phút.
                    upsert_candle(db, reg.instrument_id, "1m", bar, source="oanda", final=True, replace_final=True)
                db.commit()
            written = len(candles)
        # Chỉ cập nhật `oanda_backfill_gap` và công bố `feed_status` SAU khi commit nến thành công
        # (kể cả khi trạng thái kết nối `oanda` giữ nguyên `live`).
        if backfill_gap is not _UNSET:
            gap_changed = backfill_gap != self._published_oanda_backfill_gap
            self._oanda_backfill_gap = backfill_gap
            if gap_changed:
                # Chỉ đánh dấu đã công bố SAU khi `_publish()` ghi thành công để lần sau còn thử lại.
                self._publish()
                self._published_oanda_backfill_gap = backfill_gap
        return written

    def backfill_oanda(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        max_pages: int = _OANDA_MAX_BACKFILL_PAGES,
    ) -> int:
        self.prepare()
        accepted_at_start = self._accepted.get("oanda", 0)
        watermark = since_open_time if since_open_time is not None else self._oanda_latest_final_open_time()
        candles, error, gap = self._fetch_oanda_history_with_gap(
            gap_seconds, since_open_time=watermark, max_pages=max_pages
        )
        return self.apply_oanda_history(candles, error, accepted_at_start, backfill_gap=gap)

    async def backfill_oanda_async(
        self,
        gap_seconds: float | None,
        *,
        since_open_time: datetime | None = None,
        max_pages: int = _OANDA_MAX_BACKFILL_PAGES,
    ) -> int:
        self.prepare()
        accepted_at_start = self._accepted.get("oanda", 0)
        watermark = since_open_time if since_open_time is not None else self._oanda_latest_final_open_time()
        candles, error, gap = await asyncio.to_thread(
            self._fetch_oanda_history_with_gap, gap_seconds, since_open_time=watermark, max_pages=max_pages
        )
        return self.apply_oanda_history(candles, error, accepted_at_start, backfill_gap=gap)

    async def run_oanda_finalizer(self, stop: asyncio.Event) -> None:
        """Định kỳ lấy nến M1 đã hoàn tất từ REST OANDA để đối soát và chốt chuẩn trong kết nối dài.

        Lỗi DB/ghi `feed_status` tạm thời không làm thoát tác vụ: tự lùi nhịp ngắn có giới hạn
        (không vượt `self._oanda_finalize_seconds`) rồi thử lại ở nhịp kế tiếp.
        """
        backoff = Backoff()
        wait_seconds = self._oanda_finalize_seconds
        while not stop.is_set():
            await self._sleep_or_stop(stop, wait_seconds)
            if stop.is_set():
                break
            try:
                await self.backfill_oanda_async(max(120.0, self._oanda_finalize_seconds * 2))
                backoff.reset()
                wait_seconds = self._oanda_finalize_seconds
            except Exception as exc:  # noqa: BLE001 - không log URL/header chứa token
                raw_delay = float(backoff.next())
                wait_seconds = (
                    min(self._oanda_finalize_seconds, raw_delay)
                    if self._oanda_finalize_seconds > 0
                    else 0.0
                )
                logger.warning(
                    "Lượt chốt nến OANDA định kỳ lỗi (%s); sẽ thử lại sau %.2fs.",
                    exc.__class__.__name__,
                    wait_seconds,
                )

    async def run_oanda(self, stop: asyncio.Event) -> None:
        """Vòng lặp luồng OANDA (chỉ chạy khi `eurusd_live=True` và đủ cấu hình)."""
        self.prepare()
        if not self._settings.eurusd_live:
            return
        if not self._settings.oanda_account_id.strip() or not self._settings.oanda_api_token.get_secret_value().strip():
            self.note_down("oanda", "Thiếu cấu hình OANDA")
            return
        backoff = Backoff()
        url = self._oanda_stream_url()
        while not stop.is_set():
            finalizer: asyncio.Task[None] | None = None
            try:
                async with self._oanda_connect(url, self._oanda_headers()) as stream:
                    await self.backfill_oanda_async(self._gap_seconds("oanda"))
                    finalizer = asyncio.create_task(self.run_oanda_finalizer(stop))
                    # Đua từng lần chờ dòng với `stop`: stream im lặng không giữ vòng lặp
                    # (và finalizer) chạy khi dừng tiến trình; thoát `async with` đóng kết nối.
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
                        if self.handle_oanda_message(raw):
                            backoff.reset()
                    self.note_down("oanda", "luồng đã đóng")
            except Exception as exc:  # noqa: BLE001 - không log URL/header chứa token
                self.note_down("oanda", exc.__class__.__name__)
            finally:
                if finalizer is not None:
                    finalizer.cancel()
                    try:
                        await finalizer
                    except asyncio.CancelledError:
                        pass
                    except Exception as exc:  # noqa: BLE001 - cô lập lỗi finalizer khỏi vòng reconnect
                        logger.warning(
                            "Tác vụ chốt nến OANDA kết thúc với lỗi (%s); vẫn tiếp tục nối lại nếu chưa dừng.",
                            exc.__class__.__name__,
                        )
            if stop.is_set():
                break
            await self._sleep_or_stop(stop, backoff.next())

    async def _sleep_or_stop(self, stop: asyncio.Event, seconds: float) -> None:
        """Chờ tối đa `seconds` nhưng thoát ngay khi `stop` đặt; không để tác vụ chờ còn chạy.

        Dùng cho backoff reconnect của OANDA: `stop` đặt giữa lúc chờ không cần chờ hết nhịp
        backoff, kết nối đã đóng và finalizer đã hủy ở `finally` của `run_oanda`.
        """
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
        if self._settings.eurusd_live:
            tasks.append(self.run_oanda(stop))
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
        if source_name == "oanda":
            return [reg.instrument_id for (src, _), reg in self._by_source.items() if src == "oanda"]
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
        if "oanda" in detail and self._oanda_backfill_gap is not None:
            detail["oanda"]["backfill_gap"] = {
                "from": self._oanda_backfill_gap[0].isoformat(),
                "to": self._oanda_backfill_gap[1].isoformat(),
            }
        state = overall_state([health.state for health in self._health.values()])
        with self._factory() as db:
            set_feed_status(db, "live", state, detail, now=now)
            db.commit()
