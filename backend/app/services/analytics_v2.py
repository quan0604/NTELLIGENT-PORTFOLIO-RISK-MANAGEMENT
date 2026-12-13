"""Định giá, hiệu suất, phân bổ và rủi ro theo tiền cơ sở (B1 V2) cho danh mục đa tiền tệ.

Áp dụng khi `uses_v2_read`: danh mục VND, hoặc có giao dịch VND/fx_exchange, hoặc danh mục USD có hai tài sản cùng
symbol ở hai sàn (định danh theo asset_id, V2B1-IMP-4 D1). Danh mục USD thuần còn lại giữ đường v1
(app.services.analytics, app.services.risk), không đổi. Tiêu chí ghi (`is_multicurrency`) không đổi.

Phân công:
- Engine app.analytics.multicurrency giữ số dư, phí, thuế, NAV theo tiền cơ sở và thiếu tỷ giá/giá. Module này
  không tính lại công thức đó.
- Sổ được dựng một lần từ DB (portfolio_v2._event_of, _build_book). Với mỗi phiên, sổ được replay đến phiên đó
  rồi định giá: NAV từng ngày là nguồn chung cho hiệu suất, phân bổ và rủi ro.
- Hiệu suất: TWR chuỗi theo phiên từ mốc đầu tiên có NAV dương; dòng tiền ngoài (nạp, rút) quy về tiền cơ sở tại
  ngày phát sinh. Thiếu tỷ giá hoặc giá làm đứt chuỗi thì TWR là null kèm trạng thái.
- Lịch: hợp các phiên của sàn mà danh mục đang giữ (calendar union, FX-3). Không có mã nào thì dùng XNYS.
- calendar=union (mặc định, D-T24-02): sàn của mã nghỉ mà sàn khác trong danh mục mở thì lấy close gần nhất trước
  đó (carry_forward); sàn đó mở mà thiếu giá thì để missing_prices.
- calendar=primary (D-T24-02): chỉ phiên của sàn chính; mã sàn khác nghỉ thì carry-forward như union. Chỉ chọn lịch
  và chuẩn bị giá đầu vào; công thức engine không đổi.
- Làm tròn một lần ở biên: VND 0 chữ số, USD 2 chữ số.

Khác v1: giá tra theo symbol (kho giá T06), nên hai mã trùng symbol ở hai sàn dùng chung giá. Ghi nhận như giới hạn.
"""

from __future__ import annotations

import functools
from bisect import bisect_left
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from types import SimpleNamespace
from typing import Any

from sqlalchemy import distinct, func, or_, select
from sqlalchemy.orm import Session

from app.analytics import calculate_pearson, calculate_concentration, calculate_risk_metrics
from app.analytics.fx_convert import MAX_STALE_DAYS, lookup
from app.analytics.multicurrency import Book, Event, Listing, MissingFxError, Valuation
from app.analytics.performance import PerformanceMetric
from app.core.errors import ApiError
from app.db.models import Asset, Exchange, Portfolio, Transaction
from app.schemas.analytics import BaselineOut, CashOut, MetricOut, MissingPriceOut, PeriodOut, SeriesPointOut, WeightOut
from app.schemas.analytics_v2 import (
    CarryForwardOut,
    HoldingPositionV2Out,
    HoldingsV2Out,
    AllocationV2ItemOut,
    AllocationV2Out,
    CashByCurrencyOut,
    MissingFxOut,
    PerformanceV2Out,
    ValuationV2Out,
    ValuedPositionV2Out,
)
from app.schemas.risk import RiskAnalyticsOut, RiskMetricsOut, RiskParametersOut
from app.services import analytics as analytics_service
from app.services import portfolio_v2
from app.services.prices import AssetPriceRow, load_asset_prices
from app.services.risk import (
    NO_POSITIONS,
    NO_TRANSACTIONS,
    _concentration_out,
    _correlation_out,
    _metric_out,
    _response_status,
    _selected_symbols,
    _union_missing,
    benchmark_beta_metric,
    format_drawdown_series,
    var_metric_out,
)

ZERO = Decimal("0")
ONE = Decimal("1")
CENT = Decimal("0.01")
MISSING_LIMIT = analytics_service.MISSING_PRICES_LIMIT
ONE_DAY = timedelta(days=1)


# ----------------------------------------------------------------- nhận diện đường
def is_multicurrency(db: Session, portfolio: Portfolio) -> bool:
    """Đường v2 khi danh mục không phải USD hoặc đã có dòng VND/fx_exchange (LĐ-V2-01)."""
    if portfolio.base_currency != "USD":
        return True
    hit = db.scalar(
        select(Transaction.id)
        .where(
            Transaction.portfolio_id == portfolio.id,
            or_(Transaction.currency == "VND", Transaction.type == "fx_exchange"),
        )
        .limit(1)
    )
    return hit is not None


def has_duplicate_symbol_history(db: Session, portfolio: Portfolio) -> bool:
    """Danh mục đã từng giữ hai tài sản cùng symbol ở hai sàn (kể cả đã bán hết): đường v1 gộp theo symbol sai."""
    hit = db.scalar(
        select(Asset.symbol)
        .join(Transaction, Transaction.asset_id == Asset.id)
        .where(Transaction.portfolio_id == portfolio.id)
        .group_by(Asset.symbol)
        .having(func.count(distinct(Asset.id)) > 1)
        .limit(1)
    )
    return hit is not None


def uses_v2_read(db: Session, portfolio: Portfolio) -> bool:
    """Chọn engine cho các API đọc (holdings, valuation, performance, allocation, risk).

    Đa tiền tệ (is_multicurrency) hoặc có hai tài sản cùng symbol trong lịch sử danh mục. Tiêu chí này tách khỏi
    is_multicurrency, vì đó là tiêu chí ghi và điều kiện kiểm sổ khi ghi: không được đổi hành vi v1 của danh mục USD thường.
    """
    return is_multicurrency(db, portfolio) or has_duplicate_symbol_history(db, portfolio)


# ----------------------------------------------------------------- định dạng tiền theo đồng tiền
def _places(currency: str) -> Decimal:
    return ONE if currency == "VND" else CENT


def amount_text(value: Decimal, currency: str) -> str:
    """Số tiền đã làm tròn một lần (ROUND_HALF_UP) theo đồng tiền, không có số âm không."""
    with localcontext() as ctx:
        ctx.prec = 60
        rounded = value.quantize(_places(currency), rounding=ROUND_HALF_UP)
    if rounded == 0:
        rounded = Decimal("0").quantize(_places(currency))
    return format(rounded, "f")


def amount_or_none(value: Decimal | None, currency: str) -> str | None:
    return None if value is None else amount_text(value, currency)


# ----------------------------------------------------------------- sổ, lịch và giá
@dataclass(frozen=True, slots=True)
class _Ledger:
    base: str
    events: tuple[Event, ...]
    assets: dict[str, Asset]
    listings: dict[str, Listing]
    fee_schedules: tuple[Any, ...]
    rates: tuple[Any, ...]
    sessions: dict[str, frozenset[date]]

    def book_on(self, day: date) -> Book:
        """Sổ mới, replay các sự kiện đến hết `day`. Sổ dùng chung lịch, phí và tỷ giá nên rẻ để dựng nhiều lần."""
        book = Book(
            base_currency=self.base,
            listings=self.listings,
            fee_schedules=self.fee_schedules,
            rates=self.rates,
            sessions=self.sessions,
        )
        return book.replay([item for item in self.events if item.trade_date <= day])

    def symbol(self, key: str) -> str:
        return self.assets[key].symbol


def _load_ledger(db: Session, portfolio: Portfolio, *, through: date, now: datetime) -> _Ledger:
    rows = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.portfolio_id == portfolio.id)
            .order_by(Transaction.trade_date, Transaction.sequence)
        )
    )
    events = [portfolio_v2._event_of(row) for row in rows]
    book, assets = portfolio_v2._build_book(
        db, base_currency=portfolio.base_currency, events=events, through=through, now=now
    )
    return _Ledger(
        base=portfolio.base_currency,
        events=tuple(events),
        assets=assets,
        listings=dict(book.listings),
        fee_schedules=tuple(book.fee_schedules),
        rates=tuple(book.rates),
        sessions=dict(book.sessions),
    )


def _calendar(ledger: _Ledger, day: date, now: datetime) -> list[date]:
    days: set[date] = set()
    for sessions in ledger.sessions.values():
        days.update(item for item in sessions if item <= day)
    if not days:
        days.update(analytics_service._sessions_through(day, now))
    return sorted(days)


# ----------------------------------------------------------------- lịch sàn chính (D-T24-02)
UNION = "union"
PRIMARY = "primary"
# Cận dưới khi tìm close gần nhất trước ngày định giá: đúng mốc đầu của lịch (validate_as_of, T08).
CARRY_FLOOR = date(2015, 1, 1)


@dataclass(frozen=True, slots=True)
class Calendar:
    """Lịch đã chọn. `primary` là MIC sàn chính khi calendar=primary; None là union."""

    primary: str | None = None

    @property
    def mode(self) -> str:
        return UNION if self.primary is None else PRIMARY


UNION_CALENDAR = Calendar()


def resolve_calendar(
    db: Session, *, calendar: str | None, primary_exchange: str | None, xnys_day: date, now: datetime
) -> tuple[Calendar, date, frozenset[date]]:
    """Lịch đã chọn, ngày định giá và phiên của sàn chính (rỗng khi union).

    Ngày định giá là phiên XNYS đã lùi (resolve_as_of). Với calendar=primary, lùi tiếp về phiên gần nhất của sàn chính.
    """
    if calendar in (None, UNION):
        return UNION_CALENDAR, xnys_day, frozenset()
    if calendar != PRIMARY:
        raise analytics_service._invalid_choice("calendar", "Lịch phải là union hoặc primary.")
    mic = (primary_exchange or "").strip().upper()
    if not mic:
        raise ApiError(422, "primary_exchange_required", "Cần chỉ định sàn chính khi calendar=primary.")
    exchange = db.get(Exchange, mic)
    if exchange is None:
        raise analytics_service._invalid_choice("primary_exchange", "Sàn chính không có trong danh mục sàn.")
    sessions = portfolio_v2._sessions_for(db, exchange, xnys_day, now)
    candidates = [item for item in sessions if item <= xnys_day]
    if not candidates:
        raise analytics_service._out_of_range("as_of", "Sàn chính không có phiên trước hoặc vào ngày này.")
    return Calendar(mic), max(candidates), sessions


def primary_carry_fills(
    *,
    days: Sequence[date],
    primary: str | None,
    held: Mapping[str, str],
    sessions: Mapping[str, frozenset[date]],
    history: Mapping[str, Sequence[tuple[date, Decimal]]],
    real: Collection[tuple[str, date]],
) -> dict[tuple[str, date], tuple[date, Decimal]]:
    """Carry-forward: mã của sàn nghỉ trong ngày (khi sàn khác trong danh mục mở) thì lấy close gần nhất trước đó.

    primary None là calendar=union (D-T24-02, Đặc tả §mục lịch định giá): mọi sàn đều được carry khi nghỉ.
    primary là MIC sàn chính: sàn chính không carry, mã sàn khác carry khi nghỉ.
    held: khóa tài sản -> MIC sàn. sessions: MIC -> phiên của sàn. history: khóa -> (ngày, close) tăng dần.
    real: cặp (khóa, ngày) đã có giá thật, không carry. Sàn mở mà thiếu giá không vào kết quả: đó là missing_prices.
    Không có close trước ngày đó thì không carry: giá vẫn thiếu, không lấy giá tương lai và không điền 0.
    Trả về (khóa, ngày) -> (ngày của close dùng, close).
    """
    fills: dict[tuple[str, date], tuple[date, Decimal]] = {}
    for key, mic in held.items():
        if primary is not None and mic == primary:
            continue
        own = sessions.get(mic, frozenset())
        series = history.get(key, ())
        if not own or not series:
            continue
        dates = [day for day, _close in series]
        for day in days:
            if day in own or (key, day) in real:
                continue
            position = bisect_left(dates, day) - 1
            if position >= 0:
                fills[(key, day)] = series[position]
    return fills


def _history(prices: Mapping[tuple[str, date], Decimal]) -> dict[str, list[tuple[date, Decimal]]]:
    out: dict[str, list[tuple[date, Decimal]]] = {}
    for (key, day), close in prices.items():
        out.setdefault(key, []).append((day, close))
    for series in out.values():
        series.sort()
    return out


def _fill_carry(
    ledger: _Ledger,
    choice: Calendar,
    days: Sequence[date],
    prices: dict[tuple[str, date], Decimal],
    index: dict[tuple[str, date], AssetPriceRow],
) -> dict[tuple[str, date], tuple[date, Decimal]]:
    """Điền carry-forward vào giá đầu vào của engine, cho cả union và primary. Trả về các ô đã điền."""
    fills = primary_carry_fills(
        days=days,
        primary=choice.primary,
        held={key: asset.exchange for key, asset in ledger.assets.items()},
        sessions=ledger.sessions,
        history=_history(prices),
        real=prices.keys(),
    )
    for (key, day), (price_day, close) in fills.items():
        prices[(key, day)] = close
        index[(key, day)] = index[(key, price_day)]
    return fills


def _carry_rows(
    ledger: _Ledger, fills: Mapping[tuple[str, date], tuple[date, Decimal]], days: Iterable[tuple[date, Iterable[str]]]
) -> list[CarryForwardOut]:
    """carry_forward của phản hồi: chỉ các vị thế đang giữ tại ngày đã carry."""
    out: list[CarryForwardOut] = []
    for day, keys in days:
        for key in sorted(keys, key=lambda item: (ledger.symbol(item), ledger.assets[item].exchange)):
            fill = fills.get((key, day))
            if fill is None:
                continue
            price_day, close = fill
            out.append(
                CarryForwardOut(
                    symbol=ledger.symbol(key),
                    exchange=ledger.assets[key].exchange,
                    date=day,
                    price_date=price_day,
                    close=analytics_service.price_text(close),
                )
            )
    return out


def _prices(
    db: Session, ledger: _Ledger, start: date, end: date
) -> tuple[dict[tuple[str, date], Decimal], dict[tuple[str, date], AssetPriceRow]]:
    """Giá theo khóa tài sản (asset_id), không theo symbol: hai mã trùng symbol ở hai sàn có giá riêng."""
    key_of_asset = {asset.id: key for key, asset in ledger.assets.items()}
    rows = load_asset_prices(db, key_of_asset.keys(), start, end)
    prices: dict[tuple[str, date], Decimal] = {}
    index: dict[tuple[str, date], AssetPriceRow] = {}
    for row in rows:
        key = key_of_asset[row.asset_id]
        prices[(key, row.session_date)] = row.close
        index[(key, row.session_date)] = row
    return prices, index


def _source(used: set[tuple[str, date]], index: dict[tuple[str, date], AssetPriceRow]) -> tuple[str | None, bool]:
    """price_source và is_simulated từ các dòng giá đã dùng, theo khóa tài sản. Không dùng giá nào thì (null, false)."""
    rows = [index[key] for key in used if key in index]
    if not rows:
        return None, False
    sources = {row.source for row in rows}
    source = next(iter(sources)) if len(sources) == 1 else "mixed"
    return source, any(row.is_simulated for row in rows)


def _labels(ledger: _Ledger, keys: list[str]) -> dict[str, str]:
    """Nhãn hiển thị cho ma trận tương quan: symbol; nếu trùng symbol trong tập mã thì symbol.MIC để không lẫn."""
    counts: dict[str, int] = {}
    for key in keys:
        counts[ledger.symbol(key)] = counts.get(ledger.symbol(key), 0) + 1
    return {
        key: ledger.symbol(key) if counts[ledger.symbol(key)] == 1 else f"{ledger.symbol(key)}.{ledger.assets[key].exchange}"
        for key in keys
    }


def _rate(ledger: _Ledger, currency: str, day: date) -> Decimal | None:
    """Tỷ giá currency → cơ sở tại ngày, cho phép lệch tối đa MAX_STALE_DAYS ngày. None khi thiếu."""
    if currency == ledger.base:
        return ONE
    result = lookup(ledger.rates, currency, ledger.base, day, max_stale_days=MAX_STALE_DAYS)
    return None if result.is_missing else result.rate


def _external_flow(ledger: _Ledger, lo: date | None, hi: date) -> Decimal | None:
    """Dòng tiền ngoài (nạp dương, rút âm) trong (lo, hi] theo tiền cơ sở. lo None là từ đầu. None khi thiếu tỷ giá.

    Dòng trước mốc đầu kỳ không vào: lo None nghĩa là đầu kỳ đã được truyền vào cùng hi.
    """
    total = ZERO
    for item in ledger.events:
        if item.type not in ("deposit", "withdrawal"):
            continue
        if item.trade_date > hi or (lo is not None and item.trade_date <= lo):
            continue
        amount = item.amount if item.type == "deposit" else -item.amount
        rate = _rate(ledger, item.currency, item.trade_date)
        if rate is None:
            return None
        total += amount * rate
    return total


def _missing_lists(
    ledger: _Ledger, raw_prices: list[dict[str, str]], raw_fx: tuple[dict[str, str], ...]
) -> tuple[list[tuple[str, date]], list[dict[str, Any]]]:
    prices = {
        (ledger.symbol(item["symbol"]), date.fromisoformat(item["date"])) for item in raw_prices
    }
    fx = [
        {"base": item["base"], "quote": item["quote"], "date": date.fromisoformat(item["date"])}
        for item in raw_fx
    ]
    return sorted(prices, key=lambda pair: (pair[1], pair[0])), fx


def _missing_out(pairs: list[tuple[str, date]]) -> tuple[list[MissingPriceOut], int]:
    listed = [MissingPriceOut(symbol=symbol, date=day) for symbol, day in pairs[:MISSING_LIMIT]]
    return listed, len(pairs)


# ----------------------------------------------------------------- định giá tại một ngày
def _no_transactions_or(ledger: _Ledger, valuation: Valuation) -> tuple[str, str | None]:
    if not ledger.events:
        return "no_data", NO_TRANSACTIONS
    return valuation.status, valuation.reason


def _positions_out(
    ledger: _Ledger,
    book: Book,
    valuation: Valuation,
    prices: dict[tuple[str, date], Decimal],
    day: date,
    base: str,
    fills: Mapping[tuple[str, date], tuple[date, Decimal]] | None = None,
) -> list[ValuedPositionV2Out]:
    out: list[ValuedPositionV2Out] = []
    fills = fills or {}
    # Hai listing trùng symbol: thứ tự theo (symbol, sàn) để phản hồi ổn định giữa các lần gọi.
    for key in sorted(valuation.positions, key=lambda item: (ledger.symbol(item), ledger.assets[item].exchange)):
        position = book.position(key)
        if position is None or position.quantity == 0:
            continue
        values = valuation.positions[key]
        market = values["market_value_base"]
        close = prices.get((key, day))
        # Vị thế carry-forward: giá là close của ngày trước, price_date ghi ngày đó.
        price_day = fills[(key, day)][0] if (key, day) in fills else day
        out.append(
            ValuedPositionV2Out(
                symbol=ledger.symbol(key),
                currency=ledger.listings[key].currency,
                exchange=ledger.assets[key].exchange,
                quantity=analytics_service.quantity_text(position.quantity),
                price=analytics_service.price_text(close) if close is not None else None,
                price_date=price_day if close is not None else None,
                market_value=amount_or_none(market, base),
                cost_basis=amount_text(position.cost_basis_base, base),
                unrealized_pnl=amount_or_none(None if market is None else market - position.cost_basis_base, base),
            )
        )
    return out


def _cash_base_total(ledger: _Ledger, value: Valuation, day: date) -> Decimal | None:
    """Tổng tiền mặt quy đổi tiền cơ sở, cộng từ số dư từng đồng tiền (không phụ thuộc giá).

    Không dùng NAV − giá trị vị thế: khi thiếu giá, NAV và giá trị vị thế đều thiếu nên tiền mặt bị báo 0.
    None chỉ khi thiếu tỷ giá của một đồng tiền còn số dư.
    """
    total = ZERO
    for currency, units in value.cash_by_currency.items():
        if units == ZERO:
            continue
        rate = _rate(ledger, currency, day)
        if rate is None:
            return None
        total += units * rate
    return total


def _cash_breakdown(ledger: _Ledger, value: Valuation, day: date) -> tuple[list[CashByCurrencyOut], str | None]:
    """Tiền mặt theo đồng tiền (lô đã rút hết bỏ qua) và tổng quy đổi tiền cơ sở, None khi thiếu tỷ giá."""
    base = ledger.base
    rows: list[CashByCurrencyOut] = []
    for currency, units in value.cash_by_currency.items():
        if units == ZERO:  # lô đã rút hết không còn là một dòng tiền của danh mục
            continue
        rate = _rate(ledger, currency, day)
        rows.append(
            CashByCurrencyOut(
                currency=currency,
                amount=amount_text(units, currency),
                amount_base=None if rate is None else amount_text(units * rate, base),
            )
        )
    total = _cash_base_total(ledger, value, day)
    return rows, None if total is None else amount_text(total, base)


def _missing_fx_422(fn: Any) -> Any:
    """Phát lại sổ có thể gặp tỷ giá lịch sử thiếu (dữ liệu ghi trước kiểm tra ghi). Trả 422 missing_fx, không 500.

    Dùng chung cho mọi API B1 đi qua đường phát lại sổ. Thiếu tỷ giá chỉ ở ngày định giá không đi vào đây:
    đường đó vẫn trả 200 với data_status=missing_fx.
    """

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except MissingFxError as exc:
            raise portfolio_v2._missing_fx_error(exc, field="as_of") from None

    return wrapper


@_missing_fx_422
def valuation(
    db: Session,
    *,
    portfolio: Portfolio,
    as_of: str | None,
    now: datetime,
    calendar: str | None = None,
    primary_exchange: str | None = None,
) -> ValuationV2Out:
    base = portfolio.base_currency
    xnys_day = analytics_service.resolve_as_of(db, as_of, now=now)
    choice, day, _primary_sessions = resolve_calendar(
        db, calendar=calendar, primary_exchange=primary_exchange, xnys_day=xnys_day, now=now
    )
    ledger = _load_ledger(db, portfolio, through=day, now=now)
    # Carry-forward cần close trước ngày định giá ở mọi lịch (union và primary).
    prices, index = _prices(db, ledger, CARRY_FLOOR, day)
    fills = _fill_carry(ledger, choice, [day], prices, index)
    book = ledger.book_on(day)
    value = book.valuate(day, prices)
    status, reason = _no_transactions_or(ledger, value)

    cash_rows, cash_total_base = _cash_breakdown(ledger, value, day)

    used = {
        (key, day)
        for key, values in value.positions.items()
        if values["market_value_base"] is not None
    }
    missing_pairs, missing_fx = _missing_lists(ledger, value.missing_prices, value.missing_fx)
    missing, total = _missing_out(missing_pairs)
    price_source, is_simulated = _source(used, index)
    return ValuationV2Out(
        portfolio_id=str(portfolio.id),
        currency=base,
        base_currency=base,
        as_of=day,
        data_status=status,
        data_reason=reason,
        price_source=price_source,
        is_simulated=is_simulated,
        nav=amount_or_none(value.nav, base),
        cash=amount_text(value.cash_by_currency.get(base, ZERO), base),
        cash_by_currency=cash_rows,
        cash_total_base=cash_total_base,
        positions_value=amount_or_none(value.positions_value, base),
        realized_pnl=amount_text(book.realized_base, base),
        unrealized_pnl=amount_or_none(value.unrealized_total, base),
        unrealized_price_gain_base=amount_or_none(value.price_gain, base),
        unrealized_fx_gain_base=amount_or_none(value.fx_gain_position, base),
        cash_fx_gain_base=amount_or_none(value.fx_gain_cash, base),
        positions=_positions_out(ledger, book, value, prices, day, base, fills),
        missing_prices=missing,
        missing_prices_total=total,
        missing_fx=[MissingFxOut(**item) for item in missing_fx],
        calendar=choice.mode,
        primary_exchange=choice.primary,
        carry_forward=_carry_rows(ledger, fills, [(day, value.positions.keys())]),
    )


# ----------------------------------------------------------------- chuỗi NAV theo phiên
@dataclass(frozen=True, slots=True)
class _Point:
    day: date
    book: Book
    valuation: Valuation
    flow: Decimal | None

    @property
    def nav(self) -> Decimal | None:
        return self.valuation.nav


@dataclass(frozen=True, slots=True)
class _Core:
    """Kết quả chung cho hiệu suất và rủi ro: chuỗi NAV, TWR và trạng thái."""

    base: str
    period_code: str
    day: date
    start: date
    ledger: _Ledger
    prices: dict[tuple[str, date], Decimal]
    index: dict[tuple[str, date], AssetPriceRow]
    points: list[_Point]
    returns: list[Decimal | None]
    baseline_index: int | None
    twr: Decimal | None
    twr_status: str
    twr_reason: str | None
    twr_observations: int
    data_status: str
    data_reason: str | None
    missing_pairs: list[tuple[str, date]]
    missing_fx: list[dict[str, Any]]
    calendar: Calendar
    fills: dict[tuple[str, date], tuple[date, Decimal]]


def _break_reason(prev: _Point, cur: _Point) -> tuple[str, str]:
    if cur.flow is None or prev.valuation.status == "missing_fx" or cur.valuation.status == "missing_fx":
        return "missing_fx", "missing_fx"
    return "missing_prices", "missing_prices"


def _core(
    db: Session,
    *,
    portfolio: Portfolio,
    period: str | None,
    as_of: str | None,
    now: datetime,
    calendar: str | None = None,
    primary_exchange: str | None = None,
    since: date | None = None,
) -> _Core:
    base = portfolio.base_currency
    period_code = analytics_service._period_code(period)
    xnys_day = analytics_service.resolve_as_of(db, as_of, now=now)
    choice, day, primary_sessions = resolve_calendar(
        db, calendar=calendar, primary_exchange=primary_exchange, xnys_day=xnys_day, now=now
    )
    ledger = _load_ledger(db, portfolio, through=day, now=now)
    first_trade = ledger.events[0].trade_date if ledger.events else None
    start = analytics_service.effective_start(period_code, day, first_trade)
    anchored = False
    if since is not None and first_trade is not None:
        # Kỳ tự chọn của báo cáo: mốc đầu là cuối phiên của ngày đầu kỳ, cùng ngày với "NAV đầu kỳ".
        anchor = analytics_service.resolve_as_of(db, since.isoformat(), now=now)
        anchored = anchor > first_trade
        start = min(max(anchor, first_trade), day)

    if choice.primary is None:
        dates = [item for item in _calendar(ledger, day, now) if start <= item <= day]
    else:
        dates = sorted(item for item in primary_sessions if start <= item <= day)
    # Carry-forward cần close trước start ở mọi lịch: lấy từ CARRY_FLOOR.
    prices, index = _prices(db, ledger, CARRY_FLOOR, day)
    if not dates or dates[-1] != day:
        dates.append(day)
    if anchored and choice.primary is None and dates[0] != start:
        # Ngày mốc là ngày mọi sàn đang nắm nghỉ: vẫn định giá (carry) để không mất lợi suất của phiên kế tiếp.
        dates.insert(0, start)
    fills = _fill_carry(ledger, choice, dates, prices, index)

    points: list[_Point] = []
    previous: date | None = None
    for item in dates:
        book = ledger.book_on(item)
        value = book.valuate(item, prices)
        # Đầu kỳ lấy từ ngày trước start để gồm cả dòng tiền của chính start.
        flow = _external_flow(ledger, previous if previous is not None else start - ONE_DAY, item)
        points.append(_Point(day=item, book=book, valuation=value, flow=flow))
        previous = item

    baseline_index = next((i for i, point in enumerate(points) if point.nav is not None and point.nav > ZERO), None)
    returns: list[Decimal | None] = [None] * len(points)
    broken: tuple[str, str] | None = None
    if baseline_index is not None:
        for i in range(baseline_index + 1, len(points)):
            prev, cur = points[i - 1], points[i]
            if prev.nav is None or cur.nav is None or cur.flow is None:
                broken = broken or _break_reason(prev, cur)
                continue
            if prev.nav <= ZERO:
                broken = broken or ("no_data", "no_nav_baseline")
                continue
            returns[i] = (cur.nav - prev.nav - cur.flow) / prev.nav

    # Hợp đồng getPerformance: phiên thiếu giá hay thiếu tỷ giá ở bất kỳ chỗ nào trong kỳ (kể cả ngày đầu kỳ) làm
    # TWR và MDD `null`, dù giá trở lại sau đó. Giống engine v1.
    if broken is None:
        if any(point.valuation.status == "missing_fx" or point.flow is None for point in points):
            broken = ("missing_fx", "missing_fx")
        elif any(point.valuation.status == "missing_prices" for point in points):
            broken = ("missing_prices", "missing_prices")

    observations = sum(1 for item in returns if item is not None)
    twr: Decimal | None = None
    if baseline_index is None or (observations == 0 and broken is None):
        twr_status, twr_reason = "no_data", "no_nav_baseline"
    elif broken is not None:
        twr_status, twr_reason = broken
    else:
        product = ONE
        for item in returns:
            if item is not None:
                product *= ONE + item
        twr = product - ONE
        twr_status, twr_reason = "ok", None

    missing_pairs: set[tuple[str, date]] = set()
    missing_fx_keys: dict[tuple[str, str, str], dict[str, Any]] = {}
    for point in points:
        pairs, fx = _missing_lists(ledger, point.valuation.missing_prices, point.valuation.missing_fx)
        missing_pairs.update(pairs)
        for entry in fx:
            missing_fx_keys[(entry["base"], entry["quote"], entry["date"].isoformat())] = entry

    if not ledger.events:
        data_status, data_reason = "no_data", NO_TRANSACTIONS
    elif any(point.valuation.status == "missing_fx" for point in points):
        data_status, data_reason = "missing_fx", "missing_fx"
    elif any(point.valuation.status == "missing_prices" for point in points):
        data_status, data_reason = "missing_prices", "missing_prices"
    else:
        data_status, data_reason = "ok", None

    return _Core(
        base=base,
        period_code=period_code,
        day=day,
        start=start,
        ledger=ledger,
        prices=prices,
        index=index,
        points=points,
        returns=returns,
        baseline_index=baseline_index,
        twr=twr,
        twr_status=twr_status,
        twr_reason=twr_reason,
        twr_observations=observations,
        data_status=data_status,
        data_reason=data_reason,
        missing_pairs=sorted(missing_pairs, key=lambda pair: (pair[1], pair[0])),
        missing_fx=[missing_fx_keys[key] for key in sorted(missing_fx_keys)],
        calendar=choice,
        fills=fills,
    )


# ----------------------------------------------------------------- hiệu suất
def _used_pairs(core: _Core) -> set[tuple[str, date]]:
    used: set[tuple[str, date]] = set()
    for point in core.points:
        for key, values in point.valuation.positions.items():
            if values["market_value_base"] is not None:
                used.add((key, point.day))
    return used


@_missing_fx_422
def performance(
    db: Session,
    *,
    portfolio: Portfolio,
    period: str | None,
    as_of: str | None,
    now: datetime,
    calendar: str | None = None,
    primary_exchange: str | None = None,
    since: date | None = None,
) -> PerformanceV2Out:
    core = _core(
        db, portfolio=portfolio, period=period, as_of=as_of, now=now, calendar=calendar,
        primary_exchange=primary_exchange, since=since,
    )
    base = core.base
    baseline = None
    if core.baseline_index is not None:
        point = core.points[core.baseline_index]
        baseline = BaselineOut(date=point.day, nav=amount_or_none(point.nav, base))
    series = [
        SeriesPointOut(
            date=point.day,
            nav=amount_or_none(point.nav, base),
            net_cash_flow=amount_text(point.flow or ZERO, base),
            daily_return=analytics_service.percent_or_none(core.returns[i]),
        )
        for i, point in enumerate(core.points)
    ]
    total_flow = sum((point.flow or ZERO for point in core.points), ZERO)
    missing, total = _missing_out(core.missing_pairs)
    price_source, is_simulated = _source(_used_pairs(core), core.index)
    return PerformanceV2Out(
        portfolio_id=str(portfolio.id),
        currency=base,
        base_currency=base,
        as_of=core.day,
        period=PeriodOut(type=core.period_code, start=core.start, end=core.day),
        price_source=price_source,
        is_simulated=is_simulated,
        data_status=core.data_status,
        data_reason=core.data_reason,
        twr=MetricOut(
            value=analytics_service.percent_or_none(core.twr),
            status=core.twr_status,
            reason=core.twr_reason,
            observations=core.twr_observations,
        ),
        net_cash_flow_total=amount_text(total_flow, base),
        baseline=baseline,
        series=series,
        missing_prices=missing,
        missing_prices_total=total,
        missing_fx=[MissingFxOut(**item) for item in core.missing_fx],
        calendar=core.calendar.mode,
        primary_exchange=core.calendar.primary,
        carry_forward=_carry_rows(
            core.ledger, core.fills, [(point.day, point.valuation.positions.keys()) for point in core.points]
        ),
    )


# ----------------------------------------------------------------- phân bổ
_LABELS = analytics_service.ASSET_TYPE_LABELS


@_missing_fx_422
def allocation(db: Session, *, portfolio: Portfolio, dimension: str, as_of: str | None, now: datetime) -> AllocationV2Out:
    dimension = analytics_service.check_dimension(dimension)
    base = portfolio.base_currency
    day = analytics_service.resolve_as_of(db, as_of, now=now)
    ledger = _load_ledger(db, portfolio, through=day, now=now)
    # Cùng lịch mặc định với định giá: sàn của mã nghỉ thì dùng close gần nhất trước đó (D-T24-02).
    prices, index = _prices(db, ledger, CARRY_FLOOR, day)
    _fill_carry(ledger, UNION_CALENDAR, [day], prices, index)
    book = ledger.book_on(day)
    value = book.valuate(day, prices)
    status, reason = _no_transactions_or(ledger, value)
    nav = value.nav

    groups = _group_values(ledger, value, dimension)
    items: list[AllocationV2ItemOut] = []
    for key, (label, amount) in groups.items():
        weight = None
        if amount is not None and nav is not None and nav > ZERO:
            weight = amount / nav
        items.append(
            AllocationV2ItemOut(
                key=key,
                label=label,
                value=amount_or_none(amount, base),
                weight=WeightOut(value=analytics_service.percent_or_none(weight)),
            )
        )
    items.sort(key=lambda item: (item.value is None, -_as_decimal(item.value), item.key))

    cash_total = _cash_base_total(ledger, value, day)
    cash_weight = cash_total / nav if cash_total is not None and nav is not None and nav > ZERO else None
    used = {
        (key, day)
        for key, values in value.positions.items()
        if values["market_value_base"] is not None
    }
    missing_pairs, missing_fx = _missing_lists(ledger, value.missing_prices, value.missing_fx)
    missing, total = _missing_out(missing_pairs)
    price_source, is_simulated = _source(used, index)
    return AllocationV2Out(
        portfolio_id=str(portfolio.id),
        currency=base,
        base_currency=base,
        as_of=day,
        dimension=dimension,
        price_source=price_source,
        is_simulated=is_simulated,
        data_status=status,
        data_reason=reason,
        nav=amount_or_none(nav, base),
        items=items,
        cash=CashOut(
            value=None if cash_total is None else amount_text(cash_total, base),
            weight=WeightOut(value=analytics_service.percent_or_none(cash_weight)),
        ),
        missing_prices=missing,
        missing_prices_total=total,
        missing_fx=[MissingFxOut(**item) for item in missing_fx],
    )


def _as_decimal(text: str | None) -> Decimal:
    return ZERO if text is None else Decimal(text)


def _group_values(ledger: _Ledger, value: Valuation, dimension: str) -> dict[str, tuple[str, Decimal | None]]:
    """Gộp giá trị vị thế theo chiều. Nhóm có vị thế thiếu giá/tỷ giá thì giá trị nhóm là null."""
    groups: dict[str, tuple[str, Decimal | None]] = {}
    for key, values in value.positions.items():
        asset = ledger.assets[key]
        if dimension == "symbol":
            group, label = asset.symbol, asset.symbol
        elif dimension == "asset_type":
            group, label = asset.asset_type, _LABELS.get(asset.asset_type, asset.asset_type)
        elif dimension == "exchange":
            group, label = asset.exchange, asset.exchange
        elif dimension == "currency":
            group, label = asset.currency, asset.currency
        else:
            sector = asset.sector or analytics_service.UNCLASSIFIED_KEY
            group = sector
            label = analytics_service.UNCLASSIFIED_LABEL if sector == analytics_service.UNCLASSIFIED_KEY else sector
        market = values["market_value_base"]
        previous = groups.get(group)
        if previous is None:
            groups[group] = (label, market)
        else:
            prior = previous[1]
            total = None if prior is None or market is None else prior + market
            groups[group] = (label, total)
    return groups


# ----------------------------------------------------------------- rủi ro
@_missing_fx_422
def risk(
    db: Session, *, portfolio: Portfolio, period: str | None, as_of: str | None, now: datetime, since: date | None = None
) -> RiskAnalyticsOut:
    core = _core(db, portfolio=portfolio, period=period, as_of=as_of, now=now, since=since)
    ledger, day, base = core.ledger, core.day, core.base
    no_transactions = not ledger.events
    period_start = day if no_transactions else core.start
    period_out = PeriodOut(type=core.period_code, start=period_start, end=day)

    final = core.points[-1]
    value = final.valuation
    # Vị thế đang giữ tại ngày chốt (engine chỉ đưa vào positions các mã có số lượng khác 0).
    labels = _labels(ledger, list(value.positions))
    held = {
        labels[key]: SimpleNamespace(market_value=values["market_value_base"])
        for key, values in value.positions.items()
    }
    key_of_label = {label: key for key, label in labels.items()}

    # Hiệu suất đủ hình dạng cho engine rủi ro: calculate_risk_metrics chỉ đọc series, kỳ, thiếu giá và max_drawdown.
    drawdown = _max_drawdown(core)
    performance_like = SimpleNamespace(
        series=[SimpleNamespace(daily_return=item) for item in core.returns],
        period_start=core.start,
        period_end=day,
        missing_prices=(),
        max_drawdown=drawdown,
    )
    metrics = calculate_risk_metrics(performance_like)

    # Phân bổ đủ hình dạng cho calculate_concentration: as_of, data_reason, nav, missing_prices, by_symbol/by_sector, cash_weight.
    nav = value.nav
    by_symbol = _weights_by(ledger, value, nav, "symbol")
    by_sector = _weights_by(ledger, value, nav, "sector")
    cash_total = _cash_base_total(ledger, value, day)
    cash_weight = cash_total / nav if cash_total is not None and nav is not None and nav > ZERO else None
    allocation_like = SimpleNamespace(
        as_of=day,
        data_reason=None if (value.status == "ok") else value.reason,
        nav=nav,
        missing_prices=(),
        by_symbol=by_symbol,
        by_sector=by_sector,
        cash_weight=cash_weight,
    )
    concentration = calculate_concentration(allocation_like)

    # Lợi suất tương quan tính trên giá quy về tiền cơ sở: giá × tỷ giá của chính ngày đó. Ngày thiếu tỷ giá bỏ qua.
    selected = _selected_symbols(held)
    chosen = {key_of_label[label] for label in selected}
    price_rows: list[dict[str, Any]] = []
    for (key, session_date), close in core.prices.items():
        if key not in chosen:
            continue
        rate = _rate(ledger, ledger.listings[key].currency, session_date)
        if rate is None:
            continue
        price_rows.append({"symbol": labels[key], "session_date": session_date, "close": close * rate})
    calendar = _calendar(ledger, day, now)
    cells = calculate_pearson(
        selected,
        xnys_sessions=calendar,
        prices=price_rows,
        period_start=core.start,
        period_end=day,
    )
    reason_when_empty = NO_TRANSACTIONS if no_transactions else NO_POSITIONS
    # _union_missing đọc .symbol và .date: hiệu suất thiếu giá cả kỳ, định giá thiếu giá tại ngày chốt.
    final_missing, _ = _missing_lists(ledger, value.missing_prices, ())
    missing, missing_total = _union_missing(
        tuple(SimpleNamespace(symbol=symbol, date=item_day) for symbol, item_day in core.missing_pairs),
        tuple(SimpleNamespace(symbol=symbol, date=item_day) for symbol, item_day in final_missing),
        cells,
        period_start=core.start,
    )
    data_status, data_reason = _response_status(core.data_status, core.data_reason, missing_total)
    price_source, is_simulated = _source(_used_pairs(core), core.index)
    period_as_of = day
    portfolio_returns = [
        (point.day, ret)
        for point, ret in zip(core.points, core.returns, strict=True)
        if ret is not None
    ]
    var_95_1d = var_metric_out(
        [ret for _, ret in portfolio_returns],
        period=period_out,
        as_of=period_as_of,
    )
    benchmark_code, beta_benchmark = benchmark_beta_metric(
        db,
        portfolio=portfolio,
        portfolio_returns=portfolio_returns,
        period=period_out,
        as_of=period_as_of,
        rate_lookup=lambda currency, rate_day: _rate(ledger, currency, rate_day),
    )
    dd_points: list[tuple[date, Decimal]] = []
    if drawdown.status == "ok" and core.baseline_index is not None:
        dd_index = dd_peak = ONE
        dd_points.append((core.points[core.baseline_index].day, ZERO))
        for idx in range(core.baseline_index + 1, len(core.points)):
            ret = core.returns[idx]
            if ret is None:
                continue
            dd_index *= ONE + ret
            dd_peak = max(dd_peak, dd_index)
            dd_points.append((core.points[idx].day, (dd_peak - dd_index) / dd_peak))
    drawdown_series = format_drawdown_series(dd_points)

    return RiskAnalyticsOut(
        portfolio_id=str(portfolio.id),
        as_of=period_as_of,
        period=period_out,
        price_source=price_source,
        is_simulated=is_simulated,
        data_status=data_status,
        data_reason=data_reason,
        parameters=RiskParametersOut(),
        metrics=RiskMetricsOut(
            volatility=_metric_out(metrics.volatility, period=period_out, as_of=period_as_of),
            sharpe=_metric_out(metrics.sharpe, period=period_out, as_of=period_as_of),
            max_drawdown=_metric_out(metrics.max_drawdown, period=period_out, as_of=period_as_of),
            var_95_1d=var_95_1d,
            beta_benchmark=beta_benchmark,
        ),
        concentration=_concentration_out(concentration, allocation_nav=nav, period=period_out, as_of=period_as_of),
        correlation=_correlation_out(
            cells,
            symbols=selected,
            symbols_total=len(held),
            period=period_out,
            as_of=period_as_of,
            reason_when_empty=reason_when_empty,
        ),
        benchmark_code=benchmark_code,
        drawdown_series=drawdown_series,
        missing_prices=missing,
        missing_prices_total=missing_total,
    )


def _weights_by(ledger: _Ledger, value: Valuation, nav: Decimal | None, dimension: str) -> dict[str, SimpleNamespace]:
    out: dict[str, SimpleNamespace] = {}
    for group, (_label, amount) in _group_values(ledger, value, dimension).items():
        weight = amount / nav if amount is not None and nav is not None and nav > ZERO else None
        out[group] = SimpleNamespace(value=amount, weight=weight)
    return out


def _max_drawdown(core: _Core) -> PerformanceMetric:
    """Mức sụt giảm lớn nhất của chỉ số NAV từ các lợi suất ngày liên tiếp (cùng công thức B4 của engine hiệu suất)."""
    if core.twr_status in ("missing_prices", "missing_fx"):
        return PerformanceMetric(None, "ratio", core.twr_status, core.twr_reason, None)
    if core.baseline_index is None:
        return PerformanceMetric(None, "ratio", "no_data", "no_nav_baseline", 0)
    index = peak = ONE
    drawdowns = [ZERO]
    observations = 1
    for item in core.returns:
        if item is None:
            continue
        index *= ONE + item
        peak = max(peak, index)
        drawdowns.append((peak - index) / peak)
        observations += 1
    if observations <= 1:
        return PerformanceMetric(None, "ratio", "no_data", "no_nav_baseline", observations)
    return PerformanceMetric(max(drawdowns), "ratio", "ok", None, observations)


# ----------------------------------------------------------------- đọc cho cảnh báo (V2B3 · E5)
def max_symbol_weight_percent(db: Session, *, portfolio: Portfolio, as_of: date, now: datetime) -> str | None:
    """Tỷ trọng (%) của mã lớn nhất tại `as_of`, lấy từ đúng API phân bổ theo mã. Không có NAV hoặc thiếu giá: None.

    Danh mục chưa có vị thế thì trả "0.00". Tiền mặt không tính là một mã.
    """
    result = allocation(db, portfolio=portfolio, dimension="symbol", as_of=as_of.isoformat(), now=now)
    if result.nav is None or Decimal(result.nav) <= ZERO:
        return None
    weights = [item.weight.value for item in result.items]
    if any(weight is None for weight in weights):
        return None
    if not weights:
        return "0.00"
    return max(weights, key=Decimal)


def max_drawdown_percent(db: Session, *, portfolio: Portfolio, as_of: date, now: datetime) -> str | None:
    """Mức sụt giảm lớn nhất (%) của chỉ số TWR từ đầu lịch sử đến `as_of`. Kỳ thiếu giá hoặc chưa có NAV: None."""
    core = _core(db, portfolio=portfolio, period=None, as_of=as_of.isoformat(), now=now)
    if core.data_status != "ok":
        return None
    metric = _max_drawdown(core)
    if metric.value is None:
        return None
    return analytics_service.percent(metric.value)


# ----------------------------------------------------------------- holdings đa tiền tệ (sổ engine, không theo USD)
@_missing_fx_422
def holdings(db: Session, *, portfolio: Portfolio, as_of: date, now: datetime) -> HoldingsV2Out:
    """Vị thế tại ngày `as_of` (đã kiểm bởi validate_as_of ở route). Số liệu lấy từ sổ engine đa tiền tệ.

    Cùng quy tắc với định giá: NAV và giá trị theo tiền cơ sở; giá vốn và giá trung bình theo tiền của sàn.
    """
    base = portfolio.base_currency
    ledger = _load_ledger(db, portfolio, through=as_of, now=now)
    prices, index = _prices(db, ledger, CARRY_FLOOR, as_of)
    _fill_carry(ledger, UNION_CALENDAR, [as_of], prices, index)
    book = ledger.book_on(as_of)
    value = book.valuate(as_of, prices)
    status, _reason = _no_transactions_or(ledger, value)

    realized_by_key: dict[str, Decimal] = {}
    for applied in book.applied:
        if applied.symbol is not None and applied.realized_base is not None:
            realized_by_key[applied.symbol] = realized_by_key.get(applied.symbol, ZERO) + applied.realized_base

    positions: list[HoldingPositionV2Out] = []
    for key, position in book.holdings().items():
        if position.quantity == 0:
            continue
        currency = ledger.listings[key].currency
        values = value.positions.get(key, {})
        rate = _rate(ledger, currency, as_of)
        positions.append(
            HoldingPositionV2Out(
                symbol=ledger.symbol(key),
                quantity=analytics_service.quantity_text(position.quantity),
                average_cost=analytics_service.price_text(position.average_cost_listing) if position.average_cost_listing is not None else "0.00",
                cost_basis=amount_text(position.cost_basis_listing, currency),
                realized_pnl=amount_text(realized_by_key.get(key, ZERO), base),
                currency=currency,
                exchange=ledger.assets[key].exchange,
                fx_rate=None if rate is None else analytics_service.price_text(rate),
                market_value_base=amount_or_none(values.get("market_value_base"), base),
                unrealized_price_gain_base=amount_or_none(values.get("price_gain_base"), base),
                unrealized_fx_gain_base=amount_or_none(values.get("fx_gain_base"), base),
            )
        )

    cash_rows, cash_total_base = _cash_breakdown(ledger, value, as_of)
    missing_pairs, missing_fx = _missing_lists(ledger, value.missing_prices, value.missing_fx)
    return HoldingsV2Out(
        portfolio_id=str(portfolio.id),
        currency=base,
        base_currency=base,
        as_of=as_of,
        cash=amount_text(value.cash_by_currency.get(base, ZERO), base),
        realized_pnl=amount_text(book.realized_base, base),
        positions=positions,
        cash_by_currency=cash_rows,
        cash_total_base=cash_total_base,
        data_status=status,
        missing_prices=[MissingPriceOut(symbol=symbol, date=day) for symbol, day in missing_pairs],
        missing_fx=[MissingFxOut(**item) for item in missing_fx],
    )
