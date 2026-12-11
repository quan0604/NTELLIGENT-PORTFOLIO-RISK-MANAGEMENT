import hashlib
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import Asset, NewsItem, PriceHistory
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


# ---- Task 7: API chỉ báo kỹ thuật


def test_technicals_have_fourteen_indicators_and_no_advice_words(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/technicals")
    assert response.status_code == 200
    assert_matches_contract("getAssetTechnicals", 200, response)
    assert len(response.json()["indicators"]) == 14
    assert "Mua" not in response.text and "Bán" not in response.text


def test_technicals_bad_interval_is_422(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/technicals?interval=hour")
    assert response.status_code == 422
    assert_matches_contract("getAssetTechnicals", 422, response)


def test_technicals_require_login(new_client, msa):
    response = new_client().get(f"/api/v1/assets/{msa}/technicals")
    assert response.status_code == 401
    assert_matches_contract("getAssetTechnicals", 401, response)


def test_technicals_unknown_asset_is_404(client, msa):
    response = client.get("/api/v1/assets/999999/technicals")
    assert response.status_code == 404
    assert_matches_contract("getAssetTechnicals", 404, response)


def test_technicals_as_of_is_last_bar_of_each_interval(client, msa):
    for interval in ("day", "week", "month"):
        response = client.get(f"/api/v1/assets/{msa}/technicals?interval={interval}")
        assert response.status_code == 200, interval
        assert_matches_contract("getAssetTechnicals", 200, response)
        body = response.json()
        candles = client.get(f"/api/v1/assets/{msa}/candles?range=ALL&interval={interval}").json()
        assert body["interval"] == interval
        assert body["as_of"] == candles["bars"][-1]["date"], interval
        assert body["is_simulated"] is True
        assert len(body["indicators"]) == 14


def test_technicals_thin_history_gives_nulls_not_500(client, db_session, msa):
    exchange = db_session.scalar(select(Asset.exchange).where(Asset.symbol == "MSA"))
    asset = Asset(symbol="TSTVN", name="Mã thử ít phiên", asset_type="stock", currency="VND", exchange=exchange)
    db_session.add(asset)
    db_session.flush()
    for day, close in ((date(2026, 1, 5), "10000"), (date(2026, 1, 6), "10100")):
        db_session.add(
            PriceHistory(
                asset_id=asset.id, session_date=day, close=Decimal(close), currency="VND",
                source="fixture", is_simulated=True,
            )
        )
    db_session.commit()
    response = client.get(f"/api/v1/assets/{asset.id}/technicals")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetTechnicals", 200, response)
    assert len(body["indicators"]) == 14
    assert all(item["value"] is None and item["vote"] is None for item in body["indicators"])
    assert body["overall"]["label"] is None and body["up_volume_share"] is None
    assert body["as_of"] == "2026-01-06" and body["is_simulated"] is True


def test_seasonality_shape(client, msa):
    response = client.get(f"/api/v1/assets/{msa}/seasonality?years=3")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetSeasonality", 200, response)
    assert 1 <= len(body["years"]) <= 3 and len(body["positive"]) == 12
    assert all(len(year["monthly"]) == 12 for year in body["years"])


def test_seasonality_years_out_of_range_is_422(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/seasonality?years=9").status_code == 422


def _asset_with_closes(db_session, symbol: str, closes: tuple[tuple[date, str], ...]) -> int:
    exchange = db_session.scalar(select(Asset.exchange).where(Asset.symbol == "MSA"))
    asset = Asset(symbol=symbol, name="Mã thử", asset_type="stock", currency="VND", exchange=exchange)
    db_session.add(asset)
    db_session.flush()
    for day, close in closes:
        db_session.add(
            PriceHistory(
                asset_id=asset.id, session_date=day, close=Decimal(close), currency="VND",
                source="fixture", is_simulated=True,
            )
        )
    db_session.commit()
    return asset.id


def test_seasonality_without_prices_is_200_not_500(client, db_session, msa):
    asset_id = _asset_with_closes(db_session, "TSTNOP", ())
    response = client.get(f"/api/v1/assets/{asset_id}/seasonality")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetSeasonality", 200, response)
    assert body["years"] == [] and body["is_simulated"] is False
    assert body["positive"] == [{"month": m, "positive": 0, "total": 0} for m in range(1, 13)]


def test_seasonality_two_sessions_is_200_with_null_months(client, db_session, msa):
    asset_id = _asset_with_closes(
        db_session, "TSTTWO", ((date(2026, 1, 5), "10000"), (date(2026, 1, 6), "10100"))
    )
    response = client.get(f"/api/v1/assets/{asset_id}/seasonality?years=3")
    body = response.json()
    assert response.status_code == 200
    assert_matches_contract("getAssetSeasonality", 200, response)
    year = body["years"][0]
    assert year["year"] == 2026 and len(year["points"]) == 2
    assert isinstance(year["points"][1]["percent"], str)
    assert year["monthly"][0] == "1.00" and all(value is None for value in year["monthly"][1:])
    assert body["positive"][0] == {"month": 1, "positive": 1, "total": 1}
    assert body["positive"][1] == {"month": 2, "positive": 0, "total": 0}


# ---- tin tức theo mã (Task 10)


def add_news(db, title, symbols, days_ago):
    db.add(
        NewsItem(
            source="Thử", published_at=START - timedelta(days=days_ago), title=title, body_excerpt="",
            symbols=symbols, language="vi", is_simulated=True,
            content_sha256=hashlib.sha256(title.encode()).hexdigest(),
        )
    )
    db.commit()


def test_news_only_for_this_symbol_newest_first(client, msa, db_session):
    add_news(db_session, "MSA cũ", ["MSA"], 3)
    add_news(db_session, "Mã khác", ["FPT"], 1)
    add_news(db_session, "MSA mới", ["MSA"], 1)
    response = client.get(f"/api/v1/assets/{msa}/news")
    assert_matches_contract("getAssetNews", 200, response)
    assert [item["title"] for item in response.json()["items"]] == ["MSA mới", "MSA cũ"]


def test_news_empty_list_when_none(client, msa):
    assert client.get(f"/api/v1/assets/{msa}/news").json() == {"items": []}


def test_news_hides_items_published_in_the_future(client, msa, db_session):
    add_news(db_session, "MSA sắp đăng", ["MSA"], -1)
    add_news(db_session, "MSA đã đăng", ["MSA"], 1)
    response = client.get(f"/api/v1/assets/{msa}/news")
    assert_matches_contract("getAssetNews", 200, response)
    assert [item["title"] for item in response.json()["items"]] == ["MSA đã đăng"]


def test_news_limit_returns_only_the_newest_n(client, msa, db_session):
    add_news(db_session, "MSA 1", ["MSA"], 3)
    add_news(db_session, "MSA 2", ["MSA"], 2)
    add_news(db_session, "MSA 3", ["MSA"], 1)
    response = client.get(f"/api/v1/assets/{msa}/news?limit=2")
    assert_matches_contract("getAssetNews", 200, response)
    assert [item["title"] for item in response.json()["items"]] == ["MSA 3", "MSA 2"]


def test_news_limit_out_of_range_is_422(client, msa):
    for bad in ("0", "51"):
        response = client.get(f"/api/v1/assets/{msa}/news?limit={bad}")
        assert response.status_code == 422, bad
        assert_matches_contract("getAssetNews", 422, response)
