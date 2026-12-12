"""Vòng lặp feed (v3 Task 20): nối WebSocket Binance, bù REST, giám sát độ tươi, bộ giả lập.

- Hai nguồn độc lập: "spot" và "futures". Một nguồn rớt không làm nguồn kia dừng.
- Giá mới nhất chỉ đến từ luồng 1m đã nhận. REST bù và gói trễ không ghi giá, không gọi hook.
- Mã nguồn "simulated" chạy bộ giả lập trong cả hai chế độ.
- Trạng thái tổng: live khi cả hai nguồn live; down khi cả hai cùng rớt; còn lại là stale.
"""

from __future__ import annotations

import asyncio
import math
import urllib.request
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import websockets
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import Instrument
from app.feed.binance import BASE_INTERVALS, INTERVAL_SECONDS, parse_kline_message, parse_rest_klines, stream_url
from app.feed.simulator import SimInstrument, SimulatedFeed
from app.feed.store import mark_quotes_state, set_feed_status, upsert_candle, write_quote
from app.market_data.instruments import INSTRUMENT_CATALOG, sync_catalog

SOURCE_BY_NAME: dict[str, str] = {"spot": "binance_spot", "futures": "binance_futures"}
REST_MAX_LIMIT: dict[str, int] = {"1m": 1000, "1h": 720, "1d": 730}
_BACKOFF_STEPS: tuple[int, ...] = (1, 2, 4, 8, 16, 30)
_REST_TIMEOUT_SECONDS = 10

Clock = Callable[[], datetime]
SessionFactory = sessionmaker[Session]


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
    ) -> None:
        self._settings = settings
        self._factory = session_factory
        self._clock = clock
        self._connect = connect or _default_connect
        self._rest_get = rest_get or _default_rest_get
        self._sleep = sleep or asyncio.sleep
        self._tick_seconds = tick_seconds
        self._rng_seed = rng_seed
        self._health: dict[str, SourceHealth] = {"spot": SourceHealth(), "futures": SourceHealth()}
        self._registry: dict[str, Registered] = {}
        self._by_source: dict[tuple[str, str], Registered] = {}
        self._prices: dict[str, Decimal] = {}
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
            if reg.source in SOURCE_BY_NAME.values():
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

        quote_ts = datetime.fromtimestamp(event.event_time / 1000, UTC)
        wrote_quote = False
        with self._factory() as db:
            upsert_candle(db, reg.instrument_id, event.interval, event, source=binance_source, final=event.is_final)
            if recovered:
                mark_quotes_state(db, self._ids_for(binance_source), "live")
            if event.interval == "1m":
                wrote_quote = write_quote(db, reg.instrument_id, event.close, quote_ts, "live")
            db.commit()

        if wrote_quote:
            prev = self._prices.get(reg.symbol)
            self._prices[reg.symbol] = event.close
            if prev != event.close:
                self.on_price(reg.instrument_id, prev, event.close, quote_ts)
        if recovered:
            self._publish()
        return True

    def note_down(self, name: str, error: str) -> None:
        health = self._health[name]
        health.state = "down"
        health.error = error
        with self._factory() as db:
            mark_quotes_state(db, self._ids_for(SOURCE_BY_NAME[name]), "down")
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
                    mark_quotes_state(db, self._ids_for(SOURCE_BY_NAME[name]), "stale")
                    db.commit()
        if stale:
            self._publish()
        return stale

    def backfill(self, name: str, gap_seconds: float | None) -> int:
        """Bù nến đã đóng qua REST. Lỗi thì đánh dấu nguồn down, giữ nguyên dữ liệu đã có, trả 0."""
        self.prepare()
        binance_source = SOURCE_BY_NAME[name]
        base = self._settings.feed_spot_rest if name == "spot" else self._settings.feed_futures_rest
        limits = backfill_limits(gap_seconds)
        now_ms = int(self._clock().timestamp() * 1000)
        regs = [reg for reg in self._registry.values() if reg.source == binance_source]

        fetched: list[tuple[Registered, str, list[Any]]] = []
        try:
            for reg in regs:
                symbol = reg.source_symbol or reg.symbol
                for interval in BASE_INTERVALS:
                    url = f"{base}?symbol={symbol}&interval={interval}&limit={limits[interval]}"
                    events = parse_rest_klines(self._rest_get(url), source_symbol=symbol, interval=interval,
                                               now_ms=now_ms)
                    fetched.append((reg, interval, events))
        except Exception as exc:  # noqa: BLE001 - mọi lỗi REST đều chỉ đánh dấu nguồn, không làm dừng feed
            self._health[name].state = "down"
            self._health[name].error = f"REST bù dữ liệu lỗi: {exc.__class__.__name__}"
            self._publish()
            return 0

        stored = 0
        with self._factory() as db:
            for reg, interval, events in fetched:
                for event in events:
                    upsert_candle(db, reg.instrument_id, interval, event, source=binance_source, final=True)
                    stored += 1
            db.commit()
        return stored

    # ---------- vòng lặp ----------

    async def run_source(self, name: str, stop: asyncio.Event) -> None:
        self.prepare()
        backoff = Backoff()
        url = self._stream_url(name)
        while not stop.is_set():
            try:
                async with self._connect(url) as stream:
                    gap = self._gap_seconds(name)
                    await asyncio.to_thread(self.backfill, name, gap)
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
        with self._factory() as db:
            for bar in bars:
                upsert_candle(db, bar.instrument_id, bar.interval, bar.candle, source="simulated", final=bar.closed)
            for tick in ticks:
                if write_quote(db, tick.instrument_id, tick.price, tick.ts, "simulated"):
                    written.append(tick)
            db.commit()
        for tick in written:
            prev = self._prices.get(tick.symbol)
            self._prices[tick.symbol] = tick.price
            if prev != tick.price:
                self.on_price(tick.instrument_id, prev, tick.price, tick.ts)

    async def run_live(self, stop: asyncio.Event) -> None:
        self.prepare()
        self._publish()
        await asyncio.gather(
            self.run_source("spot", stop),
            self.run_source("futures", stop),
            self.run_watchdog(stop),
            self.run_simulator(stop),
        )

    async def run_simulated(self, stop: asyncio.Event) -> None:
        self.prepare()
        self._publish()
        await self.run_simulator(stop)

    # ---------- nội bộ ----------

    def _ids_for(self, binance_source: str) -> list[int]:
        return [reg.instrument_id for reg in self._registry.values() if reg.source == binance_source]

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
        detail = {
            name: {
                "state": health.state,
                "last_seen": health.last_seen.isoformat() if health.last_seen else None,
                "error": health.error,
            }
            for name, health in self._health.items()
        }
        state = overall_state([health.state for health in self._health.values()])
        with self._factory() as db:
            set_feed_status(db, "live", state, detail, now=now)
            db.commit()
