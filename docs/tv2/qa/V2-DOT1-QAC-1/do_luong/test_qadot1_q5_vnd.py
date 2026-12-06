"""TẠM (QA V2-DOT1-QAC-1 Q5): calendar sai trên danh mục VND (đường v2) vẫn 422; union giống khi bỏ tham số.

File này chỉ được sao vào backend/tests khi chạy QA, rồi xóa. Bản lưu trong docs/tv2/qa/V2-DOT1-QAC-1/do_luong/.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "qadot1.q5.vnd@example.com"
DAY = "2026-11-02"
ROUTES = ("valuation", "performance")


@pytest.fixture
def vnd_portfolio(new_client: Callable[..., TestClient]) -> tuple[TestClient, str, str]:
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    created = client.post(
        "/api/v1/portfolios", json={"name": "Q5 VND", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    deposit = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": DAY, "currency": "VND", "amount": "254000000"},
        headers=csrf_headers(token),
    )
    assert deposit.status_code == 201, deposit.text
    return client, token, pid


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("calendar", ["foo", "UNION", " union", ""])
def test_calendar_sai_tren_vnd_la_422(vnd_portfolio, route: str, calendar: str) -> None:
    client, _token, pid = vnd_portfolio
    response = client.get(f"/api/v1/portfolios/{pid}/{route}", params={"calendar": calendar})
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert {"field": "calendar", "code": "invalid_choice"}.items() <= error["details"][0].items()


@pytest.mark.parametrize("route", ROUTES)
def test_calendar_union_tren_vnd_giong_khi_bo_tham_so(vnd_portfolio, route: str) -> None:
    client, _token, pid = vnd_portfolio
    url = f"/api/v1/portfolios/{pid}/{route}"
    omitted = client.get(url)
    union = client.get(url, params={"calendar": "union"})
    assert omitted.status_code == 200, omitted.text
    assert union.status_code == 200, union.text
    assert union.json() == omitted.json()
