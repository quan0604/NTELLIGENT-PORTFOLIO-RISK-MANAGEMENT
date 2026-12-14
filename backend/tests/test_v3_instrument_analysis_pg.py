"""API phân tích kỹ thuật, mùa vụ, tin và thống kê cho instruments (v3 Task 47) trên PostgreSQL."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Instrument, InstrumentCandle, NewsItem
from app.market_data.instruments import sync_catalog
from tests.conftest import PASSWORD_A, START
from tests.contract import assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "inst.analysis.a@example.com"


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_A, PASSWORD_A)


def _seed_daily_candles(db: Session, instrument_id: int, count: int, *, end_dt: datetime | None = None) -> None:
    end = end_dt or datetime(2026, 12, 12, 0, 0, tzinfo=UTC)
    start = end - timedelta(days=count - 1)
    rows: list[InstrumentCandle] = []
    for i in range(count):
        base = Decimal("3000") + Decimal(i) * Decimal("1.25") + Decimal((i % 5) - 2) * Decimal("3.5")
        rows.append(
            InstrumentCandle(
                instrument_id=instrument_id,
                interval="1d",
                open_time=start + timedelta(days=i),
                source="simulated",
                open=base,
                high=base + Decimal("6"),
                low=base - Decimal("4"),
                close=base + Decimal("2"),
                volume=Decimal(1000 + i * 10),
                is_final=True,
            )
        )
    db.add_all(rows)
    db.commit()


def _seed_hourly_candles(db: Session, instrument_id: int, count: int) -> None:
    start = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
    rows: list[InstrumentCandle] = []
    for i in range(count):
        base = Decimal("100") + Decimal(i) * Decimal("0.5")
        rows.append(
            InstrumentCandle(
                instrument_id=instrument_id,
                interval="1h",
                open_time=start + timedelta(hours=i),
                source="simulated",
                open=base,
                high=base + Decimal("2"),
                low=base - Decimal("1"),
                close=base + Decimal("1"),
                volume=Decimal(50 + i),
                is_final=True,
            )
        )
    db.add_all(rows)
    db.commit()


def test_technicals_730_and_50_candles_and_4hour_from_1h(
    db_session: Session,
    client_a: tuple[TestClient, str],
) -> None:
    sync_catalog(db_session)
    xau_id = db_session.scalar(select(Instrument.id).where(Instrument.symbol == "XAUUSD"))
    btc_id = db_session.scalar(select(Instrument.id).where(Instrument.symbol == "BTCUSDT"))
    assert xau_id is not None and btc_id is not None

    _seed_daily_candles(db_session, xau_id, 730)
    _seed_daily_candles(db_session, btc_id, 50)
    _seed_hourly_candles(db_session, btc_id, 120)

    client, _ = client_a

    # 730 candles -> all 14 indicators present and non-null
    res730 = client.get(f"/api/v1/instruments/{xau_id}/technicals?interval=day")
    assert res730.status_code == 200
    body730 = res730.json()
    assert len(body730["indicators"]) == 14
    assert all(item["value"] is not None for item in body730["indicators"])
    assert body730["overall"]["label"] is not None

    # 50 candles -> sma200 is null
    res50 = client.get(f"/api/v1/instruments/{btc_id}/technicals?interval=day")
    assert res50.status_code == 200
    sma200 = next(i for i in res50.json()["indicators"] if i["key"] == "sma200")
    assert sma200["value"] is None

    # 4hour resampled from stored 1h candles (120 1h bars -> 30 4h bars -> macd/rsi/sma20 populated)
    res4h = client.get(f"/api/v1/instruments/{btc_id}/technicals?interval=4hour")
    assert res4h.status_code == 200
    assert res4h.json()["interval"] == "4hour"
    sma20_4h = next(i for i in res4h.json()["indicators"] if i["key"] == "sma20")
    assert sma20_4h["value"] is not None


def test_seasonality_years_validation_and_stats(
    db_session: Session,
    client_a: tuple[TestClient, str],
) -> None:
    sync_catalog(db_session)
    xau_id = db_session.scalar(select(Instrument.id).where(Instrument.symbol == "XAUUSD"))
    assert xau_id is not None
    _seed_daily_candles(db_session, xau_id, 730)

    client, _ = client_a
    assert client.get(f"/api/v1/instruments/{xau_id}/seasonality?years=6").status_code == 422

    res_s = client.get(f"/api/v1/instruments/{xau_id}/seasonality?years=2")
    assert res_s.status_code == 200
    assert len(res_s.json()["positive"]) == 12

    res_stats = client.get(f"/api/v1/instruments/{xau_id}/stats")
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["day_low"] is not None
    assert stats["day_high"] is not None
    assert stats["low_52w"] is not None
    assert stats["high_52w"] is not None
    assert stats["volume"] is not None
    assert set(stats["performance"].keys()) == {"1w", "1m", "3m", "6m", "ytd", "1y"}


def test_seed_instrument_news_idempotent_and_news_endpoint(
    db_session: Session,
    client_a: tuple[TestClient, str],
) -> None:
    from app.services.instrument_analysis import seed_instrument_news

    sync_catalog(db_session)
    now = START
    first = seed_instrument_news(db_session, now=now)
    db_session.commit()
    count_after_first = db_session.scalar(select(func.count(NewsItem.id)))
    assert first["inserted"] >= 18  # >= 3 items per 6 instrument groups
    assert count_after_first == first["inserted"]

    # Second seed must be idempotent (0 new rows)
    second = seed_instrument_news(db_session, now=now)
    db_session.commit()
    count_after_second = db_session.scalar(select(func.count(NewsItem.id)))
    assert second["inserted"] == 0
    assert count_after_second == count_after_first

    # Verify each instrument group has >= 3 matching news items via API
    client, _ = client_a
    for symbol in ("EURUSD", "BTCUSDT", "XAUUSD", "SPX", "AAPL", "SPY"):
        inst_id = db_session.scalar(select(Instrument.id).where(Instrument.symbol == symbol))
        assert inst_id is not None
        res = client.get(f"/api/v1/instruments/{inst_id}/news")
        assert res.status_code == 200
        items = res.json()["items"]
        assert len(items) >= 3
        assert all(item["is_simulated"] is True for item in items)


def test_instrument_analysis_requires_auth_and_valid_instrument(
    db_session: Session,
    new_client: Callable[..., TestClient],
) -> None:
    sync_catalog(db_session)
    xau_id = db_session.scalar(select(Instrument.id).where(Instrument.symbol == "XAUUSD"))
    assert xau_id is not None

    anon = new_client()
    for suffix in ("technicals?interval=day", "seasonality?years=5", "news", "stats"):
        assert anon.get(f"/api/v1/instruments/{xau_id}/{suffix}").status_code == 401

    register_and_login(anon, "inst.auth.check@example.com", PASSWORD_A)
    for op_id, suffix in (
        ("getInstrumentTechnicals", "technicals?interval=day"),
        ("getInstrumentSeasonality", "seasonality?years=5"),
        ("getInstrumentNews", "news"),
        ("getInstrumentStats", "stats"),
    ):
        res_404 = anon.get(f"/api/v1/instruments/999999/{suffix}")
        assert res_404.status_code == 404
        assert_matches_contract(op_id, 404, res_404)
