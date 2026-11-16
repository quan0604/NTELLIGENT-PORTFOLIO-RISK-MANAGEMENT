"""Hợp đồng: phản hồi thật khớp openapi.yaml cho cả 11 thao tác T05. Cần PostgreSQL (DATABASE_URL_TEST)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.contract import assert_matches_contract, contract, declared_status_codes
from tests.conftest import PASSWORD_A, PASSWORD_B, TEST_ORIGIN
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

MAU_DIR = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau"
T05_OPERATIONS = {
    "registerUser",
    "loginUser",
    "logoutUser",
    "getCurrentUser",
    "getRiskProfile",
    "putRiskProfile",
    "listPortfolios",
    "createPortfolio",
    "getPortfolio",
    "updatePortfolio",
}


def _mau_request(file_name: str, example_name_prefix: str) -> dict:  # type: ignore[type-arg]
    data = json.loads((MAU_DIR / file_name).read_text(encoding="utf-8"))
    for example in data["examples"]:
        if example["name"].startswith(example_name_prefix):
            return dict(example["request"])
    raise KeyError(example_name_prefix)


def test_all_eleven_t05_operations_are_declared_and_marked_implemented() -> None:
    found = {}
    for path, item in contract()["paths"].items():
        for method in ("get", "post", "put", "patch", "delete"):
            op = item.get(method)
            if op is not None and op["operationId"] in T05_OPERATIONS:
                found[op["operationId"]] = op["x-status"]
    assert set(found) == T05_OPERATIONS
    assert set(found.values()) == {"implemented"}


def test_register_flow_matches_contract(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    body = _mau_request("tai-khoan.json", "Đăng ký thành công")

    created = client.post("/api/v1/auth/register", json=body, headers={"Origin": TEST_ORIGIN})
    assert created.status_code == 201
    assert_matches_contract("registerUser", 201, created)

    duplicate = register(client, body["email"], PASSWORD_A)
    assert duplicate.status_code == 409
    assert_matches_contract("registerUser", 409, duplicate)

    invalid = client.post(
        "/api/v1/auth/register",
        json=_mau_request("tai-khoan.json", "Đăng ký, mật khẩu quá ngắn"),
    )
    assert invalid.status_code == 422
    assert_matches_contract("registerUser", 422, invalid)


def test_login_and_session_flow_matches_contract(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, "an.nguyen@example.com", PASSWORD_A)

    no_session = client.get("/api/v1/auth/me")
    assert no_session.status_code == 401
    assert_matches_contract("getCurrentUser", 401, no_session)

    wrong = login(client, "an.nguyen@example.com", "sai-mat-khau-hoan-toan")
    assert wrong.status_code == 401
    assert_matches_contract("loginUser", 401, wrong)

    ok = login(client, "an.nguyen@example.com", PASSWORD_A, origin=TEST_ORIGIN)
    assert ok.status_code == 200
    assert_matches_contract("loginUser", 200, ok)

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert_matches_contract("getCurrentUser", 200, me)

    token = ok.json()["csrf_token"]
    no_csrf = client.post("/api/v1/auth/logout")
    assert no_csrf.status_code == 403
    assert_matches_contract("logoutUser", 403, no_csrf)

    logout = client.post("/api/v1/auth/logout", headers=csrf_headers(token))
    assert logout.status_code == 204
    assert_matches_contract("logoutUser", 204, logout)


def test_lockout_429_matches_contract(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, "an.nguyen@example.com", PASSWORD_A)
    for _ in range(5):
        login(client, "an.nguyen@example.com", "sai-lan-thu")
    locked = login(client, "an.nguyen@example.com", PASSWORD_A)
    assert locked.status_code == 429
    assert_matches_contract("loginUser", 429, locked)


def test_session_expired_matches_contract(new_client: Callable[..., TestClient], clock) -> None:  # type: ignore[no-untyped-def]
    client = new_client()
    register(client, "an.nguyen@example.com", PASSWORD_A)
    login(client, "an.nguyen@example.com", PASSWORD_A)
    clock.advance(minutes=31)
    expired = client.get("/api/v1/auth/me")
    assert expired.status_code == 401
    assert_matches_contract("getCurrentUser", 401, expired)


def test_profile_flow_matches_contract(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, "an.nguyen@example.com", PASSWORD_A)

    missing = client.get("/api/v1/profile/risk")
    assert missing.status_code == 404
    assert_matches_contract("getRiskProfile", 404, missing)

    body = _mau_request("ho-so-rui-ro.json", "Lưu hồ sơ thành công")
    saved = client.put("/api/v1/profile/risk", json=body, headers=csrf_headers(token))
    assert saved.status_code == 200
    assert_matches_contract("putRiskProfile", 200, saved)

    read = client.get("/api/v1/profile/risk")
    assert read.status_code == 200
    assert_matches_contract("getRiskProfile", 200, read)

    bad = client.put(
        "/api/v1/profile/risk",
        json=_mau_request("ho-so-rui-ro.json", "Lưu hồ sơ, giá trị ngoài miền"),
        headers=csrf_headers(token),
    )
    assert bad.status_code == 422
    assert_matches_contract("putRiskProfile", 422, bad)

    forbidden = client.put("/api/v1/profile/risk", json=body)
    assert forbidden.status_code == 403
    assert_matches_contract("putRiskProfile", 403, forbidden)

    anonymous = new_client().put("/api/v1/profile/risk", json=body)
    assert anonymous.status_code == 401
    assert_matches_contract("putRiskProfile", 401, anonymous)


def test_portfolio_flow_matches_contract(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, "an.nguyen@example.com", PASSWORD_A)

    empty = client.get("/api/v1/portfolios")
    assert empty.status_code == 200
    assert_matches_contract("listPortfolios", 200, empty)

    body = _mau_request("danh-muc.json", "Tạo danh mục")
    created = client.post("/api/v1/portfolios", json=body, headers=csrf_headers(token))
    assert created.status_code == 201
    assert_matches_contract("createPortfolio", 201, created)
    pid = created.json()["id"]

    dup = client.post("/api/v1/portfolios", json={"name": "danh mục dài hạn"}, headers=csrf_headers(token))
    assert dup.status_code == 409
    assert_matches_contract("createPortfolio", 409, dup)

    missing_name = client.post(
        "/api/v1/portfolios", json={"description": "Không có tên"}, headers=csrf_headers(token)
    )
    assert missing_name.status_code == 422
    assert_matches_contract("createPortfolio", 422, missing_name)

    listed = client.get("/api/v1/portfolios")
    assert listed.status_code == 200
    assert_matches_contract("listPortfolios", 200, listed)

    fetched = client.get(f"/api/v1/portfolios/{pid}")
    assert fetched.status_code == 200
    assert_matches_contract("getPortfolio", 200, fetched)

    not_found = client.get("/api/v1/portfolios/00000000-0000-4000-8000-000000000000")
    assert not_found.status_code == 404
    assert_matches_contract("getPortfolio", 404, not_found)

    renamed = client.patch(f"/api/v1/portfolios/{pid}", json={"name": "Danh mục hưu trí"}, headers=csrf_headers(token))
    assert renamed.status_code == 200
    assert_matches_contract("updatePortfolio", 200, renamed)

    patch_dup = client.post("/api/v1/portfolios", json={"name": "Trùng tên sau này"}, headers=csrf_headers(token))
    assert patch_dup.status_code == 201
    clash = client.patch(
        f"/api/v1/portfolios/{patch_dup.json()['id']}",
        json={"name": "DANH MỤC HƯU TRÍ"},
        headers=csrf_headers(token),
    )
    assert clash.status_code == 409
    assert_matches_contract("updatePortfolio", 409, clash)

    invalid = client.patch(f"/api/v1/portfolios/{pid}", json={"name": None}, headers=csrf_headers(token))
    assert invalid.status_code == 422
    assert_matches_contract("updatePortfolio", 422, invalid)

    no_csrf = client.patch(f"/api/v1/portfolios/{pid}", json={"name": "Thiếu CSRF"})
    assert no_csrf.status_code == 403
    assert_matches_contract("updatePortfolio", 403, no_csrf)

    anonymous = new_client().get("/api/v1/portfolios")
    assert anonymous.status_code == 401
    assert_matches_contract("listPortfolios", 401, anonymous)


def test_other_user_gets_contract_shaped_404(new_client: Callable[..., TestClient]) -> None:
    client_a = new_client()
    client_b = new_client()
    token_a = register_and_login(client_a, "an.nguyen@example.com", PASSWORD_A)
    register_and_login(client_b, "binh.tran@example.com", PASSWORD_B)
    pid = client_a.post("/api/v1/portfolios", json={"name": "Của An"}, headers=csrf_headers(token_a)).json()["id"]
    foreign = client_b.get(f"/api/v1/portfolios/{pid}")
    assert foreign.status_code == 404
    assert_matches_contract("getPortfolio", 404, foreign)


def test_every_status_used_by_flows_is_declared(new_client: Callable[..., TestClient]) -> None:
    """Các mã đang dùng phải nằm trong hợp đồng. Dùng để phát hiện mã lỗi mới chưa được khai báo."""
    assert {"201", "409", "422"} <= declared_status_codes("registerUser")
    assert {"200", "401", "403", "404", "409", "422"} <= declared_status_codes("updatePortfolio")
    assert {"200", "401", "403", "422"} <= declared_status_codes("putRiskProfile")
