"""Regression tests for Twelve Data FX (EUR/USD M1) using real redacted Gate B payload shapes."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import FeedStatus, Instrument, InstrumentCandle, LiveQuote
from app.feed.runner import FeedRunner
from app.feed.store import read_feed_status, write_quote
from app.feed.twelvedata_fx import (
    TwelveDataCandleBuilder,
    parse_twelvedata_m1_candles,
    parse_twelvedata_ws_message,
)
from app.market_data.instruments import sync_catalog
from app.services.instruments import candles as list_candles
from app.services.stream import snapshot

# Exact redacted structure captured at Gate B (2026-12-21T11:32:05Z)
REAL_GATE_B_REST_PAYLOAD = {
    "meta": {
        "symbol": "EUR/USD",
        "interval": "1min",
        "currency_base": "Euro",
        "currency_quote": "US Dollar",
        "type": "Physical Currency",
    },
    "values": [
        {"datetime": "2026-12-21 11:29:00", "open": "1.07086", "high": "1.07086", "low": "1.07076", "close": "1.07078"},
        {"datetime": "2026-12-21 11:30:00", "open": "1.07082", "high": "1.07086", "low": "1.07074", "close": "1.07082"},
        # In-progress minute when now_utc = 11:32:05Z should still be included as complete; 11:32:00 must be excluded
        {"datetime": "2026-12-21 11:32:00", "open": "1.07090", "high": "1.07095", "low": "1.07085", "close": "1.07091"},
    ],
    "status": "ok",
}


def _live_settings(*, reconcile_seconds: float = 600.0) -> Settings:
    return Settings(
        feed_mode="live",
        eurusd_live=True,
        twelve_data_fx_api_key=SecretStr("td-test-fake-key"),
        twelve_data_rest_url="https://api.twelvedata.com",
        twelve_data_ws_url="wss://ws.twelvedata.com/v1/quotes/price",
        fx_rest_reconcile_seconds=reconcile_seconds,
    )


def _session_factory(db_session: Session) -> sessionmaker[Session]:
    return sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)


@pytest.mark.postgres
def test_initial_fx_history_bootstrap_expands_sparse_existing_history(db_session: Session) -> None:
    from urllib.parse import parse_qs, urlparse
    from app.feed.store import upsert_candle
    from app.market_data.intraday_synthetic import Candle

    factory = _session_factory(db_session)
    now = datetime(2026, 12, 21, 11, 32, 5, tzinfo=UTC)
    sizes: list[int] = []

    def fake_get(url: str, _headers: dict[str, str]) -> str:
        sizes.append(int(parse_qs(urlparse(url).query)["outputsize"][0]))
        return json.dumps(REAL_GATE_B_REST_PAYLOAD)

    runner = FeedRunner(_live_settings(), factory, lambda: now, fx_rest_get=fake_get)
    runner.prepare()
    with factory() as db:
        instrument = db.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert instrument is not None
        candle = Candle(int((now - timedelta(minutes=2)).timestamp()) // 60 * 60,
                        Decimal("1.08"), Decimal("1.08"), Decimal("1.08"), Decimal("1.08"), Decimal("0"))
        upsert_candle(db, instrument.id, "1m", candle, source="twelvedata", final=True)
        db.commit()

    assert asyncio.run(runner.backfill_twelvedata_async(None, bootstrap=True)) == 2
    assert sizes == [5000]


@pytest.mark.postgres
def test_fx_higher_intervals_resample_real_minutes_for_history_and_stream(db_session: Session) -> None:
    from app.feed.store import upsert_candle
    from app.market_data.intraday_synthetic import Candle

    factory = _session_factory(db_session)
    runner = FeedRunner(_live_settings(), factory, lambda: datetime(2026, 12, 21, 12, 5, tzinfo=UTC))
    runner.prepare()
    with factory() as db:
        instrument = db.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert instrument is not None
        for minute in (datetime(2026, 12, 21, 10, 0, tzinfo=UTC), datetime(2026, 12, 21, 11, 0, tzinfo=UTC)):
            candle = Candle(int(minute.timestamp()), Decimal("1.08"), Decimal("1.09"), Decimal("1.07"), Decimal("1.085"), Decimal("0"))
            upsert_candle(db, instrument.id, "1m", candle, source="twelvedata", final=True)
        db.commit()
        series = list_candles(db, instrument, interval="1h", limit=10, eurusd_live=True)
        assert series.source == "twelvedata"
        assert len(series.bars) == 2
        assert all(not bar.is_final for bar in series.bars)  # missing minutes must not look finalized
        frame = snapshot(db, watch_ids=[], bar=(instrument.id, "1h"), since={}, now=runner._clock(), stale_seconds=15, eurusd_live=True)
        assert len(frame.bars) == 2
        assert all(bar["source"] == "twelvedata" for bar in frame.bars)
        assert all(not bar["is_final"] for bar in frame.bars)


def test_parse_twelvedata_rest_handles_missing_volume_and_filters_open_minute() -> None:
    now = datetime(2026, 12, 21, 11, 32, 5, tzinfo=UTC)
    bars = parse_twelvedata_m1_candles(REAL_GATE_B_REST_PAYLOAD, now_utc=now)
    assert len(bars) == 2
    assert [datetime.fromtimestamp(b.open_time, UTC).strftime("%H:%M") for b in bars] == ["11:29", "11:30"]
    assert bars[-1].close == Decimal("1.07082")
    assert bars[-1].volume == Decimal(0)


def test_parse_twelvedata_ws_ignores_subscribe_status_and_parses_real_price_frames() -> None:
    sub_msg = json.dumps(
        {
            "event": "subscribe-status",
            "status": "ok",
            "success": [{"symbol": "EUR/USD", "exchange": "PHYSICAL CURRENCY", "type": "PHYSICAL_CURRENCY"}],
            "fails": None,
        }
    )
    assert parse_twelvedata_ws_message(sub_msg) is None

    recv = datetime(2026, 12, 21, 11, 31, 42, tzinfo=UTC)
    frame = json.dumps(
        {
            "event": "price",
            "symbol": "EUR/USD",
            "currency_base": "Euro",
            "currency_quote": "US Dollar",
            "type": "Physical Currency",
            "timestamp": 1797852660,
            "price": 1.07089,
        }
    )
    quote = parse_twelvedata_ws_message(frame, received_at=recv)
    assert quote is not None
    assert quote.symbol == "EUR/USD"
    assert quote.price == Decimal("1.07089")
    assert quote.time == datetime.fromtimestamp(1797852660, UTC)
    assert quote.received_at == recv


def test_candle_builder_handles_minute_truncated_ws_ticks_and_rejects_old_minute() -> None:
    builder = TwelveDataCandleBuilder()
    t1 = json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1797852660, "price": 1.07088})
    t2 = json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1797852660, "price": 1.07091})
    t3 = json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1797852720, "price": 1.07090})
    stale_prev = json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1797852660, "price": 1.05000})

    bar1 = builder.update(parse_twelvedata_ws_message(t1))  # type: ignore[arg-type]
    bar2 = builder.update(parse_twelvedata_ws_message(t2))  # type: ignore[arg-type]
    assert bar1 is not None and bar2 is not None
    assert bar2.open == Decimal("1.07088")
    assert bar2.high == Decimal("1.07091")
    assert bar2.close == Decimal("1.07091")

    bar3 = builder.update(parse_twelvedata_ws_message(t3))  # type: ignore[arg-type]
    closed = builder.pop_closed()
    assert bar3 is not None and closed is not None
    assert closed.open_time == 1797852660
    assert closed.close == Decimal("1.07091")
    assert bar3.open_time == 1797852720

    # Tick from previous minute must be ignored completely
    assert builder.update(parse_twelvedata_ws_message(stale_prev)) is None  # type: ignore[arg-type]


def test_feed_runner_uses_received_at_for_freshness_isolates_sim_and_reconciles_rest(db_session: Session) -> None:
    factory = _session_factory(db_session)
    # 2026-12-21 11:31:50Z is Monday (FX open)
    clock_state = {"now": datetime(2026, 12, 21, 11, 31, 50, tzinfo=UTC)}
    rest_calls: list[tuple[str, dict[str, str]]] = []

    def fake_rest_get(url: str, headers: dict[str, str]) -> str:
        rest_calls.append((url, headers))
        return json.dumps(REAL_GATE_B_REST_PAYLOAD)

    runner = FeedRunner(
        _live_settings(),
        factory,
        lambda: clock_state["now"],
        fx_rest_get=fake_rest_get,
    )
    runner.prepare()
    eurusd = runner.registered("EURUSD")
    assert ("twelvedata", "EUR/USD") in runner._by_source

    # Minute-truncated timestamp 11:31:00Z received at 11:31:50Z -> LiveQuote.ts must be 11:31:50Z
    frame = json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1797852660, "price": 1.07089})
    assert runner.handle_twelvedata_message(frame) is True

    # Simulator tick with newer timestamp must NOT overwrite twelvedata while eurusd_live=True
    with factory() as db:
        wrote_sim = write_quote(
            db,
            eurusd.instrument_id,
            Decimal("1.99999"),
            clock_state["now"] + timedelta(seconds=5),
            "simulated",
            source="simulated",
            protect_sources=("twelvedata",),
        )
        db.commit()
    assert wrote_sim is False

    # SSE stream at 11:31:55Z reports state=live (NOT stale despite provider timestamp 11:31:00Z)
    with factory() as db:
        frame_out = snapshot(
            db,
            watch_ids=[eurusd.instrument_id],
            bar=(eurusd.instrument_id, "1m"),
            since={},
            now=datetime(2026, 12, 21, 11, 31, 55, tzinfo=UTC),
            stale_seconds=15,
            eurusd_live=True,
        )
        assert len(frame_out.quotes) == 1
        assert frame_out.quotes[0]["source"] == "twelvedata"
        assert frame_out.quotes[0]["state"] == "live"
        assert frame_out.bars[0]["is_final"] is False

    # REST reconciliation replaces/finalizes completed bars using Authorization header (no key in URL)
    clock_state["now"] = datetime(2026, 12, 21, 11, 32, 5, tzinfo=UTC)
    written = runner.backfill_twelvedata(600.0)
    assert written == 2
    assert len(rest_calls) == 1
    assert "apikey=" not in rest_calls[0][0]
    assert rest_calls[0][1]["Authorization"] == "apikey td-test-fake-key"

    with factory() as db:
        inst = db.scalar(select(Instrument).where(Instrument.id == eurusd.instrument_id))
        assert inst is not None
        series = list_candles(db, inst, interval="1m", limit=10, eurusd_live=True)
        assert series.source == "twelvedata"
        final_bars = [b for b in series.bars if b.is_final]
        assert len(final_bars) == 2

    # Rollback (no protect_sources): simulated quote with newer ts cleanly replaces twelvedata
    with factory() as db:
        wrote_after_disable = write_quote(
            db,
            eurusd.instrument_id,
            Decimal("1.08000"),
            clock_state["now"] + timedelta(seconds=10),
            "simulated",
            source="simulated",
        )
        db.commit()
    assert wrote_after_disable is True


def test_twelvedata_finalizer_skips_rest_when_fx_market_closed_and_publishes_large_gap(db_session: Session) -> None:
    factory = _session_factory(db_session)
    # Saturday 2026-12-26 12:00 UTC (FX market closed)
    sat_now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    calls = 0

    def fake_rest_get(url: str, headers: dict[str, str]) -> str:
        nonlocal calls
        calls += 1
        return json.dumps(REAL_GATE_B_REST_PAYLOAD)

    runner = FeedRunner(
        _live_settings(reconcile_seconds=600.0),
        factory,
        lambda: sat_now,
        fx_rest_get=fake_rest_get,
    )
    runner.prepare()

    async def _run() -> None:
        stop = asyncio.Event()
        sleeps = 0

        async def fake_sleep(_sec: float) -> None:
            nonlocal sleeps
            sleeps += 1
            if sleeps >= 2:
                stop.set()

        runner._sleep = fake_sleep
        await runner.run_twelvedata_finalizer(stop)

    asyncio.run(_run())
    assert calls == 0  # Zero REST credits burned while FX market is closed

    # Gap > 5000 minutes (~3.5 days) publishes backfill_gap in feed_status.detail.twelvedata
    open_now = datetime(2026, 12, 21, 11, 32, 5, tzinfo=UTC)
    runner._clock = lambda: open_now
    old_watermark = open_now - timedelta(minutes=6000)
    runner.backfill_twelvedata(None, since_open_time=old_watermark)
    assert runner.fx_backfill_gap is not None
    with factory() as db:
        st = read_feed_status(db)
        assert st is not None
        assert "twelvedata" in st.detail
        assert "backfill_gap" in st.detail["twelvedata"]
    # Clearing gap removes backfill_gap from feed_status
    runner.backfill_twelvedata(None, since_open_time=open_now - timedelta(minutes=10))
    assert runner.fx_backfill_gap is None
    with factory() as db:
        st = read_feed_status(db)
        assert st is not None
        assert "backfill_gap" not in st.detail["twelvedata"]


def test_run_twelvedata_connects_subscribes_and_stops_cleanly(db_session: Session) -> None:
    factory = _session_factory(db_session)
    now = datetime(2026, 12, 21, 11, 32, 5, tzinfo=UTC)
    seen_sub: list[dict] = []
    tick_done = asyncio.Event()

    @asynccontextmanager
    async def fake_connect(url: str, sub: dict):
        assert "apikey=td-test-fake-key" in url
        seen_sub.append(sub)

        async def _gen():
            yield json.dumps({"event": "subscribe-status", "status": "ok"})
            yield json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1797852720, "price": 1.07090})
            await asyncio.Event().wait()

        yield _gen()

    runner = FeedRunner(
        _live_settings(),
        factory,
        lambda: now,
        fx_connect=fake_connect,
        fx_rest_get=lambda _u, _h: json.dumps(REAL_GATE_B_REST_PAYLOAD),
    )
    orig_handle = runner.handle_twelvedata_message

    def signal_handle(raw: str) -> bool:
        ok = orig_handle(raw)
        if ok:
            tick_done.set()
        return ok

    runner.handle_twelvedata_message = signal_handle  # type: ignore[method-assign]

    async def _run() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(runner.run_twelvedata(stop))
        await asyncio.wait_for(tick_done.wait(), timeout=5.0)
        stop.set()
        await asyncio.wait_for(task, timeout=2.0)

    asyncio.run(_run())
    assert seen_sub == [{"action": "subscribe", "params": {"symbols": "EUR/USD"}}]
    with factory() as db:
        eurusd_id = runner.registered("EURUSD").instrument_id
        q = db.scalar(select(LiveQuote).where(LiveQuote.instrument_id == eurusd_id))
        assert q is not None and q.source == "twelvedata" and q.price == Decimal("1.07090")
