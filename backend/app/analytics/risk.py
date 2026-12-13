"""Pure risk measures over T12 performance/allocation and XNYS closes."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from itertools import pairwise
from typing import Any

from ._portfolio import decimal_context, normalize_sessions, parse_date, unique_missing_prices
from .accounting import AccountingInputError, MissingPrice, _closing_prices
from .allocation import PortfolioAllocation
from .performance import PerformanceResult

ANNUALIZATION_DAYS = 252
RISK_FREE_RATE = Decimal("0")
MIN_OBSERVATIONS = 20
MIN_VAR_BETA_OBSERVATIONS = 60
ZERO = Decimal("0")
ONE = Decimal("1")


@dataclass(frozen=True, slots=True)
class RiskMetric:
    value: Decimal | None
    unit: str
    period_start: date
    period_end: date
    observations: int | None
    status: str = "ok"
    reason: str | None = None
    missing_prices: tuple[MissingPrice, ...] = ()


@dataclass(frozen=True, slots=True)
class RiskMetrics:
    volatility: RiskMetric
    sharpe: RiskMetric
    max_drawdown: RiskMetric


@dataclass(frozen=True, slots=True, kw_only=True)
class PearsonCell(RiskMetric):
    symbols: tuple[str, str]


@dataclass(frozen=True, slots=True)
class Concentration:
    largest_position_symbol: str | None
    largest_position: RiskMetric
    cash_weight: RiskMetric
    by_symbol: Mapping[str, RiskMetric]
    by_sector: Mapping[str, RiskMetric]


def _center(values: tuple[Decimal, ...]) -> tuple[Decimal, tuple[Decimal, ...]]:
    # Shift first so equal repeating Decimals yield exactly zero deviations.
    offsets = tuple(value - values[0] for value in values)
    mean_offset = sum(offsets, ZERO) / len(values)
    return values[0] + mean_offset, tuple(offset - mean_offset for offset in offsets)


@decimal_context
def calculate_risk_metrics(performance: PerformanceResult) -> RiskMetrics:
    """Use T12's adjacent-session TWR returns and its B4 drawdown result."""

    returns = tuple(point.daily_return for point in performance.series if point.daily_return is not None)
    n = len(returns)
    start, end = performance.period_start, performance.period_end
    missing = performance.missing_prices
    volatility = RiskMetric(None, "percent", start, end, n, missing_prices=missing)
    sharpe = replace(volatility, unit="ratio")
    mdd = performance.max_drawdown
    drawdown = RiskMetric(mdd.value, "percent", start, end, mdd.observations, mdd.status, mdd.reason, missing)

    if n < MIN_OBSERVATIONS:
        unavailable = {"status": "insufficient_data", "reason": "insufficient_observations"}
        return RiskMetrics(replace(volatility, **unavailable), replace(sharpe, **unavailable), drawdown)

    mean, deviations = _center(returns)
    variance = sum((delta * delta for delta in deviations), ZERO) / (n - 1)
    stddev = variance.sqrt()
    annualizer = Decimal(ANNUALIZATION_DAYS).sqrt()
    volatility = replace(volatility, value=stddev * annualizer)
    if stddev == ZERO:
        sharpe = replace(sharpe, status="undefined", reason="zero_variance")
    else:
        sharpe = replace(sharpe, value=(mean - RISK_FREE_RATE) / stddev * annualizer)
    return RiskMetrics(volatility, sharpe, drawdown)


def _pearson_value(xs: tuple[Decimal, ...], ys: tuple[Decimal, ...]) -> Decimal | None:
    _, dx = _center(xs)
    _, dy = _center(ys)
    sum_xx = sum((x * x for x in dx), ZERO)
    sum_yy = sum((y * y for y in dy), ZERO)
    if not sum_xx or not sum_yy:
        return None
    sum_xy = sum((x * y for x, y in zip(dx, dy, strict=True)), ZERO)
    # Keep the coefficient in range if finite-precision arithmetic spills by an ulp.
    return max(-ONE, min(ONE, sum_xy / (sum_xx * sum_yy).sqrt()))


@decimal_context
def calculate_pearson(
    symbols: Iterable[str],
    *,
    xnys_sessions: Iterable[date | str],
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None,
    period_start: date | str,
    period_end: date | str,
) -> tuple[tuple[PearsonCell, ...], ...]:
    """Return a square matrix in the order of the supplied distinct symbols.

    Include the XNYS session immediately before the period when available.
    Symbol selection and ordering are supplied by the caller.
    """

    sessions = normalize_sessions(xnys_sessions)
    start = parse_date(period_start, field="period_start")
    end = parse_date(period_end, field="period_end")
    if start > end:
        raise AccountingInputError("period", "invalid_range", "period_start must not be after period_end.")
    ordered = tuple(symbols)
    if len(set(ordered)) != len(ordered):
        raise AccountingInputError("symbols", "duplicate", "Pearson symbols must be distinct.")

    links = tuple((prev, day) for prev, day in pairwise(sessions) if start <= day <= end)
    required_dates = {day for link in links for day in link}
    closes = _closing_prices(prices, required_dates) if ordered and required_dates else {}
    returns: dict[str, dict[date, Decimal]] = {}
    gaps: dict[str, tuple[MissingPrice, ...]] = {}
    for symbol in ordered:
        series = {day: closes[(symbol, day)] for day in required_dates if (symbol, day) in closes}
        returns[symbol] = {
            day: (series[day] - series[prev]) / series[prev]
            for prev, day in links
            if prev in series and day in series
        }
        gaps[symbol] = tuple(MissingPrice(symbol, day) for day in sorted(required_dates - series.keys()))

    cells: dict[tuple[str, str], PearsonCell] = {}
    for i, left in enumerate(ordered):
        for right in ordered[i:]:
            common = sorted(returns[left].keys() & returns[right].keys())
            pair = (left, right)
            cell = PearsonCell(
                None, "ratio", start, end, len(common),
                missing_prices=unique_missing_prices(gaps[left], gaps[right]),
                symbols=pair,
            )
            if len(common) < MIN_OBSERVATIONS:
                cell = replace(cell, status="insufficient_data", reason="insufficient_observations")
            else:
                xs = tuple(returns[left][day] for day in common)
                ys = tuple(returns[right][day] for day in common)
                value = _pearson_value(xs, ys)
                if value is None:
                    cell = replace(cell, status="undefined", reason="zero_variance")
                else:
                    cell = replace(cell, value=ONE if left == right else value)
            cells[pair] = cell
            if left != right:
                cells[right, left] = replace(cell, symbols=(right, left))
    return tuple(tuple(cells[left, right] for right in ordered) for left in ordered)


def calculate_concentration(allocation: PortfolioAllocation) -> Concentration:
    """Expose T12 symbol and sector weights and the largest non-cash position."""

    at = allocation.as_of
    reason = allocation.data_reason
    if allocation.nav == ZERO and reason is None:
        reason = "no_positions"

    def weight_metric(weight: Decimal | None) -> RiskMetric:
        if weight is not None:
            return RiskMetric(weight, "percent", at, at, 1)
        unavailable = reason or "no_positions"
        status = "missing_prices" if unavailable == "missing_prices" else "no_data"
        return RiskMetric(None, "percent", at, at, None, status, unavailable, allocation.missing_prices)

    by_symbol = {symbol: weight_metric(item.weight) for symbol, item in allocation.by_symbol.items()}
    by_sector = {sector: weight_metric(item.weight) for sector, item in allocation.by_sector.items()}
    # Market values have a common positive NAV denominator. Rank on USD values
    # so an exact tie uses symbol order even before division.
    largest = None
    if by_symbol and allocation.nav is not None and allocation.nav > ZERO:
        largest = max(sorted(by_symbol), key=lambda symbol: allocation.by_symbol[symbol].value)
    return Concentration(
        largest_position_symbol=largest,
        largest_position=by_symbol[largest] if largest is not None else weight_metric(None),
        cash_weight=weight_metric(allocation.cash_weight),
        by_symbol=by_symbol,
        by_sector=by_sector,
    )


@decimal_context
def historical_var(
    returns: Sequence[Decimal],
    confidence: Decimal = Decimal("0.95"),
) -> Decimal | None:
    """VaR lịch sử 1 ngày tại phân vị đuôi lỗ `1 - confidence`, trả mức lỗ tỷ lệ không âm.

    Quy tắc phân vị: sắp `returns` tăng dần, tính vị trí `pos = (1 - confidence) * (n - 1)`
    rồi nội suy tuyến tính giữa hai phần tử kề nhau; nếu `pos` cho kết quả dương thì kẹp về 0.
    Dưới 60 quan sát hoặc `confidence` ngoài (0, 1) trả `None`.
    """
    if not (ZERO < confidence < ONE) or len(returns) < MIN_VAR_BETA_OBSERVATIONS:
        return None
    ordered = sorted(returns)
    pos = (ONE - confidence) * Decimal(len(ordered) - 1)
    lower = int(pos)
    frac = pos - Decimal(lower)
    quantile = ordered[lower]
    if lower + 1 < len(ordered) and frac != ZERO:
        quantile = quantile + frac * (ordered[lower + 1] - ordered[lower])
    return max(ZERO, -quantile)


@decimal_context
def beta(
    portfolio: Sequence[Decimal],
    benchmark: Sequence[Decimal],
) -> Decimal | None:
    """Beta danh mục theo benchmark: hiệp phương sai mẫu chia phương sai mẫu của benchmark.

    Hai chuỗi phải ghép cặp sẵn theo ngày cùng độ dài. Dưới 60 cặp hoặc phương sai mẫu của
    benchmark bằng 0 trả `None`. Giữ toàn bộ phép tính bằng `Decimal`.
    """
    if len(portfolio) != len(benchmark):
        raise ValueError("portfolio và benchmark phải có cùng số cặp quan sát.")
    n = len(portfolio)
    if n < MIN_VAR_BETA_OBSERVATIONS:
        return None
    _, dp = _center(tuple(portfolio))
    _, db = _center(tuple(benchmark))
    var_b = sum((item * item for item in db), ZERO) / Decimal(n - 1)
    if var_b == ZERO:
        return None
    cov = sum((p * b for p, b in zip(dp, db, strict=True)), ZERO) / Decimal(n - 1)
    return cov / var_b
