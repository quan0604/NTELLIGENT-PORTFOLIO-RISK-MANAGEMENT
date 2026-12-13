"""Cảnh báo giá theo cắt qua mức (v3 Task 23): tạo, sửa, hủy, danh sách, nhật ký và đánh giá theo tick.

- Nguồn của cảnh báo là nguồn của quote mà bàn đang dùng cho mã đó lúc tạo; client không chọn nguồn.
- Đánh giá chỉ xét cảnh báo cùng mã và cùng nguồn với tick. Mỗi cảnh báo được khóa dòng rồi đọc lại ngưỡng và
  hướng trước khi tính phép cắt; hai lượt đánh giá đua nhau thì lượt thứ hai thấy trạng thái đã triggered và bỏ qua.
- Quote Binance quá hạn theo đúng ranh giới SSE (tuổi lớn hơn feed_stale_seconds) coi như không có giá.
- Đổi trạng thái, lưu giá, đặt email pending và ghi thông báo nằm trong cùng giao dịch; người gọi commit.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.analytics.price_cross import crossed, direction_for
from app.core.errors import ApiError
from app.db.models import Instrument, LiveQuote, Notification, PriceAlert, User
from app.feed.store import read_feed_status
from app.schemas.price_alerts import PriceAlertList, PriceAlertOut
from app.services.instruments import get_instrument
from app.services.stream import effective_state

MAX_ACTIVE_PER_USER = 50
SIMULATED = "simulated"
PRICE_UNAVAILABLE_MESSAGE = "Chưa có giá phù hợp với nguồn của mã này. Thử lại khi giá trực tiếp hoạt động."
NOT_FOUND_MESSAGE = "Không tìm thấy cảnh báo này."
NOT_ACTIVE_MESSAGE = "Cảnh báo này không còn đang chạy."
LIMIT_MESSAGE = "Bạn đã có tối đa 50 cảnh báo đang chạy. Hủy bớt trước khi tạo thêm."
SOURCE_LABELS = {
    "binance_spot": "Binance Spot",
    "binance_futures": "Binance Futures",
    SIMULATED: "Mô phỏng (không phải giá thị trường thật)",
}


def _price_unavailable() -> ApiError:
    return ApiError(422, "price_unavailable", PRICE_UNAVAILABLE_MESSAGE)


def _plain(value: Decimal) -> str:
    return format(value.normalize(), "f")


def current_quote(db: Session, instrument: Instrument, *, now: datetime, stale_seconds: int) -> tuple[str, Decimal]:
    """Nguồn và giá đang hiệu lực để đặt cảnh báo cho mã này, theo chế độ feed.

    - Feed mô phỏng, hoặc mã mô phỏng: chỉ quote `simulated`.
    - Feed trực tiếp và mã Binance: chỉ quote có trạng thái hiệu lực `live` (theo `effective_state`, cùng ranh giới
      với SSE), nguồn là nguồn của mã. Trạng thái hiệu lực `stale` hoặc `down` coi như không có giá.
    Không có quote, quote sai nhãn, không live hoặc không có dòng feed thì trả 422 price_unavailable.
    """
    feed = read_feed_status(db)
    quote = db.get(LiveQuote, instrument.id)
    if feed is None or quote is None:
        raise _price_unavailable()
    if feed.mode == "live" and instrument.source != SIMULATED:
        expected_state, source = "live", instrument.source
    else:
        expected_state, source = SIMULATED, SIMULATED
    if quote.state != expected_state:
        raise _price_unavailable()
    if expected_state == "live" and effective_state(quote.state, quote.ts, now, stale_seconds) != "live":
        raise _price_unavailable()
    return source, quote.price


def _active_count(db: Session, user_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(PriceAlert)
            .where(PriceAlert.user_id == user_id, PriceAlert.status == "active")
        )
        or 0
    )


def _owned(db: Session, user_id: uuid.UUID, alert_id: int) -> PriceAlert:
    """Cảnh báo của chính người dùng, khóa dòng để không đua với lượt kích hoạt. Không có thì 404."""
    row = db.scalar(
        select(PriceAlert).where(PriceAlert.id == alert_id, PriceAlert.user_id == user_id).with_for_update()
    )
    if row is None:
        raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
    return row


def _symbol(db: Session, instrument_id: int) -> str:
    return db.scalar(select(Instrument.symbol).where(Instrument.id == instrument_id)) or ""


def _out(row: PriceAlert, symbol: str) -> PriceAlertOut:
    return PriceAlertOut(
        id=row.id,
        instrument_id=row.instrument_id,
        symbol=symbol,
        source=row.source,
        direction=row.direction,
        status=row.status,
        target_price=_plain(row.target_price),
        created_at=row.created_at,
        triggered_at=row.triggered_at,
        triggered_price=_plain(row.triggered_price) if row.triggered_price is not None else None,
        email_status=row.email_status,
    )


def create_alert(
    db: Session,
    *,
    user_id: uuid.UUID,
    instrument_id: int,
    target_price: Decimal,
    now: datetime,
    stale_seconds: int,
) -> PriceAlert:
    """Tạo cảnh báo. Khóa dòng người dùng để hai lượt tạo đồng thời không vượt giới hạn."""
    instrument = get_instrument(db, str(instrument_id))
    db.execute(select(User.id).where(User.id == user_id).with_for_update()).scalar_one()
    if _active_count(db, user_id) >= MAX_ACTIVE_PER_USER:
        db.rollback()
        raise ApiError(409, "alert_limit", LIMIT_MESSAGE)
    source, price = current_quote(db, instrument, now=now, stale_seconds=stale_seconds)
    direction = direction_for(price, target_price)
    row = PriceAlert(
        user_id=user_id,
        instrument_id=instrument.id,
        source=source,
        target_price=target_price,
        direction=direction,
        status="active",
        created_at=now,
        email_attempts=0,
    )
    db.add(row)
    db.commit()
    return row


def create_alert_out(
    db: Session, *, user_id: uuid.UUID, instrument_id: int, target_price: Decimal, now: datetime, stale_seconds: int
) -> PriceAlertOut:
    row = create_alert(
        db, user_id=user_id, instrument_id=instrument_id, target_price=target_price, now=now, stale_seconds=stale_seconds
    )
    return _out(row, _symbol(db, row.instrument_id))


def update_target(
    db: Session, *, user_id: uuid.UUID, alert_id: int, target_price: Decimal, now: datetime, stale_seconds: int
) -> PriceAlertOut:
    """Sửa giá đích. Hướng tính lại từ quote hiện hành của đúng nguồn đã lưu; khác nguồn hoặc quá hạn thì giữ nguyên bản ghi."""
    row = _owned(db, user_id, alert_id)
    if row.status != "active":
        db.rollback()
        raise ApiError(409, "not_active", NOT_ACTIVE_MESSAGE)
    instrument = db.get(Instrument, row.instrument_id)
    if instrument is None:
        db.rollback()
        raise _price_unavailable()
    try:
        source, price = current_quote(db, instrument, now=now, stale_seconds=stale_seconds)
    except ApiError:
        db.rollback()
        raise
    if source != row.source:
        db.rollback()
        raise _price_unavailable()
    row.direction = direction_for(price, target_price)
    row.target_price = target_price
    db.commit()
    return _out(row, instrument.symbol)


def cancel_alert(db: Session, *, user_id: uuid.UUID, alert_id: int) -> None:
    row = _owned(db, user_id, alert_id)
    if row.status != "active":
        db.rollback()
        raise ApiError(409, "not_active", NOT_ACTIVE_MESSAGE)
    row.status = "cancelled"
    db.commit()


def list_alerts(db: Session, *, user_id: uuid.UUID, status: str | None) -> PriceAlertList:
    stmt = (
        select(PriceAlert, Instrument.symbol)
        .join(Instrument, Instrument.id == PriceAlert.instrument_id)
        .where(PriceAlert.user_id == user_id)
    )
    if status is not None:
        stmt = stmt.where(PriceAlert.status == status)
    rows = db.execute(stmt.order_by(PriceAlert.created_at.desc(), PriceAlert.id.desc())).all()
    return PriceAlertList(items=[_out(row, symbol) for row, symbol in rows])


def alert_log(db: Session, *, user_id: uuid.UUID, limit: int) -> PriceAlertList:
    rows = db.execute(
        select(PriceAlert, Instrument.symbol)
        .join(Instrument, Instrument.id == PriceAlert.instrument_id)
        .where(PriceAlert.user_id == user_id, PriceAlert.status == "triggered")
        .order_by(PriceAlert.triggered_at.desc(), PriceAlert.id.desc())
        .limit(limit)
    ).all()
    return PriceAlertList(items=[_out(row, symbol) for row, symbol in rows])


def _notice(symbol: str, target: Decimal, price: Decimal, source: str) -> tuple[str, str]:
    title = f"{symbol} chạm {_plain(target)}"
    body = f"Giá hiện tại {_plain(price)}. Nguồn: {SOURCE_LABELS[source]}."
    return title, body


def evaluate_price(
    db: Session,
    *,
    instrument_id: int,
    source: str,
    prev: Decimal | None,
    price: Decimal,
    now: datetime,
) -> list[int]:
    """Kích hoạt các cảnh báo active cùng mã và nguồn vừa bị cắt qua mức. Trả id đã kích hoạt trong lượt này."""
    if prev is None:
        return []
    candidate_ids = db.scalars(
        select(PriceAlert.id)
        .where(
            PriceAlert.instrument_id == instrument_id,
            PriceAlert.source == source,
            PriceAlert.status == "active",
        )
        .order_by(PriceAlert.id)
    ).all()
    fired: list[int] = []
    symbol: str | None = None
    for alert_id in candidate_ids:
        # Khóa dòng rồi đọc lại ngưỡng, hướng và trạng thái: phép cắt dùng giá trị hiện hành, không dùng lần đọc
        # đầu có thể đã cũ nếu phiên khác vừa sửa và commit. Khóa theo thứ tự id nên hai lượt không kẹt vòng.
        current = db.execute(
            select(PriceAlert.user_id, PriceAlert.target_price, PriceAlert.direction)
            .where(
                PriceAlert.id == alert_id,
                PriceAlert.instrument_id == instrument_id,
                PriceAlert.source == source,
                PriceAlert.status == "active",
            )
            .with_for_update()
        ).first()
        if current is None:
            continue
        user_id, target, direction = current
        if not crossed(prev, price, target, direction):
            continue
        notify_email, notify_in_app = db.execute(
            select(User.notify_email, User.notify_in_app).where(User.id == user_id)
        ).one()
        won = db.execute(
            update(PriceAlert)
            .where(PriceAlert.id == alert_id, PriceAlert.status == "active")
            .values(
                status="triggered",
                triggered_at=now,
                triggered_price=price,
                email_status="pending" if notify_email else "skipped",
            )
            .returning(PriceAlert.id)
            .execution_options(synchronize_session=False)
        ).first()
        if won is None:
            continue
        if symbol is None:
            symbol = _symbol(db, instrument_id)
        title, body = _notice(symbol, target, price, source)
        if notify_in_app:
            db.add(
                Notification(
                    user_id=user_id,
                    kind="alert",
                    title=title,
                    body=body,
                    link=f"#/bieu-do?s={symbol}",
                )
            )
        fired.append(alert_id)
    return fired
