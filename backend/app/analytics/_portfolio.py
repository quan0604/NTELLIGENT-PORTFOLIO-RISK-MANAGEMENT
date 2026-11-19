"""Shared input and Decimal helpers for portfolio analytics."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Context, Decimal, DecimalException, localcontext
from functools import wraps
from typing import Any, Callable, ParamSpec, TypeVar

from .accounting import ACCOUNTING_DECIMAL_PRECISION, AccountingInputError

_P = ParamSpec("_P")
_R = TypeVar("_R")


def parse_date(value: date | str, *, field: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise AccountingInputError(field, "invalid_format", f"{field} must be a date or YYYY-MM-DD string.")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise AccountingInputError(field, "invalid_format", f"{field} must use YYYY-MM-DD.") from error


def normalize_sessions(sessions: Iterable[date | str] | None) -> tuple[date, ...]:
    if sessions is None:
        raise AccountingInputError("xnys_sessions", "required", "XNYS sessions must be supplied.")
    normalized = tuple(sorted({parse_date(item, field="xnys_sessions") for item in sessions}))
    if not normalized:
        raise AccountingInputError("xnys_sessions", "required", "At least one XNYS session must be supplied.")
    return normalized


def resolve_as_of(value: date | str, sessions: tuple[date, ...]) -> date:
    requested = parse_date(value, field="as_of")
    eligible = [session for session in sessions if session <= requested]
    if not eligible:
        raise AccountingInputError("as_of", "out_of_range", "No supplied XNYS session is on or before as_of.")
    return eligible[-1]


def materialize_prices(prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None) -> Any:
    if prices is None:
        return ()
    if isinstance(prices, Mapping):
        return dict(prices)
    return tuple(prices)


def materialize_transactions(transactions: Iterable[Mapping[str, Any]]) -> tuple[Mapping[str, Any], ...]:
    if isinstance(transactions, Mapping):
        raise AccountingInputError("transactions", "invalid_format", "transactions must be an iterable of event rows.")
    return tuple(transactions)


def decimal_context(function: Callable[_P, _R]) -> Callable[_P, _R]:
    """Run analytics math with the same isolated precision as Accounting Engine."""

    @wraps(function)
    def wrapped(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        try:
            with localcontext(Context(prec=ACCOUNTING_DECIMAL_PRECISION)):
                return function(*args, **kwargs)
        except DecimalException as error:
            raise AccountingInputError(
                "calculation",
                "out_of_range",
                "Numeric input exceeds the supported analytics calculation range.",
            ) from error

    return wrapped


def exact_decimal(value: Any, *, field: str) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise AccountingInputError(field, "invalid_format", f"{field} must be supplied as an exact decimal value.")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except Exception as error:
        raise AccountingInputError(field, "invalid_format", f"{field} must be a decimal value.") from error
    if not result.is_finite():
        raise AccountingInputError(field, "invalid_format", f"{field} must be finite.")
    return result


def missing_prices_key(item: Any) -> tuple[date, str]:
    return (item.date, item.symbol)


def unique_missing_prices(*collections: Iterable[Any]) -> tuple[Any, ...]:
    found: dict[tuple[date, str], Any] = {}
    for collection in collections:
        for item in collection:
            found[missing_prices_key(item)] = item
    return tuple(found[key] for key in sorted(found))
