"""Hồ sơ rủi ro và danh mục, gồm ca hai tài khoản tách dữ liệu. Cần PostgreSQL (DATABASE_URL_TEST)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD_A, PASSWORD_B, TEST_ORIGIN
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "an.nguyen@example.com"
EMAIL_B = "binh.tran@example.com"
MISSING_ID = "00000000-0000-4000-8000-000000000000"

RISK_BODY = {
    "goal": "balanced_growth",
    "horizon_years": 10,
    "volatility_tolerance": "medium",
    "loss_tolerance_pct": "20.00",
    "liquidity_need": "low",
    "investment_style": "passive",
}


def _two_users(new_client: Callable[..., TestClient]) -> tuple[TestClient, str, TestClient, str]:
    client_a = new_client()
    client_b = new_client()
    token_a = register_and_login(client_a, EMAIL_A, PASSWORD_A)
    token_b = register_and_login(client_b, EMAIL_B, PASSWORD_B)
    return client_a, token_a, client_b, token_b


# ---------------------------------------------------------------- hồ sơ rủi ro


def test_risk_profile_not_set_is_404(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register_and_login(client, EMAIL_A, PASSWORD_A)
    response = client.get("/api/v1/profile/risk")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "risk_profile_not_set"


def test_put_then_get_risk_profile_matches(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    saved = client.put("/api/v1/profile/risk", json=RISK_BODY, headers=csrf_headers(token))
    assert saved.status_code == 200
    body = saved.json()
    assert body["risk_category"] == "balanced"
    assert body["loss_tolerance_pct"] == "20.00"
    assert body["updated_at"].endswith("Z")
    for key, value in RISK_BODY.items():
        assert body[key] == value
    fetched = client.get("/api/v1/profile/risk")
    assert fetched.status_code == 200
    assert fetched.json() == body


def test_put_replaces_whole_profile_and_recomputes_category(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    client.put("/api/v1/profile/risk", json=RISK_BODY, headers=csrf_headers(token))
    aggressive = {**RISK_BODY, "volatility_tolerance": "high", "loss_tolerance_pct": "30", "horizon_years": 12}
    response = client.put("/api/v1/profile/risk", json=aggressive, headers=csrf_headers(token))
    assert response.status_code == 200
    assert response.json()["risk_category"] == "aggressive"
    assert response.json()["loss_tolerance_pct"] == "30.00"


@pytest.mark.parametrize(
    ("volatility", "loss", "horizon", "expected"),
    [
        ("low", "5", 2, "conservative"),
        ("low", "10", 10, "balanced"),
        ("high", "25", 10, "aggressive"),
    ],
)
def test_risk_category_thresholds_through_api(
    new_client: Callable[..., TestClient], volatility: str, loss: str, horizon: int, expected: str
) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    body = {**RISK_BODY, "volatility_tolerance": volatility, "loss_tolerance_pct": loss, "horizon_years": horizon}
    response = client.put("/api/v1/profile/risk", json=body, headers=csrf_headers(token))
    assert response.status_code == 200, response.text
    assert response.json()["risk_category"] == expected


def test_out_of_range_profile_values_are_422_with_fields(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    body = {**RISK_BODY, "horizon_years": 0, "loss_tolerance_pct": "150"}
    response = client.put("/api/v1/profile/risk", json=body, headers=csrf_headers(token))
    assert response.status_code == 422
    details = {(d["field"], d["code"]) for d in response.json()["error"]["details"]}
    assert ("horizon_years", "out_of_range") in details
    assert ("loss_tolerance_pct", "out_of_range") in details


def test_unknown_goal_and_extra_field_are_422(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    bad_goal = client.put(
        "/api/v1/profile/risk", json={**RISK_BODY, "goal": "giau-nhanh"}, headers=csrf_headers(token)
    )
    assert bad_goal.status_code == 422
    assert ("goal", "invalid_choice") in {(d["field"], d["code"]) for d in bad_goal.json()["error"]["details"]}
    client_sets_category = client.put(
        "/api/v1/profile/risk", json={**RISK_BODY, "risk_category": "aggressive"}, headers=csrf_headers(token)
    )
    assert client_sets_category.status_code == 422
    assert ("risk_category", "unknown_field") in {
        (d["field"], d["code"]) for d in client_sets_category.json()["error"]["details"]
    }


def test_risk_profile_is_private_to_owner(new_client: Callable[..., TestClient]) -> None:
    client_a, token_a, client_b, _ = _two_users(new_client)
    client_a.put("/api/v1/profile/risk", json=RISK_BODY, headers=csrf_headers(token_a))
    response = client_b.get("/api/v1/profile/risk")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "risk_profile_not_set"


# ---------------------------------------------------------------- danh mục


def test_create_list_get_patch_portfolio(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    created = client.post(
        "/api/v1/portfolios",
        json={"name": "  Danh mục dài hạn  ", "description": "Cổ phiếu và ETF", "base_currency": "USD"},
        headers=csrf_headers(token),
    )
    assert created.status_code == 201
    portfolio = created.json()
    assert portfolio["name"] == "Danh mục dài hạn"  # cắt khoảng trắng đầu cuối
    assert portfolio["base_currency"] == "USD"
    assert portfolio["transaction_count"] == 0  # chưa có giao dịch; T08 đếm thật, xem test_transactions_pg
    pid = portfolio["id"]

    listed = client.get("/api/v1/portfolios")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [pid]

    fetched = client.get(f"/api/v1/portfolios/{pid}")
    assert fetched.status_code == 200
    assert fetched.json() == portfolio

    patched = client.patch(f"/api/v1/portfolios/{pid}", json={"name": "Danh mục hưu trí"}, headers=csrf_headers(token))
    assert patched.status_code == 200
    assert patched.json()["name"] == "Danh mục hưu trí"
    assert patched.json()["description"] == "Cổ phiếu và ETF"  # không gửi thì giữ nguyên


def test_new_user_sees_empty_list(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register_and_login(client, EMAIL_A, PASSWORD_A)
    assert client.get("/api/v1/portfolios").json() == {"items": []}


def test_portfolio_name_taken_ignores_case_on_create_and_patch(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    client.post("/api/v1/portfolios", json={"name": "Danh mục dài hạn"}, headers=csrf_headers(token))
    dup = client.post("/api/v1/portfolios", json={"name": "danh mục DÀI HẠN"}, headers=csrf_headers(token))
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "portfolio_name_taken"

    other = client.post("/api/v1/portfolios", json={"name": "Danh mục khác"}, headers=csrf_headers(token))
    pid = other.json()["id"]
    patch_dup = client.patch(f"/api/v1/portfolios/{pid}", json={"name": "DANH MỤC DÀI HẠN"}, headers=csrf_headers(token))
    assert patch_dup.status_code == 409
    assert patch_dup.json()["error"]["code"] == "portfolio_name_taken"


def test_same_name_allowed_for_different_users(new_client: Callable[..., TestClient]) -> None:
    client_a, token_a, client_b, token_b = _two_users(new_client)
    assert client_a.post("/api/v1/portfolios", json={"name": "Chung tên"}, headers=csrf_headers(token_a)).status_code == 201
    assert client_b.post("/api/v1/portfolios", json={"name": "Chung tên"}, headers=csrf_headers(token_b)).status_code == 201


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_portfolio_name_is_422_required(new_client: Callable[..., TestClient], name: str) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    response = client.post("/api/v1/portfolios", json={"name": name}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert ("name", "required") in {(d["field"], d["code"]) for d in response.json()["error"]["details"]}


def test_missing_name_is_422(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    response = client.post("/api/v1/portfolios", json={"description": "Không có tên"}, headers=csrf_headers(token))
    assert response.status_code == 422
    assert ("name", "required") in {(d["field"], d["code"]) for d in response.json()["error"]["details"]}


def test_patch_with_no_fields_or_null_name_is_422(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    pid = client.post("/api/v1/portfolios", json={"name": "Có tên"}, headers=csrf_headers(token)).json()["id"]
    empty = client.patch(f"/api/v1/portfolios/{pid}", json={}, headers=csrf_headers(token))
    assert empty.status_code == 422
    null_name = client.patch(f"/api/v1/portfolios/{pid}", json={"name": None}, headers=csrf_headers(token))
    assert null_name.status_code == 422
    assert ("name", "required") in {(d["field"], d["code"]) for d in null_name.json()["error"]["details"]}


def test_user_b_cannot_see_or_change_user_a_portfolio(new_client: Callable[..., TestClient]) -> None:
    client_a, token_a, client_b, token_b = _two_users(new_client)
    created = client_a.post("/api/v1/portfolios", json={"name": "Của An"}, headers=csrf_headers(token_a)).json()
    pid = created["id"]

    assert client_b.get("/api/v1/portfolios").json() == {"items": []}

    read = client_b.get(f"/api/v1/portfolios/{pid}")
    assert read.status_code == 404
    assert read.json()["error"]["code"] == "not_found"

    write = client_b.patch(f"/api/v1/portfolios/{pid}", json={"name": "Bị đổi"}, headers=csrf_headers(token_b))
    assert write.status_code == 404
    assert write.json()["error"]["code"] == "not_found"

    still = client_a.get(f"/api/v1/portfolios/{pid}").json()
    assert still["name"] == "Của An"
    assert still["updated_at"] == created["updated_at"]


def test_missing_and_malformed_portfolio_ids_look_identical_to_foreign_ones(
    new_client: Callable[..., TestClient],
) -> None:
    client_a, token_a, client_b, token_b = _two_users(new_client)
    foreign = client_a.post("/api/v1/portfolios", json={"name": "Của An"}, headers=csrf_headers(token_a)).json()["id"]

    responses = [
        client_b.get(f"/api/v1/portfolios/{foreign}"),
        client_b.get(f"/api/v1/portfolios/{MISSING_ID}"),
        client_b.get("/api/v1/portfolios/khong-phai-uuid"),
    ]
    for response in responses:
        assert response.status_code == 404
        assert set(response.json()) == {"error"}
        assert set(response.json()["error"]) == {"code", "message", "details", "request_id"}
        assert response.json()["error"]["code"] == "not_found"
        assert response.json()["error"]["message"] == "Không tìm thấy tài nguyên."

    patch_missing = client_b.patch(
        f"/api/v1/portfolios/{MISSING_ID}", json={"name": "X"}, headers=csrf_headers(token_b)
    )
    assert patch_missing.status_code == 404


def test_portfolio_write_requires_session(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = client.post("/api/v1/portfolios", json={"name": "Không phiên"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


def test_login_from_other_origin_does_not_matter_for_portfolio_reads(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register_and_login(client, EMAIL_A, PASSWORD_A)
    assert client.get("/api/v1/portfolios", headers={"Origin": "https://khong-lien-quan.example"}).status_code == 200
    assert login(client, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 200
    assert register(client, "khac@example.com", PASSWORD_B, origin=TEST_ORIGIN).status_code == 201


# ---------------------------------------------------------------- mô tả danh mục: null và khoảng trắng (QA-101)


LONG_OK = "m" * 500
LONG_TOO_MANY = "m" * 501


def _create_portfolio(client: TestClient, token: str, **extra: object) -> object:
    return client.post(
        "/api/v1/portfolios", json={"name": "Danh mục mô tả", **extra}, headers=csrf_headers(token)
    )


@pytest.mark.parametrize("description", [None, "   "])
def test_create_with_null_or_blank_description_is_201_and_null(
    new_client: Callable[..., TestClient], description: str | None
) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    response = _create_portfolio(client, token, description=description)
    assert response.status_code == 201, response.text
    assert response.json()["description"] is None
    assert_matches_contract("createPortfolio", 201, response)


def test_create_without_description_field_is_201_and_null(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    response = _create_portfolio(client, token)
    assert response.status_code == 201, response.text
    assert response.json()["description"] is None
    assert_matches_contract("createPortfolio", 201, response)


def test_create_with_500_chars_description_is_201(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    response = _create_portfolio(client, token, description=LONG_OK)
    assert response.status_code == 201, response.text
    assert response.json()["description"] == LONG_OK


def test_create_with_501_chars_description_is_422_on_description(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    response = _create_portfolio(client, token, description=LONG_TOO_MANY)
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "description"
    assert error["details"][0]["code"] == "too_long"


def _create_with_description(client: TestClient, token: str, description: str) -> str:
    created = _create_portfolio(client, token, description=description)
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def test_patch_description_null_clears_description(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    portfolio_id = _create_with_description(client, token, "Mô tả cũ")
    response = client.patch(
        f"/api/v1/portfolios/{portfolio_id}", json={"description": None}, headers=csrf_headers(token)
    )
    assert response.status_code == 200, response.text
    assert response.json()["description"] is None
    assert_matches_contract("updatePortfolio", 200, response)


def test_patch_blank_description_becomes_null(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    portfolio_id = _create_with_description(client, token, "Mô tả cũ")
    response = client.patch(
        f"/api/v1/portfolios/{portfolio_id}", json={"description": "   "}, headers=csrf_headers(token)
    )
    assert response.status_code == 200, response.text
    assert response.json()["description"] is None


def test_patch_without_description_keeps_it(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    portfolio_id = _create_with_description(client, token, "Mô tả giữ nguyên")
    response = client.patch(
        f"/api/v1/portfolios/{portfolio_id}", json={"name": "Đổi tên thôi"}, headers=csrf_headers(token)
    )
    assert response.status_code == 200, response.text
    assert response.json()["description"] == "Mô tả giữ nguyên"
    assert response.json()["name"] == "Đổi tên thôi"


def test_patch_501_chars_description_is_422(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    portfolio_id = _create_with_description(client, token, "Mô tả cũ")
    response = client.patch(
        f"/api/v1/portfolios/{portfolio_id}", json={"description": LONG_TOO_MANY}, headers=csrf_headers(token)
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["details"][0]["field"] == "description"
    assert response.json()["error"]["details"][0]["code"] == "too_long"
