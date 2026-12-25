"""Nến giá: chuẩn hóa, gộp theo tuần hoặc tháng, hiệu suất theo kỳ. Thuần tính toán, không đụng database."""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

INTERVALS = ("day", "week", "month")
PERIOD_KEYS = ("1W", "1M", "3M", "6M", "YTD", "1Y")


@dataclass(frozen=True, slots=True)
class Bar:
    day: date
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    close: Decimal
    volume: int | None


def normalize(bar: Bar) -> Bar:
    """Giá đóng có thể được đồng bộ sửa sau khi đã có OHLC: nới high/low cho bao trùm open và close."""
    if bar.open is None or bar.high is None or bar.low is None:
        return replace(bar, open=None, high=None, low=None)
    return replace(bar, high=max(bar.high, bar.open, bar.close), low=min(bar.low, bar.open, bar.close))


def resample(bars: Sequence[Bar], interval: str) -> list[Bar]:
    """`bars` tăng dần theo ngày. Tuần là tuần ISO; ngày của nến gộp là ngày cuối cùng trong nhóm."""
    if interval not in INTERVALS:
        raise ValueError(f"interval không hỗ trợ: {interval}")
    if interval == "day":
        return list(bars)
    groups: dict[tuple[int, int], list[Bar]] = {}
    for bar in bars:
        iso = bar.day.isocalendar()
        key = (iso.year, iso.week) if interval == "week" else (bar.day.year, bar.day.month)
        groups.setdefault(key, []).append(bar)
    return [_merge(group) for group in groups.values()]


def _merge(group: list[Bar]) -> Bar:
    first, last = group[0], group[-1]
    volumes = [bar.volume for bar in group if bar.volume is not None]
    has_ohlc = any(bar.open is not None for bar in group)
    return Bar(
        day=last.day,
        open=(first.open if first.open is not None else first.close) if has_ohlc else None,
        high=max(bar.high if bar.high is not None else bar.close for bar in group) if has_ohlc else None,
        low=min(bar.low if bar.low is not None else bar.close for bar in group) if has_ohlc else None,
        close=last.close,
        volume=sum(volumes) if volumes else None,
    )


def shift_months(day: date, months: int) -> date:
    """Lùi `months` tháng; ngày 31 lùi về tháng ngắn thì lấy ngày cuối tháng."""
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def percent_change(now: Decimal, then: Decimal | None) -> Decimal | None:
    if then is None or then == 0:
        return None
    return ((now / then - 1) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _period_targets(last_day: date) -> dict[str, date]:
    return {
        "1W": last_day - timedelta(days=7),
        "1M": shift_months(last_day, 1),
        "3M": shift_months(last_day, 3),
        "6M": shift_months(last_day, 6),
        "YTD": date(last_day.year - 1, 12, 31),
        "1Y": shift_months(last_day, 12),
    }


def performance_anchors(bars: Sequence[Bar]) -> dict[str, Decimal | None]:
    """Giá đóng cửa mốc neo gần nhất tại hoặc trước mốc của mỗi kỳ."""
    if not bars:
        return dict.fromkeys(PERIOD_KEYS)
    targets = _period_targets(bars[-1].day)
    result: dict[str, Decimal | None] = {}
    for key in PERIOD_KEYS:
        result[key] = next((bar.close for bar in reversed(bars) if bar.day <= targets[key]), None)
    return result


def performance(bars: Sequence[Bar]) -> dict[str, Decimal | None]:
    """% thay đổi của giá đóng cuối so với giá đóng gần nhất tại hoặc trước mốc của mỗi kỳ."""
    if not bars:
        return dict.fromkeys(PERIOD_KEYS)
    last_close = bars[-1].close
    anchors = performance_anchors(bars)
    return {key: percent_change(last_close, anchors[key]) for key in PERIOD_KEYS}
