"""Sổ giao dịch, khóa gửi lại, số dư và nắm giữ (T08).

Thứ tự ghi (createTransaction): kiểm tra đầu vào, khóa hàng danh mục FOR UPDATE, tra khóa gửi lại, phát lại
sổ bằng app.analytics.accounting.validate_transaction_insert, rồi ghi và cập nhật last_sequence trong cùng giao
dịch cơ sở dữ liệu. Yêu cầu bị từ chối không ghi dòng nào và không làm tăng last_sequence.

Engine T09 là nguồn duy nhất tính tiền, giá vốn và lãi bán. Module này không tự tính lại các giá trị đó.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.analytics.accounting import (
    AccountingInputError,
    AccountingViolation,
    calculate_accounting,
    validate_transaction_insert,
)
from app.core.errors import ApiError, field_detail
from app.db.models import Asset, Portfolio, Transaction
from app.services.assets import AmbiguousSymbol, find_active_asset_by_symbol
from app.schemas.transaction import ISO_DAY, HoldingsOut, PositionOut, TransactionCreate, TransactionOut
from app.services import audit
from app.services.calendar import (
    EARLIEST_TRADE_DATE,
    CalendarRangeError,
    is_xnys_session,
    new_york_today,
    xnys_sessions_through,
)

ZERO = Decimal("0")
CENT = Decimal("0.01")
MIN_NOTIONAL = Decimal("0.01")
MAX_NOTIONAL = Decimal("1000000000000")
IDEMPOTENCY_KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{8,64}", re.ASCII)
VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
REUSED_MESSAGE = "Khóa này đã dùng cho một giao dịch khác trong danh mục."
NOT_FOUND_MESSAGE = "Không tìm thấy tài nguyên."


@dataclass(frozen=True, slots=True)
class CreateResult:
    transaction: Transaction
    symbol: str | None
    replayed: bool


# ----------------------------------------------------------------- định dạng số
def _money(value: Decimal) -> str:
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), "f")


def _quantity(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _price(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    if "." not in text:
        return f"{text}.00"
    places = len(text.split(".")[1])
    return text if places >= 2 else f"{text}{'0' * (2 - places)}"


# ----------------------------------------------------------------- khóa gửi lại
def request_fingerprint(body: TransactionCreate) -> str:
    """SHA-256 của nội dung chuẩn hóa: khóa sắp thứ tự, không khoảng trắng, trường vắng và null như nhau.

    Giá trị chuỗi giữ nguyên từng ký tự, nên "5" và "5.00" là hai nội dung khác nhau (openapi, POST).
    """
    payload = body.model_dump(mode="json", exclude_none=True)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _check_idempotency_key(key: str | None) -> None:
    if key is None:
        return
    if not IDEMPOTENCY_KEY_PATTERN.fullmatch(key):
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[
                field_detail(
                    "Idempotency-Key",
                    "invalid_format",
                    "Idempotency-Key gồm 8 đến 64 ký tự chữ, số, - hoặc _.",
                )
            ],
        )


# ----------------------------------------------------------------- kiểm tra đầu vào
def validate_as_of(raw: str | None, *, now: datetime) -> date:
    """Ngày chốt của nắm giữ: bỏ qua thì là hôm nay theo giờ New York. Sai định dạng, tương lai hoặc trước 2015."""
    today = new_york_today(now)
    if raw is None:
        return today
    try:
        if not ISO_DAY.fullmatch(raw):
            raise ValueError(raw)
        value = date.fromisoformat(raw)
    except ValueError:
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[field_detail("as_of", "invalid_format", "Ngày chốt phải theo dạng YYYY-MM-DD.")],
        ) from None
    if value > today:
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[field_detail("as_of", "in_future", "Ngày chốt không được sau hôm nay theo giờ New York.")],
        )
    if value < EARLIEST_TRADE_DATE:
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[field_detail("as_of", "out_of_range", "Ngày chốt không được trước 2015-01-01.")],
        )
    return value


def _rule_details(body: TransactionCreate) -> list[dict[str, str]]:
    """Trường bắt buộc và trường cấm theo loại giao dịch (openapi, TransactionCreate.allOf)."""
    details: list[dict[str, str]] = []
    kind = body.type

    def required(field: str, message: str) -> None:
        details.append(field_detail(field, "required", message))

    def forbidden(field: str) -> None:
        details.append(field_detail(field, "unknown_field", f"Trường {field} không được gửi cho lệnh {kind}."))

    if kind in ("deposit", "withdrawal", "fee"):
        if body.amount is None:
            required("amount", "Số tiền là bắt buộc.")
        for field in ("symbol", "quantity", "price", "fee"):
            if getattr(body, field) is not None:
                forbidden(field)
    elif kind in ("buy", "sell"):
        if not body.symbol:
            required("symbol", "Mã chứng khoán là bắt buộc cho lệnh mua và bán.")
        if body.quantity is None:
            required("quantity", "Số lượng là bắt buộc cho lệnh mua và bán.")
        if body.price is None:
            required("price", "Đơn giá là bắt buộc cho lệnh mua và bán.")
        if body.amount is not None:
            forbidden("amount")
    elif kind == "dividend":
        if body.amount is None:
            required("amount", "Số tiền cổ tức là bắt buộc.")
        for field in ("quantity", "price", "fee"):
            if getattr(body, field) is not None:
                forbidden(field)
    return details


AMBIGUOUS_SYMBOL_MESSAGE = "Mã có ở nhiều sàn. Hãy gửi asset_id của đúng sàn."


def _find_asset(db: Session, symbol: str) -> Asset | None:
    try:
        return find_active_asset_by_symbol(db, symbol)
    except AmbiguousSymbol as exc:
        details = [
            {
                "field": "symbol",
                "code": "ambiguous_symbol",
                "message": f"Sàn {row.exchange}: gửi asset_id {row.id}.",
            }
            for row in exc.candidates
        ]
        raise ApiError(422, "ambiguous_symbol", AMBIGUOUS_SYMBOL_MESSAGE, details=details) from None


def _validate_candidate(db: Session, body: TransactionCreate, *, now: datetime) -> tuple[list[dict[str, str]], Asset | None]:
    details = _rule_details(body)
    today = new_york_today(now)
    if body.trade_date > today:
        details.append(field_detail("trade_date", "in_future", "Ngày giao dịch không được sau hôm nay theo giờ New York."))
    elif body.trade_date < EARLIEST_TRADE_DATE:
        details.append(field_detail("trade_date", "out_of_range", "Ngày giao dịch không được trước 2015-01-01."))

    asset: Asset | None = None
    if body.symbol:
        asset = _find_asset(db, body.symbol)
        if asset is None:
            details.append(field_detail("symbol", "unknown_symbol", "Mã chứng khoán không có trong danh mục."))

    if body.type in ("buy", "sell") and body.quantity is not None and body.price is not None:
        with localcontext() as ctx:
            ctx.prec = 60
            notional = Decimal(body.quantity) * Decimal(body.price)
        if notional < MIN_NOTIONAL or notional > MAX_NOTIONAL:
            details.append(
                field_detail(
                    "quantity",
                    "out_of_range",
                    "Quantity × price phải từ 0,01 đến 1.000.000.000.000 USD.",
                )
            )
    # Phiên XNYS chỉ kiểm khi ngày đã hợp lệ (không tương lai, không trước 2015).
    date_ok = not any(item["field"] == "trade_date" for item in details)
    if body.type in ("buy", "sell") and date_ok:
        try:
            open_session = is_xnys_session(body.trade_date, now)
        except CalendarRangeError:
            details.append(
                field_detail("trade_date", "out_of_range", "Ngày nằm ngoài phạm vi lịch phiên được hỗ trợ.")
            )
        else:
            if not open_session:
                details.append(
                    field_detail("trade_date", "non_trading_session", "Lệnh mua hoặc bán chỉ nhận trong phiên XNYS.")
                )
    return details, asset


# ----------------------------------------------------------------- đọc sổ
def _ledger_rows(db: Session, portfolio_id: uuid.UUID) -> list[dict[str, Any]]:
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
            "symbol": symbol,
            "quantity": row.quantity,
            "price": row.price,
            "amount": row.amount,
            "fee": row.fee,
        }
        for row, symbol in db.execute(stmt).all()
    ]


def _symbol_of(db: Session, transaction: Transaction) -> str | None:
    if transaction.asset_id is None:
        return None
    return db.scalar(select(Asset.symbol).where(Asset.id == transaction.asset_id))


def to_transaction_out(transaction: Transaction, symbol: str | None) -> TransactionOut:
    return TransactionOut(
        id=str(transaction.id),
        sequence=transaction.sequence,
        trade_date=transaction.trade_date,
        type=transaction.type,  # type: ignore[arg-type]
        symbol=symbol,
        quantity=None if transaction.quantity is None else _quantity(transaction.quantity),
        price=None if transaction.price is None else _price(transaction.price),
        amount=None if transaction.amount is None else _money(transaction.amount),
        fee=_money(transaction.fee),
        note=transaction.note,
        created_at=transaction.created_at,
    )


def list_transaction_rows(db: Session, *, portfolio_id: uuid.UUID, limit: int, offset: int) -> tuple[int, list[Transaction]]:
    """Cùng thứ tự và phân trang với list_transactions, trả dòng ORM để đường v2 tự định dạng tiền."""
    total = db.scalar(select(func.count()).select_from(Transaction).where(Transaction.portfolio_id == portfolio_id))
    stmt = (
        select(Transaction)
        .where(Transaction.portfolio_id == portfolio_id)
        .order_by(Transaction.trade_date, Transaction.sequence)
        .limit(limit)
        .offset(offset)
    )
    return int(total or 0), list(db.scalars(stmt).all())


def list_transactions(db: Session, *, portfolio_id: uuid.UUID, limit: int, offset: int) -> tuple[int, list[TransactionOut]]:
    total = db.scalar(select(func.count()).select_from(Transaction).where(Transaction.portfolio_id == portfolio_id))
    stmt = (
        select(Transaction, Asset.symbol)
        .outerjoin(Asset, Asset.id == Transaction.asset_id)
        .where(Transaction.portfolio_id == portfolio_id)
        .order_by(Transaction.trade_date, Transaction.sequence)
        .limit(limit)
        .offset(offset)
    )
    items = [to_transaction_out(row, symbol) for row, symbol in db.execute(stmt).all()]
    return int(total or 0), items


def count_transactions(db: Session, portfolio_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not portfolio_ids:
        return {}
    stmt = (
        select(Transaction.portfolio_id, func.count())
        .where(Transaction.portfolio_id.in_(portfolio_ids))
        .group_by(Transaction.portfolio_id)
    )
    return {pid: int(count) for pid, count in db.execute(stmt).all()}


# ----------------------------------------------------------------- ghi giao dịch
def _stored_values(body: TransactionCreate) -> dict[str, Decimal | None]:
    """Giá trị lưu theo loại. Chỉ đầu vào được lưu, nằm trong NUMERIC(24,8). Phí mặc định 0, chỉ buy và sell có phí."""
    if body.type in ("buy", "sell"):
        return {
            "quantity": Decimal(body.quantity or "0"),
            "price": Decimal(body.price or "0"),
            "amount": None,
            "fee": Decimal(body.fee) if body.fee is not None else ZERO,
        }
    return {
        "quantity": None,
        "price": None,
        "amount": Decimal(body.amount or "0"),
        "fee": ZERO,
    }


def _field_for(kind: str, code: str) -> str:
    """Ô nhập hiện lỗi 409, theo loại giao dịch đang gửi (openapi, bảng ở 409)."""
    if kind in ("withdrawal", "fee"):
        return "amount"
    if kind == "buy":
        return "quantity"
    if kind == "sell":
        return "quantity" if code == "insufficient_quantity" else "fee"
    return "amount"


def _violation_message(code: str, shortfall: str, day: date, symbol: str | None) -> str:
    if code == "insufficient_quantity":
        unit = f" {symbol}" if symbol else ""
        return f"Thiếu {shortfall}{unit} vào ngày {day.isoformat()}."
    return f"Thiếu {shortfall} USD tiền mặt vào ngày {day.isoformat()}."


def create_transaction(
    db: Session,
    *,
    portfolio_id: uuid.UUID,
    user_id: uuid.UUID,
    body: TransactionCreate,
    idempotency_key: str | None,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> CreateResult:
    _check_idempotency_key(idempotency_key)
    details, asset = _validate_candidate(db, body, now=now)
    if details:
        raise ApiError(422, "validation_error", VALIDATION_MESSAGE, details=details)

    fingerprint = request_fingerprint(body)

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

    ledger = _ledger_rows(db, portfolio_id)
    sequence = locked.last_sequence + 1
    values = _stored_values(body)
    candidate: dict[str, Any] = {
        "trade_date": body.trade_date,
        "sequence": sequence,
        "type": body.type,
        "symbol": body.symbol or None,
        **values,
    }
    try:
        sessions = xnys_sessions_through(new_york_today(now), now)
    except CalendarRangeError:
        db.rollback()
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[field_detail("trade_date", "out_of_range", "Ngày nằm ngoài phạm vi lịch phiên được hỗ trợ.")],
        ) from None

    try:
        validate_transaction_insert(ledger, candidate, xnys_sessions=sessions, opening_cash=ZERO)
    except AccountingInputError as exc:
        db.rollback()
        raise ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[exc.to_error_detail()]) from None
    except AccountingViolation as exc:
        db.rollback()
        symbol = exc.symbol
        detail: dict[str, Any] = exc.to_error_detail()
        # Tiền theo USD (2 chữ số); số lượng theo đơn vị của mã, bỏ số 0 thừa của NUMERIC(24,8).
        shortfall = _money(exc.shortfall) if exc.code == "insufficient_cash" else _quantity(exc.shortfall)
        detail["shortfall"] = shortfall
        detail["field"] = _field_for(body.type, exc.code)
        detail["message"] = _violation_message(exc.code, shortfall, exc.trade_date, symbol)
        raise ApiError(
            409,
            exc.code,
            "Giao dịch làm số dư âm ở một mốc sự kiện.",
            details=[detail],
        ) from None

    row = Transaction(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        sequence=sequence,
        trade_date=body.trade_date,
        type=body.type,
        asset_id=asset.id if asset is not None else None,
        quantity=values["quantity"],
        price=values["price"],
        amount=values["amount"],
        fee=values["fee"],
        tax=ZERO,
        # Payload v1 là USD; mã giao dịch lấy tiền của tài sản (v1 chỉ có tài sản USD trong hợp đồng).
        currency=asset.currency if asset is not None else "USD",
        note=body.note,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint if idempotency_key is not None else None,
        created_by=user_id,
        created_at=now,
    )
    # Danh mục đa tiền tệ: sổ phải dựng lại được với dòng mới (thiếu tỷ giá → 422 missing_fx trước commit).
    # Import cục bộ: analytics_v2 → portfolio_v2 → transactions, nên không import ở đầu module.
    from app.services import analytics_v2, portfolio_v2

    if analytics_v2.is_multicurrency(db, locked):
        portfolio_v2.check_v1_write(db, portfolio=locked, row=row, now=now)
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


def _replay_or_conflict(
    db: Session, portfolio_id: uuid.UUID, idempotency_key: str, fingerprint: str
) -> CreateResult | None:
    existing = db.scalar(
        select(Transaction).where(
            Transaction.portfolio_id == portfolio_id,
            Transaction.idempotency_key == idempotency_key,
        )
    )
    if existing is None:
        return None
    symbol = _symbol_of(db, existing)
    db.rollback()
    if existing.request_fingerprint == fingerprint:
        return CreateResult(transaction=existing, symbol=symbol, replayed=True)
    raise ApiError(409, "idempotency_key_reused", REUSED_MESSAGE)


# ----------------------------------------------------------------- nắm giữ
def _fmt_positions(result_positions: dict[str, Any]) -> list[PositionOut]:
    out: list[PositionOut] = []
    for symbol in sorted(result_positions):
        position = result_positions[symbol]
        if position.quantity <= ZERO:
            continue
        out.append(
            PositionOut(
                symbol=symbol,
                quantity=_quantity(position.quantity),
                average_cost=_money(position.average_cost),
                cost_basis=_money(position.cost_basis),
                realized_pnl=_money(position.realized_pnl),
            )
        )
    return out


def holdings(db: Session, *, portfolio_id: uuid.UUID, as_of: date, now: datetime) -> HoldingsOut:
    """Tiền mặt, số lượng, giá vốn và lãi đã thực hiện tại hết ngày as_of. Không dùng giá thị trường."""
    ledger = _ledger_rows(db, portfolio_id)
    try:
        sessions = xnys_sessions_through(new_york_today(now), now)
    except CalendarRangeError:
        raise ApiError(
            422,
            "validation_error",
            VALIDATION_MESSAGE,
            details=[field_detail("as_of", "out_of_range", "Ngày chốt nằm ngoài phạm vi lịch phiên được hỗ trợ.")],
        ) from None
    result = calculate_accounting(ledger, xnys_sessions=sessions, opening_cash=ZERO, valuation_date=as_of)
    realized = sum((position.realized_pnl for position in result.positions.values()), ZERO)
    return HoldingsOut(
        portfolio_id=str(portfolio_id),
        currency="USD",
        as_of=as_of,
        cash=_money(result.cash),
        realized_pnl=_money(realized),
        positions=_fmt_positions(result.positions),
    )
