"""Ghi nến, giá mới nhất và trạng thái feed vào PostgreSQL (v3 Task 20).

Các hàm không commit; người gọi quyết định giao dịch.
- Nến: khóa (instrument_id, interval, open_time, source). Gói trùng khóa cập nhật một dòng, không nhân đôi.
  Nến đã final không bị ghi đè. Khối lượng thay thế bằng GREATEST, không cộng dồn.
- Giá: chỉ ghi khi ts mới hơn; gói trễ không kéo giá lùi.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import FeedStatus, InstrumentCandle, LiveQuote
from app.feed.binance import KlineEvent
from app.market_data.intraday_synthetic import Candle

_CANDLES = InstrumentCandle.__table__
_QUOTES = LiveQuote.__table__
_STATUS = FeedStatus.__table__


def _utc(epoch_seconds: int) -> datetime:
    return datetime.fromtimestamp(epoch_seconds, UTC)


def upsert_candle(
    db: Session,
    instrument_id: int,
    interval: str,
    candle: KlineEvent | Candle,
    *,
    source: str,
    final: bool,
) -> None:
    values = {
        "instrument_id": instrument_id,
        "interval": interval,
        "open_time": _utc(candle.open_time),
        "source": source,
        "open": candle.open,
        "high": candle.high,
        "low": candle.low,
        "close": candle.close,
        "volume": candle.volume,
        "is_final": final,
    }
    stmt = pg_insert(_CANDLES).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["instrument_id", "interval", "open_time", "source"],
        set_={
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "volume": func.greatest(_CANDLES.c.volume, stmt.excluded.volume),
            "is_final": stmt.excluded.is_final,
        },
        where=_CANDLES.c.is_final.is_(False),
    )
    db.execute(stmt)


def write_quote(db: Session, instrument_id: int, price: Decimal, ts: datetime, state: str) -> bool:
    """Ghi giá nếu ts mới hơn giá hiện có. Trả True khi dòng được ghi."""
    stmt = pg_insert(_QUOTES).values(instrument_id=instrument_id, price=price, ts=ts, state=state)
    # ts bằng nhau chỉ đưa quote stale/down về live (gói 1m hợp lệ đến lại). Quote simulated không bao giờ đổi nhãn nhờ ts bằng nhau.
    fresher = _QUOTES.c.ts < stmt.excluded.ts
    restored = and_(
        _QUOTES.c.ts == stmt.excluded.ts,
        _QUOTES.c.state.in_(("stale", "down")),
        stmt.excluded.state == "live",
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["instrument_id"],
        set_={"price": stmt.excluded.price, "ts": stmt.excluded.ts, "state": stmt.excluded.state},
        where=or_(fresher, restored),
    ).returning(_QUOTES.c.instrument_id)
    return db.execute(stmt).first() is not None


def mark_quotes_state(db: Session, instrument_ids: Sequence[int], state: str, *, only_from: Sequence[str]) -> None:
    """Đổi nhãn chỉ với quote đang ở một trong only_from. Quote simulated không nằm trong danh sách nên giữ nguyên."""
    if not instrument_ids:
        return
    db.execute(
        update(_QUOTES)
        .where(_QUOTES.c.instrument_id.in_(list(instrument_ids)), _QUOTES.c.state.in_(tuple(only_from)))
        .values(state=state)
    )


def latest_price(db: Session, instrument_id: int) -> Decimal | None:
    return db.scalar(select(LiveQuote.price).where(LiveQuote.instrument_id == instrument_id))


def set_feed_status(
    db: Session,
    mode: str,
    state: str,
    detail: dict[str, Any],
    *,
    now: datetime | None = None,
) -> None:
    stamp = now or datetime.now(UTC)
    stmt = pg_insert(_STATUS).values(id=1, mode=mode, state=state, updated_at=stamp, detail=detail)
    stmt = stmt.on_conflict_do_update(
        index_elements=["id"],
        set_={
            "mode": stmt.excluded.mode,
            "state": stmt.excluded.state,
            "updated_at": stmt.excluded.updated_at,
            "detail": stmt.excluded.detail,
        },
    )
    db.execute(stmt)


def read_feed_status(db: Session) -> FeedStatus | None:
    # populate_existing: phiên đọc lại sau khi tiến trình ghi thì thấy giá trị mới, không phải bản đã nạp trước đó.
    return db.scalars(
        select(FeedStatus).where(FeedStatus.id == 1).execution_options(populate_existing=True)
    ).first()
