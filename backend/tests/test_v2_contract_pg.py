"""Hợp đồng v2 của createTransaction trên PostgreSQL: phản hồi 201 khớp TransactionV2, lỗi 409 khớp ErrorV2.

Thân v2 (có asset_id, currency, fx_*, hoặc loại stock_dividend/fx_exchange) đi qua đường v2. Phản hồi được đối
chiếu với schema được khai báo trong x-v2-schema của openapi.yaml, không chỉ với schema v1 đang công bố.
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
from tests.contract import assert_matches_v2_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "contract.v2@example.com"
DAY = "2026-11-02"


@pytest.fixture
def world(db_session: Session) -> Session:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) VALUES"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1)"
        )
    )
    asset_id = int(db_session.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    db_session.add(
        PriceHistory(asset_id=asset_id, session_date=date(2026, 11, 2), close=Decimal("100"), source="fixture", is_simulated=True)
    )
    db_session.add(FxRate(base="USD", quote="VND", rate_date=date(2026, 11, 2), rate=Decimal("25400")))
    db_session.commit()
    return db_session


@pytest.fixture
def client_pid(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str, str]:
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "Hợp đồng v2"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return client, token, str(created.json()["id"])


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> Any:
    return client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))


def _xyz(db: Session) -> int:
    return int(db.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())


def test_v2_deposit_201_matches_transaction_v2(client_pid: tuple[TestClient, str, str], world: Session) -> None:
    client, token, pid = client_pid
    response = _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "1000.00"})
    assert response.status_code == 201, response.text
    assert_matches_v2_contract("createTransaction", 201, response)


def test_v2_buy_201_carries_symbol_and_exchange_mic(client_pid: tuple[TestClient, str, str], world: Session) -> None:
    client, token, pid = client_pid
    _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "10000.00"})
    response = _post(
        client, pid, token, {"type": "buy", "trade_date": DAY, "asset_id": str(_xyz(world)), "quantity": "10", "price": "100"}
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["symbol"] == "XYZ" and body["exchange_mic"] == "XNYS"
    assert_matches_v2_contract("createTransaction", 201, response)


def test_v2_stock_dividend_201_matches_transaction_v2(client_pid: tuple[TestClient, str, str], world: Session) -> None:
    client, token, pid = client_pid
    _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "10000.00"})
    _post(client, pid, token, {"type": "buy", "trade_date": DAY, "asset_id": str(_xyz(world)), "quantity": "10", "price": "100"})
    response = _post(
        client, pid, token, {"type": "stock_dividend", "trade_date": DAY, "asset_id": str(_xyz(world)), "quantity": "1"}
    )
    assert response.status_code == 201, response.text
    assert_matches_v2_contract("createTransaction", 201, response)


def test_v2_fx_exchange_201_matches_transaction_v2(client_pid: tuple[TestClient, str, str], world: Session) -> None:
    client, token, pid = client_pid
    _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "10000.00"})
    response = _post(
        client,
        pid,
        token,
        {"type": "fx_exchange", "trade_date": DAY, "fx_from": "USD", "fx_to": "VND", "amount": "1000.00", "fx_rate": "25400"},
    )
    assert response.status_code == 201, response.text
    assert_matches_v2_contract("createTransaction", 201, response)


def test_v2_insufficient_cash_409_matches_error_v2(client_pid: tuple[TestClient, str, str], world: Session) -> None:
    client, token, pid = client_pid
    response = _post(
        client, pid, token, {"type": "buy", "trade_date": DAY, "asset_id": str(_xyz(world)), "quantity": "10", "price": "100"}
    )
    assert response.status_code == 409, response.text
    detail = response.json()["error"]["details"][0]
    assert detail["currency"] == "USD" and detail["shortfall"] == "1000.00"
    assert_matches_v2_contract("createTransaction", 409, response)
