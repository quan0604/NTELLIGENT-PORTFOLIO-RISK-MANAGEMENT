"""V2B1-QAC-2 F1 trên PostgreSQL: danh mục USD chỉ giữ MỘT niêm yết, khi danh mục tài sản có thêm niêm yết cùng symbol.

Tái lập (trước khi sửa): AAPL có ba tài sản: NASDAQ (giá 101), XNYS (giá 100), XNAS (giá 200), cùng phiên. Danh mục
chỉ giữ một trong số đó. Đường v1 nạp giá theo symbol trên mọi tài sản nên trả 422 duplicate_price_key ở valuation,
performance, allocation và risk, dù danh mục không giữ niêm yết thứ hai.

Sau khi sửa: giá và metadata lấy theo asset_id của tài sản đã giữ. Bốn API trả 200 và dùng đúng giá của từng tài sản.
Nếu tài sản đang giữ thiếu giá, không được lấy giá của niêm yết cùng symbol: kết quả báo thiếu giá.

Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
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
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "single.listing@example.com"
D1, D2 = "2026-11-02", "2026-11-03"
SESSIONS = ("2026-11-02", "2026-11-03", "2026-11-04")
CLOSE = {"NASDAQ": "101", "XNYS": "100", "XNAS": "200"}
SECTOR = {"NASDAQ": "Information Technology", "XNYS": "Consumer", "XNAS": "Technology"}


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


@pytest.fixture
def three_listings(db_session: Session) -> dict[str, int]:
    """Ba tài sản AAPL (NASDAQ, XNYS, XNAS), giá khác nhau trên mọi phiên. Trả về asset_id theo sàn."""
    seed_market_demo(db_session, now=START)
    ids: dict[str, int] = {}
    for exchange in CLOSE:
        ids[exchange] = int(
            db_session.execute(
                text(
                    "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector)"
                    " VALUES ('AAPL', 'Apple', 'stock', 'USD', :x, true, 1, :s) RETURNING id"
                ),
                {"x": exchange, "s": SECTOR[exchange]},
            ).scalar_one()
        )
    for exchange, asset_id in ids.items():
        for day in SESSIONS:
            db_session.add(
                PriceHistory(
                    asset_id=asset_id,
                    session_date=date.fromisoformat(day),
                    close=Decimal(CLOSE[exchange]),
                    source="fixture",
                    is_simulated=True,
                )
            )
    db_session.commit()
    return ids


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _usd_portfolio(client_and_token: tuple[TestClient, str], name: str, listing_id: int) -> str:
    """Danh mục USD: nạp 1000.00, mua 5 AAPL ở đúng một niêm yết với giá 100, phí 0."""
    client, token = client_and_token
    created = client.post("/api/v1/portfolios", json={"name": name, "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "amount": "1000.00"})
    _post(
        client,
        pid,
        token,
        {"type": "buy", "trade_date": D1, "asset_id": str(listing_id), "quantity": "5", "price": "100", "fee": "0"},
    )
    return pid


def _get(client_and_token: tuple[TestClient, str], pid: str, path: str) -> Any:
    client, _token = client_and_token
    response = client.get(f"/api/v1/portfolios/{pid}/{path}")
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("exchange", ["NASDAQ", "XNYS"])
def test_single_listing_portfolio_reads_all_four_apis_with_its_own_price(
    client_a: tuple[TestClient, str], three_listings: dict[str, int], exchange: str
) -> None:
    pid = _usd_portfolio(client_a, f"Chỉ {exchange}", three_listings[exchange])
    holdings = _get(client_a, pid, f"holdings?as_of={D2}")
    assert holdings["positions"][0]["quantity"] == "5"
    valuation = _get(client_a, pid, f"valuation?as_of={D2}")
    assert valuation["data_status"] == "ok"
    market_value = f"{5 * int(CLOSE[exchange])}.00"
    assert valuation["positions"][0]["market_value"] == market_value
    # F2: payload USD v1 giữ hai chữ số thập phân cho mọi trường tiền của vị thế.
    cost = 500
    assert valuation["positions"][0]["cost_basis"] == "500.00"
    assert valuation["positions"][0]["unrealized_pnl"] == f"{5 * int(CLOSE[exchange]) - cost}.00"
    assert valuation["nav"] == f"{500 + 5 * int(CLOSE[exchange])}.00"
    _get(client_a, pid, f"performance?as_of={D2}&period=ALL")
    allocation = _get(client_a, pid, f"allocation?dimension=symbol&as_of={D2}")
    assert allocation["items"][0]["value"] == market_value
    _get(client_a, pid, f"risk?as_of={D2}&period=ALL")


def test_allocation_by_sector_uses_metadata_of_the_held_listing(
    client_a: tuple[TestClient, str], three_listings: dict[str, int]
) -> None:
    """Nhãn ngành lấy từ tài sản đã giữ (XNYS = Consumer), không lấy từ niêm yết cùng symbol."""
    pid = _usd_portfolio(client_a, "Ngành XNYS", three_listings["XNYS"])
    allocation = _get(client_a, pid, f"allocation?dimension=sector&as_of={D2}")
    assert [item["label"] for item in allocation["items"]] == [SECTOR["XNYS"]]


def test_missing_price_on_held_listing_is_not_filled_from_same_symbol_listing(
    client_a: tuple[TestClient, str], three_listings: dict[str, int], db_session: Session
) -> None:
    """XNYS (đang giữ) thiếu giá D2, NASDAQ và XNAS có giá: không được dùng giá của mã khác sàn."""
    pid = _usd_portfolio(client_a, "Thiếu giá XNYS", three_listings["XNYS"])
    db_session.execute(
        text("DELETE FROM price_history WHERE asset_id = :a AND session_date = :d"),
        {"a": three_listings["XNYS"], "d": date.fromisoformat(D2)},
    )
    db_session.commit()
    valuation = _get(client_a, pid, f"valuation?as_of={D2}")
    assert valuation["data_status"] == "missing_prices"
    assert valuation["nav"] is None
    assert valuation["positions"][0]["price"] is None
    assert valuation["positions"][0]["market_value"] is None
    assert [(item["symbol"], item["date"]) for item in valuation["missing_prices"]] == [("AAPL", D2)]


def test_history_after_full_sale_of_the_only_held_listing(
    client_a: tuple[TestClient, str], three_listings: dict[str, int]
) -> None:
    client, token = client_a
    pid = _usd_portfolio(client_a, "Bán hết", three_listings["NASDAQ"])
    _post(
        client,
        pid,
        token,
        {"type": "sell", "trade_date": D2, "asset_id": str(three_listings["NASDAQ"]), "quantity": "5", "price": "101", "fee": "0"},
    )
    past = _get(client_a, pid, f"valuation?as_of={D1}")
    assert past["data_status"] == "ok"
    assert past["positions"][0]["market_value"] == "505.00"
    now = _get(client_a, pid, f"holdings?as_of={D2}")
    assert now["positions"] == []
    _get(client_a, pid, f"performance?as_of={D2}&period=ALL")
