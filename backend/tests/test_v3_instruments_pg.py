"""Danh mục mã, cờ yêu thích và nến lưu sẵn (v3 Task 15). Cần PostgreSQL (DATABASE_URL_TEST).

- 16 mã, nguồn và ánh xạ AAPL sang tài sản hiện có.
- Nến BTC và vàng seed luôn mang nguồn simulated; hai nguồn cùng một ô giờ lưu được.
- Cờ thuộc người dùng: hai người dùng độc lập.
- Seed không ghi đè nến cũ (thật hay mô phỏng, trong hay ngoài cửa sổ), cùng mốc chèn 0, mốc muộn hơn chỉ chèn ô trống.
- Downgrade 0014 → 0013 rồi upgrade lại.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from alembic import command
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Asset, Instrument, InstrumentCandle, InstrumentFlag, User
from app.market_data.instruments import INSTRUMENT_CATALOG, seed_instruments, sync_catalog
from tests.conftest import _alembic_config, create_test_schema, drop_test_schema, make_schema_engine

pytestmark = pytest.mark.postgres

NOW = datetime(2026, 12, 12, 8, 30, 15, tzinfo=UTC)
NEW_TABLES = {"instruments", "instrument_flags", "candles"}
PER_INSTRUMENT = 2880 + 2160 + 730
BINANCE_SPOT = {"BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"}
SIMULATED = {"EURUSD", "USDJPY", "GBPUSD", "AUDUSD", "SPX", "NDX", "AAPL", "NVDA", "TSLA", "MSFT", "SPY"}


def _floor(ts: datetime, step: int) -> int:
    epoch = int(ts.timestamp())
    return epoch - epoch % step


def _at(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, tz=UTC)


def _snapshot(db: Session) -> dict[tuple[Any, ...], tuple[Any, ...]]:
    rows = db.execute(
        text(
            "SELECT instrument_id, interval, open_time, source, open, high, low, close, volume, is_final"
            " FROM candles"
        )
    ).all()
    return {(r[0], r[1], r[2], r[3]): tuple(r) for r in rows}


def _tables(engine: Any) -> set[str]:
    with engine.connect() as conn:
        return set(inspect(conn).get_table_names()) - {"alembic_version"}


def _revision(engine: Any) -> str:
    with engine.connect() as conn:
        return str(conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one())


def _instrument_id(db: Session, symbol: str) -> int:
    return int(db.scalar(select(Instrument.id).where(Instrument.symbol == symbol)))  # type: ignore[arg-type]


def _user(db: Session, email: str) -> uuid.UUID:
    now = datetime(2026, 12, 12, tzinfo=UTC)
    user = User(
        id=uuid.uuid4(), email=email, password_hash="x", display_name=email.split("@")[0],
        role="user", is_active=True, failed_login_count=0, created_at=now, updated_at=now,
    )
    db.add(user)
    db.flush()
    return user.id


def test_catalog_has_sixteen_instruments_with_expected_sources() -> None:
    symbols = [spec.symbol for spec in INSTRUMENT_CATALOG]
    assert len(symbols) == 16
    assert len(set(symbols)) == 16
    assert {s.symbol for s in INSTRUMENT_CATALOG if s.source == "binance_spot"} == BINANCE_SPOT
    assert all(s.source_symbol == s.symbol for s in INSTRUMENT_CATALOG if s.source == "binance_spot")
    gold = next(s for s in INSTRUMENT_CATALOG if s.symbol == "XAUUSD")
    assert (gold.source, gold.source_symbol, gold.kind) == ("binance_futures", "XAUUSDT", "commodity")
    assert {s.symbol for s in INSTRUMENT_CATALOG if s.source == "simulated"} == SIMULATED
    assert all(s.source_symbol is None for s in INSTRUMENT_CATALOG if s.source == "simulated")


def test_seed_inserts_sixteen_maps_aapl_and_writes_simulated_closed_candles(db_session: Session) -> None:
    db_session.add(
        Asset(symbol="AAPL", name="Apple Inc.", asset_type="stock", currency="USD", exchange="XNYS", is_active=True)
    )
    db_session.flush()
    aapl_asset = db_session.scalar(select(Asset.id).where(Asset.symbol == "AAPL"))

    stats = seed_instruments(db_session, now=NOW)

    assert stats.instruments == 16
    assert stats.candles == 16 * PER_INSTRUMENT
    assert db_session.scalar(select(func.count()).select_from(Instrument)) == 16
    assert db_session.scalar(select(Instrument.asset_id).where(Instrument.symbol == "AAPL")) == aapl_asset
    assert db_session.scalar(select(func.count()).where(Instrument.asset_id.is_not(None))) == 1

    for symbol in ("BTCUSDT", "XAUUSD"):
        sources = set(db_session.scalars(
            select(InstrumentCandle.source).join(Instrument).where(Instrument.symbol == symbol)
        ))
        assert sources == {"simulated"}
    assert db_session.scalar(select(func.count()).where(InstrumentCandle.is_final.is_(False))) == 0

    minute_end = _floor(NOW, 60)
    minutes = db_session.scalars(
        select(InstrumentCandle.open_time).where(
            InstrumentCandle.interval == "1m", InstrumentCandle.instrument_id == _instrument_id(db_session, "BTCUSDT")
        )
    ).all()
    assert len(minutes) == 2880
    assert max(minutes).timestamp() == minute_end - 60
    assert min(minutes).timestamp() == minute_end - 2880 * 60
    day_end = _floor(NOW, 86400)
    days = db_session.scalars(
        select(InstrumentCandle.open_time).where(
            InstrumentCandle.interval == "1d", InstrumentCandle.instrument_id == _instrument_id(db_session, "BTCUSDT")
        )
    ).all()
    assert len(days) == 730
    assert max(days).timestamp() == day_end - 86400


def test_real_and_simulated_candles_share_one_hour_but_same_source_conflicts(db_session: Session) -> None:
    sync_catalog(db_session)
    btc = _instrument_id(db_session, "BTCUSDT")
    hour = _at(_floor(NOW, 3600) - 3600)
    base = dict(instrument_id=btc, interval="1h", open_time=hour, open=Decimal("1"), high=Decimal("2"),
                low=Decimal("1"), close=Decimal("2"), volume=Decimal("0"), is_final=True)
    db_session.add(InstrumentCandle(source="binance_spot", **base))
    db_session.add(InstrumentCandle(source="simulated", **base))
    db_session.flush()
    assert db_session.scalar(select(func.count()).where(InstrumentCandle.open_time == hour)) == 2

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(InstrumentCandle(source="simulated", **base))
            db_session.flush()


def test_flags_belong_to_their_user_only(db_session: Session) -> None:
    sync_catalog(db_session)
    btc = _instrument_id(db_session, "BTCUSDT")
    alice, bob = _user(db_session, "alice@example.test"), _user(db_session, "bob@example.test")
    now = datetime(2026, 12, 12, tzinfo=UTC)
    db_session.add_all([
        InstrumentFlag(user_id=alice, instrument_id=btc, created_at=now),
        InstrumentFlag(user_id=bob, instrument_id=btc, created_at=now),
    ])
    db_session.flush()

    assert [r for r in db_session.scalars(select(InstrumentFlag.user_id).where(InstrumentFlag.user_id == alice))] == [alice]
    db_session.execute(text("DELETE FROM instrument_flags WHERE user_id = :u"), {"u": alice})
    assert db_session.scalars(select(InstrumentFlag.user_id)).all() == [bob]

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(InstrumentFlag(user_id=bob, instrument_id=btc, created_at=now))
            db_session.flush()


@pytest.mark.parametrize(
    "overrides",
    [
        {"source": "kraken"},
        {"interval": "5m"},
        {"low": Decimal("3")},  # low > min(open, close)
        {"volume": Decimal("-1")},
        {"low": Decimal("0"), "open": Decimal("0"), "close": Decimal("0")},
    ],
)
def test_candle_constraints_reject_invalid_rows(db_session: Session, overrides: dict[str, Any]) -> None:
    sync_catalog(db_session)
    row = dict(
        instrument_id=_instrument_id(db_session, "BTCUSDT"), interval="1h", open_time=_at(_floor(NOW, 3600) - 3600),
        source="simulated", open=Decimal("2"), high=Decimal("5"), low=Decimal("1"), close=Decimal("2"),
        volume=Decimal("1"), is_final=True,
    )
    row.update(overrides)
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(InstrumentCandle(**row))
            db_session.flush()


def test_seed_regression_keeps_old_candles_and_fills_only_empty_slots(db_session: Session) -> None:
    sync_catalog(db_session)
    btc = _instrument_id(db_session, "BTCUSDT")
    hour_end = _floor(NOW, 3600)
    real_open, custom_open = hour_end - 5 * 3600, hour_end - 6 * 3600
    old_real_open, old_day_open = hour_end - 200 * 86400, _floor(NOW, 86400) - 900 * 86400

    def bar(open_time: int, source: str, close: str, volume: str) -> InstrumentCandle:
        c = Decimal(close)
        return InstrumentCandle(
            instrument_id=btc, interval="1d" if open_time == old_day_open else "1h", open_time=_at(open_time),
            source=source, open=c - Decimal("10"), high=c + Decimal("20"), low=c - Decimal("20"), close=c,
            volume=Decimal(volume), is_final=True,
        )

    db_session.add_all([
        bar(real_open, "binance_spot", "47123.45000000", "12.50000000"),
        bar(custom_open, "simulated", "12345.67800000", "7.00000000"),
        bar(old_real_open, "binance_spot", "30000.00000000", "3.00000000"),
        bar(old_day_open, "simulated", "99999.00000000", "1.00000000"),
    ])
    db_session.flush()
    before = _snapshot(db_session)
    assert len(before) == 4

    first = seed_instruments(db_session, now=NOW)
    assert first.instruments == 0
    assert first.candles == 16 * PER_INSTRUMENT - 2  # hai ô giờ trong cửa sổ đã có nến
    after_first = _snapshot(db_session)
    for key, row in before.items():
        assert after_first[key] == row
    assert [k for k in after_first if k[0] == btc and k[1] == "1h" and k[2] == _at(real_open)] == [
        (btc, "1h", _at(real_open), "binance_spot")
    ]

    same_instant = seed_instruments(db_session, now=NOW)
    assert same_instant.instruments == 0
    assert same_instant.candles == 0
    assert _snapshot(db_session) == after_first

    later = seed_instruments(db_session, now=NOW + timedelta(days=1))
    expected_new_per_instrument = 1440 + 24 + 1  # phút, giờ, ngày mới ở cửa sổ muộn hơn một ngày
    assert later.candles == 16 * expected_new_per_instrument
    after_later = _snapshot(db_session)
    assert len(after_later) == len(after_first) + later.candles
    for key, row in after_first.items():
        assert after_later[key] == row
    assert all(k[3] != "simulated" for k in after_later if k[0] == btc and k[1] == "1h" and k[2] == _at(real_open))


@pytest.fixture
def schema_at_0014() -> Iterator[Any]:
    """Schema thử migrate tới đúng 0014_instruments, không tới head: vòng 0014 → 0013 → 0014 không phụ thuộc revision mới hơn."""
    schema = create_test_schema()
    engine = make_schema_engine(schema)
    try:
        with engine.connect() as conn:
            cfg = _alembic_config()
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "0014_instruments")
            conn.commit()
        yield engine
    finally:
        engine.dispose()
        drop_test_schema(schema)


def test_migration_0014_downgrade_then_upgrade_keeps_old_tables(schema_at_0014: Any) -> None:
    engine = schema_at_0014
    assert NEW_TABLES <= _tables(engine)
    assert _revision(engine) == "0014_instruments"

    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0013_alert_indicator_kinds")
        conn.commit()
    assert NEW_TABLES.isdisjoint(_tables(engine))
    assert {"alert_rules", "economic_events", "assets"} <= _tables(engine)
    assert _revision(engine) == "0013_alert_indicator_kinds"

    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0014_instruments")
        conn.commit()
    assert NEW_TABLES <= _tables(engine)
    assert _revision(engine) == "0014_instruments"
