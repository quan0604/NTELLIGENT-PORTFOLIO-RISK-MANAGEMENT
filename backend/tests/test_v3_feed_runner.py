"""Tiến trình feed: kết nối giả, REST giả, đồng hồ giả, không mạng ngoài (v3 Task 20)."""

from __future__ import annotations

import asyncio
import json
import threading
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import Instrument, InstrumentCandle, LiveQuote, Notification, PriceAlert, User
from app.feed import runner as feed_runner_module
from app.feed.binance import KlineEvent
from app.feed.runner import Backoff, FeedRunner, backfill_limits, overall_state
from app.feed.simulator import PriceTick
from app.feed.store import read_feed_status, upsert_candle, write_quote
from app.market_data.instruments import sync_catalog
from app.services.mailer import MailError
from tests.conftest import FakeClock

FIXTURES = Path(__file__).parent / "fixtures"
SPOT_MESSAGES = json.loads((FIXTURES / "binance_kline_spot.json").read_text(encoding="utf-8"))["messages"]
BASE_MS = 1_797_062_560_000


def _pick(messages: list[str], stream: str) -> str:
    return next(raw for raw in messages if json.loads(raw)["stream"] == stream)


def _with_close(raw: str, close: str, event_ms: int) -> str:
    """Đặt giá đóng và nới low/high để nến vẫn nhất quán (low <= close <= high), như sàn trả về."""
    doc = json.loads(raw)
    k = doc["data"]["k"]
    k["c"] = close
    k["l"] = str(min(Decimal(k["l"]), Decimal(close)))
    k["h"] = str(max(Decimal(k["h"]), Decimal(close)))
    doc["data"]["E"] = event_ms
    return json.dumps(doc)


BTC_1M = _pick(SPOT_MESSAGES, "btcusdt@kline_1m")
BTC_1H = _pick(SPOT_MESSAGES, "btcusdt@kline_1h")


class FakeStream:
    def __init__(self, messages: list[str]) -> None:
        self._messages = list(messages)

    def __aiter__(self) -> AsyncIterator[str]:
        return self

    async def __anext__(self) -> str:
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)


def fake_connect(script: list[Any]) -> tuple[Callable[[str], Any], list[str]]:
    """Mỗi lần mở kết nối lấy một bước: Exception thì lỗi khi mở, danh sách thì nhận các thông điệp rồi đóng."""
    urls: list[str] = []

    @asynccontextmanager
    async def connect(url: str) -> AsyncIterator[FakeStream]:
        urls.append(url)
        step = script.pop(0) if script else ConnectionError("hết kịch bản")
        if isinstance(step, Exception):
            raise step
        yield FakeStream(step)

    return connect, urls


class FakeSleep:
    """Ghi lại mọi lần chờ; đủ `stop_after` lần thì đặt cờ dừng."""

    def __init__(self, stop: asyncio.Event, stop_after: int) -> None:
        self.delays: list[float] = []
        self._stop = stop
        self._stop_after = stop_after

    async def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)
        if len(self.delays) >= self._stop_after:
            self._stop.set()
        await asyncio.sleep(0)


class Recorder(FeedRunner):
    """Ghi lại lời gọi hook on_price."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.calls: list[tuple[int, Decimal | None, Decimal, datetime]] = []

    def on_price(self, instrument_id: int, prev: Decimal | None, price: Decimal, ts: datetime) -> None:
        self.calls.append((instrument_id, prev, price, ts))


def _no_rest(url: str) -> str:
    return "[]"


def _raise_os(url: str) -> str:
    raise OSError("REST không tới được")


@pytest.fixture
def catalog(pg_schema: Any) -> Any:
    """Phiên có danh mục 16 mã đã nạp, dùng để đọc kiểm tra."""
    engine, _schema = pg_schema
    session: Session = sessionmaker(bind=engine, expire_on_commit=False)()
    sync_catalog(session)
    session.commit()
    yield session
    session.close()


@pytest.fixture
def build_runner(
    pg_schema: Any, settings_factory: Callable[..., Settings], clock: FakeClock
) -> Callable[..., Recorder]:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def build(
        *,
        mode: str = "live",
        connect: Any = None,
        rest_get: Callable[[str], str] | None = None,
        sleep: Any = None,
        mail_send: Any = None,
        mail_sleep: Any = None,
        **settings_overrides: Any,
    ) -> Recorder:
        settings = settings_factory(feed_mode=mode, feed_stale_seconds=15, **settings_overrides)
        mail: dict[str, Any] = {}
        if mail_send is not None:
            mail["mail_send"] = mail_send
        if mail_sleep is not None:
            mail["mail_sleep"] = mail_sleep
        return Recorder(
            settings,
            factory,
            clock,
            connect=connect,
            rest_get=rest_get or _no_rest,
            sleep=sleep,
            rng_seed=7,
            **mail,
        )

    return build


# ---------- thuần, không cơ sở dữ liệu ----------


def test_backoff_grows_1_2_4_8_16_then_stays_at_30_and_resets() -> None:
    backoff = Backoff()

    assert [backoff.next() for _ in range(8)] == [1, 2, 4, 8, 16, 30, 30, 30]
    backoff.reset()
    assert backoff.next() == 1


def test_backfill_limits_match_the_startup_plan_and_stay_bounded_on_reconnect() -> None:
    assert backfill_limits(None) == {"1m": 1000, "1h": 720, "1d": 730}

    short = backfill_limits(60)
    long = backfill_limits(10 * 365 * 86_400)
    assert short["1m"] < long["1m"]
    assert long == {"1m": 1000, "1h": 720, "1d": 730}


def test_overall_state_is_stale_when_only_part_of_the_feed_is_lost() -> None:
    assert overall_state(["live", "live"]) == "live"
    assert overall_state(["live", "down"]) == "stale"
    assert overall_state(["down", "down"]) == "down"
    assert overall_state(["connecting", "connecting"]) == "down"


def test_default_settings_match_the_plan() -> None:
    settings = Settings(_env_file=None)

    assert settings.feed_mode == "live"
    assert settings.feed_stale_seconds == 15
    assert settings.feed_spot_ws == "wss://stream.binance.com:9443/stream?streams="
    assert settings.feed_futures_ws == "wss://fstream.binance.com/market/stream?streams="


# ---------- có cơ sở dữ liệu thử ----------


@pytest.mark.postgres
def test_futures_down_while_spot_keeps_running_is_reported_per_source(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    runner = build_runner()
    runner.prepare()
    runner.note_down("futures", "không kết nối được")

    assert runner.handle_message("spot", BTC_1M) is True

    status = read_feed_status(catalog)
    assert status is not None
    assert status.state == "stale"
    assert status.detail["spot"]["state"] == "live"
    assert status.detail["futures"]["state"] == "down"


@pytest.mark.postgres
def test_silence_past_the_threshold_marks_stale_and_a_new_message_recovers(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    runner = build_runner()
    runner.prepare()
    runner.handle_message("spot", BTC_1M)

    clock.advance(seconds=14)
    assert runner.watchdog_once() == []
    clock.advance(seconds=2)
    assert runner.watchdog_once() == ["spot"]

    status = read_feed_status(catalog)
    assert status is not None and status.detail["spot"]["state"] == "stale"
    btc_id = runner.registered("BTCUSDT").instrument_id
    assert catalog.get(LiveQuote, btc_id).state == "stale"  # type: ignore[union-attr]

    assert runner.handle_message("spot", BTC_1M) is True
    status = read_feed_status(catalog)
    assert status is not None and status.detail["spot"]["state"] == "live"


@pytest.mark.postgres
def test_reconnect_after_a_drop_waits_one_second_and_recovers_with_fresh_data(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    stop = asyncio.Event()
    sleep = FakeSleep(stop, stop_after=2)
    connect, urls = fake_connect([ConnectionError("đứt"), [BTC_1M]])
    runner = build_runner(connect=connect, sleep=sleep)
    runner.prepare()

    asyncio.run(runner.run_source("spot", stop))

    assert sleep.delays == [1, 1]  # sau khi nhận tin hợp lệ thì lùi nhịp về 1
    assert len(urls) == 2
    assert runner.health("spot").state == "down"
    assert runner.latest_price_of("BTCUSDT") == Decimal(json.loads(BTC_1M)["data"]["k"]["c"])


@pytest.mark.postgres
def test_repeated_failures_back_off_exponentially_up_to_thirty_seconds(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    stop = asyncio.Event()
    sleep = FakeSleep(stop, stop_after=7)
    connect, _urls = fake_connect([ConnectionError("x")] * 20)
    runner = build_runner(connect=connect, sleep=sleep)
    runner.prepare()

    asyncio.run(runner.run_source("futures", stop))

    assert sleep.delays == [1, 2, 4, 8, 16, 30, 30]


@pytest.mark.postgres
def test_rest_failure_keeps_stored_candles_and_the_source_recovers_with_the_stream(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    runner = build_runner(rest_get=_raise_os)
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    upsert_candle(
        catalog,
        btc_id,
        "1m",
        KlineEvent("BTCUSDT", "1m", int(clock().timestamp()) - 600, Decimal("1"), Decimal("2"), Decimal("1"),
                   Decimal("2"), Decimal("1"), True, 1),
        source="binance_spot",
        final=True,
    )
    catalog.commit()

    assert runner.backfill("spot", None) == 0
    assert runner.health("spot").state == "down"
    assert catalog.scalar(select(func.count()).select_from(InstrumentCandle)) == 1

    assert runner.handle_message("spot", BTC_1M) is True
    assert runner.health("spot").state == "live"


@pytest.mark.postgres
def test_rest_backfill_never_moves_the_quote_or_calls_the_hook(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    now_ms = int(clock().timestamp() * 1000)
    rows = [[now_ms - 180_000, "47000", "47010", "46990", "47005", "3", now_ms - 120_001, "0", 1, "0", "0", "0"]]
    runner = build_runner(rest_get=lambda url: json.dumps(rows))
    runner.prepare()
    runner.handle_message("spot", BTC_1M)
    quote_before = runner.latest_price_of("BTCUSDT")
    hooks_before = len(runner.calls)

    stored = runner.backfill("spot", None)

    assert stored > 0
    assert runner.latest_price_of("BTCUSDT") == quote_before
    assert len(runner.calls) == hooks_before


@pytest.mark.postgres
def test_hourly_packets_never_update_the_quote_or_the_hook(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    runner = build_runner()
    runner.prepare()

    runner.handle_message("spot", BTC_1H)
    assert runner.latest_price_of("BTCUSDT") is None
    assert runner.calls == []


@pytest.mark.postgres
def test_hook_gets_the_previous_price_and_skips_a_repeated_price(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    runner = build_runner()
    runner.prepare()

    for raw in (
        _with_close(BTC_1M, "47000", BASE_MS),
        _with_close(BTC_1M, "47010", BASE_MS + 1000),
        _with_close(BTC_1M, "47010", BASE_MS + 2000),
    ):
        runner.handle_message("spot", raw)

    assert [(prev, price) for _id, prev, price, _ts in runner.calls] == [
        (None, Decimal("47000")),
        (Decimal("47000"), Decimal("47010")),
    ]


@pytest.mark.postgres
def test_late_packet_older_than_the_quote_is_ignored(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    runner = build_runner()
    runner.prepare()
    runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 5000))

    runner.handle_message("spot", _with_close(BTC_1M, "46000", BASE_MS))

    assert runner.latest_price_of("BTCUSDT") == Decimal("47100")
    assert len(runner.calls) == 1


@pytest.mark.postgres
def test_simulated_mode_opens_no_connection_and_writes_only_simulated_quotes(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    stop = asyncio.Event()
    sleep = FakeSleep(stop, stop_after=2)

    def refuse(url: str) -> Any:
        raise AssertionError("chế độ mô phỏng không được mở WebSocket")

    runner = build_runner(mode="simulated", connect=refuse, rest_get=_raise_os, sleep=sleep)

    asyncio.run(runner.run_simulated(stop))

    status = read_feed_status(catalog)
    assert status is not None
    assert status.mode == "simulated"
    assert status.state == "simulated"
    assert set(catalog.scalars(select(LiveQuote.state))) == {"simulated"}


@pytest.mark.postgres
def test_live_mode_keeps_simulated_instruments_running_while_both_feeds_fail(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    stop = asyncio.Event()
    sleep = FakeSleep(stop, stop_after=6)
    connect, _urls = fake_connect([ConnectionError("a")] * 20)
    runner = build_runner(connect=connect, sleep=sleep)

    asyncio.run(runner.run_live(stop))

    status = read_feed_status(catalog)
    assert status is not None
    assert status.mode == "live"
    assert status.state == "down"
    assert status.detail["spot"]["state"] == "down"
    assert status.detail["futures"]["state"] == "down"
    assert catalog.scalar(select(func.count()).select_from(LiveQuote).where(LiveQuote.state == "simulated")) > 0


# ---------- thứ tự gói, nguồn quote và REST bù đồng thời (Task 20 · lượt sửa) ----------

def _candle_rows(db: Session, instrument_id: int, interval: str) -> list[tuple[Any, ...]]:
    rows = db.execute(
        select(
            InstrumentCandle.open_time, InstrumentCandle.source, InstrumentCandle.open, InstrumentCandle.high,
            InstrumentCandle.low, InstrumentCandle.close, InstrumentCandle.volume, InstrumentCandle.is_final,
        )
        .where(InstrumentCandle.instrument_id == instrument_id, InstrumentCandle.interval == interval)
        .order_by(InstrumentCandle.open_time, InstrumentCandle.source)
    ).all()
    return [tuple(row) for row in rows]


def _quote(db: Session, instrument_id: int) -> tuple[Any, ...] | None:
    row = db.execute(
        select(LiveQuote.price, LiveQuote.ts, LiveQuote.state).where(LiveQuote.instrument_id == instrument_id)
    ).first()
    return tuple(row) if row is not None else None


def _at(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, UTC)


@pytest.mark.postgres
def test_older_minute_packet_in_the_same_second_never_rewrites_the_open_candle_or_quote(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    runner = build_runner()
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    assert runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 5000)) is True
    before = _candle_rows(catalog, btc_id, "1m")

    assert runner.handle_message("spot", _with_close(BTC_1M, "46000", BASE_MS + 4000)) is False

    assert _candle_rows(catalog, btc_id, "1m") == before
    assert _quote(catalog, btc_id) == (Decimal("47100"), _at(BASE_MS + 5000), "live")
    assert runner.latest_price_of("BTCUSDT") == Decimal("47100")
    assert len(runner.calls) == 1


@pytest.mark.postgres
@pytest.mark.parametrize("stream", ["btcusdt@kline_1h", "btcusdt@kline_1d"])
def test_hourly_and_daily_packets_follow_the_same_order_and_never_touch_the_quote(
    stream: str, build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    runner = build_runner()
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    interval = stream.rsplit("_", 1)[1]
    raw_newer = _pick(SPOT_MESSAGES, stream)
    assert runner.handle_message("spot", _with_close(raw_newer, "47200", BASE_MS + 5000)) is True
    before = _candle_rows(catalog, btc_id, interval)

    assert runner.handle_message("spot", _with_close(raw_newer, "46000", BASE_MS + 4000)) is False
    assert _candle_rows(catalog, btc_id, interval) == before

    assert runner.handle_message("spot", _with_close(raw_newer, "47300", BASE_MS + 6000)) is True
    newest = _candle_rows(catalog, btc_id, interval)
    assert newest[0][5] == Decimal("47300")
    assert _quote(catalog, btc_id) is None
    assert runner.calls == []


@pytest.mark.postgres
def test_simulated_quote_keeps_price_time_and_label_until_a_valid_newer_minute_packet(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    runner = build_runner()
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    simulated_ts = _at(BASE_MS + 10_000)
    assert write_quote(catalog, btc_id, Decimal("47000"), simulated_ts, "simulated") is True
    catalog.commit()

    assert runner.handle_message("spot", BTC_1H) is True
    assert _quote(catalog, btc_id) == (Decimal("47000"), simulated_ts, "simulated")

    # Gói 1m đến muộn hơn quote mô phỏng: quote và nhãn giữ nguyên, hook không được gọi.
    runner.handle_message("spot", _with_close(BTC_1M, "46500", BASE_MS))
    assert _quote(catalog, btc_id) == (Decimal("47000"), simulated_ts, "simulated")
    assert runner.calls == []

    assert runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 20_000)) is True
    assert _quote(catalog, btc_id) == (Decimal("47100"), _at(BASE_MS + 20_000), "live")
    assert len(runner.calls) == 1


@pytest.mark.postgres
def test_stale_and_down_transitions_never_relabel_a_simulated_quote(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    runner = build_runner()
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    simulated_ts = _at(BASE_MS + 10_000)
    write_quote(catalog, btc_id, Decimal("47000"), simulated_ts, "simulated")
    catalog.commit()
    runner.handle_message("spot", BTC_1H)

    clock.advance(seconds=16)
    assert runner.watchdog_once() == ["spot"]
    assert _quote(catalog, btc_id) == (Decimal("47000"), simulated_ts, "simulated")

    runner.note_down("spot", "mất kết nối")
    assert _quote(catalog, btc_id) == (Decimal("47000"), simulated_ts, "simulated")


@pytest.mark.postgres
def test_late_backfill_failure_keeps_the_source_that_is_still_receiving_packets(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    gate = threading.Event()

    def slow_failure(url: str) -> str:
        gate.wait(5)
        raise OSError("REST trễ")

    runner = build_runner(rest_get=slow_failure)
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 5000))
    spot_seen = runner.health("spot").last_seen
    spot_quote = _quote(catalog, btc_id)

    async def scenario() -> int:
        task = asyncio.create_task(runner.backfill_async("spot", None))
        await asyncio.sleep(0)  # để lượt bù chạy tới REST và đang chờ
        clock.advance(seconds=2)
        assert runner.handle_message("spot", _with_close(BTC_1M, "47200", BASE_MS + 9000)) is True
        gate.set()
        return await task

    assert asyncio.run(scenario()) == 0

    assert runner.health("spot").state == "live"
    assert runner.health("spot").last_seen != spot_seen
    assert _quote(catalog, btc_id)[0] == Decimal("47200")  # type: ignore[index]
    assert spot_quote is not None and spot_quote[0] == Decimal("47100")


@pytest.mark.postgres
def test_late_backfill_failure_marks_only_its_own_source_down(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    gate = threading.Event()

    def slow_failure(url: str) -> str:
        gate.wait(5)
        raise OSError("REST trễ")

    runner = build_runner(rest_get=slow_failure)
    runner.prepare()
    btc_id = runner.registered("BTCUSDT").instrument_id
    runner.handle_message("spot", BTC_1M)
    spot_seen = runner.health("spot").last_seen

    async def scenario() -> int:
        task = asyncio.create_task(runner.backfill_async("futures", None))
        await asyncio.sleep(0)
        clock.advance(seconds=3)
        assert runner.handle_message("spot", _with_close(BTC_1M, "47300", BASE_MS + 9000)) is True
        gate.set()
        return await task

    assert asyncio.run(scenario()) == 0

    assert runner.health("futures").state == "down"
    assert runner.health("spot").state == "live"
    assert runner.health("spot").last_seen != spot_seen
    assert _quote(catalog, btc_id)[0] == Decimal("47300")  # type: ignore[index]


# ---------- cảnh báo giá gắn vào feed (v3 Task 23) ----------


class StubSim:
    """Bộ giả lập giả: mỗi lần tick trả một lô giá đã định trước, để ca kiểm soát đúng giá mô phỏng."""

    def __init__(self, batches: list[list[PriceTick]]) -> None:
        self._batches = list(batches)

    def tick(self, now: datetime) -> list[PriceTick]:
        return self._batches.pop(0) if self._batches else []

    def bar_events(self) -> list[Any]:
        return []


def _user(db: Session, email: str) -> uuid.UUID:
    user_id = uuid.uuid4()
    db.add(User(id=user_id, email=email, password_hash="khong-dung", display_name="Feed"))
    db.commit()
    return user_id


def _btc_id(db: Session) -> int:
    return db.scalar(select(Instrument.id).where(Instrument.symbol == "BTCUSDT"))  # type: ignore[return-value]


def _btc_alert(db: Session, user_id: uuid.UUID, *, source: str, target: str, direction: str = "cross_up") -> int:
    row = PriceAlert(
        user_id=user_id,
        instrument_id=_btc_id(db),
        source=source,
        target_price=Decimal(target),
        direction=direction,
        status="active",
        email_attempts=0,
    )
    db.add(row)
    db.commit()
    return row.id


def _alert_status(db: Session, alert_id: int) -> str:
    db.expire_all()
    row = db.get(PriceAlert, alert_id)
    assert row is not None
    return row.status


def _notes(db: Session, user_id: uuid.UUID) -> int:
    db.expire_all()
    return len(db.scalars(select(Notification).where(Notification.user_id == user_id)).all())


# ---------- vòng gửi email cảnh báo (v3 Task 24) ----------

MAILPIT = "smtp://mailpit:1025"


class FakeMailSender:
    """Người gửi giả cho vòng gửi: ghi lại lần gọi; ném MailError theo kịch bản (None là gửi được)."""

    def __init__(self, outcomes: list[BaseException | None] | None = None) -> None:
        self.outcomes = list(outcomes or [])
        self.calls: list[dict[str, Any]] = []

    def __call__(self, **kwargs: Any) -> int:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if isinstance(outcome, BaseException):
            raise outcome
        return 1


def _triggered_btc(db: Session, user_id: uuid.UUID, *, target: str = "47050") -> int:
    row = PriceAlert(
        user_id=user_id,
        instrument_id=_btc_id(db),
        source="binance_spot",
        target_price=Decimal(target),
        direction="cross_up",
        status="triggered",
        triggered_at=datetime(2026, 12, 12, 9, 0, tzinfo=UTC),
        triggered_price=Decimal("47100"),
        email_status="pending",
        email_attempts=0,
    )
    db.add(row)
    db.commit()
    return row.id


def _email_state(db: Session, alert_id: int) -> tuple[str, int]:
    db.expire_all()
    row = db.get(PriceAlert, alert_id)
    assert row is not None
    return row.email_status, row.email_attempts


@pytest.mark.postgres
def test_mail_loop_sends_pending_alerts_in_simulated_mode(build_runner: Callable[..., Recorder], catalog: Session) -> None:
    user_id = _user(catalog, "mail.mo.phong@example.com")
    alert_id = _triggered_btc(catalog, user_id)
    stop = asyncio.Event()
    sender = FakeMailSender()
    runner = build_runner(
        mode="simulated",
        rest_get=_raise_os,
        sleep=FakeSleep(stop, stop_after=10**9),
        mail_send=sender,
        mail_sleep=FakeSleep(stop, stop_after=1),
        smtp_url=MAILPIT,
    )

    asyncio.run(runner.run_simulated(stop))

    assert len(sender.calls) == 1
    assert _email_state(catalog, alert_id) == ("sent", 1)


@pytest.mark.postgres
def test_mail_loop_is_wired_into_live_mode(
    build_runner: Callable[..., Recorder], catalog: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = _user(catalog, "mail.truc.tiep@example.com")
    alert_id = _triggered_btc(catalog, user_id)
    stop = asyncio.Event()
    sender = FakeMailSender()
    runner = build_runner(mode="live", mail_send=sender, mail_sleep=FakeSleep(stop, stop_after=1), smtp_url=MAILPIT)

    async def idle(*_args: Any) -> None:
        return None

    monkeypatch.setattr(runner, "run_source", idle)
    monkeypatch.setattr(runner, "run_watchdog", idle)
    monkeypatch.setattr(runner, "run_simulator", idle)

    asyncio.run(runner.run_live(stop))

    assert len(sender.calls) == 1
    assert _email_state(catalog, alert_id) == ("sent", 1)


@pytest.mark.postgres
def test_database_error_in_a_mail_pass_is_logged_without_details_and_the_next_pass_runs(
    build_runner: Callable[..., Recorder], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    runner = build_runner(mode="simulated", smtp_url=MAILPIT, mail_send=FakeMailSender())
    seen: list[int] = []

    def flaky(db: Session, **_kwargs: Any) -> int:
        seen.append(1)
        if len(seen) == 1:
            raise SQLAlchemyError("ket noi bi cat boi may chu")
        return 0

    monkeypatch.setattr(feed_runner_module, "send_pending", flaky)

    runner._send_mail_once()
    runner._send_mail_once()

    assert len(seen) == 2
    assert "SQLAlchemyError" in caplog.text
    assert "ket noi bi cat boi may chu" not in caplog.text


@pytest.mark.postgres
def test_smtp_failure_is_recorded_on_the_alert_and_never_raises_into_the_feed(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    user_id = _user(catalog, "mail.loi.smtp@example.com")
    alert_id = _triggered_btc(catalog, user_id)
    runner = build_runner(mode="simulated", smtp_url=MAILPIT, mail_send=FakeMailSender([MailError("smtp_unavailable", 1)]))

    runner._send_mail_once()

    assert _email_state(catalog, alert_id) == ("pending", 1)


@pytest.mark.postgres
def test_first_tick_of_a_source_only_sets_the_baseline_and_a_later_crossing_triggers(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    user_id = _user(catalog, "feed.baseline@example.com")
    alert_id = _btc_alert(catalog, user_id, source="binance_spot", target="47050")
    runner = build_runner()
    runner.prepare()

    runner.handle_message("spot", _with_close(BTC_1M, "47000", BASE_MS + 1000))
    assert _alert_status(catalog, alert_id) == "active"

    runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 2000))
    assert _alert_status(catalog, alert_id) == "triggered"
    assert _notes(catalog, user_id) == 1


@pytest.mark.postgres
def test_restart_takes_no_previous_price_from_the_database(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    user_id = _user(catalog, "feed.restart@example.com")
    alert_id = _btc_alert(catalog, user_id, source="binance_spot", target="47050")
    before = build_runner()
    before.prepare()
    before.handle_message("spot", _with_close(BTC_1M, "47000", BASE_MS + 1000))

    after = build_runner()
    after.prepare()
    after.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 2000))

    assert _alert_status(catalog, alert_id) == "active"
    assert _notes(catalog, user_id) == 0


@pytest.mark.postgres
def test_binance_and_simulated_alerts_on_one_instrument_fire_only_from_their_own_ticks(
    build_runner: Callable[..., Recorder], catalog: Session
) -> None:
    user_id = _user(catalog, "feed.sources@example.com")
    binance_alert = _btc_alert(catalog, user_id, source="binance_spot", target="47050")
    simulated_alert = _btc_alert(catalog, user_id, source="simulated", target="47050")
    runner = build_runner()
    runner.prepare()
    runner.handle_message("spot", _with_close(BTC_1M, "47000", BASE_MS + 1000))
    runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 2000))

    assert _alert_status(catalog, binance_alert) == "triggered"
    assert _alert_status(catalog, simulated_alert) == "active"

    btc = _btc_id(catalog)
    # Thời điểm mô phỏng phải mới hơn quote Binance (2026-12-12), nếu không write_quote sẽ bỏ tick.
    sim_first = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
    sim_second = datetime(2026, 12, 12, 9, 1, tzinfo=UTC)
    runner._sim = StubSim(  # type: ignore[assignment]
        [
            [PriceTick(btc, "BTCUSDT", Decimal("47000"), Decimal("1"), sim_first)],
            [PriceTick(btc, "BTCUSDT", Decimal("47100"), Decimal("1"), sim_second)],
        ]
    )
    runner.simulate_step()
    runner.simulate_step()

    assert runner.latest_price_of("BTCUSDT") == Decimal("47100")
    assert _alert_status(catalog, simulated_alert) == "triggered"
    assert _notes(catalog, user_id) == 2


@pytest.mark.postgres
def test_late_packet_hourly_packet_and_rest_backfill_never_trigger(
    build_runner: Callable[..., Recorder], catalog: Session, clock: FakeClock
) -> None:
    user_id = _user(catalog, "feed.late@example.com")
    alert_id = _btc_alert(catalog, user_id, source="binance_spot", target="47050")
    now_ms = int(clock().timestamp() * 1000)
    rows = [[now_ms - 180_000, "47000", "47100", "46990", "47100", "3", now_ms - 120_001, "0", 1, "0", "0", "0"]]
    runner = build_runner(rest_get=lambda url: json.dumps(rows))
    runner.prepare()
    runner.handle_message("spot", _with_close(BTC_1M, "47000", BASE_MS + 1000))
    runner.handle_message("spot", _with_close(BTC_1M, "47010", BASE_MS + 3000))

    runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 2000))
    assert _alert_status(catalog, alert_id) == "active"

    runner.handle_message("spot", _with_close(BTC_1H, "47100", BASE_MS + 5000))
    assert _alert_status(catalog, alert_id) == "active"

    runner.backfill("spot", None)
    assert _alert_status(catalog, alert_id) == "active"

    runner.handle_message("spot", _with_close(BTC_1M, "47100", BASE_MS + 4000))
    assert _alert_status(catalog, alert_id) == "triggered"
