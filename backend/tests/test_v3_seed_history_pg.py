from datetime import date

import pytest
from sqlalchemy import func, select

from app.db.models import Asset, PriceHistory
from app.market_data.synthetic import seed_market_history
from app.services.markets import seed_market_demo
from tests.conftest import START

pytestmark = pytest.mark.postgres
FROM = date(2026, 1, 5)


@pytest.fixture
def db(db_session):
    seed_market_demo(db_session, now=START)
    db_session.commit()
    return db_session


def rows(db, symbol="MSA"):
    query = select(PriceHistory).join(Asset).where(Asset.symbol == symbol).order_by(PriceHistory.session_date)
    return list(db.scalars(query))


def run(db):
    result = seed_market_history(db, start=FROM)
    db.commit()
    return result


def test_adds_history_with_ohlcv(db):
    assert run(db).inserted > 0
    got = rows(db)
    assert got[0].session_date == FROM and all(r.open is not None and r.volume > 0 for r in got)


def test_second_run_changes_nothing(db):
    run(db)
    again = run(db)
    assert (again.inserted, again.filled) == (0, 0)


def test_existing_closes_and_latest_date_are_untouched(db):
    before = {r.session_date: r.close for r in rows(db)}
    latest = db.scalar(select(func.max(PriceHistory.session_date)))
    run(db)
    after = {r.session_date: r.close for r in rows(db)}
    assert {day: after[day] for day in before} == before
    assert db.scalar(select(func.max(PriceHistory.session_date))) == latest


def test_asset_with_any_real_price_is_skipped(db):
    first = rows(db)[0]
    first.is_simulated, first.source = False, "csv"
    db.commit()
    count = len(rows(db))
    run(db)
    assert len(rows(db)) == count and rows(db)[0].open is None
