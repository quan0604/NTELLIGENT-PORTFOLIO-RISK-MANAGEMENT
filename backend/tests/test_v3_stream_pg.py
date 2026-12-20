"""Luồng SSE trực tiếp (v3 Task 21) trên PostgreSQL thật.

Ca HTTP (TestClient gom cả phản hồi rồi mới trả) chỉ kiểm xác thực, tham số, tiêu đề và khung mở đầu.
Ca thay đổi giữa chừng gọi thẳng generator sse_frames với đồng hồ giả, hàm ngủ giả và hàm kiểm ngắt kết nối giả.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import SESSION_COOKIE_NAME
from app.api.v1.stream import get_session_factory, get_stream_clock, get_stream_timing
from app.core.config import Settings
from app.db.models import Instrument, LiveQuote, User, UserSession
from app.feed.store import mark_quotes_state, set_feed_status, upsert_candle, write_quote
from app.market_data.instruments import sync_catalog
from app.market_data.intraday_synthetic import Candle
from app.services.auth import resolve_session
from app.services.stream import StreamTiming, sse_frames, snapshot
from tests.conftest import PASSWORD_A, START, FakeClock
from tests.contract import BASE, _registry, assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "stream.user@example.com"
MAU_V3 = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau" / "v3.json"
SHORT = StreamTiming(poll_seconds=0.05, ping_seconds=15.0, max_seconds=0.3)
EVENTS = ("status", "quote", "bar")


# --- Dựng dữ liệu và phiên ------------------------------------------------------------------------


def _epoch(moment: datetime) -> int:
    return int(moment.timestamp())


def _id_of(factory: sessionmaker[Session], symbol: str) -> int:
    with factory() as db:
        sync_catalog(db)
        db.commit()
        return int(db.scalar(select(Instrument.id).where(Instrument.symbol == symbol)))  # type: ignore[arg-type]


def _put_quote(factory: sessionmaker[Session], instrument_id: int, price: str, ts: datetime, state: str = "live") -> None:
    with factory() as db:
        write_quote(db, instrument_id, Decimal(price), ts, state)
        db.commit()


def _put_candle(
    factory: sessionmaker[Session],
    instrument_id: int,
    interval: str,
    open_time: int,
    source: str,
    ohlcv: tuple[str, str, str, str, str],
    *,
    final: bool = True,
) -> None:
    open_, high, low, close, volume = (Decimal(value) for value in ohlcv)
    with factory() as db:
        upsert_candle(
            db,
            instrument_id,
            interval,
            Candle(open_time=open_time, open=open_, high=high, low=low, close=close, volume=volume),
            source=source,
            final=final,
        )
        db.commit()


def _ohlcv(bar: dict[str, Any]) -> tuple[Decimal, ...]:
    return tuple(Decimal(bar[key]) for key in ("open", "high", "low", "close", "volume"))


def _dec(*values: str) -> tuple[Decimal, ...]:
    return tuple(Decimal(value) for value in values)


def _login(client: TestClient) -> str:
    register_and_login(client, EMAIL, PASSWORD_A)
    token = client.cookies.get(SESSION_COOKIE_NAME)
    assert token is not None
    return token


def _session_row(factory: sessionmaker[Session]) -> UserSession:
    with factory() as db:
        return db.scalars(select(UserSession)).one()


@pytest.fixture
def stream_factory(pg_schema: tuple[Engine, str]) -> sessionmaker[Session]:
    engine, _ = pg_schema
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def make_stream_client(
    make_app: Callable[..., Any], stream_factory: sessionmaker[Session], clock: FakeClock
) -> Callable[..., TestClient]:
    def build(timing: StreamTiming = SHORT) -> TestClient:
        app = make_app()
        app.dependency_overrides[get_session_factory] = lambda: stream_factory
        app.dependency_overrides[get_stream_clock] = lambda: clock
        app.dependency_overrides[get_stream_timing] = lambda: timing
        return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    return build


# --- Đồng hồ giả và vòng phát ---------------------------------------------------------------------


class Stage:
    """Hàm ngủ giả: tăng đồng hồ treo và đồng hồ dữ liệu, ghi số kết nối đang mượn, rồi chạy kịch bản của lượt ngủ đó."""

    def __init__(self, engine: Engine, clock: FakeClock) -> None:
        self.engine = engine
        self.clock = clock
        self.mono = 0.0
        self.sleeps = 0
        self.checked_out: list[int] = []
        self.actions: dict[int, Callable[[], None]] = {}

    def monotonic(self) -> float:
        return self.mono

    async def sleep(self, seconds: float) -> None:
        self.checked_out.append(self.engine.pool.checkedout())
        self.mono += seconds
        self.clock.advance(seconds=seconds)
        self.sleeps += 1
        action = self.actions.get(self.sleeps)
        if action is not None:
            action()


async def _never() -> bool:
    return False


@dataclass
class Run:
    chunks: list[tuple[int, str]] = field(default_factory=list)  # (số lượt ngủ lúc phát, khung)

    def events(self) -> list[tuple[str, dict[str, Any]]]:
        out: list[tuple[str, dict[str, Any]]] = []
        for _, chunk in self.chunks:
            if chunk == ": ping\n\n":
                continue
            lines = chunk.split("\n")
            assert lines[0].startswith("event: ") and lines[1].startswith("data: ") and chunk.endswith("\n\n")
            assert len(lines) == 4  # hai dòng dữ liệu và dòng trống cuối
            out.append((lines[0].removeprefix("event: "), json.loads(lines[1].removeprefix("data: "))))
        return out


def _drive(
    stage: Stage,
    factory: sessionmaker[Session],
    settings: Settings,
    token: str,
    *,
    timing: StreamTiming,
    bar: tuple[int, str] | None = None,
    watch: tuple[int, ...] = (),
    is_disconnected: Callable[[], Any] = _never,
) -> Run:
    async def main() -> Run:
        run = Run()
        generator = sse_frames(
            factory=factory,
            settings=settings,
            token=token,
            bar=bar,
            watch_ids=list(watch),
            now=stage.clock,
            is_disconnected=is_disconnected,
            timing=timing,
            monotonic=stage.monotonic,
            sleep=stage.sleep,
        )
        async for chunk in generator:
            run.chunks.append((stage.sleeps, chunk))
        return run

    return asyncio.run(main())


@pytest.fixture
def stage(pg_schema: tuple[Engine, str], clock: FakeClock) -> Stage:
    engine, _ = pg_schema
    return Stage(engine, clock)


@pytest.fixture
def logged_in(
    make_stream_client: Callable[..., TestClient], stream_factory: sessionmaker[Session]
) -> tuple[str, sessionmaker[Session]]:
    token = _login(make_stream_client())
    return token, stream_factory


# --- HTTP: xác thực, tham số, tiêu đề ---------------------------------------------------------------


def test_stream_without_session_is_401(make_stream_client: Callable[..., TestClient]) -> None:
    response = make_stream_client().get("/api/v1/stream", params={"watch": "1"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"
    assert_matches_contract("streamEvents", 401, response)


@pytest.mark.parametrize("bar", ["abc", "1:7m", "0:1m", "1:1m:x", "1"])
def test_bad_bar_is_422(make_stream_client: Callable[..., TestClient], bar: str) -> None:
    client = make_stream_client()
    _login(client)
    response = client.get("/api/v1/stream", params={"bar": bar})
    assert response.status_code == 422
    assert_matches_contract("streamEvents", 422, response)


def test_watch_over_fifty_or_malformed_is_422(make_stream_client: Callable[..., TestClient]) -> None:
    client = make_stream_client()
    _login(client)
    too_many = ",".join(str(i) for i in range(1, 52))
    response = client.get("/api/v1/stream", params={"watch": too_many})
    assert response.status_code == 422
    assert_matches_contract("streamEvents", 422, response)
    assert client.get("/api/v1/stream", params={"watch": "1,abc"}).status_code == 422


def test_unknown_bar_instrument_is_404(make_stream_client: Callable[..., TestClient]) -> None:
    client = make_stream_client()
    _login(client)
    response = client.get("/api/v1/stream", params={"bar": "999999:1m"})
    assert response.status_code == 404
    assert_matches_contract("streamEvents", 404, response)


def test_status_is_the_first_frame_and_headers_are_sse(
    make_stream_client: Callable[..., TestClient], stream_factory: sessionmaker[Session]
) -> None:
    client = make_stream_client()
    _login(client)
    btc = _id_of(stream_factory, "BTCUSDT")
    response = client.get("/api/v1/stream", params={"bar": f"{btc}:1m", "watch": str(btc)})
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert response.text.startswith("event: status\ndata: ")
    # Không có feed_status: mode null, state down.
    first = response.text.split("\n")[1].removeprefix("data: ")
    assert json.loads(first) == {"mode": None, "state": "down", "updated_at": None}


# --- Vòng phát: nội dung thay đổi giữa chừng ---------------------------------------------------------


def test_new_quote_arrives_within_two_polls(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    stage.actions[1] = lambda: _put_quote(factory, btc, "47000", stage.clock.now + timedelta(seconds=0))
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 5.0), watch=(btc,))
    seen_at = [s for s, chunk in run.chunks if chunk.startswith("event: quote")]
    assert seen_at, "không có khung quote nào"
    # Lượt ngủ 1 ghi giá; poll 2 (sau một lần ngủ) phải phát ngay.
    assert seen_at[0] <= 1
    quote = next(data for name, data in run.events() if name == "quote")
    assert (quote["id"], quote["symbol"], quote["price"], quote["state"], quote["source"]) == (
        btc, "BTCUSDT", "47000.00000000", "live", "binance_spot",
    )
    assert quote["day_change_pct"] is None


def test_quote_state_changes_when_only_state_changes(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    ts = stage.clock.now
    _put_quote(factory, btc, "47000", ts, "live")

    def feed_marks_stale() -> None:
        with factory() as db:
            mark_quotes_state(db, [btc], "stale", only_from=("live",))
            db.commit()

    stage.actions[1] = feed_marks_stale
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 3.0), watch=(btc,))
    quotes = [data for name, data in run.events() if name == "quote"]
    assert [q["state"] for q in quotes] == ["live", "stale"]
    assert quotes[0]["ts"] == quotes[1]["ts"] == _epoch(ts)


def test_quote_state_ages_without_any_db_write(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    _put_quote(factory, btc, "47000", stage.clock.now, "live")
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 20.0), watch=(btc,))
    states = [data["state"] for name, data in run.events() if name == "quote"]
    assert states == ["live", "stale", "down"]  # tuổi 11 giây rồi 16 giây, DB không đổi
    with factory() as db:
        assert db.scalar(select(LiveQuote.state).where(LiveQuote.instrument_id == btc)) == "live"


def test_status_turns_down_when_newest_live_quote_is_old(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    with factory() as db:
        set_feed_status(db, "live", "live", {}, now=START)
        db.commit()
    _put_quote(factory, btc, "47000", stage.clock.now, "live")
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(20.0, 15.0, 30.0), watch=(btc,))
    statuses = [data for name, data in run.events() if name == "status"]
    assert [s["state"] for s in statuses] == ["live", "down"]
    assert statuses[0]["mode"] == statuses[1]["mode"] == "live"
    assert statuses[0]["updated_at"] == _epoch(START)


def test_bar_close_changes_when_candle_is_updated(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    t0 = _epoch(START)
    _put_candle(factory, btc, "1m", t0, "binance_spot", ("99", "101", "98", "100", "1"), final=False)

    def tick_moves_close() -> None:
        _put_candle(factory, btc, "1m", t0, "binance_spot", ("99", "106", "98", "105", "2"), final=False)

    stage.actions[1] = tick_moves_close
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 3.0), bar=(btc, "1m"))
    bars = [data for name, data in run.events() if name == "bar"]
    assert [Decimal(b["close"]) for b in bars] == [Decimal("100"), Decimal("105")]
    assert bars[0]["open_time"] == bars[1]["open_time"] == t0
    assert bars[1]["source"] == "binance_spot" and bars[1]["interval"] == "1m"


def test_four_hour_bar_aggregates_hourly_candles_and_emits_previous_first(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    base = _epoch(datetime(2026, 11, 16, 0, 0, tzinfo=UTC))
    for h in range(6):  # 00:00 đến 05:00 UTC
        _put_candle(
            factory, btc, "1h", base + h * 3600, "binance_spot",
            (str(100 + h), str(110 + h), str(90 + h), str(101 + h), "1"),
        )
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 1.0), bar=(btc, "4h"))
    bars = [data for name, data in run.events() if name == "bar"]
    assert [b["open_time"] for b in bars] == [base, base + 4 * 3600]  # ô trước phát trước
    assert {b["interval"] for b in bars} == {"4h"}
    first, current = bars
    assert _ohlcv(first) == _dec("100", "113", "90", "104", "4")
    assert _ohlcv(current) == _dec("104", "115", "94", "106", "2")


def test_daily_bar_emits_previous_day_then_current(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    eth = _id_of(factory, "ETHUSDT")
    day1 = _epoch(datetime(2026, 11, 15, tzinfo=UTC))
    day2 = day1 + 86400
    _put_candle(factory, eth, "1d", day1, "binance_spot", ("100", "110", "90", "105", "10"))
    _put_candle(factory, eth, "1d", day2, "binance_spot", ("105", "112", "95", "108", "7"))
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 1.0), bar=(eth, "1d"))
    bars = [data for name, data in run.events() if name == "bar"]
    assert [b["open_time"] for b in bars] == [day1, day2]
    assert [Decimal(b["close"]) for b in bars] == [Decimal("105"), Decimal("108")]


# --- Nguồn: tách riêng, chọn theo mode feed (snapshot trực tiếp) -------------------------------------


def test_sources_never_mix_and_simulated_mode_selects_simulated(stream_factory: sessionmaker[Session]) -> None:
    btc = _id_of(stream_factory, "BTCUSDT")
    t0 = _epoch(START)
    for minute in range(3):
        _put_candle(stream_factory, btc, "1m", t0 + minute * 60, "binance_spot", ("200", "210", "190", "205", "7"))
    for minute in range(2):
        _put_candle(stream_factory, btc, "1m", t0 + minute * 60, "simulated", ("100", "102", "99", "101", "1"))

    def bars_in_mode(mode: str | None) -> list[dict[str, Any]]:
        with stream_factory() as db:
            if mode is not None:
                set_feed_status(db, mode, mode, {}, now=START)
            db.commit()
            frame = snapshot(
                db, watch_ids=[], bar=(btc, "1m"), since={}, now=START, stale_seconds=15
            )
        return frame.bars

    live_bars = bars_in_mode("live")
    assert {bar["source"] for bar in live_bars} == {"binance_spot"}
    assert [bar["open_time"] for bar in live_bars] == [t0 + 60, t0 + 120]

    none_bars = bars_in_mode(None)  # chưa có feed_status cũng chọn nguồn dự kiến
    assert {bar["source"] for bar in none_bars} == {"binance_spot"}

    simulated_bars = bars_in_mode("simulated")
    assert {bar["source"] for bar in simulated_bars} == {"simulated"}
    assert [bar["open_time"] for bar in simulated_bars] == [t0, t0 + 60]
    assert Decimal(simulated_bars[-1]["close"]) == Decimal("101")


# --- Vòng đời: phiên, thời lượng, ping, kết nối DB, last_seen_at -----------------------------------


@pytest.mark.parametrize("mutation", ["revoked", "expired", "idle_expired", "user_inactive"])
def test_stream_closes_when_session_is_revoked_expired_or_user_locked(
    logged_in: tuple[str, sessionmaker[Session]],
    stage: Stage,
    settings_factory: Callable[..., Settings],
    mutation: str,
) -> None:
    token, factory = logged_in
    settings = settings_factory()

    def apply() -> None:
        with factory() as db:
            if mutation == "revoked":
                db.execute(update(UserSession).values(revoked_at=stage.clock.now))
            elif mutation == "expired":
                db.execute(update(UserSession).values(expires_at=stage.clock.now))
            elif mutation == "idle_expired":
                db.execute(
                    update(UserSession).values(
                        last_seen_at=stage.clock.now - timedelta(minutes=settings.session_idle_minutes)
                    )
                )
            else:
                db.execute(update(User).values(is_active=False))
            db.commit()

    stage.actions[1] = apply
    _drive(stage, factory, settings, token, timing=StreamTiming(1.0, 15.0, 600.0))
    assert stage.sleeps == 1  # lượt poll sau khi đổi trạng thái thì luồng kết thúc, không ngủ tiếp


def test_stream_ends_by_itself_after_max_seconds(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 30.0))
    assert stage.sleeps == 30


def test_idle_stream_sends_ping_every_interval(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    run = _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 3.0, 10.0))
    pings = [chunk for _, chunk in run.chunks if chunk == ": ping\n\n"]
    assert len(pings) == 3  # tại 3, 6 và 9 giây; mốc 10 giây đóng luồng


def test_no_db_connection_is_held_while_waiting(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    btc = _id_of(factory, "BTCUSDT")
    _put_quote(factory, btc, "47000", stage.clock.now, "live")
    _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 6.0), watch=(btc,), bar=(btc, "1m"))
    assert stage.checked_out, "hàm ngủ chưa được gọi"
    assert set(stage.checked_out) == {0}
    assert stage.engine.pool.checkedout() == 0


def test_stream_never_moves_last_seen_at(
    logged_in: tuple[str, sessionmaker[Session]], stage: Stage, settings_factory: Callable[..., Settings]
) -> None:
    token, factory = logged_in
    before = _session_row(factory).last_seen_at
    stage.clock.advance(seconds=60)
    _drive(stage, factory, settings_factory(), token, timing=StreamTiming(1.0, 15.0, 5.0))
    assert _session_row(factory).last_seen_at == before
    with factory() as db:
        assert resolve_session(db, settings=settings_factory(), token=token, now=stage.clock.now, touch=False)


# --- Hợp đồng mẫu: ba sự kiện trong mau/v3.json đúng tên trường ----------------------------------


def test_v3_sample_events_match_the_event_schemas() -> None:
    samples = json.loads(MAU_V3.read_text(encoding="utf-8"))["examples"]
    stream = [ex for ex in samples if ex["operationId"] == "streamEvents"]
    assert sorted(ex["su_kien"]["event"] for ex in stream) == sorted(EVENTS)
    for example in stream:
        assert example["status"] == 200
        event = example["su_kien"]
        schema = {"$ref": f"{BASE}#/components/schemas/Stream{event['event'].capitalize()}Event"}
        errors = list(Draft202012Validator(schema, registry=_registry()).iter_errors(event["data"]))
        assert not errors, [e.message for e in errors]
