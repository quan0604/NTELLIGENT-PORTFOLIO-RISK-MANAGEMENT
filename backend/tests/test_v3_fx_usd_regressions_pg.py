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

    # WS chữ thường thiếu LastUpdate -> ứng viên không chắc thứ tự (không âm thầm bỏ qua,
    # cũng không được ghi đè snapshot): tầng đồng bộ cách ly + đối soát snapshot có mốc.
    no_ts_ws = json.dumps({
        "calendarId": "3001",
        "country": "United States",
        "actual": "0.3%",
    })
    [uncertain] = adapter.parse_ws_message(no_ts_ws, existing_by_id=by_id)
    assert uncertain.ordering_uncertain is True
    assert uncertain.actual == Decimal("0.3")
    assert uncertain.title == "CPI MoM"
    assert uncertain.source_updated_at == datetime(2026, 11, 16, 9, 0, tzinfo=UTC)

    # Frame thiếu mốc nhưng trùng hoàn toàn snapshot là bản trùng -> bỏ qua an toàn ([]).
    duplicate_ws = json.dumps({
        "calendarId": "3001",
        "country": "United States",
        "actual": "",
    })
    assert adapter.parse_ws_message(duplicate_ws, existing_by_id=by_id) == []

    # Bản tin cũ hơn snapshot (lastUpdate nhỏ hơn) -> bị loại theo thứ tự thời gian nguồn.
    old_ws = json.dumps({
        "calendarId": "3001",
        "country": "United States",
        "actual": "9.9%",
        "lastUpdate": "2026-11-16T08:00:00",
    })
    assert adapter.parse_ws_message(old_ws, existing_by_id=by_id) == []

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

    async def _sleep(seconds: float) -> None:
        # Tôn trọng khoảng chờ dài (finalizer 60 giây) để harness không quay vòng giả lập;
        # backoff ngắn vẫn tức thì như trước.
        await asyncio.sleep(0 if seconds < 60 else seconds)

    runner = FeedRunner(
        settings,
        factory,
        lambda: now,
        oanda_connect=fake_oanda_connect,
        oanda_rest_get=fake_oanda_rest,
        sleep=_sleep,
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
        # Nến phút đã qua do tick tổng hợp là nến tạm: chưa được đối soát REST
        # nên `is_final` phải False, không được thể hiện như nến M1 hoàn tất.
        assert bar is not None and bar.is_final is False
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
    # Nội dung worker gửi được kiểm trực tiếp theo literal hợp đồng nhà cung cấp
    # (docs.tradingeconomics.com/economic_calendar/streaming/), không suy từ helper nội bộ.
    assert sent == ['{"topic": "subscribe", "to": "calendar"}']
    assert json.loads(sent[0]) == {"topic": "subscribe", "to": "calendar"}

    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "worker-1"))
        assert row is not None
        assert row.actual == Decimal("0.4")
        assert row.status == "released"


def test_empty_actual_snapshot_with_different_unit_preserves_actual_unit_period_and_surprise(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    published = _ev(
        provider_event_id="te-unit-keep",
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="K",
        previous=Decimal("170"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=None,
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [published], received_at=START)
    db_session.commit()

    # Snapshot mới hơn gửi Actual rỗng và Forecast=0.2M, Previous=0.17M, kỳ khác
    mismatched_empty = replace(
        published,
        actual=None,
        forecast=Decimal("0.2"),
        previous=Decimal("0.17"),
        unit="M",
        period="Dec 2026",
        source_updated_at=START + timedelta(minutes=2),
    )
    upsert_provider_events(db_session, [mismatched_empty], received_at=START + timedelta(minutes=2))
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "unit-keep@example.com", PASSWORD_A)
    [item] = client.get(URL).json()["items"]
    assert item["status"] == "released"
    assert item["actual"] == "200"
    assert item["unit"] == "K"
    assert item["forecast"] == "180"
    assert item["previous"] == "170"
    assert item["period"] == "Nov 2026"
    assert item["surprise"] == "above"
    assert "199,8" not in (item["summary_vi"] or "")
    assert "200 K" in (item["summary_vi"] or "")


def test_ws_empty_actual_with_mismatched_unit_preserves_snapshot_unit_and_values() -> None:
    adapter = TradingEconomicsAdapter()
    [snap] = adapter.parse_snapshot([{
        "CalendarId": "te-ws-unit",
        "Date": "2026-11-16T08:55:00",
        "Country": "United States",
        "Category": "Payrolls",
        "Event": "Nonfarm Payrolls",
        "Reference": "Nov 2026",
        "Importance": 3,
        "Previous": "170K",
        "Forecast": "180K",
        "Actual": "200K",
        "LastUpdate": "2026-11-16T08:55:10",
    }])
    [merged] = adapter.parse_ws_message(
        json.dumps({
            "calendarId": "te-ws-unit",
            "country": "United States",
            "actual": "",
            "forecast": "0.2M",
            "previous": "0.17M",
            "lastUpdate": "2026-11-16T08:56:00",
        }),
        existing_by_id={snap.provider_event_id: snap},
    )
    assert merged.actual == Decimal("200")
    assert merged.unit == "K"
    assert merged.forecast == Decimal("180")
    assert merged.previous == Decimal("170")
    assert merged.period == "Nov 2026"


def test_calendar_worker_retries_after_transient_db_error_and_preserves_data(db_session: Session) -> None:
    from contextlib import contextmanager
    from sqlalchemy.exc import OperationalError
    from app.services.economic_sync import CalendarSyncWorker

    base_factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    upsert_provider_events(
        db_session,
        [_ev(provider_event_id="retry-1", release_at=START - timedelta(minutes=5), actual=Decimal("0.3"), unit="%")],
        received_at=START,
    )
    db_session.commit()

    attempts = 0
    rollbacks = 0
    stop = asyncio.Event()

    class _FlakySession:
        def __init__(self, inner: Session) -> None:
            self._inner = inner

        def __getattr__(self, name: str) -> Any:
            return getattr(self._inner, name)

        def commit(self) -> None:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise OperationalError("COMMIT", {}, Exception("transient db error"))
            self._inner.commit()
            stop.set()

        def rollback(self) -> None:
            nonlocal rollbacks
            rollbacks += 1
            self._inner.rollback()

    @contextmanager
    def flaky_factory():
        with base_factory() as inner:
            yield _FlakySession(inner)

    def fake_get(_url: str) -> str:
        return json.dumps([{
            "CalendarId": "retry-1",
            "Date": "2026-11-16T08:55:00",
            "Country": "United States",
            "Category": "CPI",
            "Event": "CPI MoM",
            "Reference": "Nov 2026",
            "Importance": 3,
            "Previous": "0.2%",
            "Forecast": "0.1%",
            "Actual": "0.3%",
            "LastUpdate": "2026-11-16T09:01:00",
        }, {
            "CalendarId": "retry-2",
            "Date": "2026-11-16T08:56:00",
            "Country": "United States",
            "Category": "CPI",
            "Event": "Core CPI MoM",
            "Reference": "Nov 2026",
            "Importance": 3,
            "Previous": "0.2%",
            "Forecast": "0.2%",
            "Actual": "0",
            "LastUpdate": "2026-11-16T09:01:00",
        }])

    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        await asyncio.sleep(0)

    worker = CalendarSyncWorker(
        on,
        flaky_factory,  # type: ignore[arg-type]
        lambda: START + timedelta(minutes=2),
        http_get=fake_get,
        poll_seconds=5.0,
        sleep=fake_sleep,
    )
    asyncio.run(worker.run_snapshot_loop(stop))

    assert attempts == 2
    assert rollbacks >= 1
    assert sleeps and sleeps[0] <= 5.0

    with base_factory() as check:
        rows = {
            r.provider_event_id: r
            for r in check.scalars(select(EconomicEvent).where(EconomicEvent.provider_event_id.in_(["retry-1", "retry-2"])))
        }
        assert rows["retry-1"].actual == Decimal("0.3")
        assert rows["retry-2"].actual == Decimal("0")
        assert rows["retry-2"].status == "released"


def test_oanda_chunked_backfill_from_db_watermark_closes_long_gap_and_reports_cap(db_session: Session) -> None:
    from urllib.parse import parse_qs, urlparse
    from app.feed.store import upsert_candle
    from app.market_data.intraday_synthetic import Candle

    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None
    watermark = START
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(int(watermark.timestamp()), Decimal("1.08000"), Decimal("1.08020"), Decimal("1.07990"), Decimal("1.08010"), Decimal("5")),
        source="oanda",
        final=True,
    )
    db_session.commit()

    def _bar_dict(minute_offset: int, close_px: str) -> dict[str, Any]:
        ts = (watermark + timedelta(minutes=minute_offset)).isoformat().replace("+00:00", "Z")
        return {
            "complete": True,
            "volume": 10 + (minute_offset % 5),
            "time": ts,
            "mid": {"o": "1.08000", "h": close_px, "l": "1.07950", "c": close_px},
        }

    # Trang 1: 500 nến (0..499); Trang 2: 190 nến (510..699, để hở 10 phút thị trường đóng không bịa nến)
    page1 = [_bar_dict(i, "1.08100") for i in range(500)]
    page2 = [_bar_dict(i, "1.08200") for i in range(510, 700)]
    requested_froms: list[str] = []

    def fake_rest(url: str, _headers: dict[str, str]) -> str:
        qs = parse_qs(urlparse(url).query)
        from_val = qs["from"][0]
        requested_froms.append(from_val)
        if len(requested_froms) == 1:
            return json.dumps({"instrument": "EUR_USD", "granularity": "M1", "candles": page1})
        return json.dumps({"instrument": "EUR_USD", "granularity": "M1", "candles": page2})

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    now = watermark + timedelta(minutes=700)
    runner = FeedRunner(settings, factory, lambda: now, oanda_rest_get=fake_rest)
    runner.prepare()

    saved = runner.backfill_oanda(None)
    assert saved == 690
    assert len(requested_froms) == 2
    assert runner.oanda_backfill_gap is None

    with factory() as check:
        times = check.scalars(
            select(InstrumentCandle.open_time)
            .where(InstrumentCandle.instrument_id == inst.id, InstrumentCandle.source == "oanda")
            .order_by(InstrumentCandle.open_time)
        ).all()
        assert len(times) == 690
        # Khoảng đóng cửa 500..509 không bị tự lấp
        assert (watermark + timedelta(minutes=505)) not in times

    # Kiểm khi chạm trần max_pages=1 -> ghi rõ khoảng chưa bù
    requested_froms.clear()
    runner.backfill_oanda(None, since_open_time=watermark, max_pages=1)
    assert runner.oanda_backfill_gap is not None
    assert runner.oanda_backfill_gap[0] == watermark + timedelta(minutes=500)
    assert runner.oanda_backfill_gap[1] == now


def test_ws_new_period_with_empty_actual_preserves_old_period_and_surprise(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    published = _ev(
        provider_event_id="te-period-bleed",
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="K",
        previous=Decimal("170"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=None,
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [published], received_at=START)
    db_session.commit()

    on = Settings(_env_file=None, usd_calendar_live=True)
    ws_frame = json.dumps({
        "calendarId": "te-period-bleed",
        "country": "United States",
        "reference": "Dec 2026",
        "actual": "",
        "forecast": "225K",
        "lastUpdate": "2026-11-16T09:10:00",
    })
    assert apply_calendar_ws_message(db_session, on, ws_frame, received_at=START + timedelta(minutes=10)) == 1
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "period-bleed@example.com", PASSWORD_A)
    [item] = client.get(URL).json()["items"]
    assert item["period"] == "Nov 2026"
    assert item["actual"] == "200"
    assert item["unit"] == "K"
    assert item["forecast"] == "180"
    assert item["surprise"] == "above"
    assert "25 K" not in (item["summary_vi"] or "")
    assert "Dec 2026" not in (item["summary_vi"] or "")
    assert "Nov 2026" in (item["summary_vi"] or "")


def test_zero_actual_preserved_on_cross_period_empty_ws(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    published = _ev(
        provider_event_id="te-zero-period",
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="K",
        previous=Decimal("5"),
        forecast=Decimal("10"),
        actual=Decimal("0"),
        revised_actual=None,
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [published], received_at=START)
    db_session.commit()

    on = Settings(_env_file=None, usd_calendar_live=True)
    ws_frame = json.dumps({
        "calendarId": "te-zero-period",
        "country": "United States",
        "reference": "Dec 2026",
        "actual": "",
        "forecast": "25K",
        "lastUpdate": "2026-11-16T09:10:00",
    })
    assert apply_calendar_ws_message(db_session, on, ws_frame, received_at=START + timedelta(minutes=10)) == 1
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "zero-period@example.com", PASSWORD_A)
    [item] = client.get(URL).json()["items"]
    assert item["actual"] == "0"
    assert item["period"] == "Nov 2026"
    assert item["forecast"] == "10"
    assert item["surprise"] == "below"
    assert item["status"] == "released"


def test_convert_metric_unit_scale_family() -> None:
    from app.market_data.economic_provider import convert_metric_unit

    assert convert_metric_unit(Decimal("0.18"), "M", "K") == Decimal("180")
    assert convert_metric_unit(Decimal("180"), "k", "M") == Decimal("0.18")
    assert convert_metric_unit(Decimal("1.5"), "B", "M") == Decimal("1500")
    assert convert_metric_unit(Decimal("0.2"), "%", "%") == Decimal("0.2")
    assert convert_metric_unit(Decimal("2.5"), "%", "K") is None
    assert convert_metric_unit(Decimal("0.18"), "", "K") is None


def test_snapshot_revised_018m_converts_to_180k_against_existing_200k(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    published = _ev(
        provider_event_id="te-rev-scale",
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="K",
        previous=Decimal("190"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=None,
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [published], received_at=START)
    db_session.commit()

    adapter = TradingEconomicsAdapter()
    events = adapter.parse_snapshot([{
        "CalendarId": "te-rev-scale",
        "Date": "2026-11-16T08:55:00",
        "Country": "United States",
        "Category": "Payrolls",
        "Event": "CPI MoM",
        "Reference": "Nov 2026",
        "Importance": 3,
        "Previous": "",
        "Forecast": "",
        "Actual": "",
        "Revised": "0.18M",
        "LastUpdate": "2026-11-16T09:10:00",
    }])
    upsert_provider_events(db_session, events, received_at=START + timedelta(minutes=10))
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "rev-scale@example.com", PASSWORD_A)
    [item] = client.get(URL).json()["items"]
    assert item["actual"] == "200"
    assert item["unit"] == "K"
    assert item["revised_actual"] == "180"
    assert "kỳ trước điều chỉnh thành 180 K" in (item["summary_vi"] or "")
    assert "0,18 K" not in (item["summary_vi"] or "")


def test_revised_with_incompatible_unit_or_different_period_is_dropped(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    base_a = _ev(
        provider_event_id="te-rev-bad-unit",
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="K",
        previous=Decimal("190"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=None,
        source_updated_at=START,
    )
    base_b = _ev(
        provider_event_id="te-rev-bad-period",
        release_at=START - timedelta(minutes=4),
        period="Nov 2026",
        unit="K",
        previous=Decimal("190"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=None,
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [base_a, base_b], received_at=START)
    db_session.commit()

    adapter = TradingEconomicsAdapter()
    events = adapter.parse_snapshot([
        {
            "CalendarId": "te-rev-bad-unit",
            "Date": "2026-11-16T08:55:00",
            "Country": "United States",
            "Category": "Payrolls",
            "Event": "CPI MoM",
            "Reference": "Nov 2026",
            "Importance": 3,
            "Actual": "",
            "Revised": "2.5%",
            "LastUpdate": "2026-11-16T09:10:00",
        },
        {
            "CalendarId": "te-rev-bad-period",
            "Date": "2026-11-16T08:56:00",
            "Country": "United States",
            "Category": "Payrolls",
            "Event": "CPI MoM",
            "Reference": "Dec 2026",
            "Importance": 3,
            "Actual": "",
            "Revised": "0.18M",
            "LastUpdate": "2026-11-16T09:10:00",
        },
    ])
    upsert_provider_events(db_session, events, received_at=START + timedelta(minutes=10))
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "rev-drop@example.com", PASSWORD_A)
    items = sorted(client.get(URL).json()["items"], key=lambda x: x["release_at"])
    assert len(items) == 2
    for item in items:
        assert item["period"] == "Nov 2026"
        assert item["actual"] == "200"
        assert item["unit"] == "K"
        assert item["revised_actual"] is None
        assert "điều chỉnh" not in (item["summary_vi"] or "")


def test_feed_status_updates_backfill_gap_while_oanda_stays_live(db_session: Session) -> None:
    from urllib.parse import parse_qs, urlparse
    from app.feed.store import read_feed_status, upsert_candle
    from app.market_data.intraday_synthetic import Candle

    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None
    t0 = START
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(int(t0.timestamp()), Decimal("1.08000"), Decimal("1.08020"), Decimal("1.07990"), Decimal("1.08010"), Decimal("5")),
        source="oanda",
        final=True,
    )
    db_session.commit()

    def _bar(minute_offset: int, px: str) -> dict[str, Any]:
        ts = (t0 + timedelta(minutes=minute_offset)).isoformat().replace("+00:00", "Z")
        return {"complete": True, "volume": 10, "time": ts, "mid": {"o": px, "h": px, "l": px, "c": px}}

    phase = {"step": "cap", "calls": 0}
    now = t0 + timedelta(minutes=1200)

    def fake_rest(url: str, _headers: dict[str, str]) -> str:
        qs = parse_qs(urlparse(url).query)
        assert "from" in qs
        phase["calls"] += 1
        if phase["step"] == "cap":
            return json.dumps({"candles": [_bar(i, "1.08100") for i in range(500)]})
        if phase["step"] == "partial":
            if phase["calls"] == 1:
                return json.dumps({"candles": [_bar(i, "1.08200") for i in range(500, 1000)]})
            raise RuntimeError("transient rest error")
        return json.dumps({"candles": [_bar(i, "1.08300") for i in range(1000, 1200)]})

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    runner = FeedRunner(settings, factory, lambda: now, oanda_rest_get=fake_rest)
    runner.prepare()

    # Giữ feed `oanda` ở trạng thái `live` xuyên suốt cả 3 bước
    assert runner.handle_oanda_message(json.dumps({
        "type": "PRICE",
        "instrument": "EUR_USD",
        "time": t0.isoformat().replace("+00:00", "Z"),
        "bids": [{"price": "1.08000"}],
        "asks": [{"price": "1.08020"}],
    }))
    with factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and fs.detail["oanda"]["state"] == "live"
        assert "backfill_gap" not in fs.detail["oanda"]

    # Bước A: Chạm trần phân trang -> feed_status phải ghi backfill_gap ngay
    runner.backfill_oanda(None, since_open_time=t0, max_pages=1)
    assert runner.health("oanda").state == "live"
    with factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and fs.detail["oanda"]["state"] == "live"
        assert fs.detail["oanda"]["backfill_gap"] == {
            "from": (t0 + timedelta(minutes=500)).isoformat(),
            "to": now.isoformat(),
        }

    # Bước B: Bù được 1 phần rồi lỗi giữa chừng -> khoảng thiếu thu hẹp
    phase.update({"step": "partial", "calls": 0})
    runner.backfill_oanda(None, since_open_time=t0 + timedelta(minutes=500), max_pages=2)
    assert runner.health("oanda").state == "live"
    with factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and fs.detail["oanda"]["state"] == "live"
        assert fs.detail["oanda"]["backfill_gap"] == {
            "from": (t0 + timedelta(minutes=1000)).isoformat(),
            "to": now.isoformat(),
        }

    # Bước C: Bù xong phần còn lại -> xóa backfill_gap
    phase.update({"step": "done", "calls": 0})
    runner.backfill_oanda(None, since_open_time=t0 + timedelta(minutes=1000), max_pages=2)
    assert runner.health("oanda").state == "live"
    with factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and fs.detail["oanda"]["state"] == "live"
        assert "backfill_gap" not in fs.detail["oanda"]


def test_backfill_gap_not_published_when_candle_commit_fails(db_session: Session) -> None:
    from contextlib import contextmanager
    from sqlalchemy.exc import OperationalError
    from app.feed.store import read_feed_status

    base_factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    t0 = START
    now = t0 + timedelta(minutes=900)

    def _bar(minute_offset: int) -> dict[str, Any]:
        ts = (t0 + timedelta(minutes=minute_offset)).isoformat().replace("+00:00", "Z")
        return {"complete": True, "volume": 10, "time": ts, "mid": {"o": "1.08", "h": "1.08", "l": "1.08", "c": "1.08"}}

    def fake_rest(_url: str, _headers: dict[str, str]) -> str:
        return json.dumps({"candles": [_bar(i) for i in range(500)]})

    fail_commit = {"on": False}

    class _FlakySession:
        def __init__(self, inner: Session) -> None:
            self._inner = inner

        def __getattr__(self, name: str) -> Any:
            return getattr(self._inner, name)

        def commit(self) -> None:
            if fail_commit["on"]:
                raise OperationalError("COMMIT", {}, Exception("transient commit failure"))
            self._inner.commit()

    @contextmanager
    def flaky_factory():
        with base_factory() as inner:
            yield _FlakySession(inner)

    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    runner = FeedRunner(settings, flaky_factory, lambda: now, oanda_rest_get=fake_rest)  # type: ignore[arg-type]
    runner.prepare()
    assert runner.handle_oanda_message(json.dumps({
        "type": "PRICE",
        "instrument": "EUR_USD",
        "time": t0.isoformat().replace("+00:00", "Z"),
        "bids": [{"price": "1.08000"}],
        "asks": [{"price": "1.08020"}],
    }))

    fail_commit["on"] = True
    with pytest.raises(OperationalError):
        runner.backfill_oanda(None, since_open_time=t0, max_pages=1)

    assert runner.oanda_backfill_gap is None
    with base_factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and "backfill_gap" not in fs.detail["oanda"]


def test_retained_revised_converts_or_drops_when_new_actual_changes_unit(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    base_k_to_m = _ev(
        provider_event_id="te-rev-unit-change-ok",
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="K",
        previous=Decimal("190"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=Decimal("180"),
        source_updated_at=START,
    )
    base_k_to_pct = _ev(
        provider_event_id="te-rev-unit-change-drop",
        release_at=START - timedelta(minutes=4),
        period="Nov 2026",
        unit="K",
        previous=Decimal("190"),
        forecast=Decimal("180"),
        actual=Decimal("200"),
        revised_actual=Decimal("180"),
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [base_k_to_m, base_k_to_pct], received_at=START)
    db_session.commit()

    adapter = TradingEconomicsAdapter()
    events = adapter.parse_snapshot([
        {
            "CalendarId": "te-rev-unit-change-ok",
            "Date": "2026-11-16T08:55:00",
            "Country": "United States",
            "Category": "Payrolls",
            "Event": "CPI MoM",
            "Reference": "Nov 2026",
            "Importance": 3,
            "Actual": "0.2M",
            "Revised": "",
            "LastUpdate": "2026-11-16T09:10:00",
        },
        {
            "CalendarId": "te-rev-unit-change-drop",
            "Date": "2026-11-16T08:56:00",
            "Country": "United States",
            "Category": "Payrolls",
            "Event": "CPI MoM",
            "Reference": "Nov 2026",
            "Importance": 3,
            "Actual": "2.5%",
            "Revised": "",
            "LastUpdate": "2026-11-16T09:10:00",
        },
    ])
    upsert_provider_events(db_session, events, received_at=START + timedelta(minutes=10))
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "rev-unit-change@example.com", PASSWORD_A)
    items = sorted(client.get(URL).json()["items"], key=lambda x: x["release_at"])
    ok_item, drop_item = items[0], items[1]

    assert ok_item["actual"] == "0.2"
    assert ok_item["unit"] == "M"
    assert ok_item["revised_actual"] == "0.18"
    assert "kỳ trước điều chỉnh thành 0,18 M" in (ok_item["summary_vi"] or "")
    assert "180 M" not in (ok_item["summary_vi"] or "")

    assert drop_item["actual"] == "2.5"
    assert drop_item["unit"] == "%"
    assert drop_item["revised_actual"] is None
    assert "điều chỉnh" not in (drop_item["summary_vi"] or "")


def test_backfill_gap_retries_publish_after_publish_failure(db_session: Session) -> None:
    from app.feed.store import read_feed_status

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    t0 = START
    now = t0 + timedelta(minutes=900)
    gap = (t0 + timedelta(minutes=500), now)
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    runner = FeedRunner(settings, factory, lambda: now)
    runner.prepare()
    # Đưa feed sang trạng thái `live` và ghi feed_status ban đầu
    assert runner.handle_oanda_message(json.dumps({
        "type": "PRICE",
        "instrument": "EUR_USD",
        "time": t0.isoformat().replace("+00:00", "Z"),
        "bids": [{"price": "1.08000"}],
        "asks": [{"price": "1.08020"}],
    }))

    orig_publish = runner._publish  # noqa: SLF001
    calls = 0

    def flaky_publish() -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("transient feed_status write error")
        orig_publish()

    runner._publish = flaky_publish  # type: ignore[method-assign]  # noqa: SLF001

    with pytest.raises(RuntimeError, match="transient feed_status write error"):
        runner.apply_oanda_history([], None, 0, backfill_gap=gap)

    # Thử lại với CÙNG khoảng thiếu -> phải gọi _publish lần 2 và ghi thành công vào DB
    runner.apply_oanda_history([], None, 0, backfill_gap=gap)
    assert calls == 2
    with factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and fs.detail["oanda"]["backfill_gap"] == {
            "from": gap[0].isoformat(),
            "to": gap[1].isoformat(),
        }


def test_run_oanda_finalizer_retries_after_feed_status_error_and_reconnects_after_stream_close(
    db_session: Session,
) -> None:
    from app.feed.store import read_feed_status, upsert_candle
    from app.market_data.intraday_synthetic import Candle

    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None
    t0 = START
    now = t0 + timedelta(minutes=900)
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(int(t0.timestamp()), Decimal("1.08000"), Decimal("1.08020"), Decimal("1.07990"), Decimal("1.08010"), Decimal("5")),
        source="oanda",
        final=True,
    )
    db_session.commit()

    def _bar(minute_offset: int) -> dict[str, Any]:
        ts = (t0 + timedelta(minutes=minute_offset)).isoformat().replace("+00:00", "Z")
        return {"complete": True, "volume": 10, "time": ts, "mid": {"o": "1.08", "h": "1.08", "l": "1.08", "c": "1.08"}}

    def fake_rest(_url: str, _headers: dict[str, str]) -> str:
        # Luôn trả đúng 500 nến để buộc phát sinh cùng một `backfill_gap` (trạng thái chạm trần).
        return json.dumps({"candles": [_bar(i) for i in range(500)]})

    stop = asyncio.Event()
    connects = 0
    tick2_done = asyncio.Event()
    publish_calls = 0

    class _ControlledStream:
        def __init__(self, idx: int) -> None:
            self._idx = idx

        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            yield json.dumps({
                "type": "PRICE",
                "instrument": "EUR_USD",
                "time": t0.isoformat().replace("+00:00", "Z"),
                "bids": [{"price": "1.08000"}],
                "asks": [{"price": "1.08020"}],
            })
            if self._idx == 1:
                # Giữ stream #1 mở qua cả 2 nhịp finalizer rồi mới đóng để kiểm reconnect.
                await asyncio.wait_for(tick2_done.wait(), timeout=5.0)
                return
            stop.set()

    @asynccontextmanager
    async def fake_connect(_url: str, _headers: dict[str, str]):
        nonlocal connects
        connects += 1
        yield _ControlledStream(connects)

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None,
        feed_mode="live",
        eurusd_live=True,
        oanda_account_id="mock",
        oanda_api_token=SecretStr("mock"),
    )
    runner = FeedRunner(
        settings,
        factory,
        lambda: now,
        oanda_connect=fake_connect,
        oanda_rest_get=fake_rest,
        oanda_finalize_seconds=0.01,
        sleep=lambda _s: asyncio.sleep(0.01),
    )
    runner.prepare()
    # Đưa flag để lỗi xảy ra đúng trong nhịp `run_oanda_finalizer` (sau khi stream #1 đã mở và qua tick đầu).
    finalizer_armed = {"on": False}
    orig_handle = runner.handle_oanda_message

    def armed_handle(raw: str) -> bool:
        ok = orig_handle(raw)
        if connects == 1:
            finalizer_armed["on"] = True
        return ok

    runner.handle_oanda_message = armed_handle  # type: ignore[method-assign]

    orig_fetch = runner._fetch_oanda_history_with_gap  # noqa: SLF001

    def capped_fetch(gap_seconds: float | None, *, since_open_time=None, max_pages: int = 20):
        # Lượt backfill đầu lúc mở kết nối trả rỗng (không lỗi); các nhịp trong finalizer mới phát sinh gap.
        if not finalizer_armed["on"]:
            return [], None, None
        return orig_fetch(gap_seconds, since_open_time=since_open_time, max_pages=1)

    runner._fetch_oanda_history_with_gap = capped_fetch  # type: ignore[method-assign]  # noqa: SLF001

    orig_publish = runner._publish  # noqa: SLF001
    gap_publish_attempts = 0

    def flaky_publish() -> None:
        nonlocal publish_calls, gap_publish_attempts
        publish_calls += 1
        if finalizer_armed["on"] and runner._oanda_backfill_gap is not None:  # noqa: SLF001
            gap_publish_attempts += 1
            if gap_publish_attempts == 1:
                raise RuntimeError("transient feed_status write error")
            orig_publish()
            tick2_done.set()
            return
        orig_publish()

    runner._publish = flaky_publish  # type: ignore[method-assign]  # noqa: SLF001

    async def _run_with_timeout() -> None:
        await asyncio.wait_for(runner.run_oanda(stop), timeout=5.0)

    asyncio.run(_run_with_timeout())

    # Lần ghi gap đầu lỗi, lần thử lại trong CÙNG stream #1 thành công, và sau khi stream #1 đóng
    # run_oanda() không thoát lỗi mà nối lại stream #2.
    assert gap_publish_attempts >= 2
    assert connects == 2
    with factory() as check:
        fs = read_feed_status(check)
        assert fs is not None and fs.detail["oanda"]["backfill_gap"] == {
            "from": (t0 + timedelta(minutes=500)).isoformat(),
            "to": now.isoformat(),
        }


def test_ws_url_keeps_client_secret_colon_and_parser_rejects_out_of_order() -> None:
    from app.services.economic_sync import build_ws_url

    settings = Settings(_env_file=None, trading_economics_api_key=SecretStr("key:secret"))
    url = build_ws_url(settings)
    assert url is not None
    # Hợp đồng TE: ?client=key:secret — dấu hai chấm giữ nguyên, không mã hóa %3A.
    assert "?client=key:secret" in url

    adapter = TradingEconomicsAdapter()
    snapshot_events = adapter.parse_snapshot([{
        "CalendarId": "4001",
        "Date": "2026-11-16T09:10:00",
        "Country": "United States",
        "Category": "Inflation Rate",
        "Event": "CPI MoM",
        "Importance": 3,
        "Actual": "",
        "LastUpdate": "2026-11-16T09:00:00",
    }])
    by_id = {ev.provider_event_id: ev for ev in snapshot_events}
    [newer] = adapter.parse_ws_message(
        json.dumps({"calendarId": "4001", "country": "United States", "actual": "0.5%",
                    "lastUpdate": "2026-11-16T09:10:00"}),
        existing_by_id=by_id,
    )
    assert newer.actual == Decimal("0.5") and newer.ordering_uncertain is False
    # Đến sai thứ tự: bản cũ hơn (09:05) về sau bản mới (09:10) phải bị loại.
    assert adapter.parse_ws_message(
        json.dumps({"calendarId": "4001", "country": "United States", "actual": "0.1%",
                    "lastUpdate": "2026-11-16T09:05:00"}),
        existing_by_id={newer.provider_event_id: newer},
    ) == []


def _snapshot_row(
    event_id: str, actual: str, last_update: str | None, date: str = "2026-11-16T09:05:00"
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "CalendarId": event_id,
        "Date": date,
        "Country": "United States",
        "Category": "CPI",
        "Event": "CPI Uncertain Test",
        "Importance": 3,
        "Previous": "0.2%",
        "Forecast": "0.1%",
        "Actual": actual,
        "SourceURL": "https://www.bls.gov/cpi/",
    }
    if last_update is not None:
        row["LastUpdate"] = last_update
    return row


def test_ws_missing_timestamp_does_not_overwrite_published_and_snapshot_resolves(
    db_session: Session,
) -> None:
    from app.services.economic_sync import CalendarSyncWorker

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    mode = {"name": "seed"}

    def fake_get(_url: str) -> str:
        if mode["name"] == "seed":
            return json.dumps([_snapshot_row("sec-u1", "0.3%", "2026-11-16T09:00:00")])
        if mode["name"] == "empty":
            return "[]"
        return json.dumps([_snapshot_row("sec-u1", "0.4%", "2026-11-16T09:06:00")])

    worker = CalendarSyncWorker(
        on, factory, lambda: START + timedelta(minutes=10), http_get=fake_get,
        sleep=lambda _s: asyncio.sleep(0),
    )
    assert worker.sync_once() == 1
    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "sec-u1"))
        assert row is not None and row.actual == Decimal("0.3") and row.status == "released"

    # Frame thiếu LastUpdate với actual khác: không ghi đè số đã công bố, giữ ở danh sách chờ.
    mode["name"] = "empty"
    applied = worker.apply_ws_once(
        json.dumps({"calendarId": "sec-u1", "country": "United States", "actual": "0.9%"})
    )
    assert applied == 0
    assert set(worker.pending_uncertain) == {"sec-u1"}
    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "sec-u1"))
        db_session.expunge_all()
        assert row is not None and row.actual == Decimal("0.3") and row.status == "released"

    # Snapshot đối soát (có mốc mới hơn) là thẩm quyền cuối: xóa chờ, cập nhật 0.4.
    mode["name"] = "confirm"
    assert worker.sync_once() == 1
    assert worker.pending_uncertain == {}
    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "sec-u1"))
        assert row is not None and row.actual == Decimal("0.4") and row.status == "released"


def test_ws_missing_timestamp_new_event_is_provisional_hidden_until_snapshot_confirms_zero(
    db_session: Session,
    new_client: Callable[..., TestClient],
) -> None:
    from app.services.economic_sync import CalendarSyncWorker

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    confirmed = {"value": False}

    def fake_get(_url: str) -> str:
        if not confirmed["value"]:
            return "[]"
        return json.dumps([_snapshot_row("sec-new", "0%", "2026-11-16T09:06:00", date="2026-11-16T08:55:00")])

    worker = CalendarSyncWorker(
        on, factory, lambda: START + timedelta(minutes=10), http_get=fake_get,
        sleep=lambda _s: asyncio.sleep(0),
    )
    frame = json.dumps({
        "calendarId": "sec-new",
        "country": "United States",
        "importance": 3,
        "event": "CPI Uncertain Test",
        "date": "2026-11-16T08:55:00",
        "actual": "0%",
        "previous": "0.2%",
        "forecast": "0.1%",
    })
    assert worker.apply_ws_once(frame) == 1
    assert set(worker.pending_uncertain) == {"sec-new"}
    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "sec-new"))
        assert row is not None
        assert row.status == "awaiting_release"
        assert row.actual == Decimal("0")
        assert row.source_updated_at is None

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "reg-provisional@example.com", PASSWORD_A)
    items = client.get(URL).json()["items"]
    [item] = [entry for entry in items if entry["title"] == "CPI Uncertain Test"]
    assert item["status"] == "awaiting_release"
    assert item["released"] is False
    assert item["actual"] is None

    confirmed["value"] = True
    assert worker.sync_once() == 1
    assert worker.pending_uncertain == {}
    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "sec-new"))
        assert row is not None and row.status == "released" and row.actual == Decimal("0")
    db_session.expunge_all()
    items = client.get(URL).json()["items"]
    [item] = [entry for entry in items if entry["title"] == "CPI Uncertain Test"]
    assert item["released"] is True
    assert item["actual"] == "0"


def test_calendar_worker_stop_during_silent_ws_closes_connection(db_session: Session) -> None:
    from app.services.economic_sync import CalendarSyncWorker

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    closed: list[bool] = []

    class _SilentWs:
        async def send(self, _payload: str) -> None:
            return None

        def __aiter__(self):
            return self

        async def __anext__(self) -> str:
            await asyncio.Event().wait()
            raise AssertionError("không tới được __anext__ khi stop")

    @asynccontextmanager
    async def fake_ws(_url: str):
        try:
            yield _SilentWs()
        finally:
            closed.append(True)

    worker = CalendarSyncWorker(on, factory, lambda: START, ws_connect=fake_ws)

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(worker.run_ws_loop(stop))
        await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, timeout=2)
        assert task.done()
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task() and not t.done()]

    asyncio.run(scenario())
    assert closed == [True]


def test_calendar_worker_stop_during_backoff_and_polling(db_session: Session) -> None:
    from app.services.economic_sync import CalendarSyncWorker

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))

    def failing_connect(_url: str):
        raise ConnectionError("mock down")

    worker = CalendarSyncWorker(
        on, factory, lambda: START, http_get=lambda _u: "[]", ws_connect=failing_connect,
        poll_seconds=30.0,
    )

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(worker.run_ws_loop(stop))
        await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, timeout=2)
        assert task.done()

        stop2 = asyncio.Event()
        task2 = asyncio.create_task(worker.run_snapshot_loop(stop2))
        await asyncio.sleep(0.05)
        stop2.set()
        await asyncio.wait_for(task2, timeout=2)
        assert task2.done()
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task() and not t.done()]

    asyncio.run(scenario())


def _oanda_frame(ts: str, price: str) -> str:
    return json.dumps({
        "type": "PRICE",
        "instrument": "EUR_USD",
        "time": ts,
        "bids": [{"price": price}],
        "asks": [{"price": price}],
    })


def _eurusd_candle(factory: sessionmaker[Session], open_time: datetime) -> InstrumentCandle:
    with factory() as check:
        inst = check.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert inst is not None
        bar = check.scalar(
            select(InstrumentCandle).where(
                InstrumentCandle.instrument_id == inst.id,
                InstrumentCandle.source == "oanda",
                InstrumentCandle.interval == "1m",
                InstrumentCandle.open_time == open_time,
            )
        )
        assert bar is not None
        check.expunge(bar)
        return bar


def test_oanda_tick_candle_stays_provisional_through_rest_outage_then_rest_confirms(
    db_session: Session,
) -> None:
    from app.market_data.intraday_synthetic import Candle
    from app.services.instruments import candles as service_candles

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None, feed_mode="live", eurusd_live=True,
        oanda_account_id="mock", oanda_api_token=SecretStr("mock"),
    )
    runner = FeedRunner(settings, factory, lambda: START)
    runner.prepare()
    assert runner.handle_oanda_message(_oanda_frame("2026-11-16T09:00:05Z", "1.10000"))
    assert runner.handle_oanda_message(_oanda_frame("2026-11-16T09:01:05Z", "1.11000"))

    # Tick qua ranh giới phút: nến 09:00 là tạm tổng hợp từ tick (chưa đối soát REST).
    bar = _eurusd_candle(factory, START)
    assert bar.is_final is False and bar.close == Decimal("1.10000")

    # REST lỗi/kéo dài: áp kết quả lỗi không được nâng nến tạm thành đã xác nhận.
    accepted = runner._accepted.get("oanda", 0)  # noqa: SLF001
    assert runner.apply_oanda_history([], "REST OANDA lỗi: TimeoutError", accepted) == 0
    bar = _eurusd_candle(factory, START)
    assert bar.is_final is False

    # REST phục hồi: nến M1 complete thay thế, thành nguồn chuẩn đã xác nhận.
    rest_bar = Candle(
        open_time=int(START.timestamp()), open=Decimal("1.10100"), high=Decimal("1.11900"),
        low=Decimal("1.09900"), close=Decimal("1.11500"), volume=Decimal("42"),
    )
    assert runner.apply_oanda_history([rest_bar], None, accepted) == 1
    bar = _eurusd_candle(factory, START)
    assert bar.is_final is True and bar.close == Decimal("1.11500") and bar.volume == Decimal("42")

    # API phân biệt rõ: 09:00 đã xác nhận REST, 09:01 còn tạm.
    with factory() as check:
        inst = check.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
        assert inst is not None
        series = service_candles(check, inst, interval="1m", limit=10, eurusd_live=True)
    by_time = {entry.open_time: entry for entry in series.bars}
    assert by_time[int(START.timestamp())].is_final is True
    assert by_time[int((START + timedelta(minutes=1)).timestamp())].is_final is False

    # Tick đến muộn của phút 09:00 không được ghi đè nến REST đã xác nhận.
    assert runner.handle_oanda_message(_oanda_frame("2026-11-16T09:00:50Z", "1.50000")) is False
    bar = _eurusd_candle(factory, START)
    assert bar.is_final is True and bar.close == Decimal("1.11500") and bar.volume == Decimal("42")


def test_oanda_reconnect_rest_backfill_wins_over_tick_closed_candle(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None, feed_mode="live", eurusd_live=True,
        oanda_account_id="mock", oanda_api_token=SecretStr("mock"),
    )
    stop = asyncio.Event()
    connects = {"count": 0}
    rest_calls = {"count": 0}

    def fake_rest(_url: str, _headers: dict[str, str]) -> str:
        rest_calls["count"] += 1
        if rest_calls["count"] == 1:
            raise RuntimeError("mock REST down")
        return json.dumps({
            "instrument": "EUR_USD",
            "granularity": "M1",
            "candles": [{
                "complete": True, "volume": 7,
                "time": "2026-11-16T09:00:00.000000000Z",
                "mid": {"o": "1.08", "h": "1.09", "l": "1.07", "c": "1.085"},
            }],
        })

    class _Stream:
        def __init__(self, lines: list[str]) -> None:
            self._lines = lines

        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            for line in self._lines:
                yield line
            if connects["count"] >= 2:
                stop.set()

    @asynccontextmanager
    async def fake_connect(_url: str, _headers: dict[str, str]):
        connects["count"] += 1
        if connects["count"] == 1:
            yield _Stream([_oanda_frame("2026-11-16T09:00:05Z", "1.10000")])
        else:
            yield _Stream([_oanda_frame("2026-11-16T09:01:05Z", "1.12000")])

    async def _sleep(seconds: float):
        await asyncio.sleep(0 if seconds < 60 else seconds)

    runner = FeedRunner(
        settings, factory, lambda: START,
        oanda_connect=fake_connect, oanda_rest_get=fake_rest,
        oanda_finalize_seconds=3600.0, sleep=_sleep,
    )
    runner.prepare()
    asyncio.run(runner.run_oanda(stop))
    assert connects["count"] == 2
    assert rest_calls["count"] == 2
    bar = _eurusd_candle(factory, START)
    # REST ở lần nối lại xác nhận 09:00 (close 1.085); tick chốt tạm 1.10000 không ghi đè.
    assert bar.is_final is True and bar.close == Decimal("1.085")
    current = _eurusd_candle(factory, START + timedelta(minutes=1))
    assert current.is_final is False and current.close == Decimal("1.12000")


def _ws_missing_ts(event_id: str, actual: str) -> str:
    return json.dumps({
        "calendarId": event_id,
        "country": "United States",
        "importance": 3,
        "event": "CPI Uncertain Test",
        "date": "2026-11-16T08:55:00",
        "actual": actual,
        "previous": "0.2%",
        "forecast": "0.1%",
    })


def _uncertain_worker(factory: sessionmaker[Session], response: dict[str, str]) -> Any:
    from app.services.economic_sync import CalendarSyncWorker

    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    return CalendarSyncWorker(
        on, factory, lambda: START + timedelta(minutes=10),
        http_get=lambda _u: response.__getitem__("body"),
        sleep=lambda _s: asyncio.sleep(0),
    )


def _event_row(factory: sessionmaker[Session], event_id: str) -> EconomicEvent:
    with factory() as check:
        row = check.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == event_id))
        assert row is not None
        check.expunge(row)
        return row


def test_reconciled_snapshot_is_committed_for_existing_event(db_session: Session) -> None:
    """QA-60fc mục 2: snapshot đối soát phải được commit dù frame WS không áp dụng trực tiếp."""
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    seed = _ev(release_at=START - timedelta(minutes=1), actual=None, source_updated_at=START)
    upsert_provider_events(db_session, [seed], received_at=START)
    db_session.commit()

    response = {"body": json.dumps([_snapshot_row("te-reg-1", "0.3%", "2026-11-16T09:01:00",
                                                  date="2026-11-16T08:59:00")])}
    # _snapshot_row dùng event_id làm CalendarId; ở đây là te-reg-1 như ca QA.
    worker = _uncertain_worker(factory, response)
    worker.apply_ws_once(_ws_missing_ts("te-reg-1", "0.3%"))
    assert worker.pending_uncertain == {}
    row = _event_row(factory, "te-reg-1")
    assert row.actual == Decimal("0.3")
    assert row.status == "released"


def test_empty_snapshot_does_not_confirm_unverified_ws_actual_and_api_hides_it(
    db_session: Session,
    new_client: Callable[..., TestClient],
) -> None:
    """QA-60fc mục 1: snapshot cùng ID, actual rỗng + có timestamp KHÔNG xác nhận actual tạm."""
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    response = {"body": json.dumps([_snapshot_row("sec-empty", "", "2026-11-16T09:01:00",
                                                  date="2026-11-16T08:59:00")])}
    worker = _uncertain_worker(factory, response)
    worker.apply_ws_once(_ws_missing_ts("sec-empty", "0.3%"))

    assert set(worker.pending_uncertain) == {"sec-empty"}
    row = _event_row(factory, "sec-empty")
    assert row.status == "awaiting_release"
    assert row.actual == Decimal("0.3")  # lưu tạm trong DB, chưa xác nhận

    from app.services.economic_calendar import _out

    out = _out(row, START + timedelta(minutes=10))
    assert out.actual is None and out.released is False and out.status == "awaiting_release"

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "reg-empty-snap@example.com", PASSWORD_A)
    items = client.get(URL).json()["items"]
    [item] = [entry for entry in items if entry["title"] == "CPI Uncertain Test"]
    assert item["actual"] is None and item["released"] is False
    assert "0,3" not in (item["summary_vi"] or "")


def test_snapshot_confirming_zero_and_differing_actuals_resolve_immediately(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)

    # Bằng 0: snapshot actual 0% (có giá trị) xác nhận ứng viên 0% -> released với "0".
    response_zero = {"body": json.dumps([_snapshot_row("sec-zero", "0%", "2026-11-16T09:06:00",
                                                      date="2026-11-16T08:59:00")])}
    worker_zero = _uncertain_worker(factory, response_zero)
    worker_zero.apply_ws_once(_ws_missing_ts("sec-zero", "0%"))
    assert worker_zero.pending_uncertain == {}
    row = _event_row(factory, "sec-zero")
    assert row.status == "released" and row.actual == Decimal("0")

    # Khác giá trị: snapshot có mốc+actual là thẩm quyền cuối -> released theo snapshot (0.4).
    response_diff = {"body": json.dumps([_snapshot_row("sec-diff", "0.4%", "2026-11-16T09:06:00",
                                                      date="2026-11-16T08:59:00")])}
    worker_diff = _uncertain_worker(factory, response_diff)
    worker_diff.apply_ws_once(_ws_missing_ts("sec-diff", "0.9%"))
    assert worker_diff.pending_uncertain == {}
    row = _event_row(factory, "sec-diff")
    assert row.status == "released" and row.actual == Decimal("0.4")


def test_snapshot_without_timestamp_or_stale_does_not_confirm(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)

    # Thiếu timestamp: snapshot có actual khớp cũng không đủ bằng chứng xác nhận.
    response_no_ts = {"body": json.dumps([_snapshot_row("sec-nots", "0.3%", None,
                                                       date="2026-11-16T08:59:00")])}
    worker_no_ts = _uncertain_worker(factory, response_no_ts)
    worker_no_ts.apply_ws_once(_ws_missing_ts("sec-nots", "0.3%"))
    assert set(worker_no_ts.pending_uncertain) == {"sec-nots"}
    row = _event_row(factory, "sec-nots")
    assert row.status == "awaiting_release" and row.source_updated_at is None

    # Cũ hơn: snapshot mốc cũ hơn bản đã công bố -> bị bỏ qua, giữ nguyên chờ + số đã công bố.
    with factory() as seed_db:
        published = _ev(
            provider_event_id="sec-stale", release_at=START - timedelta(minutes=1),
            actual=Decimal("0.3"), source_updated_at=START + timedelta(minutes=5),
        )
        upsert_provider_events(seed_db, [published], received_at=START + timedelta(minutes=5))
        seed_db.commit()
    response_stale = {"body": json.dumps([_snapshot_row("sec-stale", "0.9%", "2026-11-16T09:00:00",
                                                        date="2026-11-16T08:59:00")])}
    worker_stale = _uncertain_worker(factory, response_stale)
    worker_stale.apply_ws_once(_ws_missing_ts("sec-stale", "0.9%"))
    assert set(worker_stale.pending_uncertain) == {"sec-stale"}
    row = _event_row(factory, "sec-stale")
    assert row.status == "released" and row.actual == Decimal("0.3")


def test_empty_snapshot_preserves_published_actual_unlike_provisional(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    with factory() as seed_db:
        published = _ev(
            provider_event_id="sec-pub", release_at=START - timedelta(minutes=1),
            actual=Decimal("0.3"), source_updated_at=START,
        )
        upsert_provider_events(seed_db, [published], received_at=START)
        seed_db.commit()

    response = {"body": json.dumps([_snapshot_row("sec-pub", "", "2026-11-16T09:06:00",
                                                  date="2026-11-16T08:59:00")])}
    worker = _uncertain_worker(factory, response)
    worker.apply_ws_once(_ws_missing_ts("sec-pub", "0.9%"))
    # Ứng viên khác vẫn chờ (snapshot rỗng không xác nhận), nhưng actual ĐÃ công bố được bảo toàn.
    assert set(worker.pending_uncertain) == {"sec-pub"}
    row = _event_row(factory, "sec-pub")
    assert row.status == "released" and row.actual == Decimal("0.3")

    # Frame trùng lặp thiếu mốc với bản tạm: vẫn một mục chờ duy nhất, không nhân bản/không xác nhận.
    response_empty = {"body": "[]"}
    worker2 = _uncertain_worker(factory, response_empty)
    assert worker2.apply_ws_once(_ws_missing_ts("sec-pub", "0.9%")) == 0
    assert set(worker2.pending_uncertain) == {"sec-pub"}


def test_commit_failure_keeps_pending_and_retry_succeeds(db_session: Session) -> None:
    from sqlalchemy.exc import SQLAlchemyError

    from app.services.economic_sync import CalendarSyncWorker

    normal_factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    with normal_factory() as seed_db:
        seed = _ev(
            provider_event_id="sec-flaky", release_at=START - timedelta(minutes=1),
            actual=None, source_updated_at=START,
        )
        upsert_provider_events(seed_db, [seed], received_at=START)
        seed_db.commit()

    class _FlakySession(Session):
        fail_next = True

        def commit(self) -> None:  # noqa: D102
            if type(self).fail_next:
                type(self).fail_next = False
                raise SQLAlchemyError("mock commit failure")
            super().commit()

    flaky_factory = sessionmaker(bind=db_session.get_bind(), class_=_FlakySession, expire_on_commit=False)
    on = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("mock-key"))
    response = {"body": json.dumps([_snapshot_row("sec-flaky", "0.3%", "2026-11-16T09:01:00",
                                                  date="2026-11-16T08:59:00")])}
    worker = CalendarSyncWorker(
        on, flaky_factory, lambda: START + timedelta(minutes=10),
        http_get=lambda _u: response["body"], sleep=lambda _s: asyncio.sleep(0),
    )

    # Commit lỗi: ngoại lệ lan ra, CHƯA báo xác nhận — DB giữ nguyên, ứng viên vẫn chờ.
    with pytest.raises(SQLAlchemyError):
        worker.apply_ws_once(_ws_missing_ts("sec-flaky", "0.3%"))
    assert set(worker.pending_uncertain) == {"sec-flaky"}
    row = _event_row(normal_factory, "sec-flaky")
    assert row.actual is None and row.status != "released"

    # Thử lại qua vòng snapshot: commit thành công mới xóa chờ và công bố actual.
    assert worker.sync_once() == 1
    assert worker.pending_uncertain == {}
    row = _event_row(normal_factory, "sec-flaky")
    assert row.actual == Decimal("0.3") and row.status == "released"


def test_uncertain_future_event_scheduled_until_release_then_awaiting(
    db_session: Session,
    new_client: Callable[..., TestClient],
) -> None:
    """QA-89e: actual tạm có giờ công bố tương lai -> trước giờ `scheduled` (ẩn, không tóm tắt);
    từ đúng `release_at` -> `awaiting_release` (vẫn ẩn); snapshot xác nhận mới hiển thị."""
    from app.services.economic_calendar import _out

    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    release = START + timedelta(minutes=5)
    response = {"body": "[]"}

    def frame(actual: str) -> str:
        return json.dumps({
            "calendarId": "sec-future",
            "country": "United States",
            "importance": 3,
            "event": "CPI Uncertain Test",
            "date": "2026-11-16T09:05:00",
            "actual": actual,
            "previous": "0.2%",
            "forecast": "0.1%",
        })

    worker = _uncertain_worker(factory, response)
    worker.apply_ws_once(frame("0.3%"))
    assert set(worker.pending_uncertain) == {"sec-future"}
    row = _event_row(factory, "sec-future")
    assert row.actual == Decimal("0.3")  # lưu tạm, chưa xác nhận

    # Trước giờ: scheduled, ẩn actual, không tóm tắt (kể cả qua API ở đồng hồ START).
    before = _out(row, START + timedelta(minutes=2))
    assert before.status == "scheduled" and before.actual is None and before.released is False
    assert before.summary_vi is None
    client = new_client(usd_calendar_live=True)
    register_and_login(client, "reg-future@example.com", PASSWORD_A)
    items = client.get(URL).json()["items"]
    [item] = [entry for entry in items if entry["title"] == "CPI Uncertain Test"]
    assert item["status"] == "scheduled" and item["actual"] is None and item["summary_vi"] is None

    # Đúng giờ và sau giờ (chưa xác nhận): awaiting_release, vẫn ẩn actual, không tóm tắt.
    at_release = _out(row, release)
    assert at_release.status == "awaiting_release" and at_release.actual is None
    assert at_release.summary_vi is None and at_release.released is False
    after = _out(row, release + timedelta(minutes=1))
    assert after.status == "awaiting_release" and after.actual is None and after.summary_vi is None

    # Actual tạm bằng 0: trước giờ vẫn scheduled/ẩn, đúng giờ vẫn awaiting/ẩn cho tới khi
    # snapshot xác nhận 0% — khi đó mới hiển thị "0" từ release_at.
    response_zero = {"body": "[]"}
    worker_zero = _uncertain_worker(factory, response_zero)
    zero_frame = frame("0%").replace("sec-future", "sec-future-zero")
    worker_zero.apply_ws_once(zero_frame)
    zero_row = _event_row(factory, "sec-future-zero")
    assert zero_row.actual == Decimal("0")
    assert _out(zero_row, START + timedelta(minutes=2)).status == "scheduled"
    assert _out(zero_row, START + timedelta(minutes=2)).actual is None
    assert _out(zero_row, release).status == "awaiting_release"
    assert _out(zero_row, release).actual is None
    response_zero["body"] = json.dumps([_snapshot_row("sec-future-zero", "0%", "2026-11-16T09:06:00",
                                                      date="2026-11-16T09:05:00")])
    assert worker_zero.sync_once() == 1
    zero_row = _event_row(factory, "sec-future-zero")
    confirmed_zero = _out(zero_row, release)
    assert confirmed_zero.status == "released" and confirmed_zero.actual == "0"

    # Snapshot xác nhận (actual khớp + có mốc): từ release_at hiển thị actual, trước đó vẫn ẩn.
    response["body"] = json.dumps([_snapshot_row("sec-future", "0.3%", "2026-11-16T09:06:00",
                                                 date="2026-11-16T09:05:00")])
    assert worker.sync_once() == 1
    assert worker.pending_uncertain == {}
    row = _event_row(factory, "sec-future")
    assert _out(row, START + timedelta(minutes=2)).status == "scheduled"
    assert _out(row, START + timedelta(minutes=2)).actual is None
    confirmed = _out(row, release)
    assert confirmed.status == "released" and confirmed.actual == "0.3" and confirmed.released is True
    assert confirmed.summary_vi is not None and "0,3" in confirmed.summary_vi


def test_oanda_stop_during_silent_stream_exits_and_cancels_finalizer(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None, feed_mode="live", eurusd_live=True,
        oanda_account_id="mock", oanda_api_token=SecretStr("mock"),
    )
    closed: list[bool] = []

    class _SilentStream:
        def __aiter__(self):
            return self

        async def __anext__(self) -> str:
            await asyncio.Event().wait()
            raise AssertionError("không tới được __anext__ khi stop")

    @asynccontextmanager
    async def fake_connect(_url: str, _headers: dict[str, str]):
        try:
            yield _SilentStream()
        finally:
            closed.append(True)

    def fake_rest(_url: str, _headers: dict[str, str]) -> str:
        return json.dumps({"instrument": "EUR_USD", "granularity": "M1", "candles": []})

    runner = FeedRunner(
        settings, factory, lambda: START,
        oanda_connect=fake_connect, oanda_rest_get=fake_rest,
        oanda_finalize_seconds=3600.0,
    )
    runner.prepare()

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(runner.run_oanda(stop))
        await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, timeout=2)
        assert task.done()
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task() and not t.done()]

    asyncio.run(scenario())
    assert closed == [True]


def test_oanda_stop_interrupts_reconnect_backoff(db_session: Session) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    settings = Settings(
        _env_file=None, feed_mode="live", eurusd_live=True,
        oanda_account_id="mock", oanda_api_token=SecretStr("mock"),
    )

    def failing_connect(*_args: Any) -> Any:
        raise ConnectionError("mock down")

    async def scenario() -> None:
        entering_sleep = asyncio.Event()
        stop = asyncio.Event()

        async def blocking_sleep(_seconds: float) -> None:
            entering_sleep.set()
            await asyncio.Event().wait()

        runner = FeedRunner(
            settings, factory, lambda: START,
            oanda_connect=failing_connect, sleep=blocking_sleep,
        )
        runner.prepare()
        task = asyncio.create_task(runner.run_oanda(stop))
        await asyncio.wait_for(entering_sleep.wait(), timeout=5)
        stop.set()
        await asyncio.wait_for(task, timeout=2)
        assert task.done()
        assert not [t for t in asyncio.all_tasks() if t is not asyncio.current_task() and not t.done()]

    asyncio.run(scenario())

