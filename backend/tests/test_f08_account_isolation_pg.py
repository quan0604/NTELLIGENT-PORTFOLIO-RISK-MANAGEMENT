"""F08: hai phiên độc lập không đọc hoặc ghi được sổ của nhau trên PostgreSQL."""

from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Transaction
from tests.conftest import PASSWORD_A, PASSWORD_B
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres


def test_two_accounts_keep_distinct_ledgers_and_reject_cross_writes(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    clients = [new_client(), new_client()]
    tokens = [
        register_and_login(clients[0], "f08-a@example.com", PASSWORD_A),
        register_and_login(clients[1], "f08-b@example.com", PASSWORD_B),
    ]
    ids = []
    for index, (client, token, amount) in enumerate(zip(clients, tokens, ("1000.00", "2500.00"), strict=True)):
        created = client.post(
            "/api/v1/portfolios", json={"name": f"F08 {index + 1}", "base_currency": "USD"}, headers=csrf_headers(token)
        )
        assert created.status_code == 201
        pid = created.json()["id"]
        ids.append(pid)
        deposit = client.post(
            f"/api/v1/portfolios/{pid}/transactions",
            json={"type": "deposit", "trade_date": "2026-10-13", "amount": amount},
            headers=csrf_headers(token),
        )
        assert deposit.status_code == 201

    for index, (client, token) in enumerate(zip(clients, tokens, strict=True)):
        own, other = ids[index], ids[1 - index]
        listed = client.get("/api/v1/portfolios")
        assert [item["id"] for item in listed.json()["items"]] == [own]
        holdings = client.get(f"/api/v1/portfolios/{own}/holdings")
        assert holdings.status_code == 200
        assert Decimal(holdings.json()["cash"]) == Decimal(("1000", "2500")[index])
        for suffix in ("", "/transactions", "/holdings", "/risk", "/reports"):
            assert client.get(f"/api/v1/portfolios/{other}{suffix}").status_code == 404
        body = {"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00"}
        assert client.post(f"/api/v1/portfolios/{other}/transactions", json=body, headers=csrf_headers(token)).status_code == 404
        assert client.post(f"/api/v1/portfolios/{own}/transactions", json=body).status_code == 403
        assert client.post(
            f"/api/v1/portfolios/{own}/transactions", json=body, headers=csrf_headers(tokens[1 - index])
        ).status_code == 403

    assert db_session.scalar(select(func.count()).select_from(Transaction)) == 2
    assert clients[0].post("/api/v1/auth/logout", headers=csrf_headers(tokens[0])).status_code == 204
    assert clients[0].get(f"/api/v1/portfolios/{ids[0]}/holdings").status_code == 401
    assert clients[1].get(f"/api/v1/portfolios/{ids[1]}/holdings").status_code == 200
