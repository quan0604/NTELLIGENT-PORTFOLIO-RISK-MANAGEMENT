"""Mùa vụ (v3): % biến động của giá đóng trong từng năm, để so các năm với nhau. Thuần tính toán."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.analytics.bars import Bar, percent_change


@dataclass(frozen=True, slots=True)
class YearSeries:
    year: int
    points: tuple[tuple[date, Decimal], ...]
    monthly: tuple[Decimal | None, ...]  # đúng 12 phần tử, tháng 1 đến 12


@dataclass(frozen=True, slots=True)
class Seasonality:
    years: tuple[YearSeries, ...]  # năm mới nhất trước
    positive: tuple[tuple[int, int], ...]  # mỗi tháng: (số năm tăng, số năm có số)


def _year_series(year: int, bars: Sequence[Bar], previous_close: Decimal | None) -> YearSeries:
    base = previous_close if previous_close is not None else bars[0].close
    points = tuple((bar.day, percent_change(bar.close, base)) for bar in bars)
    month_close = {bar.day.month: bar.close for bar in bars}  # giá đóng cuối cùng của mỗi tháng
    monthly: list[Decimal | None] = []
    last = base
    for month in range(1, 13):
        close = month_close.get(month)
        if close is None:
            monthly.append(None)
            continue
        monthly.append(percent_change(close, last))
        last = close
    return YearSeries(year, points, tuple(monthly))


def seasonality(bars: Sequence[Bar], years: int = 3) -> Seasonality:
    """`bars` tăng dần. Mốc 0% của một năm là giá đóng cuối năm trước; không có thì giá đóng đầu tiên của năm."""
    by_year: dict[int, list[Bar]] = {}
    for bar in bars:
        by_year.setdefault(bar.day.year, []).append(bar)
    chosen = sorted(by_year, reverse=True)[:years]
    series = tuple(
        _year_series(year, by_year[year], by_year[year - 1][-1].close if year - 1 in by_year else None)
        for year in chosen
    )
    positive = []
    for month in range(12):
        values = [item.monthly[month] for item in series if item.monthly[month] is not None]
        positive.append((sum(1 for value in values if value > 0), len(values)))
    return Seasonality(series, tuple(positive))
