"""Tra cứu danh mục, nến theo khung giờ và cờ yêu thích của bàn biểu đồ (v3 Task 16).

Một chuỗi nến dùng đúng một nguồn thực tế: nguồn dự kiến của mã nếu có nến ở khung gốc, rồi đến `simulated`,
rồi đến nguồn có nến mới nhất. Không trộn nguồn và không lấp chỗ trống bằng nguồn khác.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Collection
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.analytics.intraday import INTERVAL_SECONDS, resample_candles, source_interval
from app.core.errors import ApiError
from app.db.models import Instrument, InstrumentCandle, InstrumentFlag
from app.feed.store import read_feed_status
from app.market_data.intraday_synthetic import Candle
from app.schemas.instruments import CandleOut, CandleSeriesOut

SIMULATED = "simulated"
FX_LIVE_SOURCE = "twelvedata"
EURUSD = "EURUSD"
NOT_FOUND_MESSAGE = "Không tìm thấy mã này."


def is_twelvedata_live_symbol(
    symbol: str,
    *,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> bool:
    """Trả True nếu mã được bật nguồn Twelve Data realtime."""
    return (eurusd_live and symbol == EURUSD) or (symbol in twelvedata_live_symbols)


def effective_source_policy(
    instrument: Instrument,
    *,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> tuple[str, bool]:
    """Trả (nguồn ưu tiên, cho phép fallback simulated). Khi bật live Twelve Data, cấm trộn dữ liệu giả."""
    if is_twelvedata_live_symbol(
        instrument.symbol, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
    ):
        return FX_LIVE_SOURCE, False
    return instrument.source, True
_ID_PATTERN = re.compile(r"[1-9][0-9]{0,17}")


def get_instrument(db: Session, raw_id: str) -> Instrument:
    """Mã đang hoạt động theo khóa. Khóa sai định dạng cũng trả 404, như mã không tồn tại."""
    if not _ID_PATTERN.fullmatch(raw_id):
        raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
    row = db.scalar(select(Instrument).where(Instrument.id == int(raw_id), Instrument.is_active.is_(True)))
    if row is None:
        raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
    return row


def list_instruments(
    db: Session,
    *,
    user_id: uuid.UUID,
    kind: str | None,
    q: str | None,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> list[dict[str, Any]]:
    stmt = select(Instrument).where(Instrument.is_active.is_(True))
    if kind is not None:
        stmt = stmt.where(Instrument.kind == kind)
    needle = (q or "").strip()
    if needle:
        pattern = f"%{_escape_like(needle)}%"
        stmt = stmt.where(
            or_(Instrument.symbol.ilike(pattern, escape="\\"), Instrument.name.ilike(pattern, escape="\\"))
        )
    stmt = stmt.order_by(Instrument.sort_order, Instrument.id)
    flagged = set(db.scalars(select(InstrumentFlag.instrument_id).where(InstrumentFlag.user_id == user_id)))
    feed_mode = read_feed_mode(db)
    rows: list[dict[str, Any]] = []
    for row in db.scalars(stmt):
        expected_source, allow_sim = effective_source_policy(
            row, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
        )
        last, day_change = _quote(db, row, feed_mode=feed_mode, expected=expected_source, allow_simulated_fallback=allow_sim)
        rows.append(
            {
                "id": row.id,
                "symbol": row.symbol,
                "name": row.name,
                "kind": row.kind,
                "source": expected_source,
                "quote_currency": row.quote_currency,
                "price_decimals": row.price_decimals,
                "sort_order": row.sort_order,
                "asset_id": row.asset_id,
                "is_live": is_twelvedata_live_symbol(
                    row.symbol, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
                ),
                "last": last,
                "day_change_pct": day_change,
                "flagged": row.id in flagged,
                "spark": _spark(db, row, feed_mode=feed_mode, expected=expected_source, allow_simulated_fallback=allow_sim),
            }
        )
    return rows


def stored_interval_for_instrument(
    instrument: Instrument,
    interval: str,
    *,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> str:
    """Twelve Data instruments are stored in minutes; aggregate those for every display interval."""
    if is_twelvedata_live_symbol(
        instrument.symbol, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
    ):
        return "1m"
    return source_interval(interval)


def candles(
    db: Session,
    instrument: Instrument,
    *,
    interval: str,
    limit: int,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> CandleSeriesOut:
    """Nến của một khung. `limit` áp lên số nến sau khi gộp; trả các nến gần nhất theo thứ tự tăng dần."""
    stored = stored_interval_for_instrument(
        instrument, interval, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
    )
    bucket_seconds = INTERVAL_SECONDS[interval]
    step_seconds = INTERVAL_SECONDS[stored]
    per_bucket = bucket_seconds // step_seconds
    expected_source, allow_sim = effective_source_policy(
        instrument, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
    )
    source = _choose_source(
        _available_sources(db, instrument.id, stored),
        expected_source,
        feed_mode=read_feed_mode(db),
        allow_simulated_fallback=allow_sim,
    )
    if source is None:
        return CandleSeriesOut(
            instrument_id=instrument.id, symbol=instrument.symbol, interval=interval, source=None, bars=[]
        )
    # Lấy thêm một ô để sau khi gộp vẫn đủ `limit` ô; ô đầu có thể chỉ có một phần nến con nên bị cắt bớt.
    newest = db.scalars(
        select(InstrumentCandle)
        .where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == stored,
            InstrumentCandle.source == source,
        )
        .order_by(InstrumentCandle.open_time.desc())
        .limit((limit + 1) * per_bucket)
    ).all()
    ordered_rows = list(reversed(newest))
    sub = [
        Candle(
            open_time=int(row.open_time.timestamp()),
            open=row.open,
            high=row.high,
            low=row.low,
            close=row.close,
            volume=row.volume,
        )
        for row in ordered_rows
    ]
    # Nến gộp chỉ coi là đã chốt khi MỌI nến con thuộc ô đều đã chốt; một nến con tạm
    # (thiếu một tick/REST chưa đối soát) làm cả ô là tạm.
    bucket_final: dict[int, bool] = {}
    bucket_count: dict[int, int] = {}
    for row in ordered_rows:
        bucket_start = int(row.open_time.timestamp()) // bucket_seconds * bucket_seconds
        bucket_final[bucket_start] = bucket_final.get(bucket_start, True) and row.is_final
        bucket_count[bucket_start] = bucket_count.get(bucket_start, 0) + 1
    if source == "twelvedata" and stored == "1m":
        bucket_final = {key: final and bucket_count[key] == per_bucket for key, final in bucket_final.items()}
    bars = resample_candles(sub, bucket_seconds)[-limit:]
    return CandleSeriesOut(
        instrument_id=instrument.id,
        symbol=instrument.symbol,
        interval=interval,
        source=source,
        bars=[_bar_out(bar, source, is_final=bucket_final.get(bar.open_time, False)) for bar in bars],
    )


def set_flag(db: Session, *, user_id: uuid.UUID, instrument: Instrument) -> None:
    db.execute(
        pg_insert(InstrumentFlag)
        .values(user_id=user_id, instrument_id=instrument.id)
        .on_conflict_do_nothing(index_elements=["user_id", "instrument_id"])
    )
    db.commit()


def clear_flag(db: Session, *, user_id: uuid.UUID, instrument: Instrument) -> None:
    db.execute(
        delete(InstrumentFlag).where(
            InstrumentFlag.user_id == user_id, InstrumentFlag.instrument_id == instrument.id
        )
    )
    db.commit()


def _available_sources(db: Session, instrument_id: int, interval: str) -> dict[str, datetime]:
    rows = db.execute(
        select(InstrumentCandle.source, func.max(InstrumentCandle.open_time))
        .where(InstrumentCandle.instrument_id == instrument_id, InstrumentCandle.interval == interval)
        .group_by(InstrumentCandle.source)
    ).all()
    return {source: newest for source, newest in rows}


def read_feed_mode(db: Session) -> str | None:
    """Chế độ feed đang chạy (live hoặc simulated); None khi chưa có dòng feed_status."""
    row = read_feed_status(db)
    return row.mode if row is not None else None


def _choose_source(
    available: dict[str, datetime],
    expected: str,
    *,
    feed_mode: str | None = None,
    allow_simulated_fallback: bool = True,
) -> str | None:
    """Nguồn của một chuỗi nến. Khi `allow_simulated_fallback=False`, chỉ chấp nhận đúng `expected`."""
    if not allow_simulated_fallback:
        return expected if expected in available else None
    if feed_mode == SIMULATED and SIMULATED in available:
        return SIMULATED
    if expected in available:
        return expected
    if SIMULATED in available:
        return SIMULATED
    if not available:
        return None
    return max(available, key=lambda source: (available[source], source))


def _spark(
    db: Session,
    instrument: Instrument,
    *,
    feed_mode: str | None,
    expected: str | None = None,
    allow_simulated_fallback: bool = True,
) -> list[float]:
    """Tối đa 24 giá đóng cửa nến 1h gần nhất theo thứ tự thời gian, chọn đúng một nguồn."""
    source = _choose_source(
        _available_sources(db, instrument.id, "1h"),
        expected or instrument.source,
        feed_mode=feed_mode,
        allow_simulated_fallback=allow_simulated_fallback,
    )
    if source is None:
        return []
    closes = db.scalars(
        select(InstrumentCandle.close)
        .where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == "1h",
            InstrumentCandle.source == source,
        )
        .order_by(InstrumentCandle.open_time.desc())
        .limit(24)
    ).all()
    return [float(value) for value in reversed(closes)]


def _quote(
    db: Session,
    instrument: Instrument,
    *,
    feed_mode: str | None,
    expected: str | None = None,
    allow_simulated_fallback: bool = True,
) -> tuple[str | None, str | None]:
    """Giá đóng của nến 1 phút mới nhất và phần trăm thay đổi so với nến cách 24 giờ trước."""
    source = _choose_source(
        _available_sources(db, instrument.id, "1m"),
        expected or instrument.source,
        feed_mode=feed_mode,
        allow_simulated_fallback=allow_simulated_fallback,
    )
    if source is None:
        return None, None
    latest = db.execute(
        select(InstrumentCandle.open_time, InstrumentCandle.close)
        .where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == "1m",
            InstrumentCandle.source == source,
        )
        .order_by(InstrumentCandle.open_time.desc())
        .limit(1)
    ).first()
    if latest is None:
        return None, None
    prior = db.scalar(
        select(InstrumentCandle.close)
        .where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == "1m",
            InstrumentCandle.source == source,
            InstrumentCandle.open_time <= latest.open_time - timedelta(days=1),
        )
        .order_by(InstrumentCandle.open_time.desc())
        .limit(1)
    )
    change = None
    if prior is not None and prior != 0:
        change = _plain(((latest.close - prior) / prior * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return _plain(latest.close), change


def _bar_out(bar: Candle, source: str, *, is_final: bool = False) -> CandleOut:
    return CandleOut(
        open_time=bar.open_time,
        open=_plain(bar.open),
        high=_plain(bar.high),
        low=_plain(bar.low),
        close=_plain(bar.close),
        volume=_plain(bar.volume),
        source=source,
        is_final=is_final,
    )


def _plain(value: Decimal) -> str:
    """Chuỗi thập phân không ký hiệu mũ, giữ đủ chữ số lẻ của cột NUMERIC."""
    return format(value, "f")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
