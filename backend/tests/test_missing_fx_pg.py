"""Thiếu tỷ giá trên PostgreSQL (B1 V2): chặn ghi trước commit, holdings báo missing_fx, danh mục USD v1 không đổi.

1. Dòng v1 (USD) vào danh mục VND khi thiếu tỷ giá ngày giao dịch: 422 missing_fx, không ghi, sequence không tăng.
2. Cùng lệnh khi đã có tỷ giá: 201, holdings 200 với tiền đã quy đổi.
3. Chỉ thiếu tỷ giá ngày định giá: holdings 200, data_status=missing_fx, missing_fx liệt kê cặp và ngày;
   số dư gốc giữ nguyên; giá trị quy đổi là null.
4. Danh mục USD v1 không có tỷ giá vẫn ghi và đọc như cũ (không kích hoạt kiểm tra đa tiền tệ).
5. Payload v2 USD vào danh mục VND thiếu tỷ giá: 422 missing_fx theo cùng cơ chế.
Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import FxRate
from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "missing.fx@example.com"
DAY = "2026-10-13"
LATER = "2026-10-20"  # cách ngày có tỷ giá 7 ngày lịch, vượt MAX_STALE_DAYS = 5


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _portfolio(client: TestClient, token: str, currency: str) -> str:
    created = client.post(
        "/api/v1/portfolios", json={"name": f"Thiếu tỷ giá {currency}", "base_currency": currency}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _v1(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> Any:
    return client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))


def _rate(db: Session, day: str, rate: str) -> None:
    db.add(FxRate(base="USD", quote="VND", rate_date=date.fromisoformat(day), rate=Decimal(rate)))
    db.commit()


def test_v1_write_without_rate_is_422_and_stores_nothing(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    pid = _portfolio(client, token, "VND")
    response = _v1(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": "1000.00"})
    assert response.status_code == 422, response.text
    detail = response.json()["error"]["details"][0]
    assert detail["code"] == "missing_fx" and detail["field"] == "trade_date"
    listed = client.get(f"/api/v1/portfolios/{pid}/transactions").json()
    assert listed["total"] == 0 and listed["items"] == []


def test_rollback_keeps_sequence_so_next_write_is_sequence_one(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    pid = _portfolio(client, token, "VND")
    assert _v1(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": "1000.00"}).status_code == 422
    _rate(db_session, DAY, "25400")
    accepted = _v1(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": "1000.00"})
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["sequence"] == 1


def test_v1_write_with_rate_is_201_and_holdings_converts(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    _rate(db_session, DAY, "25400")
    pid = _portfolio(client, token, "VND")
    assert _v1(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": "1000.00"}).status_code == 201
    response = client.get(f"/api/v1/portfolios/{pid}/holdings?as_of={DAY}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data_status"] == "ok"
    assert body["missing_fx"] == []
    assert body["cash_total_base"] == "25400000"


def test_valuation_only_missing_rate_reports_missing_fx_and_keeps_balances(
    client_a: tuple[TestClient, str], db_session: Session
) -> None:
    client, token = client_a
    _rate(db_session, DAY, "25400")
    pid = _portfolio(client, token, "VND")
    assert _v1(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": "1000.00"}).status_code == 201
    response = client.get(f"/api/v1/portfolios/{pid}/holdings?as_of={LATER}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data_status"] == "missing_fx"
    assert {"base": "USD", "quote": "VND", "date": LATER} in body["missing_fx"]
    usd = next(row for row in body["cash_by_currency"] if row["currency"] == "USD")
    assert usd["amount"] == "1000.00"
    assert usd["amount_base"] is None
    assert body["cash_total_base"] is None


def test_usd_v1_portfolio_without_any_rate_is_unchanged(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    pid = _portfolio(client, token, "USD")
    assert _v1(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": "1000.00"}).status_code == 201
    response = client.get(f"/api/v1/portfolios/{pid}/holdings?as_of={DAY}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["currency"] == "USD" and body["cash"] == "1000.00"
    assert set(body) == {"portfolio_id", "currency", "as_of", "cash", "realized_pnl", "positions"}


def test_v2_usd_deposit_into_vnd_without_rate_is_422(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    pid = _portfolio(client, token, "VND")
    response = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "1000.00"},
        headers=csrf_headers(token),
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["details"][0]["code"] == "missing_fx"
