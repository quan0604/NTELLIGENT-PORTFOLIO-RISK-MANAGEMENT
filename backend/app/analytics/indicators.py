"""Chỉ báo kỹ thuật (v3). Thuần tính toán trên chuỗi nến tăng dần. Chỉ mô tả xu hướng, không khuyến nghị."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.analytics.bars import Bar

MA_PERIODS = (10, 20, 50, 100, 200)
OSCILLATOR = "oscillator"
MOVING_AVERAGE = "moving_average"
ZERO = Decimal(0)
HUNDRED = Decimal(100)


def sma(values: Sequence[Decimal], n: int) -> Decimal | None:
    if len(values) < n:
        return None
    return sum(values[-n:], ZERO) / n


def _ema_series(values: Sequence[Decimal], n: int) -> list[Decimal]:
    """EMA từng phiên kể từ phiên thứ n; giá trị đầu là SMA của n phiên đầu."""
    if len(values) < n:
        return []
    k = Decimal(2) / (n + 1)
    out = [sum(values[:n], ZERO) / n]
    for value in values[n:]:
        out.append((value - out[-1]) * k + out[-1])
    return out


def ema(values: Sequence[Decimal], n: int) -> Decimal | None:
    series = _ema_series(values, n)
    return series[-1] if series else None


def rsi(values: Sequence[Decimal], n: int = 14) -> Decimal | None:
    """RSI làm mượt Wilder. Cần ít nhất n + 1 giá."""
    if len(values) <= n:
        return None
    changes = [after - before for before, after in zip(values, values[1:])]
    gain = sum((max(c, ZERO) for c in changes[:n]), ZERO) / n
    loss = sum((max(-c, ZERO) for c in changes[:n]), ZERO) / n
    for change in changes[n:]:
        gain = (gain * (n - 1) + max(change, ZERO)) / n
        loss = (loss * (n - 1) + max(-change, ZERO)) / n
    if loss == 0:
        return HUNDRED if gain > 0 else Decimal(50)
    return HUNDRED - HUNDRED / (1 + gain / loss)


def macd(values: Sequence[Decimal]) -> tuple[Decimal, Decimal] | None:
    """(đường MACD, đường tín hiệu) với 12-26-9. Cần ít nhất 34 giá."""
    slow = _ema_series(values, 26)
    if not slow:
        return None
    fast = _ema_series(values, 12)[-len(slow):]
    line = [f - s for f, s in zip(fast, slow)]
    signal = ema(line, 9)
    return None if signal is None else (line[-1], signal)


def momentum(values: Sequence[Decimal], n: int = 10) -> Decimal | None:
    return values[-1] - values[-1 - n] if len(values) > n else None


def stochastic_k(bars: Sequence[Bar], n: int = 14) -> Decimal | None:
    """%K của n nến cuối. Nến thiếu giá cao, thấp thì dùng giá đóng."""
    if len(bars) < n:
        return None
    window = bars[-n:]
    high = max(bar.high if bar.high is not None else bar.close for bar in window)
    low = min(bar.low if bar.low is not None else bar.close for bar in window)
    if high == low:
        return Decimal(50)
    return (window[-1].close - low) / (high - low) * HUNDRED


@dataclass(frozen=True, slots=True)
class Indicator:
    key: str
    label: str
    group: str
    value: Decimal | None
    vote: str | None  # "up" | "down" | "neutral" | None khi chưa đủ dữ liệu


@dataclass(frozen=True, slots=True)
class Gauge:
    up: int
    neutral: int
    down: int
    label: str | None


@dataclass(frozen=True, slots=True)
class TechnicalSummary:
    indicators: tuple[Indicator, ...]
    oscillators: Gauge
    moving_averages: Gauge
    overall: Gauge
    up_volume_share: Decimal | None


def label_for(up: int, neutral: int, down: int) -> str | None:
    total = up + neutral + down
    if total < 3:
        return None
    score = Decimal(up - down) / total
    if score < Decimal("-0.5"):
        return "Giảm mạnh"
    if score < Decimal("-0.1"):
        return "Nghiêng giảm"
    if score <= Decimal("0.1"):
        return "Trung tính"
    if score <= Decimal("0.5"):
        return "Nghiêng tăng"
    return "Tăng mạnh"


def _compare(left: Decimal, right: Decimal) -> str:
    return "up" if left > right else "down" if left < right else "neutral"


def _band(value: Decimal) -> str:
    """RSI và Stochastic: từ 55 trở lên là tăng, từ 45 trở xuống là giảm."""
    return "up" if value >= 55 else "down" if value <= 45 else "neutral"


def _gauge(items: Sequence[Indicator]) -> Gauge:
    votes = [item.vote for item in items if item.vote is not None]
    up, neutral, down = votes.count("up"), votes.count("neutral"), votes.count("down")
    return Gauge(up, neutral, down, label_for(up, neutral, down))


def _up_volume_share(bars: Sequence[Bar]) -> Decimal | None:
    """% khối lượng thuộc các nến đóng cao hơn mở, tính trên 20 nến cuối."""
    window = [bar for bar in bars[-20:] if bar.volume is not None and bar.open is not None]
    total = sum(bar.volume for bar in window)
    if total == 0:
        return None
    up = sum(bar.volume for bar in window if bar.close > bar.open)
    return (Decimal(up) / total * HUNDRED).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def technical_summary(bars: Sequence[Bar]) -> TechnicalSummary:
    closes = [bar.close for bar in bars]
    strength = rsi(closes)
    stoch = stochastic_k(bars)
    pair = macd(closes)
    change = momentum(closes)
    items = [
        Indicator("rsi14", "RSI (14)", OSCILLATOR, strength, None if strength is None else _band(strength)),
        Indicator("stoch14", "Stochastic %K (14)", OSCILLATOR, stoch, None if stoch is None else _band(stoch)),
        Indicator("macd", "MACD (12, 26, 9)", OSCILLATOR, pair[0] if pair else None, _compare(*pair) if pair else None),
        Indicator("momentum10", "Momentum (10)", OSCILLATOR, change, None if change is None else _compare(change, ZERO)),
    ]
    for n in MA_PERIODS:
        for key, name, value in (("sma", "SMA", sma(closes, n)), ("ema", "EMA", ema(closes, n))):
            vote = None if value is None else _compare(closes[-1], value)
            items.append(Indicator(f"{key}{n}", f"{name} {n}", MOVING_AVERAGE, value, vote))
    return TechnicalSummary(
        indicators=tuple(items),
        oscillators=_gauge([i for i in items if i.group == OSCILLATOR]),
        moving_averages=_gauge([i for i in items if i.group == MOVING_AVERAGE]),
        overall=_gauge(items),
        up_volume_share=_up_volume_share(bars),
    )
