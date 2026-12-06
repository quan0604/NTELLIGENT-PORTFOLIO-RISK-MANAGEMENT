"""Giao dịch giấy (V2B3 · E8, FX-6): đặt lệnh, khớp lệnh theo phiên và bảng xếp hạng nhóm.

Lớp dịch vụ này đọc và ghi cơ sở dữ liệu, còn toán khớp lệnh, NAV, TWR, MDD và xếp hạng nằm trong
`app.analytics.paper_matching` (hàm thuần). Mỗi lệnh khớp ghi đúng một giao dịch `source='paper'`, liên kết qua
`paper_orders.transaction_id`. Chạy khớp lệnh giữ khóa advisory để hai lượt chạy không ghi sổ trùng.

Mốc cutoff theo sàn (PAPER_CUTOFF_CLOSE) là mốc mô phỏng FX-6; cần DO xác nhận trước khi dùng cho sàn thật.
"""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.analytics.fees_vn import FeeSchedule, FeeScheduleNotFound, select_schedule
from app.analytics.paper_matching import (
    Cutoff,
    Fill,
    OrderIn,
    PriceRule,
    Standing,
    TickBand,
    UserState,
    cutoff_rule,
    match,
    nav_series,
    performance,
    rank,
    to_api_money,
    to_api_percent,
)
from app.core.errors import ApiError, field_detail
from app.db.models import (
    Asset,
    JobRun,
    PaperGroup,
    PaperGroupMember,
    PaperOrder,
    PriceHistory,
    PriceRuleSet,
    PriceTickBand,
    Portfolio,
    Transaction,
)
from app.services import audit
from app.services import portfolio as portfolio_service
from app.services.assets import TRADABLE, is_tradable
from app.services.markets import get_exchange, list_fee_schedules, list_sessions

PAPER_EXCHANGE = "XSTC"
PAPER_CUTOFF_CLOSE: dict[str, time] = {PAPER_EXCHANGE: time(14, 45)}
ORDER_SIDES = ("buy", "sell")
QUANTITY_PATTERN = re.compile(r"^[0-9]+(\.[0-9]{1,6})?$")
ADVISORY_KEY = "iprm:match-paper-orders"
REJECT_NOT_TRADABLE = "unknown_asset"
# Loại tài sản có quy tắc giá XSTC (migration 0010). Tài sản khác của sàn giấy giữ hành vi cũ, không kiểm bước giá.
PRICE_RULE_ASSET_TYPES = ("stock", "etf")
# Lùi đủ để lấy được phiên trước ngày khớp đầu tiên (giá tham chiếu, QĐ 22 Điều 33 khoản 2).
REFERENCE_LOOKBACK_DAYS = 14


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=[field_detail(field, code, message)])


def _exchange_context(db: Session, mic: str) -> tuple[Cutoff, str]:
    if mic not in PAPER_CUTOFF_CLOSE:
        raise _invalid("asset_id", "unsupported_exchange", "Sàn này chưa có cutoff giao dịch giấy.")
    exchange = get_exchange(db, mic)
    if exchange is None:
        raise _invalid("asset_id", "unsupported_exchange", "Sàn không tồn tại trong danh mục.")
    return Cutoff(timezone=ZoneInfo(exchange.timezone), close=PAPER_CUTOFF_CLOSE[mic]), exchange.calendar_id


def owned_paper_portfolio(db: Session, *, user_id: uuid.UUID, portfolio_id: str) -> tuple[Portfolio, PaperGroup]:
    """Danh mục giấy của người gọi. Người ngoài và danh mục không phải giấy đều nhận 404."""
    portfolio = portfolio_service.get_portfolio(db, user_id=user_id, portfolio_id=portfolio_id)
    if portfolio.kind != "paper" or portfolio.paper_group_id is None:
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.")
    group = db.get(PaperGroup, portfolio.paper_group_id)
    if group is None:
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.")
    return portfolio, group


def create_order(
    db: Session,
    *,
    user_id: uuid.UUID,
    portfolio_id: str,
    asset_id: str,
    side: str,
    quantity: str,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> PaperOrder:
    """Ghi nhận lệnh giấy. Lệnh sai lô được ghi `rejected/invalid_lot_size` ngay; còn lại chờ khớp lệnh."""
    portfolio, group = owned_paper_portfolio(db, user_id=user_id, portfolio_id=portfolio_id)
    try:
        asset_key = int(asset_id)
    except (TypeError, ValueError):
        raise _invalid("asset_id", "invalid_format", "asset_id phải là mã số của mã chứng khoán.") from None
    asset = db.get(Asset, asset_key)
    if not is_tradable(asset):
        raise _invalid("asset_id", "unknown_asset", "Mã chứng khoán không tồn tại hoặc đã ngừng giao dịch.")
    cutoff, _calendar = _exchange_context(db, asset.exchange)
    if side not in ORDER_SIDES:
        raise _invalid("side", "invalid_side", "side phải là buy hoặc sell.")
    if not isinstance(quantity, str) or not QUANTITY_PATTERN.fullmatch(quantity):
        raise _invalid("quantity", "invalid_quantity", "quantity phải là số dương tối đa 6 chữ số thập phân.")
    try:
        qty = Decimal(quantity)
    except InvalidOperation:
        raise _invalid("quantity", "invalid_quantity", "quantity phải là số dương tối đa 6 chữ số thập phân.") from None
    if qty <= 0:
        raise _invalid("quantity", "invalid_quantity", "quantity phải là số dương tối đa 6 chữ số thập phân.")
    local_date = now.astimezone(cutoff.timezone).date()
    if local_date > group.end_date:
        raise _invalid("portfolio_id", "group_ended", "Nhóm đã kết thúc, không nhận lệnh mới.")

    status = "pending"
    reject_reason: str | None = None
    if qty % Decimal(asset.lot_size) != 0:
        status = "rejected"
        reject_reason = "invalid_lot_size"
    order = PaperOrder(
        portfolio_id=portfolio.id,
        asset_id=asset.id,
        side=side,
        quantity=qty,
        order_date=local_date,
        status=status,
        reject_reason=reject_reason,
        order_time=now,
    )
    db.add(order)
    db.flush()
    audit.record(
        db,
        action="paper_order.created",
        now=now,
        actor_user_id=user_id,
        entity_type="paper_order",
        entity_id=str(order.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    db.refresh(order)
    return order


def list_orders(db: Session, *, portfolio: Portfolio) -> list[PaperOrder]:
    return list(db.scalars(select(PaperOrder).where(PaperOrder.portfolio_id == portfolio.id).order_by(PaperOrder.id)))


def order_out(db: Session, order: PaperOrder) -> dict[str, Any]:
    asset = db.get(Asset, order.asset_id)
    portfolio = db.get(Portfolio, order.portfolio_id)
    currency = portfolio.base_currency if portfolio else "VND"
    cutoff, calendar_id = _exchange_context(db, asset.exchange if asset else PAPER_EXCHANGE)
    sessions = [row.session_date for row in list_sessions(db, calendar_id=calendar_id, start=order.order_date,
                                                           end=order.order_date)]
    local = order.order_time.astimezone(cutoff.timezone)
    return {
        "id": str(order.id),
        "portfolio_id": str(order.portfolio_id),
        "asset_id": str(order.asset_id),
        "side": order.side,
        "quantity": format(order.quantity.normalize(), "f"),
        "order_date": order.order_date.isoformat(),
        "order_time": local.isoformat(),
        "timezone": str(cutoff.timezone),
        "close_time": cutoff.close.strftime("%H:%M"),
        "cutoff_rule": cutoff_rule(order.order_time, sessions, cutoff),
        "status": order.status,
        "fill_session": order.fill_session.isoformat() if order.fill_session else None,
        "fill_price": to_api_money(order.fill_price, currency) if order.fill_price is not None else None,
        "reject_reason": order.reject_reason,
        "transaction_id": str(order.transaction_id) if order.transaction_id else None,
    }


def _ledger_state(db: Session, portfolio_id: uuid.UUID, as_of: date | None = None) -> UserState:
    """Tiền và vị thế của danh mục giấy, dựng lại từ sổ. Vốn ban đầu là dòng deposit.

    Có `as_of` thì chỉ tính các dòng có trade_date <= as_of (tiền và vị thế tại ngày đó).
    """
    stmt = select(Transaction).where(Transaction.portfolio_id == portfolio_id)
    if as_of is not None:
        stmt = stmt.where(Transaction.trade_date <= as_of)
    rows = db.scalars(stmt.order_by(Transaction.sequence))
    cash = Decimal("0")
    positions: dict[str, Decimal] = {}
    for row in rows:
        if row.type == "deposit":
            cash += row.amount or Decimal("0")
        elif row.type == "buy":
            gross = (row.quantity or Decimal("0")) * (row.price or Decimal("0"))
            cash -= gross + row.fee
            positions[str(row.asset_id)] = positions.get(str(row.asset_id), Decimal("0")) + (row.quantity or Decimal("0"))
        elif row.type == "sell":
            gross = (row.quantity or Decimal("0")) * (row.price or Decimal("0"))
            cash += gross - row.fee - row.tax
            positions[str(row.asset_id)] = positions.get(str(row.asset_id), Decimal("0")) - (row.quantity or Decimal("0"))
    return UserState(cash=cash, positions=positions)


def _fee_for(db: Session, as_of: date) -> FeeSchedule:
    rows = list_fee_schedules(db, exchange=PAPER_EXCHANGE)
    schedules = [
        FeeSchedule(
            exchange_mic=row.exchange_mic,
            broker_code=row.broker_code,
            buy_rate=row.buy_fee_rate,
            sell_rate=row.sell_fee_rate,
            min_fee=row.min_fee,
            sell_tax_rate=row.sell_tax_rate,
            effective_from=row.effective_from,
        )
        for row in rows
    ]
    try:
        return select_schedule(schedules, as_of, exchange_mic=PAPER_EXCHANGE)
    except FeeScheduleNotFound:
        return FeeSchedule(PAPER_EXCHANGE, "NONE", Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), as_of)


def _closes(db: Session, asset_ids: set[int], start: date, end: date) -> dict[tuple[str, date], Decimal]:
    if not asset_ids:
        return {}
    rows = db.execute(
        select(PriceHistory.asset_id, PriceHistory.session_date, PriceHistory.close).where(
            PriceHistory.asset_id.in_(asset_ids),
            PriceHistory.session_date >= start,
            PriceHistory.session_date <= end,
        )
    )
    return {(str(asset_id), session): close for asset_id, session, close in rows}


def _price_rules_for(db: Session, assets: dict[int, Asset]) -> dict[str, list[PriceRule]]:
    """Quy tắc giá cho cổ phiếu và ETF của sàn giấy, theo khóa là id tài sản dạng chuỗi. Tài sản khác không có
    khóa trong kết quả, nên khớp lệnh không kiểm bước giá cho chúng."""
    checked = {
        asset_id: asset
        for asset_id, asset in assets.items()
        if asset.exchange == PAPER_EXCHANGE and asset.asset_type in PRICE_RULE_ASSET_TYPES
    }
    if not checked:
        return {}
    sets = list(
        db.scalars(
            select(PriceRuleSet).where(
                PriceRuleSet.exchange_mic == PAPER_EXCHANGE,
                PriceRuleSet.session_kind == "regular",
                PriceRuleSet.asset_type.in_(PRICE_RULE_ASSET_TYPES),
            )
        )
    )
    bands_by_set: dict[int, list[TickBand]] = defaultdict(list)
    for band in db.scalars(
        select(PriceTickBand).where(PriceTickBand.rule_set_id.in_({row.id for row in sets})).order_by(
            PriceTickBand.rule_set_id, PriceTickBand.min_price
        )
    ):
        bands_by_set[band.rule_set_id].append(TickBand(min_price=band.min_price, tick=band.tick))
    by_type: dict[str, list[PriceRule]] = defaultdict(list)
    for row in sets:
        by_type[row.asset_type].append(
            PriceRule(
                asset_type=row.asset_type,
                lot_size=row.lot_size,
                band_pct=row.band_pct,
                bands=tuple(bands_by_set[row.id]),
                effective_from=row.effective_from,
                effective_to=row.effective_to,
            )
        )
    return {str(asset_id): list(by_type.get(asset.asset_type, [])) for asset_id, asset in checked.items()}


def match_pending_orders(db: Session, *, as_of: date, now: datetime) -> dict[str, Any]:
    """Khớp các lệnh chờ có phiên mục tiêu không sau `as_of`. Chạy lặp không ghi trùng: lệnh đã quyết định bị bỏ qua."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": ADVISORY_KEY})
    _cutoff, calendar_id = _exchange_context(db, PAPER_EXCHANGE)
    snapped = list_sessions(db, calendar_id=calendar_id, start=date(2015, 1, 1), end=as_of)
    if not snapped:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[field_detail("as_of", "out_of_range", "Không có phiên nào để khớp lệnh.")])
    as_of = snapped[-1].session_date
    pending = list(
        db.scalars(select(PaperOrder).where(PaperOrder.status == "pending").order_by(PaperOrder.id))
    )
    summary: dict[str, Any] = {"as_of": as_of.isoformat(), "pending_seen": len(pending), "filled": 0, "rejected": 0,
                               "still_pending": 0}
    # Lệnh chờ trỏ tới chỉ số tham chiếu (đặt trước khi chặn lúc đặt lệnh) không bao giờ thành giao dịch.
    blocked = set(
        db.scalars(select(Asset.id).where(Asset.id.in_({order.asset_id for order in pending}), ~TRADABLE))
    )
    for order in [item for item in pending if item.asset_id in blocked]:
        order.status = "rejected"
        order.reject_reason = REJECT_NOT_TRADABLE
        summary["rejected"] += 1
    pending = [item for item in pending if item.asset_id not in blocked]
    if pending:
        cutoff, calendar_id = _exchange_context(db, PAPER_EXCHANGE)
        start = min(order.order_date for order in pending) - timedelta(days=REFERENCE_LOOKBACK_DAYS)
        sessions = [row.session_date for row in list_sessions(db, calendar_id=calendar_id, start=start, end=as_of)]
        asset_ids = {order.asset_id for order in pending}
        assets = {asset.id: asset for asset in db.scalars(select(Asset).where(Asset.id.in_(asset_ids)))}
        closes = _closes(db, asset_ids, start, as_of)
        price_rules = _price_rules_for(db, assets)
        fee = _fee_for(db, as_of)
        portfolio_ids = {order.portfolio_id for order in pending}
        portfolios = {p.id: p for p in db.scalars(select(Portfolio).where(Portfolio.id.in_(portfolio_ids)))}
        states = {str(pid): _ledger_state(db, pid, as_of=as_of) for pid in portfolio_ids}
        orders = [
            OrderIn(
                order_id=str(order.id),
                user=str(order.portfolio_id),
                asset=str(order.asset_id),
                side=order.side,
                quantity=order.quantity,
                placed_at=order.order_time,
                seq=order.id,
            )
            for order in pending
        ]
        result = match(
            orders,
            sessions=sessions,
            closes=closes,
            lot_size={str(aid): assets[aid].lot_size for aid in asset_ids},
            fee=fee,
            cutoff=cutoff,
            start_cash=Decimal("0"),
            as_of=as_of,
            states=states,
            price_rules=price_rules,
        )
        by_id = {str(order.id): order for order in pending}
        sequence = {pid: portfolios[pid].last_sequence for pid in portfolio_ids}
        ordered = sorted(
            result.fills,
            key=lambda fill: (fill.fill_session or date.max, by_id[fill.order_id].order_time, by_id[fill.order_id].id),
        )
        for fill in ordered:
            order = by_id[fill.order_id]
            if fill.status == "filled":
                sequence[order.portfolio_id] += 1
                tx = Transaction(
                    id=uuid.uuid4(),
                    portfolio_id=order.portfolio_id,
                    sequence=sequence[order.portfolio_id],
                    trade_date=fill.fill_session,
                    type=order.side,
                    asset_id=order.asset_id,
                    quantity=fill.quantity,
                    price=fill.fill_price,
                    fee=fill.fee,
                    tax=fill.tax,
                    currency=portfolios[order.portfolio_id].base_currency,
                    note="Khớp lệnh giấy",
                    created_by=portfolios[order.portfolio_id].user_id,
                    created_at=now,
                    source="paper",
                )
                db.add(tx)
                db.flush()
                order.status = "filled"
                order.fill_session = fill.fill_session
                order.fill_price = fill.fill_price
                order.transaction_id = tx.id
                summary["filled"] += 1
            elif fill.status == "rejected":
                order.status = "rejected"
                order.reject_reason = fill.reason
                order.fill_session = None
                summary["rejected"] += 1
            else:
                summary["still_pending"] += 1
        for pid, last in sequence.items():
            portfolios[pid].last_sequence = last
    db.add(
        JobRun(
            job="match-paper-orders",
            as_of=as_of,
            started_at=now,
            finished_at=now,
            status="success",
            detail=summary,
        )
    )
    db.commit()
    return summary


def leaderboard(db: Session, *, group: PaperGroup, as_of: date, now: datetime) -> dict[str, Any]:
    """Bảng xếp hạng nhóm. Chỉ tính các thành viên; mỗi thành viên hiện nhãn A, B, C... theo thứ tự tham gia."""
    cutoff, calendar_id = _exchange_context(db, PAPER_EXCHANGE)
    sessions = [row.session_date for row in list_sessions(db, calendar_id=calendar_id, start=group.start_date,
                                                           end=as_of)]
    members = list(
        db.scalars(
            select(PaperGroupMember).where(PaperGroupMember.group_id == group.id).order_by(
                PaperGroupMember.joined_at, PaperGroupMember.user_id
            )
        )
    )
    if not members or not sessions:
        return {"group_id": str(group.id), "as_of": as_of.isoformat(), "items": []}
    first = sessions[0]
    orders_by_portfolio: dict[uuid.UUID, list[PaperOrder]] = defaultdict(list)
    portfolio_ids = [m.portfolio_id for m in members]
    for order in db.scalars(select(PaperOrder).where(PaperOrder.portfolio_id.in_(portfolio_ids))):
        orders_by_portfolio[order.portfolio_id].append(order)
    asset_ids = {o.asset_id for orders in orders_by_portfolio.values() for o in orders}
    closes = _closes(db, asset_ids, first, as_of)
    standings: list[Standing] = []
    for member in members:
        ledger = list(
            db.scalars(select(Transaction).where(Transaction.portfolio_id == member.portfolio_id).order_by(Transaction.sequence))
        )
        start_cash = next((row.amount for row in ledger if row.type == "deposit"), Decimal("0")) or Decimal("0")
        fills = [
            Fill(
                order_id=str(row.id),
                user=str(member.portfolio_id),
                asset=str(row.asset_id),
                side=row.type,
                quantity=row.quantity or Decimal("0"),
                status="filled",
                target_session=row.trade_date,
                fill_session=row.trade_date,
                fill_price=row.price,
                fee=row.fee,
                tax=row.tax,
            )
            for row in ledger
            if row.type in ("buy", "sell") and row.source == "paper"
        ]
        navs = nav_series(
            sessions=sessions,
            closes=closes,
            fills=fills,
            start_cash=start_cash,
            start_session=first,
            as_of=as_of,
        )
        twr, mdd = performance(navs)
        standings.append(Standing(str(member.user_id), twr, mdd, len(fills), member.joined_at))
    labels = {str(m.user_id): _label(index) for index, m in enumerate(members)}
    items = []
    for position, item in rank(standings):
        items.append(
            {
                "rank": position,
                "display_name": labels[item.user],
                "twr": to_api_percent(item.twr),
                "mdd": to_api_percent(item.mdd),
                "trades": item.trades,
                "unit": "percent",
            }
        )
    return {"group_id": str(group.id), "as_of": as_of.isoformat(), "items": items}


def _label(index: int) -> str:
    return chr(ord("A") + index) if index < 26 else f"M{index + 1}"


AS_OF_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
MIN_AS_OF = date(2015, 1, 1)


def local_today(db: Session, now: datetime) -> date:
    """Ngày hôm nay theo múi giờ của sàn giấy (XSTC), không dùng ngày UTC."""
    cutoff, _calendar_id = _exchange_context(db, PAPER_EXCHANGE)
    return now.astimezone(cutoff.timezone).date()


def resolve_as_of(db: Session, *, raw: str | None, today: date) -> date:
    """Ngày chốt theo hợp đồng AsOf: bỏ trống là hôm nay; ngày không phải phiên thì lùi về phiên trước đó."""
    if raw is None:
        target = today
    else:
        if not AS_OF_PATTERN.fullmatch(raw):
            raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                           details=[field_detail("as_of", "invalid_format", "as_of phải có dạng YYYY-MM-DD.")])
        try:
            target = date.fromisoformat(raw)
        except ValueError:
            raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                           details=[field_detail("as_of", "invalid_format", "as_of phải có dạng YYYY-MM-DD.")]) from None
    if target > today:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[field_detail("as_of", "in_future", "as_of không được sau hôm nay.")])
    if target < MIN_AS_OF:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[field_detail("as_of", "out_of_range", "as_of không được trước 2015-01-01.")])
    _cutoff, calendar_id = _exchange_context(db, PAPER_EXCHANGE)
    rows = list_sessions(db, calendar_id=calendar_id, start=MIN_AS_OF, end=target)
    if not rows:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[field_detail("as_of", "out_of_range", "Không có phiên nào để lùi về.")])
    return rows[-1].session_date
