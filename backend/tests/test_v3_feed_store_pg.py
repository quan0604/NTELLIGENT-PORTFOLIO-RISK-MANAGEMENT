"""Ghi nến, giá mới nhất và trạng thái feed trên PostgreSQL thử (v3 Task 20)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.models import FeedStatus, Instrument, InstrumentCandle, LiveQuote
from app.feed.binance import KlineEvent
from app.feed.store import latest_price, read_feed_status, set_feed_status, upsert_candle, write_quote
from app.market_data.intraday_synthetic import Candle
from app.market_data.instruments import sync_catalog
from tests.conftest import _alembic_config, create_test_schema, drop_test_schema, make_schema_engine

pytestmark = pytest.mark.postgres

SLOT = int(datetime(2026, 12, 10, 0, 0, tzinfo=UTC).timestamp())
NEW_TABLES = {"live_quotes", "feed_status"}


def _event(open_time: int = SLOT, *, close: str = "100", volume: str = "1", final: bool = False) -> KlineEvent:
    price = Decimal(close)
    return KlineEvent(
        source_symbol="BTCUSDT",
        interval="1m",
        open_time=open_time,
        open=Decimal("99"),
        high=max(Decimal("101"), price),
        low=min(Decimal("98"), price),
        close=price,
        volume=Decimal(volume),
        is_final=final,
        event_time=open_time * 1000 + 500,
    )


def _btc(db: Session) -> int:
    sync_catalog(db)
    db.commit()
    return db.scalar(select(Instrument.id).where(Instrument.symbol == "BTCUSDT"))  # type: ignore[return-value]


def _rows(db: Session, instrument_id: int) -> list[InstrumentCandle]:
    return list(
        db.scalars(
            select(InstrumentCandle)
            .where(InstrumentCandle.instrument_id == instrument_id, InstrumentCandle.interval == "1m")
            .order_by(InstrumentCandle.open_time, InstrumentCandle.source)
        )
    )


def test_same_key_twice_updates_one_row_and_never_doubles(db_session: Session) -> None:
    btc = _btc(db_session)

    upsert_candle(db_session, btc, "1m", _event(close="100", volume="1"), source="binance_spot", final=False)
    upsert_candle(db_session, btc, "1m", _event(close="102", volume="1.5"), source="binance_spot", final=False)
    db_session.commit()

    rows = _rows(db_session, btc)
    assert len(rows) == 1
    assert rows[0].close == Decimal("102")
    assert rows[0].volume == Decimal("1.5")


def test_final_candle_is_not_overwritten_by_a_late_open_packet(db_session: Session) -> None:
    btc = _btc(db_session)
    upsert_candle(db_session, btc, "1m", _event(close="100", volume="3"), source="binance_spot", final=True)
    db_session.commit()

    upsert_candle(db_session, btc, "1m", _event(close="90", volume="9"), source="binance_spot", final=False)
    db_session.commit()

    (row,) = _rows(db_session, btc)
    assert row.is_final is True
    assert row.close == Decimal("100")
    assert row.volume == Decimal("3")


def test_real_and_simulated_candles_in_the_same_slot_are_both_kept(db_session: Session) -> None:
    btc = _btc(db_session)
    simulated = Candle(open_time=SLOT, open=Decimal("1"), high=Decimal("2"), low=Decimal("1"), close=Decimal("2"),
                       volume=Decimal("5"))
    upsert_candle(db_session, btc, "1m", simulated, source="simulated", final=True)
    upsert_candle(db_session, btc, "1m", _event(close="100"), source="binance_spot", final=False)
    db_session.commit()

    sources = {row.source: row for row in _rows(db_session, btc)}
    assert set(sources) == {"simulated", "binance_spot"}
    assert sources["simulated"].close == Decimal("2")
    assert sources["binance_spot"].close == Decimal("100")


def test_binance_volume_is_replaced_not_summed(db_session: Session) -> None:
    btc = _btc(db_session)
    upsert_candle(db_session, btc, "1m", _event(volume="1.0"), source="binance_spot", final=False)
    upsert_candle(db_session, btc, "1m", _event(volume="1.5"), source="binance_spot", final=False)
    # Gói trễ có khối lượng tích lũy nhỏ hơn không được kéo khối lượng lùi.
    upsert_candle(db_session, btc, "1m", _event(volume="0.5"), source="binance_spot", final=False)
    db_session.commit()

    (row,) = _rows(db_session, btc)
    assert row.volume == Decimal("1.5")


def test_late_quote_never_moves_the_latest_price_back(db_session: Session) -> None:
    btc = _btc(db_session)
    newer = datetime(2026, 12, 10, 0, 5, tzinfo=UTC)
    older = datetime(2026, 12, 10, 0, 4, tzinfo=UTC)

    assert write_quote(db_session, btc, Decimal("105"), newer, "live") is True
    assert write_quote(db_session, btc, Decimal("101"), older, "live") is False
    db_session.commit()

    assert latest_price(db_session, btc) == Decimal("105")
    quote = db_session.get(LiveQuote, btc)
    assert quote is not None and quote.ts == newer and quote.state == "live"


def test_latest_price_is_none_before_any_quote(db_session: Session) -> None:
    btc = _btc(db_session)

    assert latest_price(db_session, btc) is None


def test_feed_status_is_a_single_row_with_detail(db_session: Session) -> None:
    set_feed_status(db_session, "live", "stale", {"spot": {"state": "live"}, "futures": {"state": "down"}})
    set_feed_status(db_session, "live", "live", {"spot": {"state": "live"}, "futures": {"state": "live"}})
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(FeedStatus)) == 1
    status = read_feed_status(db_session)
    assert status is not None
    assert status.id == 1
    assert status.state == "live"
    assert status.detail["futures"]["state"] == "live"


@pytest.fixture
def schema_at_0014() -> Iterator[Engine]:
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


def _upgrade_to_0015(engine: Engine) -> None:
    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0015_live_quotes")
        conn.commit()


def _downgrade_to_0014(engine: Engine) -> None:
    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0014_instruments")
        conn.commit()


def _tables(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_migration_0014_to_0015_to_0014_to_0015_keeps_catalog_and_candles(schema_at_0014: Engine) -> None:
    engine = schema_at_0014
    assert NEW_TABLES.isdisjoint(_tables(engine))
    with Session(engine) as db:
        btc = _btc(db)
        upsert_candle(db, btc, "1m", _event(final=True), source="binance_spot", final=True)
        db.commit()

    _upgrade_to_0015(engine)
    assert NEW_TABLES <= _tables(engine)
    with engine.connect() as conn:
        columns = {row[0]: row[1] for row in conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = 'live_quotes'"
        ))}
    assert columns == {"instrument_id": "bigint", "price": "numeric", "ts": "timestamp with time zone", "state": "text"}
    with engine.connect() as conn:
        feed = {row[0]: row[1] for row in conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = 'feed_status'"
        ))}
    assert feed == {
        "id": "smallint",
        "mode": "text",
        "state": "text",
        "updated_at": "timestamp with time zone",
        "detail": "jsonb",
    }

    _downgrade_to_0014(engine)
    assert NEW_TABLES.isdisjoint(_tables(engine))
    _upgrade_to_0015(engine)
    assert NEW_TABLES <= _tables(engine)

    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Instrument)) == 16
        assert db.scalar(select(func.count()).select_from(InstrumentCandle)) == 1


def test_quote_table_rejects_unknown_states(db_session: Session) -> None:
    btc = _btc(db_session)

    with pytest.raises(IntegrityError):
        db_session.execute(
            text("INSERT INTO live_quotes (instrument_id, price, ts, state) VALUES (:i, 1, now(), 'bogus')"),
            {"i": btc},
        )
    db_session.rollback()


def test_equal_timestamp_restores_only_a_stale_quote_to_live(db_session: Session) -> None:
    btc = _btc(db_session)
    ts = datetime(2026, 12, 10, 0, 5, tzinfo=UTC)
    write_quote(db_session, btc, Decimal("105"), ts, "stale")
    db_session.commit()

    assert write_quote(db_session, btc, Decimal("105"), ts, "live") is True
    db_session.commit()

    quote = db_session.get(LiveQuote, btc)
    assert quote is not None and quote.state == "live"


def test_equal_timestamp_never_relabels_a_simulated_quote(db_session: Session) -> None:
    btc = _btc(db_session)
    ts = datetime(2026, 12, 10, 0, 5, tzinfo=UTC)
    write_quote(db_session, btc, Decimal("105"), ts, "simulated")
    db_session.commit()

    assert write_quote(db_session, btc, Decimal("105"), ts, "live") is False
    db_session.commit()

    quote = db_session.get(LiveQuote, btc)
    assert quote is not None and quote.state == "simulated"
