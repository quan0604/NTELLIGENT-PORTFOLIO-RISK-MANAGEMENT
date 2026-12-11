"""Thử trước khi mua (v3): tính danh mục trước và sau một lệnh giả định, hoàn toàn trong bộ nhớ.

Lệnh giả định chỉ là một Event thêm vào danh sách sự kiện của bản chép sổ. Không đi qua create_transaction_v2,
không commit, không ghi audit. Số dư, phí, thuế và lịch phiên do engine sổ v2 tính, như khi ghi thật.

Quy ước:
- Ngày tính (as_of) là phiên giá mới nhất, hoặc ngày giao dịch gần nhất nếu có giao dịch muộn hơn.
- Lệnh giả định đặt vào phiên gần nhất của sàn của mã, không sau ngày tính (engine chỉ nhận phiên hợp lệ).
- Giá không nhập thì lấy giá đóng gần nhất không sau ngày tính. Không có giá thì 422 price_unavailable.
- Sector là ngành của mã được thử. Tỷ trọng ngành đo nhóm ngành đó trên NAV.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.multicurrency import Book, Event, MissingFxError, MultiCcyInputError, Valuation, Violation
from app.analytics.what_if import aligned_returns, weighted_volatility
from app.db.models import Asset, Portfolio, Transaction
from app.schemas.what_if import WhatIfRequest, WhatIfResult, WhatIfSnapshot
from app.services import analytics as analytics_service
from app.services import analytics_v2, portfolio_v2
from app.services.assets import is_tradable
from app.services.market import load_bars

ZERO = Decimal(0)
PERCENT = Decimal("0.01")
PriceMap = dict[tuple[str, date], Decimal]


def _percent(part: Decimal | None, nav: Decimal | None) -> str | None:
    if part is None or nav is None or nav <= ZERO:
        return None
    return format((part / nav * 100).quantize(PERCENT, rounding=ROUND_HALF_UP), "f")


def _volatility(value: Valuation, prices: PriceMap, day: date) -> str | None:
    """Biến động theo tỷ trọng hiện có. Dùng cùng chuỗi giá với định giá, không tải lại lịch sử từng mã."""
    if value.nav is None or value.nav <= ZERO:
        return None
    weights: dict[str, Decimal] = {}
    for key, position in value.positions.items():
        market = position["market_value_base"]
        if market is None:
            return None
        weights[key] = market / value.nav
    history = analytics_v2._history(prices)
    closes = {key: {d: close for d, close in history.get(key, []) if d <= day} for key in weights}
    result = weighted_volatility(aligned_returns(closes), weights)
    return None if result is None else format(result, "f")


def _snapshot(ledger: analytics_v2._Ledger, book: Book, prices: PriceMap, day: date, key: str, sector: str) -> WhatIfSnapshot:
    value = book.valuate(day, prices)
    held = value.positions[key]["market_value_base"] if key in value.positions else ZERO
    groups = analytics_v2._group_values(ledger, value, "sector")
    sector_value = groups[sector][1] if sector in groups else ZERO
    return WhatIfSnapshot(
        nav=analytics_v2.amount_or_none(value.nav, ledger.base),
        cash=analytics_v2.amount_or_none(analytics_v2._cash_base_total(ledger, value, day), ledger.base),
        asset_weight=_percent(held, value.nav),
        sector_weight=_percent(sector_value, value.nav),
        volatility=_volatility(value, prices, day),
    )


def preview(db: Session, *, portfolio: Portfolio, body: WhatIfRequest, now: datetime) -> WhatIfResult:
    asset = db.get(Asset, int(body.asset_id))
    if not is_tradable(asset):
        raise portfolio_v2._invalid("asset_id", "unknown_asset", "Tài sản không có trong danh mục.")
    quantity = Decimal(body.quantity)
    if quantity <= ZERO:
        raise portfolio_v2._invalid("quantity", "out_of_range", "Số lượng phải lớn hơn 0.")

    rows = db.scalars(
        select(Transaction)
        .where(Transaction.portfolio_id == portfolio.id)
        .order_by(Transaction.trade_date, Transaction.sequence)
    )
    existing = [portfolio_v2._event_of(row) for row in rows]
    as_of = analytics_service.resolve_as_of(db, None, now=now)
    day = max([as_of, *(event.trade_date for event in existing)])

    if body.price is not None:
        price = Decimal(body.price)
    else:
        bars = [bar for bar in load_bars(db, asset.id) if bar.day <= day]
        if not bars:
            raise portfolio_v2._invalid("price", "price_unavailable", "Mã chưa có giá, hãy nhập giá.")
        price = bars[-1].close

    key = portfolio_v2.engine_key(asset.id)
    sequence = max((event.sequence for event in existing), default=0) + 1
    candidate = Event(
        sequence=sequence, trade_date=day, type=body.side, symbol=key, quantity=quantity, price=price, candidate=True
    )
    book, assets = portfolio_v2._build_book(
        db, base_currency=portfolio.base_currency, events=[*existing, candidate], through=day, now=now
    )
    sessions = sorted(session for session in book.sessions[asset.exchange] if session <= day)
    if not sessions:
        raise portfolio_v2._invalid("trade_date", "out_of_range", "Mã chưa có phiên giao dịch trước hoặc vào ngày tính.")
    trade = replace(candidate, trade_date=sessions[-1])

    ledger = analytics_v2._Ledger(
        base=portfolio.base_currency,
        events=(*existing, trade),
        assets=assets,
        listings=dict(book.listings),
        fee_schedules=tuple(book.fee_schedules),
        rates=tuple(book.rates),
        sessions=dict(book.sessions),
    )
    sector = asset.sector or analytics_service.UNCLASSIFIED_KEY
    try:
        prices, index = analytics_v2._prices(db, ledger, analytics_v2.CARRY_FLOOR, day)
        analytics_v2._fill_carry(ledger, analytics_v2.UNION_CALENDAR, [day], prices, index)
        if (key, day) not in prices:
            raise portfolio_v2._invalid("asset_id", "price_unavailable", "Mã chưa có giá tại ngày tính.")
        before_ledger = replace(ledger, events=tuple(existing))
        before = _snapshot(before_ledger, before_ledger.book_on(day), prices, day, key, sector)
        after_book = ledger.book_on(day)
        after = _snapshot(ledger, after_book, prices, day, key, sector)
    except Violation as exc:
        raise portfolio_v2._violation_error(exc, assets) from None
    except MultiCcyInputError as exc:
        raise portfolio_v2._engine_input_error(exc) from None
    except MissingFxError as exc:
        raise portfolio_v2._missing_fx_error(exc) from None

    applied = next(
        row for row in after_book.applied if row.sequence == sequence and row.trade_date == trade.trade_date
    )
    return WhatIfResult(
        as_of=day,
        trade_date=trade.trade_date,
        currency=portfolio.base_currency,
        symbol=asset.symbol,
        price_currency=asset.currency,
        price_used=analytics_service.price_text(price),
        estimated_fee=analytics_v2.amount_text(applied.fee, asset.currency),
        estimated_tax=analytics_v2.amount_text(applied.tax, asset.currency),
        before=before,
        after=after,
    )
