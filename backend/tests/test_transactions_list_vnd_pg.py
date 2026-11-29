"""V2B4-IMP-2 · FX-3 trên PostgreSQL: GET /transactions cho danh mục VND trả 200 và đúng định dạng v2.

Trước sửa: danh mục VND trả 500 (ValidationError) vì schema v1 chưa có loại fx_exchange và stock_dividend. Sau sửa:
danh mục đa tiền tệ đi qua bộ định dạng v2 (tiền theo đồng tiền), danh mục USD giữ nguyên đường v1.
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

from app.db.models import FxRate, PriceHistory
from tests.conftest import PASSWORD_A
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

D1 = "2026-11-02"
PORTFOLIOS = "/api/v1/portfolios"


@pytest.fixture
def owner(new_client: Callable[..., TestClient], db_session: Session) -> tuple[TestClient, str, int]:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1, 'Công nghệ')"
        )
    )
    xyz = int(db_session.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    db_session.add(PriceHistory(asset_id=xyz, session_date=date.fromisoformat(D1), close=Decimal("100"),
                                source="fixture", is_simulated=True))
    db_session.add(FxRate(base="USD", quote="VND", rate_date=date.fromisoformat(D1), rate=Decimal("25400")))
    db_session.commit()
    client = new_client()
    token = register_and_login(client, "fx3list.owner@example.com", PASSWORD_A)
    return client, token, xyz


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"{PORTFOLIOS}/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def test_vnd_portfolio_lists_fx_rows_with_v2_money(owner: tuple[TestClient, str, int]) -> None:
    client, token, xyz = owner
    vnd = str(client.post(PORTFOLIOS, json={"name": "FX3 VND", "base_currency": "VND"},
                          headers=csrf_headers(token)).json()["id"])
    _post(client, vnd, token, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "254000000"})
    _post(client, vnd, token, {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD",
                               "amount": "254000000", "fx_rate": "25400"})
    _post(client, vnd, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"})

    response = client.get(f"{PORTFOLIOS}/{vnd}/transactions", params={"limit": 100})
    assert response.status_code == 200, response.text
    # Thân VND được kiểm với hợp đồng listTransactions (TransactionList -> Transaction), không chỉ tên trường.
    assert_matches_contract("listTransactions", 200, response)
    body = response.json()
    assert body["total"] == 3 and len(body["items"]) == 3
    types = [item["type"] for item in body["items"]]
    assert types == ["deposit", "fx_exchange", "buy"]
    deposit = body["items"][0]
    assert deposit["amount"] == "254000000"  # VND: 0 chữ số thập phân, không ".00"
    assert deposit["currency"] == "VND"
    fx = body["items"][1]
    assert fx["type"] == "fx_exchange" and fx["currency"] == "VND"
    # Hợp đồng: tiền đích là fx_to, số tiền đích là fx_to_amount (USD 2 chữ số). Không còn fx_to_currency.
    assert fx["fx_to"] == "USD" and fx["fx_to_amount"] == "10000.00" and fx["fx_rate"] == "25400.00000000"
    assert "fx_to_currency" not in fx
    buy = body["items"][2]
    assert buy["symbol"] == "XYZ" and buy["exchange_mic"] == "XNYS"

    # Phân trang giữ nguyên: cửa sổ offset 1 giới hạn 2 trả đúng hai dòng giữa.
    page = client.get(f"{PORTFOLIOS}/{vnd}/transactions", params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 3 and page["limit"] == 2 and page["offset"] == 1
    assert [item["type"] for item in page["items"]] == ["fx_exchange", "buy"]


def test_usd_portfolio_list_keeps_v1_shape(owner: tuple[TestClient, str, int]) -> None:
    client, token, xyz = owner
    usd = str(client.post(PORTFOLIOS, json={"name": "FX3 USD", "base_currency": "USD"},
                          headers=csrf_headers(token)).json()["id"])
    _post(client, usd, token, {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"})
    _post(client, usd, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"})

    response = client.get(f"{PORTFOLIOS}/{usd}/transactions")
    assert response.status_code == 200, response.text
    assert_matches_contract("listTransactions", 200, response)
    items = response.json()["items"]
    assert [item["type"] for item in items] == ["deposit", "buy"]
    assert items[0]["amount"] == "10000.00"  # v1: hai chữ số, như trước
    assert "currency" not in items[0]  # đường v1 không đổi hình dạng
