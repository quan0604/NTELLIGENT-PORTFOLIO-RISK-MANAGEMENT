"""Sổ đa tiền tệ v2 (T26, đặc tả 02 mục 1.3, 2.1–2.3, LĐ-V2-02, LĐ-V2-03).

Module thuần Decimal, không DB, không mạng. Điểm khác v1:
- tiền mặt tách theo từng loại tiền (USD, VND); mỗi loại giữ số dư và giá vốn tiền cơ sở;
- phí và thuế theo biểu phí của sàn niêm yết; sàn không có biểu phí thì bằng 0;
- `stock_dividend` tăng số lượng, giữ nguyên tổng giá vốn (D-T24-04);
- `fx_exchange`: tiền đích làm tròn một lần ROUND_HALF_UP; phí và số tiền ghi nợ tính theo tiền nguồn;
  giá vốn tiền nguồn chuyển sang tiền đích, nên tổng giá vốn tiền cơ sở được bảo toàn;
- định giá NAV theo tiền cơ sở; lãi do giá và lãi do tỷ giá tách riêng (đặc tả 2.3).

Quy ước đầu vào `fx_rate`: số VND cho 1 USD (LĐ-V2-02). Đầu vào `amount` của `fx_exchange`
là số tiền nguồn theo `fx_from` (hợp đồng v2).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from .fees_vn import FeeSchedule, FeeScheduleNotFound, broker_fee, round_api, select_schedule, sell_tax
from .fx_convert import FxRate, lookup

ZERO = Decimal("0")
SUPPORTED_CURRENCIES = ("USD", "VND")
EVENT_TYPES = frozenset({"deposit", "withdrawal", "dividend", "fee", "buy", "sell", "stock_dividend", "fx_exchange"})
_CONTEXT_PRECISION = 28
_QTY_PLACES = Decimal("0.000001")


class MultiCcyInputError(ValueError):
    """Đầu vào sai định dạng hoặc vi phạm quy tắc, bị từ chối trước khi ghi sổ."""

    def __init__(self, field_name: str, code: str, message: str, trade_date: date | None = None) -> None:
        super().__init__(message)
        self.field = field_name
        self.code = code
        self.message = message
        self.trade_date = trade_date


class MissingFxError(LookupError):
    """Không có tỷ giá (trong 5 ngày lịch) để ghi giao dịch cần quy đổi."""

    def __init__(self, base: str, quote: str, trade_date: date) -> None:
        super().__init__(f"missing_fx {base}/{quote} {trade_date.isoformat()}")
        self.base = base
        self.quote = quote
        self.trade_date = trade_date


@dataclass(slots=True)
class Violation(Exception):
    """Sự kiện đầu tiên làm số dư âm: lỗi 422 có `details[0]` (LĐ-V2-03)."""

    code: str
    field: str
    currency: str | None
    trade_date: date
    sequence: int
    transaction_id: str | None
    shortfall: Decimal
    symbol: str | None = None
    candidate: bool = False

    def __str__(self) -> str:
        return f"{self.code} {self.field} {self.trade_date.isoformat()} shortfall={self.shortfall}"

    def to_error_detail(self) -> dict[str, object]:
        detail: dict[str, object] = {
            "field": self.field,
            "code": self.code,
            "currency": self.currency,
            "transaction_id": self.transaction_id,
            "sequence": None if self.candidate else self.sequence,
            "trade_date": self.trade_date.isoformat(),
            "shortfall": format(self.shortfall, "f"),
        }
        if self.symbol is not None:
            detail["symbol"] = self.symbol
        return detail


@dataclass(frozen=True, slots=True)
class Listing:
    symbol: str
    exchange_mic: str
    currency: str


@dataclass(frozen=True, slots=True)
class Event:
    sequence: int
    trade_date: date
    type: str
    currency: str | None = None
    symbol: str | None = None
    quantity: Decimal | None = None
    price: Decimal | None = None
    amount: Decimal | None = None
    fee: Decimal | None = None
    tax: Decimal | None = None
    fx_from: str | None = None
    fx_to: str | None = None
    fx_rate: Decimal | None = None
    transaction_id: str | None = None
    candidate: bool = False


@dataclass(frozen=True, slots=True)
class PositionV2:
    symbol: str
    currency: str
    quantity: Decimal
    cost_basis_listing: Decimal
    cost_basis_base: Decimal

    @property
    def average_cost_listing(self) -> Decimal | None:
        return self.cost_basis_listing / self.quantity if self.quantity else None


@dataclass(slots=True)
class _Position:
    quantity: Decimal = ZERO
    basis_listing: Decimal = ZERO
    basis_base: Decimal = ZERO


@dataclass(slots=True)
class _CashLot:
    units: Decimal = ZERO
    cost_base: Decimal = ZERO


@dataclass(frozen=True, slots=True)
class Valuation:
    as_of: date
    status: str
    reason: str | None
    cash_by_currency: Mapping[str, Decimal]
    nav: Decimal | None
    positions_value: Decimal | None
    price_gain: Decimal | None
    fx_gain_position: Decimal | None
    fx_gain_cash: Decimal | None
    missing_fx: tuple[dict[str, str], ...]
    missing_prices: tuple[dict[str, str], ...]
    positions: Mapping[str, Mapping[str, Decimal | None]]

    @property
    def unrealized_total(self) -> Decimal | None:
        if self.price_gain is None or self.fx_gain_position is None or self.fx_gain_cash is None:
            return None
        return self.price_gain + self.fx_gain_position + self.fx_gain_cash


def _positive(value: Decimal | None, field_name: str, trade_date: date, *, allow_zero: bool = False) -> Decimal:
    if value is None:
        raise MultiCcyInputError(field_name, "required", f"{field_name} is required.", trade_date)
    if not isinstance(value, Decimal) or not value.is_finite():
        raise MultiCcyInputError(field_name, "invalid_format", f"{field_name} must be a finite Decimal.", trade_date)
    if value < ZERO or (value == ZERO and not allow_zero):
        raise MultiCcyInputError(field_name, "out_of_range", f"{field_name} is out of range.", trade_date)
    return value


def _currency(value: str | None, field_name: str, trade_date: date) -> str:
    if value not in SUPPORTED_CURRENCIES:
        raise MultiCcyInputError(field_name, "invalid_choice", f"{field_name} must be USD or VND.", trade_date)
    return value


def _check_fx_fee(value: Decimal, currency: str, trade_date: date) -> None:
    """Phí `fx_exchange` theo tiền nguồn: VND là số nguyên không có chữ số lẻ; USD có đúng 2 chữ số lẻ."""

    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int):
        raise MultiCcyInputError("fee", "invalid_format", "fee must be finite.", trade_date)
    if currency == "VND" and exponent < 0:
        raise MultiCcyInputError("fee", "too_many_decimals", "fee must not have decimals for VND.", trade_date)
    if currency == "USD" and exponent != -2:
        raise MultiCcyInputError("fee", "invalid_format", "fee must have exactly 2 decimals for USD.", trade_date)


def _check_decimals(value: Decimal, currency: str, field_name: str, trade_date: date) -> None:
    """USD tối đa 2 chữ số lẻ; VND không có chữ số lẻ (đặc tả D-T24-05, hợp đồng v2)."""

    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int):
        raise MultiCcyInputError(field_name, "invalid_format", f"{field_name} is not finite.", trade_date)
    if currency == "VND" and exponent < 0 and value != value.to_integral_value():
        raise MultiCcyInputError(field_name, "too_many_decimals", f"{field_name} must not have decimals for VND.", trade_date)
    if currency == "USD" and exponent < -2:
        raise MultiCcyInputError(field_name, "too_many_decimals", f"{field_name} allows at most 2 decimals for USD.", trade_date)


@dataclass(frozen=True, slots=True)
class AppliedRow:
    sequence: int
    trade_date: date
    type: str
    symbol: str | None
    currency: str | None
    quantity: Decimal | None
    price: Decimal | None
    gross: Decimal | None
    fee: Decimal
    tax: Decimal
    net: Decimal | None
    target_currency: str | None
    target_amount: Decimal | None
    realized_base: Decimal | None
    quantity_after: Decimal | None
    cash_after: Mapping[str, Decimal]


@dataclass(slots=True)
class Book:
    """Sổ đa tiền tệ của một danh mục. Dùng `replay` một lần rồi `valuate` tại các ngày cần."""

    base_currency: str
    listings: Mapping[str, Listing]
    fee_schedules: Sequence[FeeSchedule]
    rates: Sequence[FxRate]
    sessions: Mapping[str, frozenset[date]]
    max_stale_days: int = 5
    cash: dict[str, _CashLot] = field(default_factory=dict)
    positions: dict[str, _Position] = field(default_factory=dict)
    fees: dict[str, Decimal] = field(default_factory=dict)
    taxes: dict[str, Decimal] = field(default_factory=dict)
    realized_base: Decimal = ZERO
    applied: list[AppliedRow] = field(default_factory=list)

    def __post_init__(self) -> None:
        _currency(self.base_currency, "base_currency", date.min)
        self.sessions = {mic: frozenset(days) for mic, days in self.sessions.items()}

    # ---- công khai -------------------------------------------------------------

    def replay(self, events: Iterable[Event]) -> Book:
        with localcontext() as ctx:
            ctx.prec = _CONTEXT_PRECISION
            ordered = sorted(events, key=lambda item: (item.trade_date, item.sequence))
            seen: set[tuple[date, int]] = set()
            for item in ordered:
                key = (item.trade_date, item.sequence)
                if key in seen:
                    raise MultiCcyInputError("sequence", "duplicate", "Duplicate (trade_date, sequence).", item.trade_date)
                seen.add(key)
            for item in ordered:
                self._apply(item)
        return self

    def valuate(self, as_of: date, prices: Mapping[tuple[str, date], Decimal]) -> Valuation:
        with localcontext() as ctx:
            ctx.prec = _CONTEXT_PRECISION
            return self._valuate(as_of, prices)

    def position(self, symbol: str) -> PositionV2 | None:
        pos = self.positions.get(symbol)
        if pos is None or pos.quantity == ZERO:
            return None
        return PositionV2(symbol, self.listings[symbol].currency, pos.quantity, pos.basis_listing, pos.basis_base)

    def holdings(self) -> dict[str, PositionV2]:
        return {symbol: snap for symbol in sorted(self.positions) if (snap := self.position(symbol)) is not None}

    def cash_units(self) -> dict[str, Decimal]:
        return {ccy: lot.units for ccy, lot in sorted(self.cash.items())}

    # ---- nội bộ ----------------------------------------------------------------

    def _lot(self, currency: str) -> _CashLot:
        return self.cash.setdefault(currency, _CashLot())

    def _rate(self, base: str, quote: str, day: date) -> Decimal:
        result = lookup(self.rates, base, quote, day, max_stale_days=self.max_stale_days)
        if result.is_missing or result.rate is None:
            raise MissingFxError(base, quote, day)
        return result.rate

    def _to_base(self, currency: str, amount: Decimal, day: date) -> Decimal:
        if currency == self.base_currency:
            return amount
        return amount * self._rate(currency, self.base_currency, day)

    def _release_cash(self, currency: str, amount: Decimal) -> Decimal:
        """Giảm tiền mặt theo giá vốn bình quân của lô tiền; trả về giá vốn tiền cơ sở được chuyển ra."""

        lot = self._lot(currency)
        released = lot.cost_base * amount / lot.units if lot.units else ZERO
        lot.units -= amount
        lot.cost_base -= released
        return released

    def _add_cash(self, currency: str, amount: Decimal, cost_base: Decimal) -> None:
        lot = self._lot(currency)
        lot.units += amount
        lot.cost_base += cost_base

    def _cash_snapshot(self) -> dict[str, Decimal]:
        return {ccy: lot.units for ccy, lot in sorted(self.cash.items())}

    def _violation(self, item: Event, *, code: str, field_name: str, currency: str | None, shortfall: Decimal, symbol: str | None = None) -> Violation:
        return Violation(
            code=code,
            field=field_name,
            currency=currency,
            trade_date=item.trade_date,
            sequence=item.sequence,
            transaction_id=item.transaction_id,
            shortfall=shortfall,
            symbol=symbol,
            candidate=item.candidate,
        )

    def _record(self, item: Event, **values: object) -> None:
        defaults: dict[str, object] = {
            "symbol": None, "currency": None, "quantity": None, "price": None, "gross": None,
            "fee": ZERO, "tax": ZERO, "net": None, "target_currency": None, "target_amount": None,
            "realized_base": None, "quantity_after": None,
        }
        defaults.update(values)
        self.applied.append(
            AppliedRow(
                sequence=item.sequence,
                trade_date=item.trade_date,
                type=item.type,
                cash_after=self._cash_snapshot(),
                **defaults,  # type: ignore[arg-type]
            )
        )

    def _apply(self, item: Event) -> None:
        if item.type not in EVENT_TYPES:
            raise MultiCcyInputError("type", "invalid_choice", "Unsupported transaction type.", item.trade_date)
        handler = getattr(self, f"_apply_{item.type}")
        handler(item)

    def _apply_deposit(self, item: Event) -> None:
        currency = _currency(item.currency, "currency", item.trade_date)
        amount = _positive(item.amount, "amount", item.trade_date)
        _check_decimals(amount, currency, "amount", item.trade_date)
        self._add_cash(currency, amount, self._to_base(currency, amount, item.trade_date))
        self._record(item, currency=currency, net=amount)

    def _apply_dividend(self, item: Event) -> None:
        currency = _currency(item.currency, "currency", item.trade_date)
        amount = _positive(item.amount, "amount", item.trade_date)
        _check_decimals(amount, currency, "amount", item.trade_date)
        self._add_cash(currency, amount, self._to_base(currency, amount, item.trade_date))
        self._record(item, currency=currency, net=amount)

    def _debit_check(self, item: Event, currency: str, amount: Decimal, field_name: str) -> None:
        available = self._lot(currency).units
        if available < amount:
            raise self._violation(item, code="insufficient_cash", field_name=field_name, currency=currency, shortfall=amount - available)

    def _apply_withdrawal(self, item: Event) -> None:
        currency = _currency(item.currency, "currency", item.trade_date)
        amount = _positive(item.amount, "amount", item.trade_date)
        _check_decimals(amount, currency, "amount", item.trade_date)
        self._debit_check(item, currency, amount, "amount")
        self._release_cash(currency, amount)
        self._record(item, currency=currency, net=-amount)

    def _apply_fee(self, item: Event) -> None:
        currency = _currency(item.currency, "currency", item.trade_date)
        amount = _positive(item.amount, "amount", item.trade_date)
        _check_decimals(amount, currency, "amount", item.trade_date)
        self._debit_check(item, currency, amount, "amount")
        self._release_cash(currency, amount)
        self.fees[currency] = self.fees.get(currency, ZERO) + amount
        self._record(item, currency=currency, fee=amount, net=-amount)

    def _listing(self, symbol: str | None, trade_date: date) -> Listing:
        if not symbol or symbol not in self.listings:
            raise MultiCcyInputError("symbol", "unknown_symbol", "Symbol is not listed in this book.", trade_date)
        return self.listings[symbol]

    def _check_session(self, listing: Listing, trade_date: date) -> None:
        sessions = self.sessions.get(listing.exchange_mic)
        if sessions is None:
            raise MultiCcyInputError("trade_date", "calendar_missing", f"No session calendar for {listing.exchange_mic}.", trade_date)
        if trade_date not in sessions:
            raise MultiCcyInputError("trade_date", "non_trading_session", f"{trade_date.isoformat()} is not a session of {listing.exchange_mic}.", trade_date)

    def _schedule(self, listing: Listing, trade_date: date) -> FeeSchedule | None:
        try:
            return select_schedule(self.fee_schedules, trade_date, exchange_mic=listing.exchange_mic)
        except FeeScheduleNotFound:
            return None

    def _apply_buy(self, item: Event) -> None:
        listing = self._listing(item.symbol, item.trade_date)
        self._check_session(listing, item.trade_date)
        quantity = _positive(item.quantity, "quantity", item.trade_date)
        price = _positive(item.price, "price", item.trade_date)
        currency = listing.currency
        gross = quantity * price
        schedule = self._schedule(listing, item.trade_date)
        if item.fee is not None:
            fee = _positive(item.fee, "fee", item.trade_date, allow_zero=True)
        else:
            fee = round_api(broker_fee(gross, schedule, sell=False), currency) if schedule else ZERO
        cost = gross + fee
        self._debit_check(item, currency, cost, "quantity")
        released = self._release_cash(currency, cost)
        pos = self.positions.setdefault(listing.symbol, _Position())
        pos.quantity += quantity
        pos.basis_listing += cost
        pos.basis_base += released
        self.fees[currency] = self.fees.get(currency, ZERO) + fee
        self._record(item, symbol=listing.symbol, currency=currency, quantity=quantity, price=price, gross=gross,
                     fee=fee, net=-cost, quantity_after=pos.quantity)

    def _apply_sell(self, item: Event) -> None:
        listing = self._listing(item.symbol, item.trade_date)
        self._check_session(listing, item.trade_date)
        quantity = _positive(item.quantity, "quantity", item.trade_date)
        price = _positive(item.price, "price", item.trade_date)
        currency = listing.currency
        pos = self.positions.get(listing.symbol, _Position())
        before = pos.quantity
        if before <= ZERO or quantity > before:
            raise self._violation(item, code="insufficient_quantity", field_name="quantity", currency=None,
                                  shortfall=quantity - before, symbol=listing.symbol)
        gross = quantity * price
        schedule = self._schedule(listing, item.trade_date)
        if item.fee is not None:
            fee = _positive(item.fee, "fee", item.trade_date, allow_zero=True)
        else:
            fee = round_api(broker_fee(gross, schedule, sell=True), currency) if schedule else ZERO
        if item.tax is not None:
            tax = _positive(item.tax, "tax", item.trade_date, allow_zero=True)
        else:
            tax = round_api(sell_tax(gross, schedule), currency) if schedule else ZERO
        net = gross - fee - tax
        if net < ZERO:
            raise MultiCcyInputError("fee", "insufficient_proceeds", "Phí và thuế lớn hơn giá trị bán.", item.trade_date)
        ratio = quantity / before
        released_listing = pos.basis_listing * ratio
        released_base = pos.basis_base * ratio
        net_base = self._to_base(currency, net, item.trade_date)
        realized = net_base - released_base
        self.realized_base += realized
        self._add_cash(currency, net, net_base)
        pos.quantity -= quantity
        pos.basis_listing -= released_listing
        pos.basis_base -= released_base
        self.fees[currency] = self.fees.get(currency, ZERO) + fee
        self.taxes[currency] = self.taxes.get(currency, ZERO) + tax
        self._record(item, symbol=listing.symbol, currency=currency, quantity=quantity, price=price, gross=gross,
                     fee=fee, tax=tax, net=net, realized_base=realized, quantity_after=pos.quantity)

    def _apply_stock_dividend(self, item: Event) -> None:
        listing = self._listing(item.symbol, item.trade_date)
        self._check_session(listing, item.trade_date)
        quantity = _positive(item.quantity, "quantity", item.trade_date)
        pos = self.positions.get(listing.symbol)
        if pos is None or pos.quantity == ZERO:
            raise MultiCcyInputError("symbol", "no_position", "stock_dividend requires a held position.", item.trade_date)
        pos.quantity += quantity
        self._record(item, symbol=listing.symbol, currency=listing.currency, quantity=quantity, quantity_after=pos.quantity)

    def _apply_fx_exchange(self, item: Event) -> None:
        source = _currency(item.fx_from, "fx_from", item.trade_date)
        target = _currency(item.fx_to, "fx_to", item.trade_date)
        if source == target:
            raise MultiCcyInputError("fx_to", "same_currency", "fx_from and fx_to must differ.", item.trade_date)
        rate = _positive(item.fx_rate, "fx_rate", item.trade_date)
        amount = _positive(item.amount, "amount", item.trade_date)
        _check_decimals(amount, source, "amount", item.trade_date)
        fee = _positive(item.fee, "fee", item.trade_date, allow_zero=True) if item.fee is not None else ZERO
        if item.fee is not None:
            _check_fx_fee(fee, source, item.trade_date)
        # fx_rate là số VND cho 1 USD: VND→USD chia, USD→VND nhân (LĐ-V2-02).
        if source == "VND":
            target_amount = round_api(amount / rate, target)
        else:
            target_amount = round_api(amount * rate, target)
        debit = amount + fee
        self._debit_check(item, source, debit, "amount")
        released = self._release_cash(source, debit)
        self._add_cash(target, target_amount, released)
        self.fees[source] = self.fees.get(source, ZERO) + fee
        self._record(item, currency=source, fee=fee, net=-debit, target_currency=target, target_amount=target_amount)

    def _valuate(self, as_of: date, prices: Mapping[tuple[str, date], Decimal]) -> Valuation:
        base = self.base_currency
        missing_fx: dict[tuple[str, str, str], dict[str, str]] = {}
        missing_prices: list[dict[str, str]] = []
        rates: dict[str, Decimal | None] = {base: Decimal("1")}

        def rate_to_base(currency: str) -> Decimal | None:
            if currency not in rates:
                result = lookup(self.rates, currency, base, as_of, max_stale_days=self.max_stale_days)
                if result.is_missing:
                    entry = result.missing_entry()
                    missing_fx[(entry["base"], entry["quote"], entry["date"])] = entry
                    rates[currency] = None
                else:
                    rates[currency] = result.rate
            return rates[currency]

        cash_by_currency = {ccy: lot.units for ccy, lot in sorted(self.cash.items())}
        cash_rates = {ccy: rate_to_base(ccy) for ccy in cash_by_currency}

        position_values: dict[str, dict[str, Decimal | None]] = {}
        market_total = ZERO
        price_gain_total = ZERO
        fx_position_total = ZERO
        complete = True
        for symbol in sorted(self.positions):
            pos = self.positions[symbol]
            if pos.quantity == ZERO:
                continue
            listing = self.listings[symbol]
            close = prices.get((symbol, as_of))
            rate = rate_to_base(listing.currency)
            if close is None:
                missing_prices.append({"symbol": symbol, "date": as_of.isoformat()})
            if close is None or rate is None:
                position_values[symbol] = {"market_value_base": None, "price_gain_base": None, "fx_gain_base": None}
                complete = False
                continue
            market_value = pos.quantity * close * rate
            price_gain = (pos.quantity * close - pos.basis_listing) * rate
            fx_gain = pos.basis_listing * rate - pos.basis_base
            position_values[symbol] = {"market_value_base": market_value, "price_gain_base": price_gain, "fx_gain_base": fx_gain}
            market_total += market_value
            price_gain_total += price_gain
            fx_position_total += fx_gain

        cash_base_total = ZERO
        fx_cash_total = ZERO
        # Lãi tỷ giá tiền mặt độc lập với giá cổ phiếu và FX của vị thế (CA-T24-01): chỉ không tính được
        # khi một số dư ngoại tệ còn lại thiếu tỷ giá.
        cash_fx_known = True
        for ccy, lot in sorted(self.cash.items()):
            rate = cash_rates[ccy]
            if rate is None:
                complete = False
                if ccy != base and lot.units != ZERO:
                    cash_fx_known = False
                continue
            cash_base_total += lot.units * rate
            if ccy != base:
                fx_cash_total += lot.units * rate - lot.cost_base

        ordered_missing_fx = [missing_fx[key] for key in sorted(missing_fx)]
        if ordered_missing_fx:
            status, reason = "missing_fx", "missing_fx"
        elif missing_prices:
            status, reason = "missing_prices", "missing_prices"
        else:
            status, reason = "ok", None

        if status != "ok" or not complete:
            return Valuation(
                as_of=as_of, status=status, reason=reason, cash_by_currency=cash_by_currency, nav=None,
                positions_value=None, price_gain=None, fx_gain_position=None,
                fx_gain_cash=fx_cash_total if cash_fx_known else None,
                missing_fx=tuple(ordered_missing_fx), missing_prices=tuple(missing_prices), positions=position_values,
            )
        return Valuation(
            as_of=as_of, status=status, reason=reason, cash_by_currency=cash_by_currency,
            nav=cash_base_total + market_total, positions_value=market_total, price_gain=price_gain_total,
            fx_gain_position=fx_position_total, fx_gain_cash=fx_cash_total,
            missing_fx=(), missing_prices=(), positions=position_values,
        )


def twr_between(nav_start: Decimal, nav_end: Decimal) -> Decimal:
    """TWR tỷ lệ giữa hai NAV không có dòng tiền bên ngoài ở giữa (đặc tả 2.3)."""

    if nav_start <= ZERO:
        raise ValueError("no_nav_baseline")
    with localcontext() as ctx:
        ctx.prec = _CONTEXT_PRECISION
        # (end − start) / start giữ đủ 28 chữ số; end/start − 1 mất chữ số khi tỷ số gần 1.
        return (nav_end - nav_start) / nav_start


def percent_display(value: Decimal) -> Decimal:
    """Hiển thị phần trăm 2 chữ số, ROUND_HALF_UP, không nhân lại 100 lần thứ hai."""

    return (value * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
