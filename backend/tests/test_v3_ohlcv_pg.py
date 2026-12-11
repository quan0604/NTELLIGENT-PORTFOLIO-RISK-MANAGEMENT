from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import Asset, PriceHistory
from app.market_data.sql_repository import SqlPriceHistoryRepository
from app.market_data.types import PriceRecord
from app.services.markets import seed_market_demo
from tests.conftest import START

pytestmark = pytest.mark.postgres


def test_reimport_without_ohlc_keeps_existing_ohlc(db_session):
    seed_market_demo(db_session, now=START)
    db_session.commit()
    repo = SqlPriceHistoryRepository(db_session, sync_run_id=None, updated_at=START)
    day = date(2026, 12, 1)
    repo.upsert_by_symbol_and_session_date(
        [PriceRecord("MSA", day, Decimal("100"), "fixture", True, Decimal("99"), Decimal("101"), Decimal("98"), 500)]
    )
    counts = repo.upsert_by_symbol_and_session_date([PriceRecord("MSA", day, Decimal("100.5"), "fixture", True)])
    db_session.commit()
    row = db_session.scalar(
        select(PriceHistory).join(Asset).where(Asset.symbol == "MSA", PriceHistory.session_date == day)
    )
    assert counts.updated == 1
    assert (row.close, row.open, row.high, row.low, row.volume) == (
        Decimal("100.5"),
        Decimal("99"),
        Decimal("101"),
        Decimal("98"),
        500,
    )
