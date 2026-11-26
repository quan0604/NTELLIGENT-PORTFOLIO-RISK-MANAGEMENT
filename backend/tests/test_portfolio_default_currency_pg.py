"""D-V2-01 trên PostgreSQL: mặc định base_currency khi tạo danh mục và payload v1 cũ.

- Tài khoản mới, client gửi payload v1 không có base_currency: VND.
- Tài khoản đã có danh mục v1 (USD): payload cũ tạo danh mục mới là USD; danh mục cũ không đổi.
- Lựa chọn USD/VND tường minh luôn được tôn trọng, kể cả khi tài khoản trống hoặc đã có danh mục.
- Phản hồi giữ đúng tập trường của PortfolioOut (client v1 không thấy trường lạ).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

V1_FIELDS = {"id", "name", "description", "base_currency", "transaction_count", "created_at", "updated_at", "kind"}


@pytest.fixture
def client_fresh(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, "d201.fresh@example.com", PASSWORD_A)


def test_v1_payload_on_new_account_gets_vnd_and_keeps_v1_fields(client_fresh: tuple[TestClient, str]) -> None:
    client, token = client_fresh
    response = client.post("/api/v1/portfolios", json={"name": "Payload cũ"}, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["base_currency"] == "VND"
    assert set(body) == V1_FIELDS


def test_v1_payload_after_usd_portfolio_gets_usd_and_old_portfolio_is_unchanged(
    client_fresh: tuple[TestClient, str],
) -> None:
    client, token = client_fresh
    old = client.post("/api/v1/portfolios", json={"name": "Đã có", "base_currency": "USD"}, headers=csrf_headers(token))
    assert old.status_code == 201
    created = client.post("/api/v1/portfolios", json={"name": "Thêm mới"}, headers=csrf_headers(token))
    assert created.status_code == 201 and created.json()["base_currency"] == "USD"
    still = client.get(f"/api/v1/portfolios/{old.json()['id']}")
    assert still.json()["base_currency"] == "USD"


def test_explicit_choice_is_respected_on_new_and_existing_accounts(client_fresh: tuple[TestClient, str]) -> None:
    client, token = client_fresh
    usd = client.post("/api/v1/portfolios", json={"name": "USD tường minh", "base_currency": "USD"}, headers=csrf_headers(token))
    assert usd.status_code == 201 and usd.json()["base_currency"] == "USD"
    vnd = client.post("/api/v1/portfolios", json={"name": "VND tường minh", "base_currency": "VND"}, headers=csrf_headers(token))
    assert vnd.status_code == 201 and vnd.json()["base_currency"] == "VND"


def test_invalid_currency_is_422_and_writes_nothing(client_fresh: tuple[TestClient, str]) -> None:
    client, token = client_fresh
    response = client.post("/api/v1/portfolios", json={"name": "Sai", "base_currency": "EUR"}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert client.get("/api/v1/portfolios").json()["items"] == []
