"""Bộ giả lập giá và nến của tiến trình feed (v3 Task 20).

Thuần: không mạng, không cơ sở dữ liệu. Cùng hạt giống và cùng thời điểm cho cùng kết quả.
Nến được gom bằng merge_tick; ô 1m, 1h, 1d căn theo mốc UTC.
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal

from app.analytics.intraday import merge_tick
from app.market_data.intraday_synthetic import Candle

BUCKET_SECONDS: dict[str, int] = {"1m": 60, "1h": 3600, "1d": 86400}
_QUANT = Decimal("0.00000001")
_MAX_PRICE = Decimal("9999999999999999.99999999")  # trần NUMERIC(24, 8)
_SIGMA = 0.0008  # biến động tương đối mỗi tick
_SHOCK_LIMIT = 0.05


@dataclass(frozen=True, slots=True)
class SimInstrument:
    instrument_id: int
    symbol: str
    start_price: Decimal


@dataclass(frozen=True, slots=True)
class PriceTick:
    instrument_id: int
    symbol: str
    price: Decimal
    volume: Decimal
    ts: datetime


@dataclass(frozen=True, slots=True)
class SimBar:
    instrument_id: int
    interval: str
    candle: Candle
    closed: bool  # True khi ô đã đóng; False khi nến còn đang hình thành


class SimulatedFeed:
    def __init__(self, instruments: Iterable[SimInstrument], rng_seed: int = 1) -> None:
        self._instruments = list(instruments)
        self._seed = rng_seed
        self._last: dict[int, Decimal] = {i.instrument_id: i.start_price for i in self._instruments}
        self._bars: dict[tuple[int, str], Candle] = {}
        self._pending: list[SimBar] = []

    def tick(self, now: datetime) -> list[PriceTick]:
        epoch = int(now.timestamp())
        ticks: list[PriceTick] = []
        for inst in self._instruments:
            rng = random.Random(f"feed:{self._seed}:{inst.symbol}:{epoch}")
            shock = max(-_SHOCK_LIMIT, min(_SHOCK_LIMIT, rng.gauss(0.0, _SIGMA)))
            price = _next_price(self._last[inst.instrument_id], shock)
            volume = Decimal(f"{rng.uniform(0.0, 5.0):.8f}")
            self._last[inst.instrument_id] = price
            ticks.append(PriceTick(inst.instrument_id, inst.symbol, price, volume, now))
            self._accumulate(inst.instrument_id, epoch, price, volume)
        return ticks

    def bar_events(self) -> list[SimBar]:
        """Trả các sự kiện nến từ lần gọi trước: ô vừa đóng và nến đang hình thành vừa đổi."""
        events, self._pending = self._pending, []
        return events

    def _accumulate(self, instrument_id: int, epoch: int, price: Decimal, volume: Decimal) -> None:
        for interval, seconds in BUCKET_SECONDS.items():
            key = (instrument_id, interval)
            bucket = epoch // seconds * seconds
            current = self._bars.get(key)
            if current is not None and current.open_time != bucket:
                self._pending.append(SimBar(instrument_id, interval, current, closed=True))
            bar = merge_tick(current, bucket, price, volume)
            self._bars[key] = bar
            self._pending.append(SimBar(instrument_id, interval, bar, closed=False))


def _next_price(last: Decimal, shock: float) -> Decimal:
    factor = Decimal(f"{1.0 + shock:.12f}")
    price = (last * factor).quantize(_QUANT, rounding=ROUND_HALF_EVEN)
    return min(max(price, _QUANT), _MAX_PRICE)
