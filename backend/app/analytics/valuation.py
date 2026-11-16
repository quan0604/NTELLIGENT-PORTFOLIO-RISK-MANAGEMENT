"""Exact-session valuation built on the T09 Accounting Engine."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from ._portfolio import decimal_context, materialize_prices, materialize_transactions, normalize_sessions, resolve_as_of
from .accounting import AccountingInputError, MissingPrice, PositionState, calculate_accounting

ZERO = Decimal("0")


@dataclass(frozen=True, slots=True)
class PortfolioValuation:
    as_of: date
    cash: Decimal
    positions: Mapping[str, PositionState]
    positions_value: Decimal | None
    realized_pnl: Decimal
    unrealized_pnl: Decimal | None
    nav: Decimal | None
    missing_prices: tuple[MissingPrice, ...]
    data_status: str
    data_reason: str | None


@decimal_context
def calculate_valuation(
    transactions: Iterable[Mapping[str, Any]],
    *,
    xnys_sessions: Iterable[date | str],
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None,
    as_of: date | str,
) -> PortfolioValuation:
    """Replay and value a ledger at the latest supplied session not after ``as_of``.

    Every open holding uses only its close for the resolved session. Missing
    closes leave cash and book accounting available while valuation totals that
    depend on all holdings are ``None``.
    """

    session_dates = normalize_sessions(xnys_sessions)
    valuation_date = resolve_as_of(as_of, session_dates)
    event_rows = materialize_transactions(transactions)
    price_rows = materialize_prices(prices)
    accounting = calculate_accounting(
        event_rows,
        xnys_sessions=session_dates,
        valuation_date=valuation_date,
        prices=price_rows,
    )

    if not accounting.event_states:
        status, reason = "no_data", "no_transactions"
    elif accounting.missing_prices:
        status, reason = "missing_prices", "missing_prices"
    elif accounting.nav == ZERO:
        status, reason = "no_data", "no_nav_baseline"
    else:
        status, reason = "ok", None

    return PortfolioValuation(
        as_of=valuation_date,
        cash=accounting.cash,
        positions=accounting.positions,
        positions_value=accounting.market_value,
        realized_pnl=accounting.realized_pnl,
        unrealized_pnl=accounting.unrealized_pnl,
        nav=accounting.nav,
        missing_prices=accounting.missing_prices,
        data_status=status,
        data_reason=reason,
    )
