"""Dữ liệu cũ thiếu tỷ giá khi phát lại sổ (B1 V2, DO chốt) trên PostgreSQL.

Dòng v1 (USD) của danh mục VND được ghi TRƯỚC khi có kiểm tra ghi nên không có tỷ giá ngày giao dịch. Sổ không dựng
được, vì vậy mọi API B1 đi qua đường phát lại phải trả 422 `missing_fx` kèm cặp tiền và ngày thiếu, không 500.
Dữ liệu đã lưu không đổi. Khi bổ sung tỷ giá hợp lệ, holdings phục hồi 200.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import FxRate, Transaction
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "legacy.fx@example.com"
LEGACY_DAY = "2026-09-01"  # không có tỷ giá trong phạm vi 5 ngày lịch quanh ngày này
B1_READS = [
    "/holdings?as_of=" + LEGACY_DAY,
    "/valuation?as_of=" + LEGACY_DAY,
    "/performance?as_of=" + LEGACY_DAY,
    "/allocation?dimension=symbol&as_of=" + LEGACY_DAY,
    "/risk?period=ALL&as_of=" + LEGACY_DAY,
]


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _legacy_portfolio(client: TestClient, token: str, db: Session) -> str:
    """Danh mục VND với một dòng v1 USD ghi thẳng vào DB, không có tỷ giá: đúng dạng dữ liệu cũ."""
    pid = str(
        client.post(
            "/api/v1/portfolios", json={"name": "Dữ liệu cũ", "base_currency": "VND"}, headers=csrf_headers(token)
        ).json()["id"]
    )
    user_id = db.execute(text("SELECT user_id FROM portfolios WHERE id = :p"), {"p": pid}).scalar_one()
    db.add(
        Transaction(
            id=uuid.uuid4(),
            portfolio_id=uuid.UUID(pid),
            sequence=1,
            trade_date=date.fromisoformat(LEGACY_DAY),
            type="deposit",
            amount=Decimal("1000"),
            fee=Decimal("0"),
            tax=Decimal("0"),
            currency="USD",
            source="manual",
            created_by=user_id,
            created_at=START,
        )
    )
    db.execute(text("UPDATE portfolios SET last_sequence = 1 WHERE id = :p"), {"p": pid})
    db.commit()
    return pid


def _assert_missing_fx(response: Any) -> None:
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    detail = body["error"]["details"][0]
    assert detail["code"] == "missing_fx"
    assert detail["base"] == "USD" and detail["quote"] == "VND"
    assert detail["date"] == LEGACY_DAY


def test_holdings_on_legacy_data_is_422_with_pair_and_date_and_keeps_rows(
    client_a: tuple[TestClient, str], db_session: Session
) -> None:
    client, token = client_a
    pid = _legacy_portfolio(client, token, db_session)
    _assert_missing_fx(client.get(f"/api/v1/portfolios/{pid}/holdings?as_of={LEGACY_DAY}"))
    stored = db_session.execute(text("SELECT count(*) FROM transactions WHERE portfolio_id = :p"), {"p": pid}).scalar_one()
    assert stored == 1


@pytest.mark.parametrize("path", B1_READS)
def test_every_b1_replay_read_on_legacy_data_is_422_not_500(
    client_a: tuple[TestClient, str], db_session: Session, path: str
) -> None:
    client, token = client_a
    pid = _legacy_portfolio(client, token, db_session)
    _assert_missing_fx(client.get(f"/api/v1/portfolios/{pid}{path}"))


def test_write_on_legacy_portfolio_is_422_and_stores_nothing(client_a: tuple[TestClient, str], db_session: Session) -> None:
    """Ghi mới tái dựng cả dòng cũ, nên cũng bị chặn trước commit."""
    client, token = client_a
    pid = _legacy_portfolio(client, token, db_session)
    response = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": "2026-09-02", "amount": "5.00"},
        headers=csrf_headers(token),
    )
    _assert_missing_fx(response)
    stored = db_session.execute(text("SELECT count(*) FROM transactions WHERE portfolio_id = :p"), {"p": pid}).scalar_one()
    assert stored == 1


def test_adding_valid_rate_restores_holdings_on_legacy_data(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    pid = _legacy_portfolio(client, token, db_session)
    _assert_missing_fx(client.get(f"/api/v1/portfolios/{pid}/holdings?as_of={LEGACY_DAY}"))
    db_session.add(FxRate(base="USD", quote="VND", rate_date=date.fromisoformat(LEGACY_DAY), rate=Decimal("25400")))
    db_session.commit()
    response = client.get(f"/api/v1/portfolios/{pid}/holdings?as_of={LEGACY_DAY}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data_status"] == "ok"
    assert body["missing_fx"] == []
    assert body["cash_total_base"] == "25400000"
