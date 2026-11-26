"""V2B2 · E7 trên PostgreSQL: danh sách theo dõi, báo giá và bộ lọc mã. Dữ liệu mô phỏng.

Giá kiểm soát được: hai mã AAPL cùng symbol ở XNYS và XNAS, và mã BMK ở XNYS, trên ba phiên XNYS liên tiếp.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import PriceHistory
from app.services.calendar import xnys_sessions_through
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "watchlist.e7@example.com"


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _sessions() -> list[date]:
    return [day for day in xnys_sessions_through(date(2026, 12, 31), START) if day >= date(2026, 10, 1)][:3]


@pytest.fixture
def listings(db_session: Session) -> dict[str, Any]:
    """AAPL XNYS và XNAS (cùng symbol, hai dòng), BMK XNYS. Giá phiên 1, 2, 3 theo bảng dưới."""
    seed_market_demo(db_session, now=START)
    days = _sessions()
    prices = {
        "AAPL@XNYS": ("XNYS", "AAPL", "Apple", "Information Technology", [Decimal("100"), Decimal("110"), Decimal("121")]),
        "AAPL@XNAS": ("XNAS", "AAPL", "Apple", "Technology", [Decimal("200"), Decimal("190"), Decimal("190")]),
        "BMK@XNYS": ("XNYS", "BMK", "Mã kiểm", "Consumer", [Decimal("50"), Decimal("49"), Decimal("47.5")]),
    }
    ids: dict[str, int] = {}
    for key, (exchange, symbol, name, sector, closes) in prices.items():
        asset_id = int(
            db_session.execute(
                text(
                    "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector)"
                    " VALUES (:s, :n, 'stock', 'USD', :x, true, 1, :sec) RETURNING id"
                ),
                {"s": symbol, "n": name, "x": exchange, "sec": sector},
            ).scalar_one()
        )
        ids[key] = asset_id
        for day, close in zip(days, closes):
            db_session.add(PriceHistory(asset_id=asset_id, session_date=day, close=close, source="fixture", is_simulated=True))
    db_session.commit()
    return {"ids": ids, "days": days}


def _create(client: TestClient, token: str, name: str) -> dict[str, Any]:
    response = client.post("/api/v1/watchlists", json={"name": name}, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    return response.json()


def test_create_list_rename_and_delete(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    created = _create(client, token, "Theo dõi")
    assert created["name"] == "Theo dõi" and created["items"] == []
    listed = client.get("/api/v1/watchlists").json()["items"]
    assert [item["name"] for item in listed] == ["Theo dõi"]
    renamed = client.patch(f"/api/v1/watchlists/{created['id']}", json={"name": "Ngân hàng"}, headers=csrf_headers(token))
    assert renamed.status_code == 200 and renamed.json()["name"] == "Ngân hàng"
    deleted = client.delete(f"/api/v1/watchlists/{created['id']}", headers=csrf_headers(token))
    assert deleted.status_code == 204
    assert client.get("/api/v1/watchlists").json()["items"] == []


def test_duplicate_name_is_rejected_case_insensitively(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    _create(client, token, "Danh sách A")
    response = client.post("/api/v1/watchlists", json={"name": "danh sách a"}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "duplicate"


def test_at_most_ten_watchlists(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    for index in range(10):
        _create(client, token, f"Danh sách {index}")
    response = client.post("/api/v1/watchlists", json={"name": "Thừa"}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "limit_reached"


def test_same_symbol_on_two_exchanges_is_two_items(client_a: tuple[TestClient, str], listings: dict[str, Any]) -> None:
    client, token = client_a
    wl = _create(client, token, "Hai sàn")
    for key in ("AAPL@XNYS", "AAPL@XNAS"):
        added = client.post(
            f"/api/v1/watchlists/{wl['id']}/items",
            json={"asset_id": str(listings["ids"][key])},
            headers=csrf_headers(token),
        )
        assert added.status_code == 201, added.text
    items = client.get("/api/v1/watchlists").json()["items"][0]["items"]
    assert sorted(item["exchange"] for item in items) == ["XNAS", "XNYS"]


def test_unknown_asset_is_rejected(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    wl = _create(client, token, "Sai mã")
    response = client.post(f"/api/v1/watchlists/{wl['id']}/items", json={"asset_id": "999999"}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "unknown_asset"


def test_quotes_show_latest_close_and_change_from_previous_session(
    client_a: tuple[TestClient, str], listings: dict[str, Any]
) -> None:
    client, token = client_a
    wl = _create(client, token, "Báo giá")
    client.post(f"/api/v1/watchlists/{wl['id']}/items", json={"asset_id": str(listings["ids"]["BMK@XNYS"])}, headers=csrf_headers(token))
    as_of = listings["days"][2].isoformat()
    response = client.get(f"/api/v1/watchlists/{wl['id']}/quotes", params={"as_of": as_of})
    assert response.status_code == 200, response.text
    quote = response.json()["quotes"][0]
    assert quote["symbol"] == "BMK" and quote["exchange"] == "XNYS"
    assert quote["as_of"] == as_of
    assert quote["close"] == "47.50"
    assert quote["change_percent"] == "-3.06"  # 47,5 / 49 − 1 = −3,0612%
    assert quote["price_source"] == "fixture"
    assert quote["is_simulated"] is True


def test_items_are_limited_to_one_hundred(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    seed_market_demo(db_session, now=START)
    ids = [
        int(
            db_session.execute(
                text(
                    "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                    " VALUES (:s, 'Mã nạp', 'stock', 'USD', 'XNYS', true, 1) RETURNING id"
                ),
                {"s": f"LIM{index:03d}"},
            ).scalar_one()
        )
        for index in range(101)
    ]
    db_session.commit()
    wl = _create(client, token, "Đầy")
    for asset_id in ids[:100]:
        assert client.post(f"/api/v1/watchlists/{wl['id']}/items", json={"asset_id": str(asset_id)}, headers=csrf_headers(token)).status_code == 201
    response = client.post(f"/api/v1/watchlists/{wl['id']}/items", json={"asset_id": str(ids[100])}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "limit_reached"


def test_remove_item_then_remove_again_is_not_found(client_a: tuple[TestClient, str], listings: dict[str, Any]) -> None:
    client, token = client_a
    wl = _create(client, token, "Bỏ mã")
    asset_id = str(listings["ids"]["BMK@XNYS"])
    client.post(f"/api/v1/watchlists/{wl['id']}/items", json={"asset_id": asset_id}, headers=csrf_headers(token))
    first = client.delete(f"/api/v1/watchlists/{wl['id']}/items", params={"asset_id": asset_id}, headers=csrf_headers(token))
    assert first.status_code == 204
    second = client.delete(f"/api/v1/watchlists/{wl['id']}/items", params={"asset_id": asset_id}, headers=csrf_headers(token))
    assert second.status_code == 404


def test_other_users_watchlist_is_not_found_and_write_needs_csrf(
    client_a: tuple[TestClient, str], new_client: Callable[..., TestClient]
) -> None:
    client, token = client_a
    wl = _create(client, token, "Riêng tư")
    other = new_client()
    other_token = register_and_login(other, "watchlist.other@example.com", PASSWORD_A)
    assert other.get(f"/api/v1/watchlists/{wl['id']}/quotes").status_code == 404
    assert other.patch(f"/api/v1/watchlists/{wl['id']}", json={"name": "X"}, headers=csrf_headers(other_token)).status_code == 404
    assert client.post("/api/v1/watchlists", json={"name": "Không CSRF"}).status_code == 403


def test_screener_filters_sort_and_paginate(client_a: tuple[TestClient, str], listings: dict[str, Any]) -> None:
    client, _token = client_a
    as_of_last = listings["days"][2]
    xnys = client.get("/api/v1/screener", params={"exchange": "XNYS", "asset_type": "stock"}).json()
    symbols = [item["symbol"] for item in xnys["items"]]
    assert "AAPL" in symbols and "BMK" in symbols
    assert all(item["exchange"] == "XNYS" for item in xnys["items"])
    assert all(item["is_simulated"] for item in xnys["items"])

    gainers = client.get("/api/v1/screener", params={"exchange": "XNYS", "change_min": "0", "change_days": "1"}).json()
    assert [item["symbol"] for item in gainers["items"]] == ["AAPL"]
    assert gainers["items"][0]["change_pct"] == "10.00"
    assert gainers["items"][0]["as_of"] == as_of_last.isoformat()

    by_price = client.get("/api/v1/screener", params={"exchange": "XNYS", "sort": "-price"}).json()
    assert [item["symbol"] for item in by_price["items"]] == ["AAPL", "BMK"]

    band = client.get("/api/v1/screener", params={"price_min": "100", "price_max": "130"}).json()
    assert {item["symbol"] for item in band["items"]} >= {"AAPL"}
    assert all(100 <= float(item["close"]) <= 130 for item in band["items"])

    page = client.get("/api/v1/screener", params={"exchange": "XNYS", "sort": "symbol", "page": "2", "page_size": "1"}).json()
    assert page["total"] == len(symbols)
    assert page["page"] == 2 and page["page_size"] == 1 and len(page["items"]) == 1


def test_screener_rejects_bad_parameters(client_a: tuple[TestClient, str]) -> None:
    client, _token = client_a
    for params in (
        {"sort": "recommend"},
        {"asset_type": "index"},
        {"price_min": "x"},
        {"price_min": "10", "price_max": "5"},
        {"page_size": "500"},
        {"change_days": "0"},
    ):
        response = client.get("/api/v1/screener", params=params)
        assert response.status_code == 422, (params, response.text)
        assert response.json()["error"]["code"] == "validation_error"


def test_screener_has_no_recommendation_fields(client_a: tuple[TestClient, str], listings: dict[str, Any]) -> None:
    client, _token = client_a
    body = client.get("/api/v1/screener", params={"exchange": "XNYS"}).json()
    forbidden = {"recommendation", "rating", "signal", "buy", "score"}
    for item in body["items"]:
        assert not forbidden & set(item)


def test_unpriced_asset_stays_in_watchlist_but_not_in_quotes(
    client_a: tuple[TestClient, str], listings: dict[str, Any], db_session: Session
) -> None:
    client, token = client_a
    seed_market_demo(db_session, now=START)
    unpriced_id = int(
        db_session.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                " VALUES ('NOPX', 'Mã chưa có giá', 'stock', 'USD', 'XNYS', true, 1) RETURNING id"
            )
        ).scalar_one()
    )
    db_session.commit()
    wl = _create(client, token, "Chưa giá")
    for asset_id in (str(listings["ids"]["BMK@XNYS"]), str(unpriced_id)):
        assert client.post(f"/api/v1/watchlists/{wl['id']}/items", json={"asset_id": asset_id}, headers=csrf_headers(token)).status_code == 201
    listed = client.get("/api/v1/watchlists").json()["items"][0]["items"]
    assert {item["symbol"] for item in listed} == {"BMK", "NOPX"}
    as_of = listings["days"][2].isoformat()
    quotes = client.get(f"/api/v1/watchlists/{wl['id']}/quotes", params={"as_of": as_of}).json()["quotes"]
    assert [quote["symbol"] for quote in quotes] == ["BMK"]
