"""Pure Decimal accounting replay for portfolio transaction ledgers.

The module deliberately has no database, web framework, network, or calendar
dependency. Callers supply an XNYS session set and, when valuation is needed,
the exact-date closing prices.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Context, Decimal, DecimalException, InvalidOperation, localcontext
from functools import wraps
from typing import Any, Callable, ParamSpec, TypeVar

ZERO = Decimal("0")
ACCOUNTING_DECIMAL_PRECISION = 28
_ACCOUNTING_DECIMAL_CONTEXT = Context(prec=ACCOUNTING_DECIMAL_PRECISION)
_P = ParamSpec("_P")
_R = TypeVar("_R")


def _as_date(value: date | str, *, field: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise AccountingInputError(field, "invalid_format", f"{field} must be a date or YYYY-MM-DD string.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AccountingInputError(field, "invalid_format", f"{field} must use YYYY-MM-DD.") from exc


def _as_decimal(value: Any, *, field: str, allow_zero: bool = False) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise AccountingInputError(field, "invalid_format", f"{field} must be an exact decimal value, not float.")
    if not isinstance(value, (Decimal, str, int)):
        raise AccountingInputError(field, "required", f"{field} must be supplied as Decimal or a decimal string.")
    try:
        result = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise AccountingInputError(field, "invalid_format", f"{field} is not a valid decimal value.") from exc
    if not result.is_finite():
        raise AccountingInputError(field, "invalid_format", f"{field} must be finite.")
    if result < ZERO or (result == ZERO and not allow_zero):
        qualifier = "non-negative" if allow_zero else "greater than zero"
        raise AccountingInputError(field, "out_of_range", f"{field} must be {qualifier}.")
    return result


@dataclass(slots=True)
class AccountingInputError(ValueError):
    """Malformed accounting input or a request rejected before replay."""

    field: str
    code: str
    message: str
    trade_date: date | None = None

    def __str__(self) -> str:
        return self.message

    def to_error_detail(self) -> dict[str, str]:
        detail = {"field": self.field, "code": self.code, "message": self.message}
        if self.trade_date is not None:
            detail["trade_date"] = self.trade_date.isoformat()
        return detail


@dataclass(slots=True)
class AccountingViolation(Exception):
    """The first replay event that would make cash or quantity negative."""

    code: str
    field: str
    message: str
    trade_date: date
    sequence: int
    transaction_id: str | None
    shortfall: Decimal
    symbol: str | None = None
    candidate: bool = False

    @property
    def date(self) -> date:
        """T03 fixture spelling for the violating event's original date."""
        return self.trade_date

    def __str__(self) -> str:
        return self.message

    def to_error_detail(self) -> dict[str, str | int | None]:
        """Project this engine finding to the T08/B6 ErrorDetail shape.

        The internal sequence always identifies the first offending event.
        B6/T08 require both transaction_id and sequence to be null when the
        offending event is the new, not-yet-persisted request.
        """
        detail: dict[str, str | int | None] = {
            "field": self.field,
            "code": self.code,
            "message": self.message,
            "transaction_id": self.transaction_id,
            "sequence": None if self.candidate else self.sequence,
            "trade_date": self.trade_date.isoformat(),
            "shortfall": format(self.shortfall, "f"),
        }
        if self.symbol is not None:
            detail["symbol"] = self.symbol
        return detail


def _decimal_range_error() -> AccountingInputError:
    return AccountingInputError(
        "calculation",
        "out_of_range",
        "Numeric input exceeds the supported accounting calculation range.",
    )


def _accounting_decimal_context(function: Callable[_P, _R]) -> Callable[_P, _R]:
    """Run public accounting operations in an isolated, fixed Decimal context."""

    @wraps(function)
    def wrapped(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        try:
            with localcontext(_ACCOUNTING_DECIMAL_CONTEXT):
                return function(*args, **kwargs)
        except DecimalException as error:
            raise _decimal_range_error() from error

    return wrapped


@dataclass(frozen=True, slots=True)
class PositionState:
    symbol: str
    quantity: Decimal
    cost_basis: Decimal
    average_cost: Decimal | None
    realized_pnl: Decimal
    market_value: Decimal | None = None
    unrealized_pnl: Decimal | None = None
    valuation_close: Decimal | None = None


@dataclass(frozen=True, slots=True)
class EventState:
    trade_date: date
    sequence: int
    transaction_id: str | None
    transaction_type: str
    cash: Decimal
    positions: Mapping[str, PositionState]
    realized_pnl: Decimal


@dataclass(frozen=True, slots=True)
class MissingPrice:
    symbol: str
    date: date


@dataclass(frozen=True, slots=True)
class AccountingResult:
    as_of: date | None
    cash: Decimal
    positions: Mapping[str, PositionState]
    realized_pnl: Decimal
    market_value: Decimal | None
    unrealized_pnl: Decimal | None
    nav: Decimal | None
    missing_prices: tuple[MissingPrice, ...]
    event_states: tuple[EventState, ...]


@dataclass(frozen=True, slots=True)
class _Transaction:
    trade_date: date
    sequence: int
    transaction_id: str | None
    transaction_type: str
    symbol: str | None
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal | None
    fee: Decimal
    candidate: bool = False


@dataclass(slots=True)
class _Position:
    quantity: Decimal = ZERO
    cost_basis: Decimal = ZERO
    realized_pnl: Decimal = ZERO

    def snapshot(self, symbol: str) -> PositionState:
        average_cost = self.cost_basis / self.quantity if self.quantity else None
        return PositionState(
            symbol=symbol,
            quantity=self.quantity,
            cost_basis=self.cost_basis,
            average_cost=average_cost,
            realized_pnl=self.realized_pnl,
        )


def _transaction(raw: Mapping[str, Any], *, candidate: bool = False) -> _Transaction:
    candidate = candidate or bool(raw.get("_accounting_candidate", False))
    date_value = raw.get("trade_date", raw.get("date"))
    if date_value is None:
        raise AccountingInputError("trade_date", "required", "A transaction date is required.")
    trade_date = _as_date(date_value, field="trade_date")

    sequence_value = raw.get("sequence")
    if isinstance(sequence_value, bool) or not isinstance(sequence_value, int) or sequence_value < 1:
        raise AccountingInputError("sequence", "invalid_format", "sequence must be a positive integer.", trade_date)

    transaction_type = raw.get("type")
    allowed = {"deposit", "withdrawal", "buy", "sell", "fee", "dividend"}
    if transaction_type not in allowed:
        raise AccountingInputError("type", "invalid_choice", "Unsupported transaction type.", trade_date)

    raw_id = raw.get("transaction_id", raw.get("id"))
    transaction_id = None if candidate or raw_id is None else str(raw_id)
    raw_symbol = raw.get("symbol")
    symbol = None if raw_symbol is None else str(raw_symbol)

    quantity = price = amount = None
    if transaction_type in {"buy", "sell"}:
        if not symbol:
            raise AccountingInputError("symbol", "required", "buy and sell transactions require a symbol.", trade_date)
        quantity = _as_decimal(raw.get("quantity"), field="quantity")
        price = _as_decimal(raw.get("price"), field="price")
        fee = _as_decimal(raw.get("fee", "0"), field="fee", allow_zero=True)
    else:
        amount = _as_decimal(raw.get("amount"), field="amount")
        fee = ZERO

    return _Transaction(
        trade_date=trade_date,
        sequence=sequence_value,
        transaction_id=transaction_id,
        transaction_type=transaction_type,
        symbol=symbol,
        quantity=quantity,
        price=price,
        amount=amount,
        fee=fee,
        candidate=candidate,
    )


def _normalize_sessions(xnys_sessions: Iterable[date | str] | None, transactions: Sequence[_Transaction]) -> set[date]:
    has_trades = any(item.transaction_type in {"buy", "sell"} for item in transactions)
    if has_trades and xnys_sessions is None:
        raise AccountingInputError("xnys_sessions", "required", "Supply the XNYS session dates for buy/sell validation.")
    return {_as_date(item, field="xnys_sessions") for item in (xnys_sessions or ())}


def _sort_and_check(transactions: Sequence[_Transaction]) -> list[_Transaction]:
    ordered = sorted(transactions, key=lambda item: (item.trade_date, item.sequence))
    previous_key: tuple[date, int] | None = None
    for item in ordered:
        key = (item.trade_date, item.sequence)
        if key == previous_key:
            raise AccountingInputError("sequence", "duplicate", "Transactions must have unique (trade_date, sequence) pairs.", item.trade_date)
        previous_key = key
    return ordered


def _validate_sessions(transactions: Sequence[_Transaction], sessions: set[date]) -> None:
    for item in sorted(transactions, key=lambda txn: (txn.trade_date, txn.sequence)):
        if item.transaction_type in {"buy", "sell"} and item.trade_date not in sessions:
            raise AccountingInputError(
                "trade_date",
                "non_trading_session",
                f"{item.trade_date.isoformat()} is not an XNYS session; {item.transaction_type} is rejected.",
                item.trade_date,
            )


def _snapshot_positions(positions: Mapping[str, _Position]) -> dict[str, PositionState]:
    return {symbol: positions[symbol].snapshot(symbol) for symbol in sorted(positions)}


def _violation(item: _Transaction, *, code: str, field: str, shortfall: Decimal, symbol: str | None = None) -> AccountingViolation:
    if code == "insufficient_cash":
        message = f"Không đủ tiền mặt vào ngày {item.trade_date.isoformat()}."
    else:
        message = f"Không đủ số lượng {symbol or 'tài sản'} vào ngày {item.trade_date.isoformat()}."
    return AccountingViolation(
        code=code,
        field=field,
        message=message,
        trade_date=item.trade_date,
        sequence=item.sequence,
        transaction_id=item.transaction_id,
        shortfall=shortfall,
        symbol=symbol,
        candidate=item.candidate,
    )


def _replay(transactions: Sequence[_Transaction], opening_cash: Decimal) -> tuple[Decimal, dict[str, _Position], tuple[EventState, ...]]:
    cash = opening_cash
    positions: dict[str, _Position] = {}
    event_states: list[EventState] = []

    for item in transactions:
        txn_type = item.transaction_type
        if txn_type == "deposit":
            assert item.amount is not None
            cash += item.amount
        elif txn_type == "withdrawal":
            assert item.amount is not None
            if cash < item.amount:
                raise _violation(item, code="insufficient_cash", field="amount", shortfall=item.amount - cash)
            cash -= item.amount
        elif txn_type == "fee":
            assert item.amount is not None
            if cash < item.amount:
                raise _violation(item, code="insufficient_cash", field="amount", shortfall=item.amount - cash)
            cash -= item.amount
        elif txn_type == "dividend":
            assert item.amount is not None
            cash += item.amount
        elif txn_type == "buy":
            assert item.symbol is not None and item.quantity is not None and item.price is not None
            total_cost = item.quantity * item.price + item.fee
            if cash < total_cost:
                raise _violation(item, code="insufficient_cash", field="amount", shortfall=total_cost - cash)
            position = positions.setdefault(item.symbol, _Position())
            cash -= total_cost
            position.quantity += item.quantity
            position.cost_basis += total_cost
        elif txn_type == "sell":
            assert item.symbol is not None and item.quantity is not None and item.price is not None
            position = positions.get(item.symbol, _Position())
            if position.quantity < item.quantity:
                raise _violation(
                    item,
                    code="insufficient_quantity",
                    field="quantity",
                    shortfall=item.quantity - position.quantity,
                    symbol=item.symbol,
                )
            gross_proceeds = item.quantity * item.price
            net_proceeds = gross_proceeds - item.fee
            cash_after = cash + net_proceeds
            if cash_after < ZERO:
                raise _violation(item, code="insufficient_cash", field="amount", shortfall=-cash_after)
            if item.quantity == position.quantity:
                cost_out = position.cost_basis
                remaining_basis = ZERO
                remaining_quantity = ZERO
            else:
                cost_out = position.cost_basis * item.quantity / position.quantity
                remaining_basis = position.cost_basis - cost_out
                remaining_quantity = position.quantity - item.quantity
            position.realized_pnl += net_proceeds - cost_out
            position.quantity = remaining_quantity
            position.cost_basis = remaining_basis
            positions[item.symbol] = position
            cash = cash_after

        event_states.append(
            EventState(
                trade_date=item.trade_date,
                sequence=item.sequence,
                transaction_id=item.transaction_id,
                transaction_type=txn_type,
                cash=cash,
                positions=_snapshot_positions(positions),
                realized_pnl=sum((position.realized_pnl for position in positions.values()), ZERO),
            )
        )

    return cash, positions, tuple(event_states)


def _valuation_prices(
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None,
    valuation_date: date | None,
) -> dict[str, Decimal]:
    if valuation_date is None:
        return {}
    return {
        symbol: close for (symbol, _), close in _closing_prices(prices, {valuation_date}).items()
    }


def _closing_prices(
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None,
    sessions: set[date],
) -> dict[tuple[str, date], Decimal]:
    """Index one strictly positive close per symbol and requested session."""
    result: dict[tuple[str, date], Decimal] = {}
    if prices is None:
        return result
    for symbol, session_date, close in _price_rows(prices):
        if session_date not in sessions:
            continue
        key = (symbol, session_date)
        if key in result:
            raise AccountingInputError(
                "session_date",
                "duplicate_price_key",
                f"Duplicate price key for {symbol} on session {session_date.isoformat()}.",
                session_date,
            )
        result[key] = _as_decimal(close, field="close")
    return result


def _price_rows(
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]],
) -> Iterator[tuple[str, date, Any]]:
    if isinstance(prices, Mapping):
        for key, raw_value in prices.items():
            if isinstance(key, tuple) and len(key) == 2:
                symbol = str(key[0])
                if not symbol or symbol == "None":
                    raise AccountingInputError("symbol", "required", "Each price row requires a symbol.")
                price_date = _price_session_date(key[1], symbol=symbol)
                close_value = raw_value
            else:
                symbol = str(key)
                if not symbol or symbol == "None":
                    raise AccountingInputError("symbol", "required", "Each price row requires a symbol.")
                if isinstance(raw_value, Mapping):
                    raw_date = raw_value.get("session_date")
                    if raw_date is None:
                        raw_date = raw_value.get("date")
                    price_date = _price_session_date(raw_date, symbol=symbol)
                    close_value = raw_value.get("close")
                else:
                    raise AccountingInputError(
                        "session_date",
                        "required",
                        f"Price for {symbol} must include a session date; symbol-to-close values are ambiguous.",
                    )
            yield symbol, price_date, close_value
        return

    for row in prices:
        symbol = row.get("symbol")
        raw_date = row.get("session_date")
        if raw_date is None:
            raw_date = row.get("date")
        if symbol is None or not str(symbol):
            raise AccountingInputError("symbol", "required", "Each price row requires a symbol.")
        price_date = _price_session_date(raw_date, symbol=str(symbol))
        yield str(symbol), price_date, row.get("close")


def _price_session_date(value: date | str | None, *, symbol: str) -> date:
    if value is None:
        raise AccountingInputError(
            "session_date",
            "required",
            f"Price for {symbol} must include a session date (session_date or date).",
        )
    return _as_date(value, field="session_date")


@_accounting_decimal_context
def calculate_accounting(
    transactions: Iterable[Mapping[str, Any]],
    *,
    xnys_sessions: Iterable[date | str] | None = None,
    opening_cash: Decimal | str | int = ZERO,
    valuation_date: date | str | None = None,
    prices: Mapping[Any, Any] | Iterable[Mapping[str, Any]] | None = None,
) -> AccountingResult:
    """Replay a ledger and optionally value its open positions.

    Transaction rows accept the T03 fixture fields (`date`, `sequence`,
    `type`, ...) and the T08 database/API fields (`trade_date`, `id`, ...).
    Events are always replayed in ascending `(trade_date, sequence)` order.
    Decimal arithmetic uses an isolated 28-significant-digit context regardless
    of the calling thread's current Decimal precision.
    """
    normalized = [_transaction(row) for row in transactions]
    as_of = None if valuation_date is None else _as_date(valuation_date, field="valuation_date")
    if as_of is not None:
        normalized = [item for item in normalized if item.trade_date <= as_of]
    ordered = _sort_and_check(normalized)
    sessions = _normalize_sessions(xnys_sessions, ordered)
    _validate_sessions(ordered, sessions)
    initial_cash = _as_decimal(opening_cash, field="opening_cash", allow_zero=True)
    cash, working_positions, event_states = _replay(ordered, initial_cash)

    prices_by_symbol = _valuation_prices(prices, as_of)
    result_positions: dict[str, PositionState] = {}
    missing: list[MissingPrice] = []
    total_market_value = ZERO
    total_unrealized = ZERO
    has_unpriced_position = False

    for symbol in sorted(working_positions):
        position = working_positions[symbol]
        base = position.snapshot(symbol)
        if position.quantity == ZERO:
            result_positions[symbol] = base
            continue
        close = prices_by_symbol.get(symbol)
        if close is None:
            has_unpriced_position = True
            if as_of is not None:
                missing.append(MissingPrice(symbol=symbol, date=as_of))
            result_positions[symbol] = base
            continue
        market_value = position.quantity * close
        unrealized_pnl = market_value - position.cost_basis
        total_market_value += market_value
        total_unrealized += unrealized_pnl
        result_positions[symbol] = PositionState(
            symbol=symbol,
            quantity=position.quantity,
            cost_basis=position.cost_basis,
            average_cost=base.average_cost,
            realized_pnl=position.realized_pnl,
            market_value=market_value,
            unrealized_pnl=unrealized_pnl,
            valuation_close=close,
        )

    if has_unpriced_position:
        market_value_result = unrealized_result = nav_result = None
    else:
        market_value_result = total_market_value
        unrealized_result = total_unrealized
        nav_result = cash + total_market_value

    return AccountingResult(
        as_of=as_of,
        cash=cash,
        positions=result_positions,
        realized_pnl=sum((position.realized_pnl for position in working_positions.values()), ZERO),
        market_value=market_value_result,
        unrealized_pnl=unrealized_result,
        nav=nav_result,
        missing_prices=tuple(missing),
        event_states=event_states,
    )


@_accounting_decimal_context
def validate_transaction_insert(
    existing_transactions: Iterable[Mapping[str, Any]],
    candidate_transaction: Mapping[str, Any],
    *,
    xnys_sessions: Iterable[date | str] | None = None,
    opening_cash: Decimal | str | int = ZERO,
) -> AccountingResult:
    """Replay existing history plus a new event without mutating either input.

    If the candidate supplies no sequence, an ephemeral sequence one greater
    than the ledger maximum is used to order same-day entries. A raised
    AccountingViolation identifies the first bad replay event, which can be a
    previously stored transaction after a backdated insert.
    """
    existing = [_transaction(row) for row in existing_transactions]
    candidate_row = dict(candidate_transaction)
    if candidate_row.get("sequence") is None:
        candidate_row["sequence"] = max((item.sequence for item in existing), default=0) + 1
    candidate = _transaction(candidate_row, candidate=True)
    return calculate_accounting(
        [*(_to_mapping(item) for item in existing), _to_mapping(candidate, include_candidate=True)],
        xnys_sessions=xnys_sessions,
        opening_cash=opening_cash,
    )


def _to_mapping(item: _Transaction, *, include_candidate: bool = False) -> dict[str, Any]:
    row: dict[str, Any] = {
        "date": item.trade_date,
        "sequence": item.sequence,
        "type": item.transaction_type,
        "transaction_id": item.transaction_id,
        "symbol": item.symbol,
        "quantity": item.quantity,
        "price": item.price,
        "amount": item.amount,
        "fee": item.fee,
    }
    # The public parser reconstructs immutable events. Preserve the candidate
    # marker in a private key solely for the 409 projection.
    if include_candidate:
        row["_accounting_candidate"] = True
    return row
