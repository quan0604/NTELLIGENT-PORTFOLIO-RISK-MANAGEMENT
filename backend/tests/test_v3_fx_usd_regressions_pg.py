"""Hồi quy 5 lỗi T0–T4: lịch USD (công bố sớm, mất số, WS, sync), cô lập nguồn quote, nến OANDA, reconnect."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import EconomicEvent, Instrument, InstrumentCandle, LiveQuote
from app.feed.oanda import OandaCandleBuilder, OandaQuote
from app.feed.runner import FeedRunner
from app.feed.store import write_quote
from app.market_data.economic_provider import NormalizedEconomicEvent, TradingEconomicsAdapter
from app.market_data.instruments import sync_catalog
from app.services.economic_calendar import upsert_provider_events
from app.services.economic_summary import summarize_economic_release
from app.services.economic_sync import apply_calendar_ws_message, sync_calendar_snapshot
from app.services.stream import snapshot
from tests.conftest import PASSWORD_A, START
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres
URL = "/api/v1/economic-events"


def _ev(**overrides: Any) -> NormalizedEconomicEvent:
    base = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-reg-1",
        code="US_CPI_MOM",
        country="US",
        title="CPI MoM",
        importance=3,
        release_at=START + timedelta(seconds=60),
        period="Nov 2026",
        unit="%",
        previous=Decimal("0.2"),
        forecast=Decimal("0.1"),
        actual=Decimal("0.3"),
        revised_actual=Decimal("0.2"),
        cancelled=False,
        source_url="https://www.bls.gov/cpi/",
        source_updated_at=START,
    )
    return replace(base, **overrides)


def test_actual_before_release_time_stays_scheduled_and_hides_actual_and_summary(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    early = _ev(release_at=START + timedelta(seconds=60), actual=Decimal("0.3"))
    upsert_provider_events(db_session, [early], received_at=START)
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "reg-early@example.com", PASSWORD_A)
    [item] = client.get(URL).json()["items"]
    assert item["status"] == "scheduled"
    assert item["released"] is False
    assert item["actual"] is None
    assert item["revised_actual"] is None
    assert item["surprise"] is None
    assert item["summary_vi"] is None


def test_newer_empty_snapshot_cannot_wipe_released_actual_but_newer_cancel_can(
    db_session: Session,
) -> None:
    released = _ev(release_at=START - timedelta(minutes=5), actual=Decimal("0.3"), source_updated_at=START)
    upsert_provider_events(db_session, [released], received_at=START)
    db_session.commit()

    # Snapshot có LastUpdate mới hơn nhưng Actual rỗng -> KHÔNG được xóa actual
    newer_empty = replace(
        released,
        actual=None,
        revised_actual=None,
        source_updated_at=START + timedelta(minutes=2),
    )
    upsert_provider_events(db_session, [newer_empty], received_at=START + timedelta(minutes=2))
    db_session.commit()

    row = db_session.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "te-reg-1"))
    assert row is not None
    assert row.actual == Decimal("0.3")
    assert row.revised_actual == Decimal("0.2")
    assert row.status == "released"

    # Hủy KHÔNG có timestamp mới hơn -> KHÔNG được xóa actual
    cancel_old = replace(
        released,
        actual=None,
        cancelled=True,
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [cancel_old], received_at=START + timedelta(minutes=3))
    db_session.commit()
    db_session.refresh(row)
    assert row.actual == Decimal("0.3")
    assert row.status == "released"

    # Sửa actual với timestamp mới hơn -> ĐƯỢC phép cập nhật
    revised_val = replace(
        released,
        actual=Decimal("0.4"),
        source_updated_at=START + timedelta(minutes=4),
    )
    upsert_provider_events(db_session, [revised_val], received_at=START + timedelta(minutes=4))
    db_session.commit()
    db_session.refresh(row)
    assert row.actual == Decimal("0.4")
    assert row.status == "released"

    # Hủy có bằng chứng cancelled=True VÀ timestamp mới hơn -> ĐƯỢC chuyển cancelled
    cancel_new = replace(
        released,
        actual=None,
        cancelled=True,
        source_updated_at=START + timedelta(minutes=5),
    )
    upsert_provider_events(db_session, [cancel_new], received_at=START + timedelta(minutes=5))
    db_session.commit()
    db_session.refresh(row)
    assert row.status == "cancelled"
    assert row.actual is None


def test_ws_parser_merges_by_id_and_rejects_missing_timestamp_over_snapshot() -> None:
    adapter = TradingEconomicsAdapter()
    snapshot_events = adapter.parse_snapshot([
        {
            "CalendarId": "3001",
            "Date": "2026-11-16T09:10:00",
            "Country": "United States",
            "Category": "Inflation Rate",
            "Event": "CPI MoM",
            "Reference": "Oct",
            "Importance": 3,
            "Previous": "0.2%",
            "Forecast": "0.1%",
            "Actual": "",
            "URL": "/united-states/inflation-cpi",
            "LastUpdate": "2026-11-16T09:00:00",
        }
    ])
    by_id = {ev.provider_event_id: ev for ev in snapshot_events}

    # Keepalive bị bỏ qua
    assert adapter.parse_ws_message(json.dumps({"topic": "keepalive"}), existing_by_id=by_id) == []

    # WS chữ thường thiếu LastUpdate -> mặc định không được ghi đè snapshot có LastUpdate
    no_ts_ws = json.dumps({
        "calendarId": "3001",
        "country": "United States",
        "actual": "0.3%",
    })
    assert adapter.parse_ws_message(no_ts_ws, existing_by_id=by_id) == []

    # WS chữ thường có LastUpdate mới hơn -> ghép đúng vào snapshot theo ID
    good_ws = json.dumps({
        "calendarId": "3001",
        "country": "United States",
        "actual": "0%",
        "revised": "0.1%",
        "lastUpdate": "2026-11-16T09:10:05",
    })
    [merged] = adapter.parse_ws_message(good_ws, existing_by_id=by_id)
    assert merged.provider_event_id == "3001"
    assert merged.title == "CPI MoM"
    assert merged.period == "Oct"
    assert merged.actual == Decimal("0")
    assert merged.revised_actual == Decimal("0.1")
    assert merged.forecast == Decimal("0.1")
    assert merged.source_url == "https://tradingeconomics.com/united-states/inflation-cpi"


def test_calendar_sync_helpers_respect_live_flag_and_work_with_mocks(db_session: Session) -> None:
    called = False

    def fake_get(url: str) -> str:
        nonlocal called
        called = True
        assert "c=dummy-key" in url
        return json.dumps([
            {
                "CalendarId": "sync-1",
                "Date": "2026-11-16T09:05:00",
                "Country": "United States",
                "Category": "CPI",
                "Event": "Core CPI MoM",
                "Importance": 3,
                "Previous": "0.2%",
                "Forecast": "0.2%",
                "Actual": "",
                "SourceURL": "https://www.bls.gov/cpi/",
                "LastUpdate": "2026-11-16T08:50:00",
            }
        ])

    off = Settings(_env_file=None, usd_calendar_live=False, trading_economics_api_key=SecretStr("dummy-key"))
    assert sync_calendar_snapshot(db_session, off, http_get=fake_get, received_at=START) == 0
    assert called is False

    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("dummy-key"))
    assert sync_calendar_snapshot(db_session, on, http_get=fake_get, received_at=START) == 1
    assert called is True
    db_session.commit()

    ws_frame = json.dumps({
        "calendarId": "sync-1",
        "country": "United States",
        "actual": "0.3%",
        "lastUpdate": "2026-11-16T09:05:03",
    })
    assert apply_calendar_ws_message(db_session, on, ws_frame, received_at=START + timedelta(minutes=10)) == 1
    db_session.commit()

    row = db_session.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "sync-1"))
    assert row is not None
    assert row.actual == Decimal("0.3")
    assert row.source_url == "https://www.bls.gov/cpi/"


def test_same_minute_late_tick_never_pulls_close_backwards() -> None:
    builder = OandaCandleBuilder()
    t05 = datetime(2026, 12, 21, 3, 0, 5, tzinfo=UTC)
    t10 = datetime(2026, 12, 21, 3, 0, 10, tzinfo=UTC)
    t06 = datetime(2026, 12, 21, 3, 0, 6, tzinfo=UTC)

    builder.update(OandaQuote("EUR_USD", t05, Decimal("1.10"), Decimal("1.10"), Decimal("1.10")))
    builder.update(OandaQuote("EUR_USD", t10, Decimal("1.11"), Decimal("1.11"), Decimal("1.11")))
    bar = builder.update(OandaQuote("EUR_USD", t06, Decimal("1.09"), Decimal("1.09"), Decimal("1.09")))

    assert bar.open == Decimal("1.10")
    assert bar.high == Decimal("1.11")
    assert bar.low == Decimal("1.09")
    assert bar.close == Decimal("1.11")  # Giữ close của tick giây 10, không lùi về 1.09
    assert bar.volume == Decimal(3)


def test_live_quote_source_isolation_and_sse_never_mislabels_simulated_as_oanda(
    db_session: Session,
) -> None:
    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None

    # 1. Ghi quote OANDA
    assert write_quote(db_session, inst.id, Decimal("1.08500"), START, "live", source="oanda") is True
    # 2a. Khi đang bật eurusd_live (protect_sources=("oanda",)), quote simulated mới hơn cũng KHÔNG được ghi đè
    assert (
        write_quote(
            db_session,
            inst.id,
            Decimal("1.99999"),
            START + timedelta(seconds=30),
            "simulated",
            source="simulated",
            protect_sources=("oanda",),
        )
        is False
    )
    db_session.commit()

    q = db_session.scalar(select(LiveQuote).where(LiveQuote.instrument_id == inst.id))
    assert q is not None
    assert q.source == "oanda"
    assert q.price == Decimal("1.08500")

    # 2b. Khi đã tắt OANDA (mặc định protect_sources=()), quote simulated MỚI HƠN được phép khôi phục
    assert (
        write_quote(
            db_session,
            inst.id,
            Decimal("1.08600"),
            START + timedelta(seconds=45),
            "simulated",
            source="simulated",
        )
        is True
    )
    db_session.commit()
    db_session.refresh(q)
    assert q.source == "simulated"
    assert q.price == Decimal("1.08600")

    # Khôi phục lại quote oanda để kiểm tra SSE ở bước 3
    assert write_quote(db_session, inst.id, Decimal("1.08500"), START, "live", source="oanda") is True
    db_session.commit()
    db_session.refresh(q)

    # 3. SSE khi bật eurusd_live phản ánh đúng nguồn `oanda`
    frame = snapshot(
        db_session, watch_ids=[inst.id], bar=None, since={}, now=START, stale_seconds=15, eurusd_live=True
    )
    assert len(frame.quotes) == 1
    assert frame.quotes[0]["source"] == "oanda"

    # 4. Nếu quote trong DB là `simulated`, SSE KHÔNG được gắn nhãn `oanda` chỉ vì eurusd_live=True
    q.source = "simulated"
    q.state = "live"
    db_session.commit()
    frame_hidden = snapshot(
        db_session, watch_ids=[inst.id], bar=None, since={}, now=START, stale_seconds=15, eurusd_live=True
    )
    assert frame_hidden.quotes == []


def test_feed_runner_oanda_stream_backfill_and_excludes_eurusd_from_simulator(
    db_session: Session,
) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    now = START
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_api_token=SecretStr("mock-token"),
        oanda_account_id="001-001-0000000-001",
    )

    class _FakeStream:
        def __init__(self, lines: list[str]) -> None:
            self._lines = lines

        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            for line in self._lines:
                yield line

    stop = asyncio.Event()
    rest_calls: list[str] = []

    def fake_oanda_rest(url: str, headers: dict[str, str]) -> str:
        rest_calls.append(url)
        assert headers.get("Authorization") == "Bearer mock-token"
        return json.dumps({
            "instrument": "EUR_USD",
            "granularity": "M1",
            "candles": [
                {
                    "complete": True,
                    "volume": 12,
                    "time": "2026-11-16T08:59:00.000000000Z",
                    "mid": {"o": "1.08100", "h": "1.08150", "l": "1.08080", "c": "1.08120"},
                }
            ],
        })

    @asynccontextmanager
    async def fake_oanda_connect(url: str, headers: dict[str, str]):
        assert "pricing/stream" in url
        yield _FakeStream([
            json.dumps({
                "type": "PRICE",
                "instrument": "EUR_USD",
                "time": "2026-11-16T09:00:05.000000000Z",
                "bids": [{"price": "1.08200"}],
                "asks": [{"price": "1.08220"}],
            })
        ])
        stop.set()

    runner = FeedRunner(
        settings,
        factory,
        lambda: now,
        oanda_connect=fake_oanda_connect,
        oanda_rest_get=fake_oanda_rest,
        sleep=lambda _s: asyncio.sleep(0),
    )
    runner.prepare()
    # EURUSD phải bị loại khỏi simulator khi bật eurusd_live
    assert runner._sim is not None
    assert "EURUSD" not in [item.symbol for item in runner._sim._instruments]  # noqa: SLF001

    # Chạy 1 vòng OANDA (backfill REST + 1 tick PRICE)
    asyncio.run(runner.run_oanda(stop))
    assert len(rest_calls) == 1

    with factory() as check_db:
        inst = check_db.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert inst is not None
        candles = check_db.scalars(
            select(InstrumentCandle)
            .where(InstrumentCandle.instrument_id == inst.id, InstrumentCandle.source == "oanda")
            .order_by(InstrumentCandle.open_time)
        ).all()
        assert len(candles) == 2
        assert candles[0].is_final is True
        assert candles[0].close == Decimal("1.08120")
        assert candles[1].is_final is False
        assert candles[1].close == Decimal("1.08210")

        q = check_db.scalar(select(LiveQuote).where(LiveQuote.instrument_id == inst.id))
        assert q is not None
        assert q.source == "oanda"
        assert q.price == Decimal("1.08210")


def test_summary_distinguishes_previous_revision_and_non_gov_source() -> None:
    from app.schemas.economic import EconomicEventOut

    ev = EconomicEventOut(
        id="1",
        release_at=START - timedelta(minutes=5),
        country="US",
        title="CPI MoM",
        importance=3,
        unit="%",
        previous="0.2",
        forecast="0.2",
        actual="0.3",
        released=True,
        surprise="above",
        is_simulated=False,
        status="released",
        period="11/2026",
        revised_actual="0.1",
        source_url="https://tradingeconomics.com/united-states/inflation-cpi",
        source_updated_at=START,
        summary_vi=None,
    )
    text = summarize_economic_release(ev)
    assert text is not None
    assert "kỳ trước điều chỉnh thành 0,1%" in text

    speech = ev.model_copy(
        update={"actual": None, "forecast": None, "previous": None, "revised_actual": None, "surprise": None}
    )
    speech_text = summarize_economic_release(speech)
    assert speech_text is not None
    assert "(xem nguồn)" in speech_text
    assert "chính thức" not in speech_text


def test_default_feed_runner_has_oanda_and_calendar_wiring(db_session: Session) -> None:
    """`FeedRunner` dựng giống `app/feed/__main__.py` phải có sẵn hook OANDA và worker lịch USD."""
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(_env_file=None)
    runner = FeedRunner(settings, factory, lambda: START)
    assert callable(runner._oanda_connect)  # noqa: SLF001
    assert callable(runner._oanda_rest_get)  # noqa: SLF001
    assert runner._calendar_worker is not None  # noqa: SLF001


def test_oanda_rollover_finalizes_prev_minute_and_rest_replaces_canonical(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    runner = FeedRunner(settings, factory, lambda: START)
    runner.prepare()

    def frame(ts: str, bid: str, ask: str) -> str:
        return json.dumps({
            "type": "PRICE",
            "instrument": "EUR_USD",
            "time": ts,
            "bids": [{"price": bid}],
            "asks": [{"price": ask}],
        })

    assert runner.handle_oanda_message(frame("2026-11-16T09:00:05Z", "1.10", "1.12"))
    assert runner.handle_oanda_message(frame("2026-11-16T09:01:05Z", "1.11", "1.13"))

    with factory() as check:
        inst = check.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert inst is not None
        bar = check.scalar(
            select(InstrumentCandle).where(
                InstrumentCandle.instrument_id == inst.id,
                InstrumentCandle.source == "oanda",
                InstrumentCandle.open_time == START,
            )
        )
        assert bar is not None and bar.is_final is True
        assert bar.close == Decimal("1.11")

    # REST M1 hoàn tất (nguồn chuẩn) vẫn cập nhật được bar đã chốt tạm
    canonical = [
        OandaQuote("EUR_USD", START, Decimal("1.105"), Decimal("1.105"), Decimal("1.105"))
    ]
    from app.market_data.intraday_synthetic import Candle

    rest_bar = Candle(
        open_time=int(canonical[0].time.timestamp()),
        open=Decimal("1.10100"),
        high=Decimal("1.11900"),
        low=Decimal("1.09900"),
        close=Decimal("1.11500"),
        volume=Decimal("42"),
    )
    assert runner.apply_oanda_history([rest_bar], None, 0) == 1
    with factory() as check:
        inst = check.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert inst is not None
        bar = check.scalar(
            select(InstrumentCandle).where(
                InstrumentCandle.instrument_id == inst.id,
                InstrumentCandle.source == "oanda",
                InstrumentCandle.open_time == START,
            )
        )
        assert bar is not None and bar.is_final is True
        assert bar.close == Decimal("1.11500")
        assert bar.volume == Decimal("42")


def test_oanda_finalizer_runs_rest_reconciliation_while_stream_open(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    stop = asyncio.Event()
    calls = 0

    def fake_rest(_url: str, _headers: dict[str, str]) -> str:
        nonlocal calls
        calls += 1
        stop.set()
        return json.dumps({
            "instrument": "EUR_USD",
            "granularity": "M1",
            "candles": [{
                "complete": True,
                "volume": 7,
                "time": "2026-11-16T09:00:00.000000000Z",
                "mid": {"o": "1.08", "h": "1.09", "l": "1.07", "c": "1.085"},
            }],
        })

    runner = FeedRunner(
        settings,
        factory,
        lambda: START,
        oanda_rest_get=fake_rest,
        oanda_finalize_seconds=0.0,
        sleep=lambda _s: asyncio.sleep(0),
    )
    runner.prepare()
    asyncio.run(runner.run_oanda_finalizer(stop))
    assert calls == 1


def test_calendar_sync_worker_runs_snapshot_and_ws_and_respects_flag_off(db_session: Session) -> None:
    from app.services.economic_sync import CalendarSyncWorker

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    off = Settings(_env_file=None, usd_calendar_live=False, trading_economics_api_key=SecretStr("mock-key"))
    off_worker = CalendarSyncWorker(off, factory, lambda: START)
    stop_off = asyncio.Event()
    asyncio.run(off_worker.run(stop_off))
    assert db_session.scalar(select(EconomicEvent)) is None

    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    stop = asyncio.Event()
    sent: list[str] = []

    class _FakeWs:
        async def send(self, payload: str) -> None:
            sent.append(payload)

        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            yield json.dumps({
                "calendarId": "worker-1",
                "country": "United States",
                "actual": "0.4%",
                "lastUpdate": "2026-11-16T09:05:01",
            })
            stop.set()

    @asynccontextmanager
    async def fake_ws(url: str):
        assert "client=mock-key" in url
        yield _FakeWs()

    def fake_get(_url: str) -> str:
        return json.dumps([{
            "CalendarId": "worker-1",
            "Date": "2026-11-16T09:05:00",
            "Country": "United States",
            "Category": "CPI",
            "Event": "CPI Worker Test",
            "Importance": 3,
            "Previous": "0.2%",
            "Forecast": "0.3%",
            "Actual": "",
            "LastUpdate": "2026-11-16T08:00:00",
        }])

    worker = CalendarSyncWorker(
        on,
        factory,
        lambda: START + timedelta(minutes=10),
        http_get=fake_get,
        ws_connect=fake_ws,
        poll_seconds=0.0,
        sleep=lambda _s: asyncio.sleep(0),
    )
    assert worker.sync_once() == 1
    asyncio.run(worker.run_ws_loop(stop))
    assert sent == [json.dumps({"topic": "calendar"})]

    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "worker-1"))
        assert row is not None
        assert row.actual == Decimal("0.4")
        assert row.status == "released"
