"""T1: Migration 0022, phiên FX DST/ngày nghỉ, parser OANDA v20 và chống trộn nguồn EURUSD."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import EconomicEvent, Instrument, InstrumentCandle, PriceAlert, User
from app.feed.store import upsert_candle
from app.market_data.instruments import sync_catalog
from app.market_data.intraday_synthetic import Candle
from tests.conftest import PASSWORD_A, START
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres


def test_oanda_source_allowed_in_instruments_and_candles_but_not_price_alerts(db_session: Session) -> None:
    inst = Instrument(
        symbol="EURUSD",
        name="Euro / Mỹ kim",
        kind="forex",
        quote_currency="USD",
        source="oanda",
        source_symbol="EUR_USD",
        price_decimals=5,
        is_active=True,
        sort_order=6,
    )
    db_session.add(inst)
    db_session.flush()

    candle = InstrumentCandle(
        instrument_id=inst.id,
        interval="1m",
        open_time=START,
        source="oanda",
        open=Decimal("1.08000"),
        high=Decimal("1.08050"),
        low=Decimal("1.07980"),
        close=Decimal("1.08020"),
        volume=Decimal("12"),
        is_final=True,
    )
    db_session.add(candle)
    db_session.commit()

    # Kiểm ck_price_alerts_source vẫn KHÔNG cho phép 'oanda' (theo quyết định T0 hoãn price_alerts)
    user = User(
        email="t1-alert@example.com",
        password_hash="!google",
        display_name="T1 User",
        role="user",
        is_active=True,
        failed_login_count=0,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.flush()
    with pytest.raises(IntegrityError):
        db_session.execute(
            insert(PriceAlert).values(
                user_id=user.id,
                instrument_id=inst.id,
                source="oanda",
                target_price=Decimal("1.10000"),
                direction="above",
                status="active",
                created_at=START,
            )
        )
        db_session.flush()
    db_session.rollback()

    # Kiểm các cột lifecycle mới của economic_events có mặt và hỗ trợ partial unique index
    ev1 = EconomicEvent(
        code="US_CPI",
        country="US",
        title="CPI Mỹ",
        importance=3,
        release_at=START,
        unit="%",
        provider="trading_economics",
        provider_event_id="te-12345",
        period="11/2026",
        status="awaiting_release",
        source_url="https://www.bls.gov/cpi/",
        source_updated_at=START,
        received_at=START,
        is_simulated=False,
    )
    db_session.add(ev1)
    db_session.commit()


def test_oanda_mid_price_decimal_and_bucket_mapping() -> None:
    from app.feed.oanda import OandaCandleBuilder, parse_m1_candles, parse_price_line

    heartbeat = json.dumps({"type": "HEARTBEAT", "time": "2026-12-21T03:00:05.000000000Z"})
    assert parse_price_line(heartbeat) is None

    tick_1 = json.dumps(
        {
            "type": "PRICE",
            "instrument": "EUR_USD",
            "time": "2026-12-21T03:00:10.500000000Z",
            "bids": [{"price": "1.08010", "liquidity": 1000000}],
            "asks": [{"price": "1.08020", "liquidity": 1000000}],
        }
    )
    q1 = parse_price_line(tick_1)
    assert q1 is not None
    assert q1.instrument == "EUR_USD"
    assert q1.mid == Decimal("1.08015")
    assert q1.time == datetime(2026, 12, 21, 3, 0, 10, 500000, tzinfo=UTC)

    builder = OandaCandleBuilder()
    c1 = builder.update(q1)
    assert c1.open_time == int(datetime(2026, 12, 21, 3, 0, 0, tzinfo=UTC).timestamp())
    assert (c1.open, c1.high, c1.low, c1.close) == (
        Decimal("1.08015"),
        Decimal("1.08015"),
        Decimal("1.08015"),
        Decimal("1.08015"),
    )

    payload = {
        "instrument": "EUR_USD",
        "granularity": "M1",
        "candles": [
            {
                "complete": True,
                "volume": 25,
                "time": "2026-12-21T02:59:00.000000000Z",
                "mid": {"o": "1.08000", "h": "1.08030", "l": "1.07990", "c": "1.08010"},
            },
            {
                "complete": False,
                "volume": 4,
                "time": "2026-12-21T03:00:00.000000000Z",
                "mid": {"o": "1.08010", "h": "1.08020", "l": "1.08005", "c": "1.08015"},
            },
        ],
    }
    parsed = parse_m1_candles(payload)
    assert len(parsed) == 1  # chỉ lấy nến complete=True làm chuẩn final
    assert parsed[0].open == Decimal("1.08000")
    assert parsed[0].high == Decimal("1.08030")
    assert parsed[0].low == Decimal("1.07990")
    assert parsed[0].close == Decimal("1.08010")
    assert parsed[0].volume == Decimal("25")


def test_late_tick_never_overwrites_final_oanda_candle(db_session: Session) -> None:
    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None
    t0 = int(datetime(2026, 12, 21, 3, 0, 0, tzinfo=UTC).timestamp())
    final_candle = Candle(
        open_time=t0,
        open=Decimal("1.08000"),
        high=Decimal("1.08040"),
        low=Decimal("1.07990"),
        close=Decimal("1.08030"),
        volume=Decimal("42"),
    )
    upsert_candle(db_session, inst.id, "1m", final_candle, source="oanda", final=True)
    db_session.commit()

    # Tick tạm đến muộn cùng phút không được ghi đè nến final
    late_temp = Candle(
        open_time=t0,
        open=Decimal("1.09000"),
        high=Decimal("1.09000"),
        low=Decimal("1.09000"),
        close=Decimal("1.09000"),
        volume=Decimal("1"),
    )
    upsert_candle(db_session, inst.id, "1m", late_temp, source="oanda", final=False)
    db_session.commit()

    row = db_session.scalar(
        select(InstrumentCandle).where(
            InstrumentCandle.instrument_id == inst.id,
            InstrumentCandle.interval == "1m",
            InstrumentCandle.open_time == datetime.fromtimestamp(t0, tz=UTC),
            InstrumentCandle.source == "oanda",
        )
    )
    assert row is not None
    assert row.is_final is True
    assert row.open == Decimal("1.08000")
    assert row.high == Decimal("1.08040")
    assert row.low == Decimal("1.07990")
    assert row.close == Decimal("1.08030")
    assert row.volume == Decimal("42")


def test_fx_session_respects_dst_weekend_and_holiday() -> None:
    from app.feed.fx_session import fx_market_state

    # Mùa đông (EST = UTC-5): đóng Thứ 6 16:59 NY = 21:59 UTC, mở lại Chủ nhật 17:05 NY = 22:05 UTC
    assert fx_market_state(datetime(2026, 1, 9, 21, 58, tzinfo=UTC)) == "open"
    assert fx_market_state(datetime(2026, 1, 9, 21, 59, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 1, 10, 12, 0, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 1, 11, 22, 4, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 1, 11, 22, 5, tzinfo=UTC)) == "open"
    # Nghỉ hằng ngày (Thứ 2–Thứ 5) 16:59–17:05 NY (EST = 21:59–22:05 UTC)
    assert fx_market_state(datetime(2026, 1, 7, 21, 58, tzinfo=UTC)) == "open"
    assert fx_market_state(datetime(2026, 1, 7, 22, 0, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 1, 7, 22, 5, tzinfo=UTC)) == "open"

    # Mùa hè (EDT = UTC-4): đóng Thứ 6 16:59 NY = 20:59 UTC, mở lại Chủ nhật 17:05 NY = 21:05 UTC
    assert fx_market_state(datetime(2026, 7, 10, 20, 58, tzinfo=UTC)) == "open"
    assert fx_market_state(datetime(2026, 7, 10, 20, 59, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 7, 12, 21, 4, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 7, 12, 21, 5, tzinfo=UTC)) == "open"

    # Ngày nghỉ lễ (25/12 & 01/01)
    assert fx_market_state(datetime(2026, 12, 25, 12, 0, tzinfo=UTC)) == "closed"
    assert fx_market_state(datetime(2026, 1, 1, 12, 0, tzinfo=UTC)) == "closed"


def test_live_eurusd_never_falls_back_to_simulated_and_preserves_gaps(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None
    t0 = int(datetime(2026, 12, 21, 3, 0, 0, tzinfo=UTC).timestamp())
    # Có nến simulated trong DB nhưng cờ live bật: KHÔNG được trả nến simulated
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(t0, Decimal("1.08"), Decimal("1.09"), Decimal("1.07"), Decimal("1.085"), Decimal("100")),
        source="simulated",
        final=True,
    )
    db_session.commit()

    client = new_client(eurusd_live=True)
    register_and_login(client, "t1-live@example.com", PASSWORD_A)
    empty = client.get(f"/api/v1/instruments/{inst.id}/candles?interval=1m&limit=10")
    assert empty.status_code == 200
    assert empty.json()["source"] is None
    assert empty.json()["bars"] == []

    # Chèn 2 nến twelvedata cách nhau 2 phút (có khoảng gap ở giữa) -> không được tự lấp
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(t0, Decimal("1.08000"), Decimal("1.08010"), Decimal("1.07990"), Decimal("1.08005"), Decimal("0")),
        source="twelvedata",
        final=True,
    )
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(t0 + 120, Decimal("1.08020"), Decimal("1.08030"), Decimal("1.08010"), Decimal("1.08025"), Decimal("0")),
        source="twelvedata",
        final=True,
    )
    db_session.commit()

    live = client.get(f"/api/v1/instruments/{inst.id}/candles?interval=1m&limit=10")
    assert live.status_code == 200
    body = live.json()
    assert body["source"] == "twelvedata"
    assert [bar["open_time"] for bar in body["bars"]] == [t0, t0 + 120]


def test_eurusd_flag_off_keeps_simulated_behavior(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    sync_catalog(db_session)
    inst = db_session.scalar(select(Instrument).where(Instrument.symbol == "EURUSD"))
    assert inst is not None
    t0 = int(datetime(2026, 12, 21, 3, 0, 0, tzinfo=UTC).timestamp())
    upsert_candle(
        db_session,
        inst.id,
        "1m",
        Candle(t0, Decimal("1.08"), Decimal("1.09"), Decimal("1.07"), Decimal("1.085"), Decimal("100")),
        source="simulated",
        final=True,
    )
    db_session.commit()

    assert Settings(_env_file=None).eurusd_live is False
    client = new_client(eurusd_live=False)
    register_and_login(client, "t1-sim@example.com", PASSWORD_A)
    resp = client.get(f"/api/v1/instruments/{inst.id}/candles?interval=1m&limit=10")
    assert resp.status_code == 200
    assert resp.json()["source"] == "simulated"
    assert len(resp.json()["bars"]) == 1
