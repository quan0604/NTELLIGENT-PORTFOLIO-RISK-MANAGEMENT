from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models import Asset, PriceHistory
from app.market_data.calendar import load_demo_calendar
from app.market_data.catalog import load_demo_catalog
from app.market_data.service import ensure_catalog_assets, run_csv_import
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


def test_tiny_csv_close_seeds_without_violating_ohlc_check(db_session):
    ensure_catalog_assets(db_session, load_demo_catalog())
    db_session.commit()
    csv_text = "symbol,session_date,close,source\nAAPL,2026-10-13,0.001,fixture\n"
    run_csv_import(
        db_session,
        csv_text=csv_text,
        catalog=load_demo_catalog(),
        calendar=load_demo_calendar(),
        is_simulated=True,
    )
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(PriceHistory)) == 1

    result = seed_market_history(db_session, start=FROM)
    db_session.commit()
    assert result.inserted > 0

    got = {r.session_date: r for r in rows(db_session, "AAPL")}
    anchor = got[date(2026, 10, 13)]
    assert anchor.close == Decimal("0.001") and anchor.is_simulated
    assert all(r.open > 0 and r.low > 0 and r.high >= r.low for r in got.values())
    assert max(got) == date(2026, 10, 13)
    assert (seed_market_history(db_session, start=FROM).inserted, seed_market_history(db_session, start=FROM).filled) == (0, 0)


def test_csv_close_at_column_limit_seeds_without_numeric_overflow(db_session):
    ensure_catalog_assets(db_session, load_demo_catalog())
    db_session.commit()
    csv_text = "symbol,session_date,close,source\nAAPL,2026-10-13,9999999999999999.99999999,fixture\n"
    report = run_csv_import(
        db_session,
        csv_text=csv_text,
        catalog=load_demo_catalog(),
        calendar=load_demo_calendar(),
        is_simulated=True,
    )
    db_session.commit()
    assert report.status == "success"

    result = seed_market_history(db_session, start=date(2026, 10, 13))
    db_session.commit()
    assert result.inserted == 0 and result.filled == 1

    anchor = rows(db_session, "AAPL")[-1]
    assert anchor.close == Decimal("9999999999999999.99999999")
    assert all(p is None or Decimal("0") < p <= Decimal("9999999999999999.99999999") for p in (anchor.open, anchor.high, anchor.low))
    assert anchor.low <= min(anchor.open, anchor.close) and anchor.high >= max(anchor.open, anchor.close)
    assert (seed_market_history(db_session, start=date(2026, 10, 13)).inserted,
            seed_market_history(db_session, start=date(2026, 10, 13)).filled) == (0, 0)
