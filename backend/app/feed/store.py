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
    replace_final: bool = False,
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
    update_kwargs: dict[str, Any] = {
        "index_elements": ["instrument_id", "interval", "open_time", "source"],
        "set_": {
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "volume": stmt.excluded.volume if replace_final else func.greatest(_CANDLES.c.volume, stmt.excluded.volume),
            "is_final": stmt.excluded.is_final,
        },
    }
    if not replace_final:
        update_kwargs["where"] = _CANDLES.c.is_final.is_(False)
    stmt = stmt.on_conflict_do_update(**update_kwargs)
    db.execute(stmt)


def write_quote(
    db: Session,
    instrument_id: int,
    price: Decimal,
    ts: datetime,
    state: str,
    source: str | None = None,
    *,
    protect_sources: Sequence[str] = (),
) -> bool:
    """Ghi giá nếu ts mới hơn giá hiện có. Trả True khi dòng được ghi.

    Cô lập theo trạng thái runtime:
    - Khi caller truyền `protect_sources=("twelvedata",)` (đang bật `eurusd_live`), quote `simulated` không được
      ghi đè quote nguồn live kể cả khi `ts` mới hơn.
    - Khi không truyền `protect_sources` (đã tắt live FX / quay về mô phỏng), quote `simulated` mới hơn
      (`ts` > bản lưu) được phép thay thế quote live cũ để khôi phục hiển thị mô phỏng.
    - Quote live (`twelvedata` / `oanda`) luôn có thể thay thế quote `simulated` khi chuyển sang live.
    """
    effective_source = source if source is not None else ("simulated" if state == "simulated" else None)
    if effective_source is None:
        from app.db.models import Instrument

        effective_source = db.scalar(select(Instrument.source).where(Instrument.id == instrument_id)) or "simulated"
    stmt = pg_insert(_QUOTES).values(
        instrument_id=instrument_id, price=price, ts=ts, state=state, source=effective_source
    )
    fresher = _QUOTES.c.ts < stmt.excluded.ts
    restored = and_(
        _QUOTES.c.ts == stmt.excluded.ts,
        _QUOTES.c.state.in_(("stale", "down")),
        stmt.excluded.state == "live",
        _QUOTES.c.source == stmt.excluded.source,
    )
    live_replaces_sim = and_(
        _QUOTES.c.source == "simulated",
        stmt.excluded.source.in_(("twelvedata", "oanda")),
    )
    where_clause = or_(fresher, restored, live_replaces_sim)
    if protect_sources and effective_source == "simulated":
        where_clause = and_(where_clause, ~_QUOTES.c.source.in_(tuple(protect_sources)))
    stmt = stmt.on_conflict_do_update(
        index_elements=["instrument_id"],
        set_={
            "price": stmt.excluded.price,
            "ts": stmt.excluded.ts,
            "state": stmt.excluded.state,
            "source": stmt.excluded.source,
        },
        where=where_clause,
    ).returning(_QUOTES.c.instrument_id)
    return db.execute(stmt).first() is not None


def mark_quotes_state(
    db: Session,
    instrument_ids: Sequence[int],
    state: str,
    *,
    only_from: Sequence[str],
    source: str | None = None,
) -> None:
    """Đổi nhãn chỉ với quote đang ở một trong only_from (và đúng `source` nếu truyền). Quote simulated giữ nguyên."""
    if not instrument_ids:
        return
    conds = [_QUOTES.c.instrument_id.in_(list(instrument_ids)), _QUOTES.c.state.in_(tuple(only_from))]
    if source is not None:
        conds.append(_QUOTES.c.source == source)
    db.execute(update(_QUOTES).where(*conds).values(state=state))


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
