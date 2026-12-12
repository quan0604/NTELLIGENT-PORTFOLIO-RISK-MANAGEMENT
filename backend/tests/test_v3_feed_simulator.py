"""Bộ giả lập giá và nến của tiến trình feed (v3 Task 20). Thuần: không mạng, không cơ sở dữ liệu."""

from __future__ import annotations

import socket
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.feed.simulator import SimInstrument, SimulatedFeed

START = datetime(2026, 12, 12, 8, 59, 40, tzinfo=UTC)
INSTRUMENTS = [
    SimInstrument(instrument_id=1, symbol="AAPL", start_price=Decimal("230")),
    SimInstrument(instrument_id=2, symbol="EURUSD", start_price=Decimal("1.08")),
    SimInstrument(instrument_id=3, symbol="BTCUSDT", start_price=Decimal("47000")),
]


def _run(seed: int, steps: int, every: int = 20) -> tuple[list, SimulatedFeed]:
    feed = SimulatedFeed(INSTRUMENTS, rng_seed=seed)
    out = []
    for step in range(steps):
        out.extend(feed.tick(START + timedelta(seconds=step * every)))
    return out, feed


def test_same_seed_and_times_give_the_same_ticks() -> None:
    first, _ = _run(seed=7, steps=60)
    second, _ = _run(seed=7, steps=60)

    assert first == second
    assert len(first) == 60 * len(INSTRUMENTS)


def test_another_seed_gives_a_different_path() -> None:
    first, _ = _run(seed=7, steps=60)
    other, _ = _run(seed=8, steps=60)

    assert [tick.price for tick in first] != [tick.price for tick in other]


def test_every_price_is_positive_and_within_storage_limits() -> None:
    ticks, _ = _run(seed=3, steps=400, every=5)

    assert ticks
    for tick in ticks:
        assert tick.price > 0
        assert tick.price < Decimal("9999999999999999")
        assert tick.volume >= 0


def test_closed_bars_end_exactly_on_utc_boundaries_for_one_minute_hour_and_day() -> None:
    feed = SimulatedFeed(INSTRUMENTS, rng_seed=11)
    closed: list[tuple[int, str, object]] = []
    now = START
    for _ in range(3 * 60 * 3):  # khoảng 3 giờ, mỗi 20 giây
        feed.tick(now)
        closed.extend((bar.instrument_id, bar.interval, bar.candle) for bar in feed.bar_events() if bar.closed)
        now += timedelta(seconds=20)

    intervals = {interval for _, interval, _ in closed}
    assert intervals == {"1m", "1h"}  # 1d chưa đóng trong khoảng 3 giờ
    for _, interval, candle in closed:
        step = {"1m": 60, "1h": 3600}[interval]
        assert candle.open_time % step == 0  # type: ignore[attr-defined]


def test_one_minute_candle_is_built_from_the_ticks_of_its_minute() -> None:
    feed = SimulatedFeed([SimInstrument(instrument_id=1, symbol="AAPL", start_price=Decimal("230"))], rng_seed=5)
    prices_by_minute: dict[int, list[Decimal]] = defaultdict(list)
    closed = []
    now = START
    for _ in range(12):
        ticks = feed.tick(now)
        for tick in ticks:
            minute = int(tick.ts.timestamp()) // 60 * 60
            prices_by_minute[minute].append(tick.price)
        closed.extend(bar.candle for bar in feed.bar_events() if bar.closed and bar.interval == "1m")
        now += timedelta(seconds=20)

    assert closed
    for candle in closed:
        prices = prices_by_minute[candle.open_time]
        assert candle.open == prices[0]
        assert candle.close == prices[-1]
        assert candle.high == max(prices)
        assert candle.low == min(prices)


def test_ohlc_is_consistent_for_open_and_closed_bars() -> None:
    feed = SimulatedFeed(INSTRUMENTS, rng_seed=21)
    now = START
    for _ in range(400):
        feed.tick(now)
        for bar in feed.bar_events():
            c = bar.candle
            assert c.low > 0
            assert c.low <= min(c.open, c.close)
            assert max(c.open, c.close) <= c.high
            assert c.volume >= 0
        now += timedelta(seconds=15)


def test_simulator_never_touches_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("bộ giả lập không được mở kết nối mạng")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    feed = SimulatedFeed(INSTRUMENTS, rng_seed=1)

    ticks = feed.tick(START)

    assert len(ticks) == len(INSTRUMENTS)
