"""Chỉ báo kỹ thuật (v3). Thuần tính toán trên chuỗi nến tăng dần. Chỉ mô tả xu hướng, không khuyến nghị."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.analytics.bars import Bar

MA_PERIODS = (10, 20, 30, 50, 100, 200)
OSCILLATOR = "oscillator"
MOVING_AVERAGE = "moving_average"
ZERO = Decimal(0)
TWO = Decimal(2)
THREE = Decimal(3)
FIFTY = Decimal(50)
HUNDRED = Decimal(100)


def _bar_high(bar: Bar) -> Decimal:
    return bar.high if bar.high is not None else bar.close


def _bar_low(bar: Bar) -> Decimal:
    return bar.low if bar.low is not None else bar.close


def sma(values: Sequence[Decimal], n: int) -> Decimal | None:
    if len(values) < n:
        return None
    return sum(values[-n:], ZERO) / n


def _wma(values: Sequence[Decimal], n: int) -> Decimal | None:
    if len(values) < n:
        return None
    window = values[-n:]
    denom = Decimal(n * (n + 1) // 2)
    return sum((val * Decimal(idx + 1) for idx, val in enumerate(window)), ZERO) / denom


def _wma_series(values: Sequence[Decimal], n: int) -> list[Decimal]:
    if len(values) < n:
        return []
    denom = Decimal(n * (n + 1) // 2)
    out: list[Decimal] = []
    for end in range(n, len(values) + 1):
        window = values[end - n : end]
        out.append(sum((val * Decimal(idx + 1) for idx, val in enumerate(window)), ZERO) / denom)
    return out


def _ema_series(values: Sequence[Decimal], n: int) -> list[Decimal]:
    """EMA từng phiên kể từ phiên thứ n; giá trị đầu là SMA của n phiên đầu."""
    if len(values) < n:
        return []
    k = TWO / (n + 1)
    out = [sum(values[:n], ZERO) / n]
    for value in values[n:]:
        out.append((value - out[-1]) * k + out[-1])
    return out


def ema(values: Sequence[Decimal], n: int) -> Decimal | None:
    series = _ema_series(values, n)
    return series[-1] if series else None


def _rsi_series(values: Sequence[Decimal], n: int = 14) -> list[Decimal]:
    """Chuỗi RSI làm mượt Wilder kể từ phiên thứ n + 1."""
    if len(values) <= n:
        return []
    changes = [after - before for before, after in zip(values, values[1:])]
    gain = sum((max(c, ZERO) for c in changes[:n]), ZERO) / n
    loss = sum((max(-c, ZERO) for c in changes[:n]), ZERO) / n
    out = [
        HUNDRED if gain > 0 else FIFTY
        if loss == 0
        else HUNDRED - HUNDRED / (1 + gain / loss)
    ]
    for change in changes[n:]:
        gain = (gain * (n - 1) + max(change, ZERO)) / n
        loss = (loss * (n - 1) + max(-change, ZERO)) / n
        if loss == 0:
            out.append(HUNDRED if gain > 0 else FIFTY)
        else:
            out.append(HUNDRED - HUNDRED / (1 + gain / loss))
    return out


def rsi(values: Sequence[Decimal], n: int = 14) -> Decimal | None:
    """RSI làm mượt Wilder. Cần ít nhất n + 1 giá."""
    series = _rsi_series(values, n)
    return series[-1] if series else None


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
    high = max(_bar_high(bar) for bar in window)
    low = min(_bar_low(bar) for bar in window)
    if high == low:
        return FIFTY
    return (window[-1].close - low) / (high - low) * HUNDRED


def cci(bars: Sequence[Bar], n: int = 20) -> Decimal | None:
    """Commodity Channel Index (20) dựa trên giá tiêu biểu (H+L+C)/3. Trả None nếu độ lệch trung bình = 0."""
    if len(bars) < n:
        return None
    window = bars[-n:]
    tps = [(_bar_high(bar) + _bar_low(bar) + bar.close) / THREE for bar in window]
    mean = sum(tps, ZERO) / n
    mean_dev = sum((abs(tp - mean) for tp in tps), ZERO) / n
    if mean_dev == 0:
        return None
    return (tps[-1] - mean) / (Decimal("0.015") * mean_dev)


def williams_r(bars: Sequence[Bar], n: int = 14) -> Decimal | None:
    """Williams %R (14). Nến phẳng (high == low) trả -50 (trung tính)."""
    if len(bars) < n:
        return None
    window = bars[-n:]
    high = max(_bar_high(bar) for bar in window)
    low = min(_bar_low(bar) for bar in window)
    if high == low:
        return -FIFTY
    return (high - window[-1].close) / (high - low) * (-HUNDRED)


def awesome_oscillator(bars: Sequence[Bar]) -> Decimal | None:
    """Awesome Oscillator: SMA(5) - SMA(34) của (H+L)/2."""
    if len(bars) < 34:
        return None
    hl2 = [(_bar_high(bar) + _bar_low(bar)) / TWO for bar in bars]
    fast = sma(hl2, 5)
    slow = sma(hl2, 34)
    if fast is None or slow is None:
        return None
    return fast - slow


def stoch_rsi(values: Sequence[Decimal], rsi_n: int = 14, stoch_n: int = 14, smooth_k: int = 3) -> Decimal | None:
    """Stochastic RSI (14, 14, 3): %K làm mượt SMA 3 chu kỳ của StochRSI(14, 14)."""
    rsis = _rsi_series(values, rsi_n)
    if len(rsis) < stoch_n + smooth_k - 1:
        return None
    raw_series: list[Decimal] = []
    for end in range(stoch_n, len(rsis) + 1):
        window = rsis[end - stoch_n : end]
        lo = min(window)
        hi = max(window)
        raw_series.append(FIFTY if hi == lo else (window[-1] - lo) / (hi - lo) * HUNDRED)
    return sma(raw_series, smooth_k)


def bull_bear_power(bars: Sequence[Bar], n: int = 13) -> Decimal | None:
    """Bull Bear Power (13): (High - EMA13) + (Low - EMA13)."""
    if len(bars) < n:
        return None
    ema_val = ema([bar.close for bar in bars], n)
    if ema_val is None:
        return None
    last = bars[-1]
    return (_bar_high(last) - ema_val) + (_bar_low(last) - ema_val)


def adx_di(bars: Sequence[Bar], n: int = 14) -> tuple[Decimal, Decimal, Decimal] | None:
    """Trả (ADX, +DI, -DI) làm mượt Wilder. Cần ít nhất 2 * n nến."""
    if len(bars) < 2 * n:
        return None
    trs: list[Decimal] = []
    pdms: list[Decimal] = []
    mdms: list[Decimal] = []
    for prev, curr in zip(bars, bars[1:]):
        prev_h = _bar_high(prev)
        prev_l = _bar_low(prev)
        h = _bar_high(curr)
        l = _bar_low(curr)
        up_move = h - prev_h
        down_move = prev_l - l
        pdms.append(up_move if (up_move > down_move and up_move > 0) else ZERO)
        mdms.append(down_move if (down_move > up_move and down_move > 0) else ZERO)
        trs.append(max(h - l, abs(h - prev.close), abs(l - prev.close)))

    tr_s = sum(trs[:n], ZERO)
    pdm_s = sum(pdms[:n], ZERO)
    mdm_s = sum(mdms[:n], ZERO)

    def _di_dx(tr_val: Decimal, pdm_val: Decimal, mdm_val: Decimal) -> tuple[Decimal, Decimal, Decimal]:
        if tr_val == 0:
            return ZERO, ZERO, ZERO
        pdi = HUNDRED * pdm_val / tr_val
        mdi = HUNDRED * mdm_val / tr_val
        di_sum = pdi + mdi
        dx = ZERO if di_sum == 0 else HUNDRED * abs(pdi - mdi) / di_sum
        return dx, pdi, mdi

    dx_list: list[Decimal] = []
    dx, last_pdi, last_mdi = _di_dx(tr_s, pdm_s, mdm_s)
    dx_list.append(dx)
    for i in range(n, len(trs)):
        tr_s = tr_s - tr_s / n + trs[i]
        pdm_s = pdm_s - pdm_s / n + pdms[i]
        mdm_s = mdm_s - mdm_s / n + mdms[i]
        dx, last_pdi, last_mdi = _di_dx(tr_s, pdm_s, mdm_s)
        dx_list.append(dx)

    if len(dx_list) < n:
        return None
    adx = sum(dx_list[:n], ZERO) / n
    for dx_val in dx_list[n:]:
        adx = (adx * (n - 1) + dx_val) / n
    return adx, last_pdi, last_mdi


def vwma(bars: Sequence[Bar], n: int = 20) -> Decimal | None:
    """Volume Weighted Moving Average (20). Trả None nếu tổng volume = 0."""
    if len(bars) < n:
        return None
    window = bars[-n:]
    total_vol = sum((Decimal(bar.volume) for bar in window if bar.volume is not None), ZERO)
    if total_vol == 0:
        return None
    pv = sum((bar.close * Decimal(bar.volume) for bar in window if bar.volume is not None), ZERO)
    return pv / total_vol


def hma(values: Sequence[Decimal], n: int = 9) -> Decimal | None:
    """Hull Moving Average (9)."""
    half_n = max(1, n // 2)
    sqrt_n = max(1, int(n**0.5))
    wma_full = _wma_series(values, n)
    if len(wma_full) < sqrt_n:
        return None
    wma_half = _wma_series(values, half_n)[-len(wma_full):]
    diff = [TWO * h - f for h, f in zip(wma_half, wma_full)]
    return _wma(diff, sqrt_n)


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
    """RSI, Stochastic và StochRSI: từ 55 trở lên là tăng, từ 45 trở xuống là giảm."""
    return "up" if value >= 55 else "down" if value <= 45 else "neutral"


def _cci_vote(value: Decimal) -> str:
    """CCI (20): từ 50 trở lên là tăng, từ -50 trở xuống là giảm."""
    return "up" if value >= 50 else "down" if value <= -50 else "neutral"


def _willr_vote(value: Decimal) -> str:
    """Williams %R (14): từ -40 trở lên là tăng, từ -60 trở xuống là giảm."""
    return "up" if value >= -40 else "down" if value <= -60 else "neutral"


def _adx_vote(adx: Decimal, plus_di: Decimal, minus_di: Decimal) -> str:
    """ADX (14): nếu ADX >= 20 thì so +DI với -DI; < 20 là trung tính."""
    if adx < 20:
        return "neutral"
    return _compare(plus_di, minus_di)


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
    cci_val = cci(bars)
    willr_val = williams_r(bars)
    ao_val = awesome_oscillator(bars)
    change = momentum(closes)
    pair = macd(closes)
    srsi_val = stoch_rsi(closes)
    bbp_val = bull_bear_power(bars)
    adx_tuple = adx_di(bars)
    items = [
        Indicator("rsi14", "RSI (14)", OSCILLATOR, strength, None if strength is None else _band(strength)),
        Indicator("stoch14", "Stochastic %K (14)", OSCILLATOR, stoch, None if stoch is None else _band(stoch)),
        Indicator("cci20", "CCI (20)", OSCILLATOR, cci_val, None if cci_val is None else _cci_vote(cci_val)),
        Indicator("willr14", "Williams %R (14)", OSCILLATOR, willr_val, None if willr_val is None else _willr_vote(willr_val)),
        Indicator("ao", "Awesome Oscillator", OSCILLATOR, ao_val, None if ao_val is None else _compare(ao_val, ZERO)),
        Indicator("momentum10", "Momentum (10)", OSCILLATOR, change, None if change is None else _compare(change, ZERO)),
        Indicator("macd", "MACD (12, 26, 9)", OSCILLATOR, pair[0] if pair else None, _compare(*pair) if pair else None),
        Indicator("stoch_rsi", "Stochastic RSI (14, 14, 3)", OSCILLATOR, srsi_val, None if srsi_val is None else _band(srsi_val)),
        Indicator("bbp13", "Bull Bear Power (13)", OSCILLATOR, bbp_val, None if bbp_val is None else _compare(bbp_val, ZERO)),
        Indicator("adx14", "ADX (14)", OSCILLATOR, adx_tuple[0] if adx_tuple else None, _adx_vote(*adx_tuple) if adx_tuple else None),
    ]
    for n in MA_PERIODS:
        for key, name, value in (("sma", "SMA", sma(closes, n)), ("ema", "EMA", ema(closes, n))):
            vote = None if value is None else _compare(closes[-1], value)
            items.append(Indicator(f"{key}{n}", f"{name} {n}", MOVING_AVERAGE, value, vote))
    vwma_val = vwma(bars, 20)
    items.append(
        Indicator("vwma20", "VWMA (20)", MOVING_AVERAGE, vwma_val, None if vwma_val is None else _compare(closes[-1], vwma_val))
    )
    hma_val = hma(closes, 9)
    items.append(
        Indicator("hma9", "Hull MA (9)", MOVING_AVERAGE, hma_val, None if hma_val is None else _compare(closes[-1], hma_val))
    )
    return TechnicalSummary(
        indicators=tuple(items),
        oscillators=_gauge([i for i in items if i.group == OSCILLATOR]),
        moving_averages=_gauge([i for i in items if i.group == MOVING_AVERAGE]),
        overall=_gauge(items),
        up_volume_share=_up_volume_share(bars),
    )
