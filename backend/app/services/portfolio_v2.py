"""Ghi giao dịch v2 (T26, LĐ-V2-01…03): dựng sổ từ DB, kiểm bằng engine app.analytics.multicurrency rồi ghi row.

Nguyên tắc:
- Engine là nguồn sự thật cho số dư, phí, thuế và số tiền đích. Service chỉ chuyển ORM sang kiểu engine, gọi
  engine, rồi ghi kết quả đã làm tròn một lần (phí, thuế, số tiền đích) vào dòng giao dịch.
- Engine nhận khóa nội bộ `asset:<id>` thay cho symbol, nên cùng một mã ở hai sàn không đụng nhau. Khi trả lỗi,
  khóa được đổi lại thành symbol thật.
- Thiếu số dư: 409 với details[0] có currency và shortfall đúng số chữ số của đồng tiền.
- Thiếu tỷ giá khi ghi: 422 validation_error, mã chi tiết `missing_fx`, kèm cặp và ngày trong message.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.analytics.fees_vn import FeeSchedule as EngineFeeSchedule
from app.analytics.fees_vn import round_api
from app.analytics.fx_convert import FxRate as EngineFxRate
from app.analytics.multicurrency import Book, Event, Listing, MissingFxError, MultiCcyInputError, Violation
from app.core.errors import ApiError, field_detail
from app.db.models import Asset, Exchange, FeeSchedule, FxRate, Portfolio, Transaction, TradingCalendar
from app.schemas.markets import fmt_rate
from app.schemas.transaction_v2 import TransactionCreateV2, TransactionV2
from app.services import audit
from app.services.assets import is_tradable
from app.services.calendar import CalendarRangeError, xnys_sessions_through
from app.services.transactions import CreateResult, _check_idempotency_key, _price, _quantity, _replay_or_conflict

VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
NOT_FOUND_MESSAGE = "Không tìm thấy tài nguyên."
NYSE_CALENDAR = "XNYS"
ZERO = Decimal("0")
CASH_TYPES = frozenset({"deposit", "withdrawal", "fee", "dividend"})
_FIELDS = ("asset_id", "currency", "quantity", "price", "amount", "fee", "tax", "fx_from", "fx_to", "fx_rate")
# Trường bắt buộc và trường được phép theo loại. Trường khác gửi lên bị từ chối với code `not_allowed`.
_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "deposit": (frozenset({"currency", "amount"}), frozenset({"currency", "amount"})),
    "withdrawal": (frozenset({"currency", "amount"}), frozenset({"currency", "amount"})),
    "fee": (frozenset({"currency", "amount"}), frozenset({"currency", "amount"})),
    "dividend": (frozenset({"currency", "amount"}), frozenset({"currency", "amount"})),
    "buy": (frozenset({"asset_id", "quantity", "price"}), frozenset({"asset_id", "quantity", "price", "fee"})),
    "sell": (
        frozenset({"asset_id", "quantity", "price"}),
        frozenset({"asset_id", "quantity", "price", "fee", "tax"}),
    ),
    "stock_dividend": (frozenset({"asset_id", "quantity"}), frozenset({"asset_id", "quantity"})),
    "fx_exchange": (
        frozenset({"fx_from", "fx_to", "amount", "fx_rate"}),
        frozenset({"fx_from", "fx_to", "amount", "fx_rate", "fee"}),
    ),
}


def engine_key(asset_id: int) -> str:
    return f"asset:{asset_id}"


def asset_id_of(key: str) -> int:
    return int(key.split(":", 1)[1])


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[field_detail(field, code, message)])


def _dec(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _money(value: Decimal, currency: str) -> str:
    """Tiền theo đồng tiền: VND 0 chữ số, USD 2 chữ số, ROUND_HALF_UP một lần ở biên."""
    return format(round_api(value, currency), "f")


def _fingerprint(body: TransactionCreateV2) -> str:
    payload = body.model_dump(mode="json", exclude_none=True)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- kiểm hình dạng theo loại
def validate_shape(body: TransactionCreateV2) -> None:
    """Trường bắt buộc, trường bị cấm theo loại, và đồng tiền nguồn khác đích."""
    required, allowed = _RULES[body.type]
    details: list[dict[str, str]] = []
    for name in sorted(required):
        if getattr(body, name) is None:
            details.append(field_detail(name, "required", "Trường này là bắt buộc cho loại giao dịch này."))
    for name in _FIELDS:
        if name not in allowed and getattr(body, name) is not None:
            details.append(field_detail(name, "not_allowed", "Trường này không được gửi cho loại giao dịch này."))
    if not details and body.type == "fx_exchange" and body.fx_from == body.fx_to:
        details.append(field_detail("fx_to", "same_currency", "Đồng tiền nguồn và đích phải khác nhau."))
    if details:
        raise ApiError(422, "validation_error", VALIDATION_MESSAGE, details=details)


# ---------------------------------------------------------------- dựng sổ từ DB
def _sessions_for(db: Session, exchange: Exchange, through: date, now: datetime) -> frozenset[date]:
    if exchange.calendar_id == NYSE_CALENDAR:
        try:
            return frozenset(xnys_sessions_through(through, now))
        except CalendarRangeError:
            raise _invalid("trade_date", "out_of_range", "Ngày nằm ngoài phạm vi lịch phiên được hỗ trợ.") from None
    return frozenset(
        db.scalars(select(TradingCalendar.session_date).where(TradingCalendar.calendar_id == exchange.calendar_id))
    )


def _engine_schedule(row: FeeSchedule) -> EngineFeeSchedule:
    return EngineFeeSchedule(
        exchange_mic=row.exchange_mic,
        broker_code=row.broker_code,
        buy_rate=row.buy_fee_rate,
        sell_rate=row.sell_fee_rate,
        min_fee=row.min_fee,
        sell_tax_rate=row.sell_tax_rate,
        effective_from=row.effective_from,
    )


def _engine_rate(row: FxRate) -> EngineFxRate:
    return EngineFxRate(
        base=row.base, quote=row.quote, rate_date=row.rate_date, rate=row.rate, is_simulated=row.is_simulated
    )


def _build_book(
    db: Session, *, base_currency: str, events: list[Event], through: date, now: datetime
) -> tuple[Book, dict[str, Asset]]:
    """Sổ engine cho các mã xuất hiện trong sự kiện. Lịch phiên theo sàn của từng mã."""
    assets: dict[str, Asset] = {}
    for key in {item.symbol for item in events if item.symbol is not None}:
        asset = db.get(Asset, asset_id_of(key))
        if asset is None:  # pragma: no cover - khóa ngoại bảo đảm mã tồn tại
            raise _invalid("asset_id", "unknown_asset", "Tài sản không có trong danh mục.")
        assets[key] = asset
    listings = {key: Listing(symbol=key, exchange_mic=asset.exchange, currency=asset.currency) for key, asset in assets.items()}
    sessions: dict[str, frozenset[date]] = {}
    for asset in assets.values():
        if asset.exchange in sessions:
            continue
        exchange = db.get(Exchange, asset.exchange)
        if exchange is None:  # pragma: no cover - khóa ngoại bảo đảm sàn tồn tại
            raise _invalid("exchange", "unknown_exchange", "Sàn của mã chưa có trong danh mục sàn.")
        sessions[asset.exchange] = _sessions_for(db, exchange, through, now)
    book = Book(
        base_currency=base_currency,
        listings=listings,
        fee_schedules=[_engine_schedule(row) for row in db.scalars(select(FeeSchedule))],
        rates=[_engine_rate(row) for row in db.scalars(select(FxRate))],
        sessions=sessions,
    )
    return book, assets


def _event_of(row: Transaction) -> Event:
    """Dòng đã ghi thành sự kiện engine. Phí và thuế đã làm tròn lúc ghi nên được truyền lại đúng như vậy."""
    base: dict[str, Any] = {"sequence": row.sequence, "trade_date": row.trade_date, "transaction_id": str(row.id)}
    # Cột NUMERIC(24,8) trả về 8 chữ số thập phân; tiền đã làm tròn đúng đồng tiền lúc ghi nên đưa về đúng số chữ số.
    if row.type in CASH_TYPES:
        return Event(**base, type=row.type, currency=row.currency, amount=round_api(row.amount, row.currency))
    if row.type == "buy":
        return Event(
            **base, type="buy", symbol=engine_key(row.asset_id), quantity=row.quantity, price=row.price,
            fee=round_api(row.fee, row.currency),
        )
    if row.type == "sell":
        return Event(
            **base, type="sell", symbol=engine_key(row.asset_id), quantity=row.quantity, price=row.price,
            fee=round_api(row.fee, row.currency), tax=round_api(row.tax, row.currency),
        )
    if row.type == "stock_dividend":
        return Event(**base, type="stock_dividend", symbol=engine_key(row.asset_id), quantity=row.quantity)
    if row.type == "fx_exchange":
        return Event(
            **base, type="fx_exchange", fx_from=row.currency, fx_to=row.fx_to_currency,
            amount=round_api(row.amount, row.currency), fee=round_api(row.fee, row.currency), fx_rate=row.fx_rate,
        )
    raise ValueError(f"Loại giao dịch lạ trong sổ: {row.type}")  # pragma: no cover


def _candidate_event(body: TransactionCreateV2, sequence: int, asset: Asset | None) -> Event:
    return Event(
        sequence=sequence,
        trade_date=body.trade_date,
        type=body.type,
        currency=body.currency,
        symbol=engine_key(asset.id) if asset is not None else None,
        quantity=_dec(body.quantity),
        price=_dec(body.price),
        amount=_dec(body.amount),
        fee=_dec(body.fee),
        tax=_dec(body.tax),
        fx_from=body.fx_from,
        fx_to=body.fx_to,
        fx_rate=_dec(body.fx_rate),
        candidate=True,
    )


# ---------------------------------------------------------------- lỗi từ engine
def _violation_error(exc: Violation, assets: dict[str, Asset]) -> ApiError:
    detail: dict[str, Any] = exc.to_error_detail()
    if exc.symbol is not None and exc.symbol in assets:
        detail["symbol"] = assets[exc.symbol].symbol
    if exc.code == "insufficient_cash":
        detail["shortfall"] = _money(exc.shortfall, exc.currency or "USD")
        detail["message"] = "Số dư tiền mặt không đủ ở một mốc sự kiện."
    else:
        detail["shortfall"] = _quantity(exc.shortfall)
        detail["message"] = "Số lượng nắm giữ không đủ ở một mốc sự kiện."
    return ApiError(409, exc.code, "Giao dịch làm số dư âm ở một mốc sự kiện.", details=[detail])


def _engine_input_error(exc: MultiCcyInputError) -> ApiError:
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[field_detail(exc.field, exc.code, exc.message)])


def _missing_fx_error(exc: MissingFxError, *, field: str = "trade_date") -> ApiError:
    """422 `missing_fx` theo cơ chế hiện có (validation_error + details). Kèm cặp tiền và ngày thiếu (DO chốt)."""
    detail: dict[str, Any] = field_detail(
        field,
        "missing_fx",
        f"Thiếu tỷ giá {exc.base}/{exc.quote} ngày {exc.trade_date.isoformat()} trong phạm vi 5 ngày lịch.",
    )
    detail.update({"base": exc.base, "quote": exc.quote, "date": exc.trade_date.isoformat()})
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[detail])


def check_v1_write(db: Session, *, portfolio: Portfolio, row: Transaction, now: datetime) -> None:
    """Chặn trước commit dòng v1 ghi vào danh mục đa tiền tệ nếu sổ không dựng lại được (thiếu tỷ giá).

    Payload v1 được diễn giải là USD. Dòng mới phải replay được cùng các dòng đã có; thiếu tỷ giá thì trả 422
    missing_fx và không ghi gì (rollback). Gọi trước `db.add(row)` và trước khi tăng last_sequence.
    """
    rows = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.portfolio_id == portfolio.id)
            .order_by(Transaction.trade_date, Transaction.sequence)
        )
    )
    events = [_event_of(item) for item in rows] + [replace(_event_of(row), candidate=True)]
    through = max(event.trade_date for event in events)
    try:
        book, assets = _build_book(db, base_currency=portfolio.base_currency, events=events, through=through, now=now)
        book.replay(events)
    except MissingFxError as exc:
        db.rollback()
        raise _missing_fx_error(exc) from None
    except Violation as exc:
        db.rollback()
        raise _violation_error(exc, assets) from None
    except MultiCcyInputError as exc:
        db.rollback()
        raise _engine_input_error(exc) from None


# ---------------------------------------------------------------- ghi giao dịch v2
def _stored_row(
    body: TransactionCreateV2,
    *,
    portfolio_id: uuid.UUID,
    sequence: int,
    asset: Asset | None,
    applied: Any,
    candidate: Event,
    user_id: uuid.UUID,
    idempotency_key: str | None,
    fingerprint: str,
    now: datetime,
) -> Transaction:
    """Giá trị ghi theo đúng `ck_transactions_type_rules`: tiền mặt dùng `amount`, mã dùng quantity/price."""
    kind = body.type
    fx = kind == "fx_exchange"
    if kind in CASH_TYPES:
        currency, amount, fee, tax = body.currency, candidate.amount, ZERO, ZERO
        quantity = price = None
        asset_id = None
    elif kind in ("buy", "sell"):
        currency, amount, fee, tax = asset.currency, None, applied.fee, applied.tax
        quantity, price, asset_id = candidate.quantity, candidate.price, asset.id
    elif kind == "stock_dividend":
        currency, amount, fee, tax = asset.currency, None, ZERO, ZERO
        quantity, price, asset_id = candidate.quantity, None, asset.id
    else:
        currency, amount, fee, tax = body.fx_from, candidate.amount, applied.fee, ZERO
        quantity = price = asset_id = None
    return Transaction(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        sequence=sequence,
        trade_date=body.trade_date,
        type=kind,
        asset_id=asset_id,
        quantity=quantity,
        price=price,
        amount=amount,
        fee=fee,
        tax=tax,
        currency=currency,
        fx_rate=candidate.fx_rate if fx else None,
        fx_to_currency=body.fx_to if fx else None,
        fx_to_amount=applied.target_amount if fx else None,
        note=body.note,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint if idempotency_key is not None else None,
        source="manual",
        created_by=user_id,
        created_at=now,
    )


def create_transaction_v2(
    db: Session,
    *,
    portfolio_id: uuid.UUID,
    user_id: uuid.UUID,
    body: TransactionCreateV2,
    idempotency_key: str | None,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> CreateResult:
    _check_idempotency_key(idempotency_key)
    validate_shape(body)
    asset: Asset | None = None
    if body.asset_id is not None:
        asset = db.get(Asset, int(body.asset_id))
        if not is_tradable(asset):
            raise _invalid("asset_id", "unknown_asset", "Tài sản không có trong danh mục.")
    fingerprint = _fingerprint(body)

    locked = db.scalar(
        select(Portfolio)
        .where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if locked is None:
        db.rollback()
        raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
    if idempotency_key is not None:
        replay = _replay_or_conflict(db, portfolio_id, idempotency_key, fingerprint)
        if replay is not None:
            return replay

    sequence = locked.last_sequence + 1
    candidate = _candidate_event(body, sequence, asset)
    rows = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.portfolio_id == portfolio_id)
            .order_by(Transaction.trade_date, Transaction.sequence)
        )
    )
    events = [_event_of(row) for row in rows] + [candidate]
    through = max(event.trade_date for event in events)
    try:
        book, assets = _build_book(db, base_currency=locked.base_currency, events=events, through=through, now=now)
        book.replay(events)
    except Violation as exc:
        db.rollback()
        raise _violation_error(exc, assets) from None
    except MultiCcyInputError as exc:
        db.rollback()
        raise _engine_input_error(exc) from None
    except MissingFxError as exc:
        db.rollback()
        raise _missing_fx_error(exc) from None
    except ApiError:
        db.rollback()
        raise

    applied = next(row for row in book.applied if row.sequence == sequence and row.trade_date == body.trade_date)
    row = _stored_row(
        body,
        portfolio_id=portfolio_id,
        sequence=sequence,
        asset=asset,
        applied=applied,
        candidate=candidate,
        user_id=user_id,
        idempotency_key=idempotency_key,
        fingerprint=fingerprint,
        now=now,
    )
    locked.last_sequence = sequence
    db.add(row)
    audit.record(
        db,
        action="transaction.created",
        now=now,
        actor_user_id=user_id,
        entity_type="transaction",
        entity_id=str(row.id),
        ip_address=ip_address,
        request_id=request_id,
        details={"type": body.type, "sequence": sequence},
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if idempotency_key is not None:
            replay = _replay_or_conflict(db, portfolio_id, idempotency_key, fingerprint)
            if replay is not None:
                return replay
        raise
    return CreateResult(transaction=row, symbol=asset.symbol if asset is not None else None, replayed=False)


# ---------------------------------------------------------------- đầu ra
def to_out(db: Session, row: Transaction) -> TransactionV2:
    asset = db.get(Asset, row.asset_id) if row.asset_id is not None else None
    return TransactionV2(
        id=str(row.id),
        sequence=row.sequence,
        trade_date=row.trade_date,
        type=row.type,  # type: ignore[arg-type]
        asset_id=str(row.asset_id) if row.asset_id is not None else None,
        symbol=asset.symbol if asset is not None else None,
        exchange_mic=asset.exchange if asset is not None else None,
        currency=row.currency,  # type: ignore[arg-type]
        quantity=None if row.quantity is None else _quantity(row.quantity),
        price=None if row.price is None else _price(row.price),
        amount=None if row.amount is None else _money(row.amount, row.currency),
        fee=_money(row.fee, row.currency),
        tax=_money(row.tax, row.currency),
        fx_rate=None if row.fx_rate is None else fmt_rate(row.fx_rate),
        fx_to=row.fx_to_currency,  # type: ignore[arg-type]
        fx_to_amount=None if row.fx_to_amount is None else _money(row.fx_to_amount, row.fx_to_currency or "USD"),
        note=row.note,
        created_at=row.created_at,  # type: ignore[arg-type]
    )
