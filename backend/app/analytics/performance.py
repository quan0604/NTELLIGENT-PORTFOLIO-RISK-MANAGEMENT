"""Daily return series and time-weighted return for supplied XNYS sessions."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Any

from ._portfolio import (
    decimal_context,
    exact_decimal,
    materialize_prices,
    materialize_transactions,
    normalize_sessions,
    parse_date,
    resolve_as_of,
    unique_missing_prices,
)
from .accounting import AccountingInputError, MissingPrice
from .valuation import PortfolioValuation, calculate_valuation

ZERO = Decimal("0")
ONE = Decimal("1")


@dataclass(frozen=True, slots=True)
class PerformancePoint:
    date: date
    cash: Decimal
    positions_value: Decimal | None
    nav: Decimal | None
    net_cash_flow: Decimal
    daily_return: Decimal | None
    reason: str | None


@dataclass(frozen=True, slots=True)
class Baseline:
    date: date
    nav: Decimal | None


@dataclass(frozen=True, slots=True)
class PerformanceMetric:
    value: Decimal | None
    unit: str
    status: str
    reason: str | None
    observations: int | None


@dataclass(frozen=True, slots=True)
class PerformanceResult:
    as_of: date
    period_start: date
    period_end: date
    baseline: Baseline | None
    series: tuple[PerformancePoint, ...]
    net_cash_flow_total: Decimal
    twr: PerformanceMetric
    max_drawdown: PerformanceMetric
    missing_prices: tuple[MissingPrice, ...]
    data_status: str
    data_reason: str | None


def _external_flows(
    transactions: tuple[Mapping[str, Any], ...], sessions: tuple[date, ...], as_of: date
) -> dict[date, Decimal]:
    flows: dict[date, Decimal] = {}
    for event in transactions:
        event_date_raw = event.get("date")
        if event_date_raw is None:
            event_date_raw = event.get("trade_date")
        event_date = parse_date(event_date_raw, field="date")
        if event_date > as_of:
            continue
        transaction_type = str(event.get("type", "")).lower()
        if transaction_type not in {"deposit", "withdrawal"}:
            continue
        next_session_index = bisect_left(sessions, event_date)
        if next_session_index >= len(sessions):
            continue
        effective_session = sessions[next_session_index]
        if effective_session > as_of:
            continue
        amount = exact_decimal(event.get("amount"), field="amount")
        flows[effective_session] = flows.get(effective_session, ZERO) + (
            amount if transaction_type == "deposit" else -amount
        )
    return flows


def _has_transactions_as_of(transactions: tuple[Mapping[str, Any], ...], as_of: date) -> bool:
    """Detect ledger history independently of valuation status or NAV amount."""

    for event in transactions:
        event_date_raw = event.get("date")
        if event_date_raw is None:
            event_date_raw = event.get("trade_date")
        if parse_date(event_date_raw, field="date") <= as_of:
            return True
    return False


def _spans_recapitalization(baseline: PortfolioValuation | None, points: tuple[PerformancePoint, ...]) -> bool:
    navs: list[Decimal | None] = []
    if baseline is not None:
        navs.append(baseline.nav)
    navs.extend(point.nav for point in points)
    positive_before_zero = False
    reached_zero = False
    for nav in navs:
        if nav is None:
            continue
        if nav > ZERO:
            if reached_zero:
                return True
            positive_before_zero = True
        elif nav == ZERO and positive_before_zero:
            reached_zero = True
    return False


def _metric(value: Decimal | None, status: str, reason: str | None, observations: int | None) -> PerformanceMetric:
    return PerformanceMetric(value=value, unit="ratio", status=status, reason=reason, observations=observations)


def _fraction_decimal(value: Fraction) -> Decimal:
    return Decimal(value.numerator) / Decimal(value.denominator)


def _drawdown_observations(
    baseline: PortfolioValuation | None, points: tuple[PerformancePoint, ...]
) -> tuple[int, Decimal | None]:
    """Count index points and calculate depth for the continuous available chain."""

    index_value = peak_value = ONE
    drawdowns = [ZERO]
    has_index_baseline = baseline is not None and baseline.nav is not None and baseline.nav > ZERO
    observations = 1 if has_index_baseline else 0
    for point in points:
        if point.daily_return is None:
            if (
                not has_index_baseline
                and point.nav is not None
                and point.nav > ZERO
                and point.reason == "no_nav_baseline"
            ):
                has_index_baseline = True
                observations = 1
            continue
        if not has_index_baseline:
            has_index_baseline = True
            observations = 1
        index_value *= ONE + point.daily_return
        peak_value = max(peak_value, index_value)
        drawdowns.append((peak_value - index_value) / peak_value)
        observations += 1
    return observations, max(drawdowns) if observations > 1 else None


@decimal_context
def calculate_performance(
    transactions: Iterable[Mapping[str, Any]],
    *,
    xnys_sessions: Iterable[date | str],
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None,
    period_start: date | str,
    period_end: date | str,
    as_of: date | str | None = None,
) -> PerformanceResult:
    """Calculate exact-session NAV, end-of-session flow-adjusted returns and TWR.

    Returns and TWR are ratios (``Decimal("0.004")`` means 0.40%). The API
    adapter is responsible for B5 percentage conversion and one-time rounding.
    """

    session_dates = normalize_sessions(xnys_sessions)
    effective_as_of = session_dates[-1] if as_of is None else resolve_as_of(as_of, session_dates)
    start_date = parse_date(period_start, field="period_start")
    requested_end = parse_date(period_end, field="period_end")
    if start_date > requested_end:
        raise AccountingInputError("period", "invalid_range", "period_start must not be after period_end.")
    end_date = min(requested_end, effective_as_of)
    period_sessions = tuple(session for session in session_dates if start_date <= session <= end_date)
    if not period_sessions:
        raise AccountingInputError("period", "out_of_range", "The requested period contains no supplied XNYS session.")
    first_index = session_dates.index(period_sessions[0])
    baseline_date = session_dates[first_index - 1] if first_index > 0 else None
    event_rows = materialize_transactions(transactions)
    price_rows = materialize_prices(prices)

    if baseline_date is None:
        baseline_value = None
        baseline = None
    else:
        baseline_value = calculate_valuation(
            event_rows, xnys_sessions=session_dates, prices=price_rows, as_of=baseline_date
        )
        baseline = Baseline(date=baseline_date, nav=baseline_value.nav)

    flows = _external_flows(event_rows, session_dates, period_sessions[-1])
    values: list[PortfolioValuation] = []
    for session in period_sessions:
        values.append(
            calculate_valuation(event_rows, xnys_sessions=session_dates, prices=price_rows, as_of=session)
        )

    point_rows: list[PerformancePoint] = []
    gross_factors: list[Fraction] = []
    previous_value = baseline_value
    for session, current_value in zip(period_sessions, values, strict=True):
        flow = flows.get(session, ZERO)
        current_return: Decimal | None = None
        reason: str | None = None
        if current_value.nav is None or (previous_value is not None and previous_value.nav is None):
            reason = "missing_prices"
        elif previous_value is None or previous_value.nav is None or previous_value.nav <= ZERO:
            reason = "no_nav_baseline"
        else:
            adjusted_nav = current_value.nav - flow
            current_return = _fraction_decimal(
                Fraction(adjusted_nav - previous_value.nav) / Fraction(previous_value.nav)
            )
            gross_factors.append(Fraction(adjusted_nav) / Fraction(previous_value.nav))
        point_rows.append(
            PerformancePoint(
                date=session,
                cash=current_value.cash,
                positions_value=current_value.positions_value,
                nav=current_value.nav,
                net_cash_flow=flow,
                daily_return=current_return,
                reason=reason,
            )
        )
        previous_value = current_value
    series = tuple(point_rows)
    missing_prices = unique_missing_prices(
        () if baseline_value is None else baseline_value.missing_prices,
        *(value.missing_prices for value in values),
    )
    has_transactions = _has_transactions_as_of(event_rows, effective_as_of)
    if not has_transactions:
        return PerformanceResult(
            as_of=effective_as_of,
            period_start=start_date,
            period_end=end_date,
            baseline=baseline,
            series=(),
            net_cash_flow_total=ZERO,
            twr=_metric(None, "no_data", "no_transactions", 0),
            max_drawdown=_metric(None, "no_data", "no_transactions", 0),
            missing_prices=(),
            data_status="no_data",
            data_reason="no_transactions",
        )
    valid_returns = [point.daily_return for point in series if point.daily_return is not None]
    recapitalized = _spans_recapitalization(baseline_value, series)
    total_flow = sum((point.net_cash_flow for point in series), ZERO)

    if missing_prices:
        twr = _metric(None, "missing_prices", "missing_prices", len(valid_returns))
        mdd = _metric(None, "missing_prices", "missing_prices", None)
        status, reason = "missing_prices", "missing_prices"
    elif recapitalized:
        twr = _metric(None, "no_data", "no_nav_baseline", len(valid_returns))
        mdd = _metric(None, "no_data", "no_nav_baseline", None)
        status, reason = "no_data", "no_nav_baseline"
    elif not valid_returns:
        twr = _metric(None, "no_data", "no_nav_baseline", 0)
        mdd = _metric(None, "no_data", "no_nav_baseline", 0)
        status, reason = "no_data", "no_nav_baseline"
    else:
        compounded_factor = Fraction(1)
        for gross_factor in gross_factors:
            compounded_factor *= gross_factor
        twr_value = _fraction_decimal(compounded_factor - 1)
        twr = _metric(twr_value, "ok", None, len(valid_returns))

        # Build the MDD index only for a continuous period with valid returns.
        drawdown_observations, drawdown_value = _drawdown_observations(baseline_value, series)
        if drawdown_observations <= 1:
            mdd = _metric(None, "no_data", "no_nav_baseline", drawdown_observations)
            status, reason = "no_data", "no_nav_baseline"
        else:
            mdd = _metric(drawdown_value, "ok", None, drawdown_observations)
            status, reason = "ok", None

    return PerformanceResult(
        as_of=effective_as_of,
        period_start=start_date,
        period_end=end_date,
        baseline=baseline,
        series=series,
        net_cash_flow_total=total_flow,
        twr=twr,
        max_drawdown=mdd,
        missing_prices=missing_prices,
        data_status=status,
        data_reason=reason,
    )
