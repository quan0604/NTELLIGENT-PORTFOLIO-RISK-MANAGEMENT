from datetime import date

import pytest
from sqlalchemy import select

from app.db.models import Asset
from app.market_data.synthetic import seed_market_history
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.contract import assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres


@pytest.fixture
def msa(db_session) -> int:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    return db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA"))


@pytest.fixture
def client(new_client):
    c = new_client()
    register_and_login(c, "v3.market@example.com", PASSWORD_A)
    return c


def test_candles_require_login(new_client, msa):
    assert new_client().get(f"/api/v1/assets/{msa}/candles").status_code == 401


def test_unknown_asset_is_404(client, msa):
    response = client.get("/api/v1/assets/999999/candles")
    assert response.status_code == 404
    assert_matches_contract("getAssetCandles", 404, response)


def test_candles_are_ascending_and_marked_simulated(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/candles?range=1Y")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetCandles", 200, response)
    days =[bar["date"] for bar in body["bars"]]
    assert len(days) > 200 and days == sorted(days) and body["is_simulated"] is True


def test_bad_range_is_422(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/candles?range=9Y").status_code == 422


def test_summary_has_all_periods(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/summary")
    body = response.json()
    assert_matches_contract("getAssetSummary", 200, response)
    assert set(body["performance"]) == {"1W", "1M", "3M", "6M", "YTD", "1Y"}
    assert body["performance"]["1Y"] is not None and body["avg_volume_30"] > 0


# ---- ca bổ sung theo brief lượt Task 4


def test_malformed_asset_id_is_404_not_500(client, msa):
    # '²' qua isdigit() nhưng int() lỗi; phải đi vào lỗi hợp đồng 404
    for bad in ("%C2%B2", "abc", "0", "-1", "1.5"):
        response = client.get(f"/api/v1/assets/{bad}/candles")
        assert response.status_code == 404, bad
        assert_matches_contract("getAssetCandles", 404, response)
        assert client.get(f"/api/v1/assets/{bad}/summary").status_code == 404, bad


def test_bad_interval_is_422(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/candles?interval=hour")
    assert response.status_code == 422
    assert_matches_contract("getAssetCandles", 422, response)


def test_close_only_history_has_null_ohlc_and_null_volume(client, db_session):
    seed_market_demo(db_session, now=START)
    db_session.commit()
    asset_id = db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA"))
    response = client.get(f"/api/v1/assets/{asset_id}/candles?range=ALL")
    body = response.json()
    assert body["bars"] and all(bar["open"] is None and bar["volume"] is None for bar in body["bars"])
    assert_matches_contract("getAssetCandles", 200, response)
