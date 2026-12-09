"""Định giá, hiệu suất, phân bổ và trạng thái giá (T11).

Engine T12 (app.analytics) tính mọi NAV, lợi suất, TWR và tỷ trọng. Module này chỉ:
- chọn ngày chốt (phiên XNYS) và kỳ tính từ lịch T08 và kho giá T06;
- đọc sổ và giá theo đúng tập mã và khoảng ngày cần;
- đổi Decimal thành chuỗi và làm tròn đúng một lần theo B5 (tiền và phần trăm, ROUND_HALF_UP, hai chữ số);
- ghép nhãn, sắp xếp, cắt danh sách thiếu giá ở 200, và tổng hợp price_source và is_simulated từ các dòng giá đã dùng.

Thứ tự kiểm tra ở route: xác thực (401), quyền sở hữu (404), rồi tham số (422). Module này không kiểm quyền.
"""

from __future__ import annotations

import calendar
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics import (
    PerformanceResult,
    calculate_allocation,
    calculate_performance,
    calculate_valuation,
)
from app.analytics.accounting import AccountingInputError
from app.core.errors import ApiError, field_detail
from app.db.models import Asset, Portfolio, Transaction
from app.schemas.analytics import (
    AllocationItemOut,
    AllocationOut,
    BaselineOut,
    CashOut,
    LastSyncOut,
    MetricOut,
    MissingPriceOut,
    PerformanceOut,
    PeriodOut,
    PriceStatusOut,
    SeriesPointOut,
    ValuationOut,
    ValuedPositionOut,
    WeightOut,
)
from app.services import transactions as transaction_service
from app.services.calendar import CalendarRangeError, new_york_today, xnys_sessions_through
from app.services.prices import PriceRow, latest_price_session, last_sync_run, load_asset_prices, sources_at

PERIODS = ("1M", "3M", "6M", "YTD", "1Y", "ALL")
PERIOD_MONTHS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12}
DIMENSIONS = ("symbol", "asset_type", "sector", "exchange", "currency")
LISTING_DIMENSIONS = ("exchange", "currency")
ASSET_TYPE_LABELS = {"stock": "Cổ phiếu", "etf": "ETF", "gold_etf": "ETF vàng"}
UNCLASSIFIED_KEY = "unclassified"
UNCLASSIFIED_LABEL = "Chưa phân loại"
MISSING_PRICES_LIMIT = 200
CENT = Decimal("0.01")
VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
OUT_OF_RANGE_MESSAGE = "Ngày chốt nằm ngoài phạm vi lịch phiên được hỗ trợ."


# ----------------------------------------------------------------- định dạng số (B5, một lần ở biên)
def _round_cent(value: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 60
        rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
    # Tránh "-0.00" khi giá trị làm tròn về 0.
    return Decimal("0.00") if rounded == 0 else rounded


def money(value: Decimal) -> str:
    return format(_round_cent(value), "f")


def money_or_none(value: Decimal | None) -> str | None:
    return None if value is None else money(value)


def percent(ratio: Decimal) -> str:
    """Tỷ lệ (0,004 là 0,40%) đổi thành điểm phần trăm rồi làm tròn một lần."""
    with localcontext() as ctx:
        ctx.prec = 60
        return money(ratio * 100)


def percent_or_none(ratio: Decimal | None) -> str | None:
    return None if ratio is None else percent(ratio)


def price_text(value: Decimal) -> str:
    """Giá giữ đủ độ chính xác, ít nhất hai chữ số thập phân."""
    text = format(value.normalize(), "f")
    if "." not in text:
        return f"{text}.00"
    places = len(text.split(".")[1])
    return text if places >= 2 else f"{text}{'0' * (2 - places)}"


def quantity_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


# ----------------------------------------------------------------- lỗi và tham số
def _invalid_choice(field: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[field_detail(field, "invalid_choice", message)])


def _out_of_range(field: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[field_detail(field, "out_of_range", message)])


def _period_code(raw: str | None) -> str:
    if raw is None:
        return "ALL"
    if raw not in PERIODS:
        raise _invalid_choice("period", "Kỳ phải là một trong 1M, 3M, 6M, YTD, 1Y, ALL.")
    return raw


def check_dimension(raw: str) -> str:
    if raw not in DIMENSIONS:
        raise _invalid_choice("dimension", "Phân bổ phải là symbol, asset_type, sector, exchange hoặc currency.")
    return raw


def _sessions_through(day: date, now: datetime) -> list[date]:
    try:
        return xnys_sessions_through(day, now)
    except CalendarRangeError:
        raise _out_of_range("as_of", OUT_OF_RANGE_MESSAGE) from None


def resolve_as_of(db: Session, raw: str | None, *, now: datetime) -> date:
    """Ngày chốt là phiên XNYS.

    Bỏ qua thì là phiên có giá mới nhất trong kho (toàn cục), nhưng không sau hôm nay theo giờ New York: giá XSTC
    có thể đã sang ngày mới trong khi New York còn ở ngày trước, và ngày mặc định phải dùng lại được làm `as_of`
    tường minh (validate_as_of chặn ngày sau hôm nay New York). Kho trống thì là phiên XNYS gần nhất không sau
    hôm nay theo giờ New York. Ngày gửi lên được lùi về phiên gần nhất không sau ngày đó (422 cho định dạng,
    tương lai, trước 2015-01-01 theo validate_as_of của T08).
    """
    if raw is None:
        today = new_york_today(now)
        latest = latest_price_session(db)
        anchor = min(latest, today) if latest is not None else today
    else:
        anchor = transaction_service.validate_as_of(raw, now=now)
    sessions = _sessions_through(anchor, now)
    if not sessions:
        # Chỉ xảy ra với 2015-01-01 (ngày lễ, trước phiên đầu của lịch): không có phiên nào lùi về được.
        raise _out_of_range("as_of", "Không có phiên XNYS nào trước hoặc vào ngày này.")
    return sessions[-1]


# ----------------------------------------------------------------- sổ, mã và giá
def _ledger(db: Session, portfolio_id: uuid.UUID) -> list[dict[str, Any]]:
    """Sổ giao dịch theo (trade_date, sequence). Cùng khóa với engine T09 đọc từ T08."""
    stmt = (
        select(Transaction, Asset.symbol)
        .outerjoin(Asset, Asset.id == Transaction.asset_id)
        .where(Transaction.portfolio_id == portfolio_id)
        .order_by(Transaction.trade_date, Transaction.sequence)
    )
    return [
        {
            "id": str(row.id),
            "trade_date": row.trade_date,
            "sequence": row.sequence,
            "type": row.type,
            "asset_id": row.asset_id,
            "symbol": symbol,
            "quantity": row.quantity,
            "price": row.price,
            "amount": row.amount,
            "fee": row.fee,
        }
        for row, symbol in db.execute(stmt).all()
    ]


def _symbols(ledger: list[dict[str, Any]]) -> set[str]:
    return {row["symbol"] for row in ledger if row["symbol"] is not None}


def _held_asset_ids(ledger: list[dict[str, Any]]) -> set[int]:
    return {row["asset_id"] for row in ledger if row["asset_id"] is not None}


def _held_prices(db: Session, ledger: list[dict[str, Any]], start: date, end: date) -> list[PriceRow]:
    """Giá của đúng các tài sản đã giữ, lọc theo asset_id (V2B1-QAC-2 F1).

    Đường v1 chỉ chạy khi mỗi mã trong sổ là một tài sản (xem analytics_v2.uses_v2_read), nên khóa theo symbol vẫn
    duy nhất. Tài sản cùng symbol ở sàn khác mà danh mục không giữ không được đọc, nên không gây duplicate_price_key.
    """
    return [
        PriceRow(symbol=row.symbol, session_date=row.session_date, close=row.close, source=row.source, is_simulated=row.is_simulated)
        for row in load_asset_prices(db, _held_asset_ids(ledger), start, end)
    ]


def _first_trade_date(ledger: list[dict[str, Any]]) -> date | None:
    return ledger[0]["trade_date"] if ledger else None


def _asset_metadata(db: Session, ledger: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Metadata của đúng các tài sản đã giữ (theo asset_id), không theo symbol (V2B1-QAC-2 F1)."""
    asset_ids = _held_asset_ids(ledger)
    if not asset_ids:
        return {}
    rows = db.execute(select(Asset.symbol, Asset.asset_type, Asset.sector).where(Asset.id.in_(asset_ids))).all()
    return {row.symbol: {"asset_type": row.asset_type, "sector": row.sector} for row in rows}


def _asset_listing(db: Session, ledger: list[dict[str, Any]]) -> dict[str, tuple[str, str]]:
    """(sàn MIC, tiền niêm yết) của đúng các tài sản đã giữ, theo symbol. Dùng cho chiều exchange và currency."""
    asset_ids = _held_asset_ids(ledger)
    if not asset_ids:
        return {}
    rows = db.execute(select(Asset.symbol, Asset.exchange, Asset.currency).where(Asset.id.in_(asset_ids))).all()
    return {row.symbol: (row.exchange, row.currency) for row in rows}


def _price_index(rows: list[PriceRow]) -> dict[tuple[str, date], PriceRow]:
    return {(row.symbol, row.session_date): row for row in rows}


def _engine_prices(rows: list[PriceRow]) -> list[dict[str, Any]]:
    return [{"symbol": row.symbol, "session_date": row.session_date, "close": row.close} for row in rows]


def _source_summary(used: set[tuple[str, date]], index: dict[tuple[str, date], PriceRow]) -> tuple[str | None, bool]:
    """price_source và is_simulated từ các dòng giá thực sự dùng. Không dùng giá nào thì (null, false)."""
    rows = [index[key] for key in used if key in index]
    if not rows:
        return None, False
    sources = {row.source for row in rows}
    source = next(iter(sources)) if len(sources) == 1 else "mixed"
    return source, any(row.is_simulated for row in rows)


def _missing(missing: tuple[Any, ...]) -> tuple[list[MissingPriceOut], int]:
    ordered = sorted(missing, key=lambda item: (item.date, item.symbol))
    listed = [MissingPriceOut(symbol=item.symbol, date=item.date) for item in ordered[:MISSING_PRICES_LIMIT]]
    return listed, len(ordered)


def _engine_call(function: Any, /, **kwargs: Any) -> Any:
    """Lỗi đầu vào của engine (miền số, khóa giá trùng) đổi thành 422, không để 500."""
    try:
        return function(**kwargs)
    except AccountingInputError as exc:
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[field_detail(exc.field, exc.code, exc.message)],
        ) from None


# ----------------------------------------------------------------- kỳ tính
def _shift_months(day: date, months: int) -> date:
    """Lùi số tháng dương lịch, kẹp về cuối tháng khi tháng đích ngắn hơn."""
    index = day.year * 12 + (day.month - 1) - months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def calendar_start(period: str, as_of: date) -> date:
    if period == "YTD":
        return date(as_of.year, 1, 1)
    return _shift_months(as_of, PERIOD_MONTHS[period])


def effective_start(period: str, as_of: date, first_trade: date | None) -> date:
    """start hiệu lực: ALL là ngày giao dịch đầu; kỳ khác là max(start theo lịch, ngày giao dịch đầu).

    Khi ngày giao dịch đầu sau as_of (hoặc không có giao dịch), start bị kẹp về as_of để start = end.
    """
    if period == "ALL":
        start = first_trade if first_trade is not None else as_of
    else:
        start = calendar_start(period, as_of)
        if first_trade is not None and first_trade > start:
            start = first_trade
    return min(start, as_of)


def _previous_session(sessions: list[date], start: date) -> date | None:
    index = bisect_left(sessions, start)
    return sessions[index - 1] if index > 0 else None


# ----------------------------------------------------------------- định giá
def valuation(db: Session, *, portfolio: Portfolio, as_of: str | None, now: datetime) -> ValuationOut:
    day = resolve_as_of(db, as_of, now=now)
    ledger = _ledger(db, portfolio.id)
    sessions = _sessions_through(day, now)
    rows = _held_prices(db, ledger, day, day)
    index = _price_index(rows)
    result = _engine_call(
        calculate_valuation,
        transactions=ledger,
        xnys_sessions=sessions,
        prices=_engine_prices(rows),
        as_of=day,
    )

    positions: list[ValuedPositionOut] = []
    used: set[tuple[str, date]] = set()
    for symbol, position in sorted(result.positions.items()):
        if position.quantity == 0:
            continue
        priced = position.valuation_close is not None
        if priced:
            used.add((symbol, result.as_of))
        positions.append(
            ValuedPositionOut(
                symbol=symbol,
                quantity=quantity_text(position.quantity),
                price=price_text(position.valuation_close) if priced else None,
                price_date=result.as_of if priced else None,
                market_value=money_or_none(position.market_value),
                cost_basis=money(position.cost_basis),
                unrealized_pnl=money_or_none(position.unrealized_pnl),
            )
        )

    price_source, is_simulated = _source_summary(used, index)
    missing, total = _missing(result.missing_prices)
    return ValuationOut(
        portfolio_id=str(portfolio.id),
        as_of=result.as_of,
        data_status=result.data_status,
        data_reason=result.data_reason,
        price_source=price_source,
        is_simulated=is_simulated,
        nav=money_or_none(result.nav),
        cash=money(result.cash),
        positions_value=money_or_none(result.positions_value),
        realized_pnl=money(result.realized_pnl),
        unrealized_pnl=money_or_none(result.unrealized_pnl),
        positions=positions,
        missing_prices=missing,
        missing_prices_total=total,
    )


# ----------------------------------------------------------------- hiệu suất
@dataclass(frozen=True, slots=True)
class PerformanceWindow:
    """Đầu vào đã dựng cho engine hiệu suất, dùng chung với API rủi ro (T14).

    Gồm đúng những gì engine đã nhận và kết quả thô, để lớp rủi ro không phải đọc lại sổ, giá và lịch.
    """

    period_code: str
    as_of: date
    ledger: list[dict[str, Any]]
    sessions: list[date]
    start: date
    baseline_day: date | None
    rows: list[PriceRow]
    index: dict[tuple[str, date], PriceRow]
    result: PerformanceResult
    used: set[tuple[str, date]]


def performance_window(
    db: Session, *, portfolio: Portfolio, period: str | None, as_of: str | None, now: datetime, since: date | None = None
) -> PerformanceWindow:
    """Chọn kỳ, đọc sổ và giá, gọi engine hiệu suất; trả cả đầu vào cho lớp rủi ro."""
    period_code = _period_code(period)
    day = resolve_as_of(db, as_of, now=now)
    ledger = _ledger(db, portfolio.id)
    sessions = _sessions_through(day, now)
    first_trade = _first_trade_date(ledger)
    start = effective_start(period_code, day, first_trade)
    if since is not None and first_trade is not None:
        # Kỳ tự chọn của báo cáo: mốc đầu là cuối phiên của ngày đầu kỳ, cùng ngày với "NAV đầu kỳ".
        anchor = resolve_as_of(db, since.isoformat(), now=now)
        if anchor > first_trade:
            start = next((item for item in sessions if anchor < item <= day), day)
    baseline_day = _previous_session(sessions, start)
    rows = _held_prices(db, ledger, baseline_day or start, day)
    index = _price_index(rows)
    engine_prices = _engine_prices(rows)

    result = _engine_call(
        calculate_performance,
        transactions=ledger,
        xnys_sessions=sessions,
        prices=engine_prices,
        period_start=start,
        period_end=day,
        as_of=day,
    )

    # Phiên có giá đã dùng: mã đang giữ tại phiên đó và có giá đóng cửa. Gồm phiên ngay trước kỳ (mẫu số đầu kỳ).
    used: set[tuple[str, date]] = set()
    scan = ([baseline_day] if baseline_day is not None else []) + [point.date for point in result.series]
    for session in scan:
        valued = _engine_call(
            calculate_valuation,
            transactions=ledger,
            xnys_sessions=sessions,
            prices=engine_prices,
            as_of=session,
        )
        for symbol, position in valued.positions.items():
            if position.quantity != 0 and position.valuation_close is not None:
                used.add((symbol, session))

    return PerformanceWindow(
        period_code=period_code,
        as_of=day,
        ledger=ledger,
        sessions=sessions,
        start=start,
        baseline_day=baseline_day,
        rows=rows,
        index=index,
        result=result,
        used=used,
    )


def performance(
    db: Session, *, portfolio: Portfolio, period: str | None, as_of: str | None, now: datetime, since: date | None = None
) -> PerformanceOut:
    window = performance_window(db, portfolio=portfolio, period=period, as_of=as_of, now=now, since=since)
    result = window.result
    period_code = window.period_code
    price_source, is_simulated = _source_summary(window.used, window.index)
    missing, total = _missing(result.missing_prices)
    baseline = None
    if result.baseline is not None:
        baseline = BaselineOut(date=result.baseline.date, nav=money_or_none(result.baseline.nav))
    twr = result.twr
    return PerformanceOut(
        portfolio_id=str(portfolio.id),
        as_of=result.as_of,
        period=PeriodOut(type=period_code, start=result.period_start, end=result.period_end),
        price_source=price_source,
        is_simulated=is_simulated,
        data_status=result.data_status,
        data_reason=result.data_reason,
        twr=MetricOut(
            value=percent_or_none(twr.value),
            status=twr.status,
            reason=twr.reason,
            observations=twr.observations,
        ),
        net_cash_flow_total=money(result.net_cash_flow_total),
        baseline=baseline,
        series=[
            SeriesPointOut(
                date=point.date,
                nav=money_or_none(point.nav),
                net_cash_flow=money(point.net_cash_flow),
                daily_return=percent_or_none(point.daily_return),
            )
            for point in result.series
        ],
        missing_prices=missing,
        missing_prices_total=total,
    )


# ----------------------------------------------------------------- phân bổ
@dataclass(frozen=True, slots=True)
class _RawItem:
    key: str
    label: str
    value: Decimal | None
    weight: Decimal | None


def _listing_items(by_symbol: Mapping[str, Any], nav: Decimal | None, key_of: dict[str, str]) -> list[_RawItem]:
    """Gộp vị thế theo sàn hoặc tiền tệ niêm yết. Một mã thiếu giá làm nhóm có value null, không điền 0."""
    groups: dict[str, list[Decimal | None]] = defaultdict(list)
    for symbol, item in by_symbol.items():
        groups[key_of[symbol]].append(item.value)
    raw: list[_RawItem] = []
    for key, values in sorted(groups.items()):
        total = None if any(value is None for value in values) else sum((value for value in values if value is not None), Decimal("0"))
        weight = None if total is None or nav is None or nav == 0 else total / nav
        raw.append(_RawItem(key=key, label=key, value=total, weight=weight))
    return raw


def _sorted_items(raw: list[_RawItem]) -> list[AllocationItemOut]:
    """value giảm dần, hòa thì key tăng dần. Mục thiếu giá (value null) xếp sau, theo key."""
    ordered = sorted(raw, key=lambda item: (item.value is None, -(item.value or Decimal("0")), item.key))
    return [
        AllocationItemOut(key=item.key, label=item.label, value=money_or_none(item.value), weight=WeightOut(value=percent_or_none(item.weight)))
        for item in ordered
    ]


def allocation(db: Session, *, portfolio: Portfolio, dimension: str, as_of: str | None, now: datetime) -> AllocationOut:
    dimension = check_dimension(dimension)
    day = resolve_as_of(db, as_of, now=now)
    ledger = _ledger(db, portfolio.id)
    sessions = _sessions_through(day, now)
    rows = _held_prices(db, ledger, day, day)
    index = _price_index(rows)
    result = _engine_call(
        calculate_allocation,
        transactions=ledger,
        xnys_sessions=sessions,
        prices=_engine_prices(rows),
        assets=_asset_metadata(db, ledger),
        as_of=day,
    )

    if dimension == "symbol":
        raw = [
            _RawItem(key=symbol, label=symbol, value=item.value, weight=item.weight)
            for symbol, item in result.by_symbol.items()
        ]
    elif dimension in LISTING_DIMENSIONS:
        position = 0 if dimension == "exchange" else 1
        listing = _asset_listing(db, ledger)
        raw = _listing_items(result.by_symbol, result.nav, {symbol: pair[position] for symbol, pair in listing.items()})
    elif dimension == "asset_type":
        raw = [
            _RawItem(key=item.key, label=ASSET_TYPE_LABELS.get(item.key, item.key), value=item.value, weight=item.weight)
            for item in result.by_asset_type.values()
        ]
    else:
        raw = [
            _RawItem(
                key=item.key,
                label=UNCLASSIFIED_LABEL if item.key == UNCLASSIFIED_KEY else item.key,
                value=item.value,
                weight=item.weight,
            )
            for item in result.by_sector.values()
        ]

    # Mã thiếu giá có value null, nên mã đã dùng giá là mã có value khác null (engine chỉ có value khi đã định giá).
    used = {(symbol, day) for symbol, item in result.by_symbol.items() if item.value is not None}
    price_source, is_simulated = _source_summary(used, index)
    missing, total = _missing(result.missing_prices)
    return AllocationOut(
        portfolio_id=str(portfolio.id),
        as_of=result.as_of,
        dimension=dimension,
        price_source=price_source,
        is_simulated=is_simulated,
        data_status=result.data_status,
        data_reason=result.data_reason,
        nav=money_or_none(result.nav),
        items=_sorted_items(raw),
        cash=CashOut(value=money(result.cash), weight=WeightOut(value=percent_or_none(result.cash_weight))),
        missing_prices=missing,
        missing_prices_total=total,
    )


# ----------------------------------------------------------------- trạng thái giá (không theo danh mục)
def _utc_z(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def price_status(db: Session, *, now: datetime) -> PriceStatusOut:
    today = new_york_today(now)
    sessions = _sessions_through(today - timedelta(days=1), now)
    expected = sessions[-1] if sessions else today

    latest = latest_price_session(db)
    if latest is None:
        source: str | None = None
        is_stale = True
    else:
        sources = sources_at(db, latest)
        source = None if not sources else (sources[0] if len(sources) == 1 else "mixed")
        is_stale = latest < expected

    run = last_sync_run(db)
    last_sync = None
    if run is not None:
        last_sync = LastSyncOut(
            status=run.status,
            finished_at=_utc_z(run.finished_at) if run.finished_at is not None else None,
        )
    return PriceStatusOut(
        latest_session_date=latest,
        expected_session_date=expected,
        is_stale=is_stale,
        price_source=source,
        last_sync=last_sync,
    )


# ----------------------------------------------------------------- phần dùng chung với API rủi ro (T14)
# Lớp rủi ro dựng đầu vào bằng đúng các bước của T11, nên các bước đó được lộ tên công khai thay vì chép lại.
period_code = _period_code
sessions_through = _sessions_through
symbols_of = _symbols
asset_metadata = _asset_metadata
price_index = _price_index
engine_prices = _engine_prices
source_summary = _source_summary
limit_missing = _missing
engine_call = _engine_call
