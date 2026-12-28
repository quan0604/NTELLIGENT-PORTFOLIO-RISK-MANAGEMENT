"""Luồng SSE trực tiếp của bàn biểu đồ (v3 Task 21): trạng thái feed, giá mã theo dõi, nến của một khung.

Mỗi lần đọc (xác thực lại và truy vấn) mở một phiên cơ sở dữ liệu ngắn rồi đóng trước khi chờ, nên không giữ
kết nối trong lúc ngủ. Mỗi vòng tái kiểm phiên bằng resolve_session(touch=False), nên luồng không làm mới
last_seen_at. Phiên hết hạn, bị thu hồi hoặc người dùng bị khóa thì luồng kết thúc.

Snapshot chỉ trả khung đã đổi so với `since` (chữ ký đã phát của từng mã, từng ô nến và trạng thái feed).
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.analytics.intraday import INTERVAL_SECONDS, resample_candles
from app.core.config import Settings
from app.core.errors import ApiError
from app.db.models import Instrument, InstrumentCandle, LiveQuote, PriceAlert, User
from app.feed.store import read_feed_status
from app.market_data.intraday_synthetic import Candle
from app.services.auth import resolve_session
from app.feed.fx_session import fx_market_state
from app.services.instruments import (
    FX_LIVE_SOURCE,
    SIMULATED,
    _available_sources,
    _choose_source,
    _plain,
    effective_source_policy,
    get_instrument,
    is_twelvedata_live_symbol,
    stored_interval_for_instrument,
)

PING = ": ping\n\n"


@dataclass(frozen=True)
class StreamTiming:
    """Thời lượng của luồng, tính bằng giây. Test thu ngắn lại; production dùng giá trị mặc định."""

    poll_seconds: float = 1.0
    ping_seconds: float = 15.0
    max_seconds: float = 600.0


@dataclass(frozen=True)
class StreamFrame:
    quotes: list[dict[str, Any]]
    bars: list[dict[str, Any]]
    status: dict[str, Any] | None
    alerts: list[dict[str, Any]] = field(default_factory=list)


def effective_state(db_state: str, ts: datetime, now: datetime, stale_seconds: int) -> str:
    """Trạng thái hiệu lực của một giá. Tuổi tính từ ts đến now, nên giá cũ đổi nhãn kể cả khi không ai ghi DB."""
    if db_state == SIMULATED:
        return SIMULATED
    age = (now - ts).total_seconds()
    if db_state == "down" or age > stale_seconds:
        return "down"
    if db_state == "stale" or age > stale_seconds * 2 / 3:
        return "stale"
    return "live"


def _prune(since: dict[str, Any], prefix: str, keep: set[str]) -> None:
    for key in [key for key in since if key.startswith(prefix) and key not in keep]:
        del since[key]


def snapshot(
    db: Session,
    *,
    watch_ids: Sequence[int],
    bar: tuple[int, str] | None,
    since: dict[str, Any],
    now: datetime,
    stale_seconds: int,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
    user_id: uuid.UUID | None = None,
) -> StreamFrame:
    row = read_feed_status(db)
    feed_mode = row.mode if row is not None else None
    status = _status(db, row, since=since, now=now, stale_seconds=stale_seconds)
    quotes = _quotes(
        db,
        watch_ids,
        since=since,
        now=now,
        stale_seconds=stale_seconds,
        eurusd_live=eurusd_live,
        twelvedata_live_symbols=twelvedata_live_symbols,
    )
    bars = _bars(
        db,
        bar,
        since=since,
        feed_mode=feed_mode,
        eurusd_live=eurusd_live,
        twelvedata_live_symbols=twelvedata_live_symbols,
    )
    alerts = _alerts(db, user_id=user_id, since=since, now=now) if user_id is not None else []
    return StreamFrame(quotes=quotes, bars=bars, status=status, alerts=alerts)


def _alerts(
    db: Session,
    *,
    user_id: uuid.UUID,
    since: dict[str, Any],
    now: datetime,
) -> list[dict[str, Any]]:
    # Lượt đầu khi mở luồng: ghi nhận các cảnh báo đã kích hoạt trước đó để không phát lại
    # và không phụ thuộc lệch đồng hồ giữa server và sàn (Binance event_time).
    if "seen_alert_ids" not in since:
        existing = db.scalars(
            select(PriceAlert.id).where(
                PriceAlert.user_id == user_id,
                PriceAlert.status == "triggered",
            )
        ).all()
        since["seen_alert_ids"] = set(existing)
        return []

    seen: set[int] = since["seen_alert_ids"]
    stmt = (
        select(PriceAlert, Instrument.symbol, User.notify_in_app)
        .join(Instrument, Instrument.id == PriceAlert.instrument_id)
        .join(User, User.id == PriceAlert.user_id)
        .where(
            PriceAlert.user_id == user_id,
            PriceAlert.status == "triggered",
            PriceAlert.triggered_at.is_not(None),
        )
    )
    if seen:
        stmt = stmt.where(PriceAlert.id.not_in(seen))
    rows = db.execute(
        stmt.order_by(PriceAlert.triggered_at.asc(), PriceAlert.id.asc()).limit(20)
    ).all()
    out: list[dict[str, Any]] = []
    for alert, symbol, notify_in_app in rows:
        if alert.id in seen:
            continue
        seen.add(alert.id)
        out.append(
            {
                "id": alert.id,
                "instrument_id": alert.instrument_id,
                "symbol": symbol,
                "target_price": _plain(alert.target_price),
                "triggered_price": _plain(alert.triggered_price) if alert.triggered_price is not None else None,
                "triggered_at": _epoch(alert.triggered_at) if alert.triggered_at is not None else _epoch(now),
                "source": alert.source,
                "email_status": alert.email_status,
                "notify_in_app": bool(notify_in_app),
            }
        )
    return out


def _status(
    db: Session, row: Any, *, since: dict[str, Any], now: datetime, stale_seconds: int
) -> dict[str, Any] | None:
    if row is None:
        mode: str | None = None
        state = "down"
        updated_at: int | None = None
    else:
        mode, state = row.mode, row.state
        updated_at = _epoch(row.updated_at)
        if mode == "live" and _newest_real_quote_is_old(db, now=now, stale_seconds=stale_seconds):
            state = "down"
    current = (mode, state)
    if since.get("status") == current:
        return None
    since["status"] = current
    return {"mode": mode, "state": state, "updated_at": updated_at}


def _newest_real_quote_is_old(db: Session, *, now: datetime, stale_seconds: int) -> bool:
    newest = db.scalar(select(func.max(LiveQuote.ts)).where(LiveQuote.state != SIMULATED))
    return newest is None or (now - newest).total_seconds() > stale_seconds


def _quotes(
    db: Session,
    watch_ids: Sequence[int],
    *,
    since: dict[str, Any],
    now: datetime,
    stale_seconds: int,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> list[dict[str, Any]]:
    ids = list(dict.fromkeys(watch_ids))
    _prune(since, "quote:", {f"quote:{instrument_id}" for instrument_id in ids})
    if not ids:
        return []
    rows = db.execute(
        select(
            Instrument.id,
            Instrument.symbol,
            Instrument.source,
            LiveQuote.price,
            LiveQuote.ts,
            LiveQuote.state,
            LiveQuote.source.label("quote_source"),
        )
        .join(LiveQuote, LiveQuote.instrument_id == Instrument.id)
        .where(Instrument.id.in_(ids), Instrument.is_active.is_(True))
        .order_by(Instrument.id)
    ).all()
    out: list[dict[str, Any]] = []
    for row in rows:
        actual_source = SIMULATED if row.state == SIMULATED else (row.quote_source or row.source)
        # Khi bật Twelve Data live cho mã này: chỉ phát quote thực sự mang nguồn `twelvedata`, không gắn nhãn live chỉ từ cờ.
        if (
            is_twelvedata_live_symbol(
                row.symbol, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
            )
            and actual_source != FX_LIVE_SOURCE
        ):
            continue
        state = effective_state(row.state, row.ts, now, stale_seconds)
        source = actual_source
        market_closed = source == FX_LIVE_SOURCE and state != SIMULATED and fx_market_state(now) == "closed"
        price = _plain(row.price)
        ts = _epoch(row.ts)
        signature = (price, ts, state, source, market_closed)
        key = f"quote:{row.id}"
        if since.get(key) == signature:
            continue
        since[key] = signature
        item: dict[str, Any] = {
            "id": row.id,
            "symbol": row.symbol,
            "price": price,
            "ts": ts,
            "state": state,
            "source": source,
            "day_change_pct": _day_change(db, row.id, source, row.price, row.ts),
        }
        if market_closed:
            item["market_closed"] = True
        out.append(item)
    return out


def _day_change(db: Session, instrument_id: int, source: str, price: Decimal, ts: datetime) -> str | None:
    """Phần trăm thay đổi so với close nến 1m cùng nguồn tại open_time <= ts - 24 giờ."""
    prior = db.scalar(
        select(InstrumentCandle.close)
        .where(
            InstrumentCandle.instrument_id == instrument_id,
            InstrumentCandle.interval == "1m",
            InstrumentCandle.source == source,
            InstrumentCandle.open_time <= ts - timedelta(hours=24),
        )
        .order_by(InstrumentCandle.open_time.desc())
        .limit(1)
    )
    if prior is None or prior == 0:
        return None
    change = (price - prior) / prior * 100
    return _plain(change.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _bars(
    db: Session,
    bar: tuple[int, str] | None,
    *,
    since: dict[str, Any],
    feed_mode: str | None,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> list[dict[str, Any]]:
    """Ô hiện tại và ô ngay trước nó, theo thứ tự thời gian. Mỗi ô chỉ phát khi nội dung đổi."""
    recent = (
        _recent_bars(
            db,
            bar,
            feed_mode=feed_mode,
            eurusd_live=eurusd_live,
            twelvedata_live_symbols=twelvedata_live_symbols,
        )
        if bar is not None
        else []
    )
    keep = {f"bar:{entry[3].open_time}" for entry in recent}
    _prune(since, "bar:", keep)
    out: list[dict[str, Any]] = []
    for instrument_id, interval, source, candle, is_final in recent:
        signature = (
            source, _plain(candle.open), _plain(candle.high), _plain(candle.low),
            _plain(candle.close), _plain(candle.volume), is_final,
        )
        key = f"bar:{candle.open_time}"
        if since.get(key) == signature:
            continue
        since[key] = signature
        out.append(
            {
                "id": instrument_id,
                "interval": interval,
                "source": source,
                "open_time": candle.open_time,
                "open": signature[1],
                "high": signature[2],
                "low": signature[3],
                "close": signature[4],
                "volume": signature[5],
                # False: nến tạm tổng hợp từ tick (chưa đối soát REST); True: đã chốt bởi nguồn xác nhận.
                "is_final": is_final,
            }
        )
    return out


def _recent_bars(
    db: Session,
    bar: tuple[int, str],
    *,
    feed_mode: str | None,
    eurusd_live: bool = False,
    twelvedata_live_symbols: Collection[str] = (),
) -> list[tuple[int, str, str, Candle, bool]]:
    instrument_id, interval = bar
    instrument = db.scalar(select(Instrument).where(Instrument.id == instrument_id, Instrument.is_active.is_(True)))
    if instrument is None:
        return []
    stored = stored_interval_for_instrument(
        instrument, interval, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
    )
    bucket = INTERVAL_SECONDS[interval]
    expected_source, allow_sim = effective_source_policy(
        instrument, eurusd_live=eurusd_live, twelvedata_live_symbols=twelvedata_live_symbols
    )
    source = _choose_source(
        _available_sources(db, instrument.id, stored),
        expected_source,
        feed_mode=feed_mode,
        allow_simulated_fallback=allow_sim,
    )
    if source is None:
        return []
    latest = db.scalar(
        select(func.max(InstrumentCandle.open_time)).where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == stored,
            InstrumentCandle.source == source,
        )
    )
    if latest is None:
        return []
    # Cửa sổ hai ô đủ để ô trước đầy đủ mọi nến con: ô hiện tại bắt đầu trong (latest - bucket, latest].
    window_start = latest - timedelta(seconds=2 * bucket)
    rows = db.scalars(
        select(InstrumentCandle)
        .where(
            InstrumentCandle.instrument_id == instrument.id,
            InstrumentCandle.interval == stored,
            InstrumentCandle.source == source,
            InstrumentCandle.open_time >= window_start,
        )
        .order_by(InstrumentCandle.open_time)
    ).all()
    sub = [
        Candle(
            open_time=_epoch(row.open_time),
            open=row.open,
            high=row.high,
            low=row.low,
            close=row.close,
            volume=row.volume,
        )
        for row in rows
    ]
    bucket_final: dict[int, bool] = {}
    bucket_count: dict[int, int] = {}
    for row in rows:
        bucket_start = _epoch(row.open_time) // bucket * bucket
        bucket_final[bucket_start] = bucket_final.get(bucket_start, True) and row.is_final
        bucket_count[bucket_start] = bucket_count.get(bucket_start, 0) + 1
    if source == "twelvedata" and stored == "1m":
        expected_count = bucket // 60
        bucket_final = {key: final and bucket_count[key] == expected_count for key, final in bucket_final.items()}
    return [
        (instrument.id, interval, source, candle, bucket_final.get(candle.open_time, False))
        for candle in resample_candles(sub, bucket)[-2:]
    ]


def _epoch(moment: datetime) -> int:
    return int(moment.timestamp())


def format_event(name: str, data: dict[str, Any]) -> str:
    """Một khung SSE: tên sự kiện và dữ liệu JSON trên một dòng."""
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}\n\n"


def _frame_chunks(frame: StreamFrame) -> list[str]:
    chunks: list[str] = []
    if frame.status is not None:
        chunks.append(format_event("status", frame.status))
    chunks.extend(format_event("quote", quote) for quote in frame.quotes)
    chunks.extend(format_event("bar", bar) for bar in frame.bars)
    chunks.extend(format_event("alert", alert) for alert in frame.alerts)
    return chunks


def open_check(
    db: Session, *, settings: Settings, token: str, now: datetime, bar: tuple[int, str] | None
) -> None:
    """Xác thực trước khi mở luồng: phiên (401) và mã của khung (404). Không làm mới phiên."""
    resolve_session(db, settings=settings, token=token, now=now, touch=False)
    if bar is not None:
        get_instrument(db, str(bar[0]))


def _poll(
    factory: sessionmaker[Session],
    settings: Settings,
    token: str,
    now: Callable[[], datetime],
    bar: tuple[int, str] | None,
    watch_ids: Sequence[int],
    since: dict[str, Any],
) -> StreamFrame:
    """Một vòng đọc trong một phiên ngắn: tái kiểm phiên rồi đọc. Phiên đóng khi hàm trả về."""
    moment = now()
    with factory() as db:
        resolved = resolve_session(db, settings=settings, token=token, now=moment, touch=False)
        return snapshot(
            db,
            watch_ids=watch_ids,
            bar=bar,
            since=since,
            now=moment,
            stale_seconds=settings.feed_stale_seconds,
            eurusd_live=settings.eurusd_live,
            twelvedata_live_symbols=frozenset(settings.effective_twelvedata_symbols()),
            user_id=resolved.user.id,
        )


async def sse_frames(
    *,
    factory: sessionmaker[Session],
    settings: Settings,
    token: str,
    bar: tuple[int, str] | None,
    watch_ids: Sequence[int],
    now: Callable[[], datetime],
    is_disconnected: Callable[[], Awaitable[bool]],
    timing: StreamTiming,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
) -> AsyncIterator[str]:
    """Các khung SSE của một luồng. Kết thúc khi ngắt kết nối, phiên không còn dùng được, hoặc hết thời lượng."""
    since: dict[str, Any] = {}
    started = monotonic()
    last_write = started
    while True:
        if await is_disconnected():
            return
        try:
            frame = await run_in_threadpool(_poll, factory, settings, token, now, bar, watch_ids, since)
        except ApiError:
            return
        for chunk in _frame_chunks(frame):
            yield chunk
            last_write = monotonic()
        if monotonic() - started >= timing.max_seconds:
            return
        if monotonic() - last_write >= timing.ping_seconds:
            yield PING
            last_write = monotonic()
        await sleep(timing.poll_seconds)
