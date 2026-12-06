"""calendar sai trên đường v1 (danh mục USD thường) trên PostgreSQL: luôn 422, đúng mẫu lỗi chung.

Hợp đồng (docs/hop-dong/openapi.yaml, tham số Calendar) chỉ cho union và primary. Danh mục USD thường không đa tiền tệ
nên đi đường v1, trước đây bỏ qua calendar và trả dữ liệu, trong khi đường v2 trả 422. Ca này khóa hai đường cho khớp.
Đối chứng: calendar=union trên cùng danh mục vẫn 200 với dữ liệu y như khi không truyền calendar.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "calendar.invalid@example.com"
DAY = "2026-11-02"
ROUTES = ("valuation", "performance")


@pytest.fixture
def usd_portfolio(new_client: Callable[..., TestClient]) -> tuple[TestClient, str, str]:
    """Danh mục USD thường (không đa tiền tệ, không trùng mã): một khoản nạp USD. Đi đường v1."""
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    created = client.post(
        "/api/v1/portfolios", json={"name": "Lịch sai USD", "base_currency": "USD"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    deposit = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": DAY, "amount": "1000.00"},
        headers=csrf_headers(token),
    )
    assert deposit.status_code == 201, deposit.text
    return client, token, pid


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("calendar", ["foo", "UNION", "Union", " union", "primary_x", ""])
def test_invalid_calendar_on_usd_v1_portfolio_is_422(usd_portfolio, route: str, calendar: str) -> None:
    client, _token, pid = usd_portfolio
    response = client.get(f"/api/v1/portfolios/{pid}/{route}", params={"calendar": calendar})
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert {"field": "calendar", "code": "invalid_choice"}.items() <= error["details"][0].items()


@pytest.mark.parametrize("route", ROUTES)
def test_invalid_calendar_on_usd_v1_is_422_even_with_primary_exchange(usd_portfolio, route: str) -> None:
    client, _token, pid = usd_portfolio
    response = client.get(
        f"/api/v1/portfolios/{pid}/{route}", params={"calendar": "foo", "primary_exchange": "XSTC"}
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["details"][0]["field"] == "calendar"


@pytest.mark.parametrize("route", ROUTES)
def test_calendar_union_on_usd_v1_matches_omitted_calendar(usd_portfolio, route: str) -> None:
    client, _token, pid = usd_portfolio
    url = f"/api/v1/portfolios/{pid}/{route}"
    omitted = client.get(url)
    union = client.get(url, params={"calendar": "union"})
    assert omitted.status_code == 200, omitted.text
    assert union.status_code == 200, union.text
    assert union.json() == omitted.json()


@pytest.mark.parametrize("route", ROUTES)
def test_calendar_union_with_primary_exchange_is_ignored_on_usd_v1(usd_portfolio, route: str) -> None:
    client, _token, pid = usd_portfolio
    url = f"/api/v1/portfolios/{pid}/{route}"
    omitted = client.get(url)
    union = client.get(url, params={"calendar": "union", "primary_exchange": "XSTC"})
    assert union.status_code == 200, union.text
    assert union.json() == omitted.json()
