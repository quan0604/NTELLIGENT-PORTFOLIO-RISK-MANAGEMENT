"""Giao dịch, nắm giữ, danh mục mã và khóa gửi lại (T08), chạy trên PostgreSQL thật. Cần DATABASE_URL_TEST.

Các ca số liệu lấy từ fixture của engine T03/T09 (backend/tests/fixtures), đi qua HTTP thật.
Mọi phản hồi được đối chiếu với openapi.yaml bằng tests.contract.assert_matches_contract.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.services import calendar as calendar_module
from app.services.assets import load_seed_file, upsert_assets
from tests.conftest import FakeClock, PASSWORD_A, PASSWORD_B, TEST_ORIGIN
from tests.contract import assert_matches_contract, contract
from tests.helpers import csrf_headers, login, register_and_login

pytestmark = pytest.mark.postgres

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CATALOG = Path(__file__).parent / "data" / "asset_catalog_t08.json"
EMAIL_A = "lan.pham@example.com"
EMAIL_B = "minh.do@example.com"
MISSING_ID = "00000000-0000-4000-8000-000000000000"
TODAY_IN_TESTS = "2026-11-16"  # FakeClock START = 2026-11-16 09:00 UTC, giờ New York cùng ngày


# ----------------------------------------------------------------- nền tảng chung
@pytest.fixture
def seeded(pg_schema: tuple[Engine, str], db_session: Session) -> Iterator[None]:
    upsert_assets(db_session, load_seed_file(CATALOG))
    db_session.commit()
    yield


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], seeded: None) -> tuple[TestClient, str]:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    return client, token


@pytest.fixture
def portfolio(client_a: tuple[TestClient, str]) -> str:
    client, token = client_a
    created = client.post("/api/v1/portfolios", json={"name": "Danh mục chính", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _login_token(client: TestClient, email: str, password: str) -> str:
    """Đăng nhập lại một tài khoản đã có (cookie jar riêng), trả CSRF token của phiên mới."""
    response = login(client, email, password, origin=TEST_ORIGIN)
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def assert_inline_200_matches(op_id: str, response: Any) -> None:
    """listAssets khai báo schema 200 nội tuyến (không $ref). Đối chiếu bằng con trỏ JSON tới schema đó."""
    from jsonschema import Draft202012Validator

    from tests.contract import BASE, _registry

    for path, item in contract()["paths"].items():
        for method, op in item.items():
            if isinstance(op, dict) and op.get("operationId") == op_id:
                pointer = f"/paths/{path.replace('~', '~0').replace('/', '~1')}/{method}/responses/200/content/application~1json/schema"
                validator = Draft202012Validator({"$ref": f"{BASE}#{pointer}"}, registry=_registry())
                errors = list(validator.iter_errors(response.json()))
                assert not errors, [e.message for e in errors]
                return
    raise KeyError(op_id)


def _path(portfolio_id: str, suffix: str = "") -> str:
    return f"/api/v1/portfolios/{portfolio_id}{suffix}"


def _post(
    client: TestClient, portfolio_id: str, token: str, body: dict[str, Any], key: str | None = None
) -> Any:
    headers = csrf_headers(token)
    if key is not None:
        headers["Idempotency-Key"] = key
    return client.post(_path(portfolio_id, "/transactions"), json=body, headers=headers)


def _deposit(client: TestClient, pid: str, token: str, day: str, amount: str) -> Any:
    response = _post(client, pid, token, {"type": "deposit", "trade_date": day, "amount": amount})
    assert response.status_code == 201, response.text
    return response


def _holdings(client: TestClient, pid: str, as_of: str | None = None) -> Any:
    query = f"?as_of={as_of}" if as_of else ""
    return client.get(_path(pid, f"/holdings{query}"))


def _err(response: Any) -> dict[str, Any]:
    return response.json()["error"]


def _detail(response: Any, index: int = 0) -> dict[str, Any]:
    return _err(response)["details"][index]


# ----------------------------------------------------------------- quyền và xác thực
def test_routes_without_session_are_401(new_client: Callable[..., TestClient], seeded: None) -> None:
    anonymous = new_client()
    pid = MISSING_ID
    assert anonymous.get("/api/v1/assets").status_code == 401
    assert anonymous.get(_path(pid, "/transactions")).status_code == 401
    assert anonymous.get(_path(pid, "/holdings")).status_code == 401
    response = anonymous.post(_path(pid, "/transactions"), json={"type": "deposit", "trade_date": "2026-10-13", "amount": "1"})
    assert response.status_code == 401
    assert _err(response)["code"] == "unauthenticated"


def test_post_without_csrf_is_403(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, _token = client_a
    response = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "deposit", "trade_date": "2026-10-13", "amount": "10.00"},
    )
    assert response.status_code == 403
    assert _err(response)["code"] == "csrf_failed"
    assert_matches_contract("createTransaction", 403, response)


def test_other_users_portfolio_is_404_before_validation(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client_b = new_client()
    token_b = register_and_login(client_b, EMAIL_B, PASSWORD_B)
    assert client_b.get(_path(portfolio, "/transactions")).status_code == 404
    assert client_b.get(_path(portfolio, "/holdings")).status_code == 404
    # Thân không hợp lệ vẫn trả 404 vì quyền sở hữu được kiểm trước đầu vào.
    response = _post(client_b, portfolio, token_b, {"type": "buy", "trade_date": "2026-09-07"})
    assert response.status_code == 404
    assert_matches_contract("createTransaction", 404, response)


# ----------------------------------------------------------------- danh mục mã
def test_assets_list_is_sorted_and_contract_valid(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    response = client.get("/api/v1/assets")
    assert response.status_code == 200
    symbols = [item["symbol"] for item in response.json()["items"]]
    assert symbols == sorted(symbols)
    assert "DEMO" in symbols
    assert_inline_200_matches("listAssets", response)


def test_assets_missing_sector_is_json_null(client_a: tuple[TestClient, str]) -> None:
    # Mã không có ngành trong danh mục seed (SPY) phải trả sector null, không phải chuỗi "None".
    client, _ = client_a
    items = {item["symbol"]: item for item in client.get("/api/v1/assets").json()["items"]}
    assert items["SPY"]["sector"] is None
    assert items["DEMO"]["sector"] == "Information Technology"


def test_assets_search_is_literal_and_case_insensitive(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    assert [a["symbol"] for a in client.get("/api/v1/assets", params={"q": "dem"}).json()["items"]] == ["DEMO"]
    assert client.get("/api/v1/assets", params={"q": "%"}).json()["items"] == []
    assert client.get("/api/v1/assets", params={"q": "_"}).json()["items"] == []
    by_name = client.get("/api/v1/assets", params={"q": "gold"}).json()["items"]
    assert "GLD" in [item["symbol"] for item in by_name]


def test_assets_filter_by_type_and_rejects_unknown_type(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    etfs = client.get("/api/v1/assets", params={"asset_type": "etf"}).json()["items"]
    assert etfs and all(item["asset_type"] == "etf" for item in etfs)
    response = client.get("/api/v1/assets", params={"asset_type": "bond"})
    assert response.status_code == 422
    assert _detail(response)["field"] == "asset_type"
    assert _detail(response)["code"] == "invalid_choice"


def test_assets_query_too_long_is_422(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    response = client.get("/api/v1/assets", params={"q": "x" * 51})
    assert response.status_code == 422
    assert _detail(response) == {"field": "q", "code": "too_long", "message": _detail(response)["message"]}


def test_inactive_asset_is_hidden(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, _ = client_a
    db_session.execute(text("update assets set is_active = false where symbol = 'SPY'"))
    db_session.commit()
    symbols = [item["symbol"] for item in client.get("/api/v1/assets").json()["items"]]
    assert "SPY" not in symbols


# ----------------------------------------------------------------- số liệu từ fixture engine
def test_accounting_basic_fixture_through_api(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    bought = _post(
        client, portfolio, token,
        {"type": "buy", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "5", "price": "100.00", "fee": "2.00"},
    )
    assert bought.status_code == 201, bought.text
    assert bought.json()["amount"] is None and bought.json()["fee"] == "2.00"
    assert_matches_contract("createTransaction", 201, bought)
    sold = _post(
        client, portfolio, token,
        {"type": "sell", "trade_date": "2026-10-15", "symbol": "DEMO", "quantity": "2", "price": "120.00", "fee": "1.00"},
    )
    assert sold.status_code == 201, sold.text

    holdings = _holdings(client, portfolio, "2026-10-15")
    assert holdings.status_code == 200
    body = holdings.json()
    assert body["cash"] == "737.00"
    assert body["realized_pnl"] == "38.20"
    assert body["positions"] == [
        {"symbol": "DEMO", "quantity": "3", "average_cost": "100.40", "cost_basis": "301.20", "realized_pnl": "38.20"}
    ]
    assert_matches_contract("getHoldings", 200, holdings)


def test_sell_all_then_rebuy_fixture_through_api(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "402.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "4", "price": "100.00", "fee": "2.00"})
    _post(client, portfolio, token, {"type": "sell", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "4", "price": "120.00", "fee": "2.00"})
    _post(client, portfolio, token, {"type": "withdrawal", "trade_date": "2026-10-14", "amount": "478.00"})
    _deposit(client, portfolio, token, "2026-10-15", "304.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-15", "symbol": "DEMO", "quantity": "2", "price": "150.00", "fee": "4.00"})

    body = _holdings(client, portfolio, "2026-10-15").json()
    assert body["cash"] == "0.00"
    assert body["realized_pnl"] == "76.00"
    assert body["positions"] == [
        {"symbol": "DEMO", "quantity": "2", "average_cost": "152.00", "cost_basis": "304.00", "realized_pnl": "76.00"}
    ]


def test_fractional_partial_sale_rounds_only_at_api_boundary(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "3", "price": "10.00", "fee": "0.01"})
    _post(client, portfolio, token, {"type": "sell", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "1", "price": "12.005", "fee": "0.02"})

    body = _holdings(client, portfolio, "2026-10-14").json()
    # Engine: tiền 81.975, lãi đã thực hiện 1.98166..., giá vốn 20.00666... Làm tròn HALF_UP một lần ở API.
    assert body["cash"] == "81.98"
    assert body["realized_pnl"] == "1.98"
    assert body["positions"] == [
        {"symbol": "DEMO", "quantity": "2", "average_cost": "10.00", "cost_basis": "20.01", "realized_pnl": "1.98"}
    ]


def test_off_session_events_fixture_through_api(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-16", "symbol": "DEMO", "quantity": "5", "price": "100.00"})
    fee = _post(client, portfolio, token, {"type": "fee", "trade_date": "2026-10-17", "amount": "2.00"})
    assert fee.status_code == 201 and fee.json()["trade_date"] == "2026-10-17"
    dividend = _post(client, portfolio, token, {"type": "dividend", "trade_date": "2026-10-17", "symbol": "DEMO", "amount": "6.00"})
    assert dividend.status_code == 201 and dividend.json()["symbol"] == "DEMO"
    # Mua ngày thứ Bảy bị từ chối; phí và cổ tức cùng ngày thì được nhận.
    rejected = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-17", "symbol": "DEMO", "quantity": "1", "price": "100.00"})
    assert rejected.status_code == 422
    assert _detail(rejected)["field"] == "trade_date"
    assert _detail(rejected)["code"] == "non_trading_session"
    assert_matches_contract("createTransaction", 422, rejected)

    body = _holdings(client, portfolio, "2026-10-19").json()
    assert body["cash"] == "504.00"
    assert body["realized_pnl"] == "0.00"
    assert body["positions"][0]["quantity"] == "5"
    assert body["positions"][0]["cost_basis"] == "500.00"


def test_backdated_withdrawal_rejected_and_reports_stored_buy(
    client_a: tuple[TestClient, str], portfolio: str, db_session: Session
) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-14", "500.00")
    buy = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-16", "symbol": "DEMO", "quantity": "4", "price": "100.00", "fee": "0.00"})
    assert buy.status_code == 201
    stored_buy_id = buy.json()["id"]

    rejected = _post(client, portfolio, token, {"type": "withdrawal", "trade_date": "2026-10-15", "amount": "250.00"})
    assert rejected.status_code == 409, rejected.text
    assert _err(rejected)["code"] == "insufficient_cash"
    detail = _detail(rejected)
    assert detail["field"] == "amount"  # theo loại giao dịch đang gửi (rút tiền)
    assert detail["transaction_id"] == stored_buy_id
    assert detail["sequence"] == 2
    assert detail["trade_date"] == "2026-10-16"
    assert detail["shortfall"] == "150.00"
    assert_matches_contract("createTransaction", 409, rejected)

    # Sổ giữ nguyên hai giao dịch, và không có lỗ hổng trong dãy sequence.
    listing = client.get(_path(portfolio, "/transactions")).json()
    assert listing["total"] == 2
    next_deposit = _deposit(client, portfolio, token, "2026-10-17", "1.00")
    assert next_deposit.json()["sequence"] == 3
    count = db_session.execute(text("select count(*) from transactions")).scalar_one()
    assert count == 3


def test_insufficient_cash_overwithdrawal_has_null_transaction_id(
    client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    rejected = _post(client, portfolio, token, {"type": "withdrawal", "trade_date": "2026-10-14", "amount": "130.00"})
    assert rejected.status_code == 409
    detail = _detail(rejected)
    assert detail == {
        "field": "amount",
        "code": "insufficient_cash",
        "message": detail["message"],
        "transaction_id": None,
        "sequence": None,
        "trade_date": "2026-10-14",
        "shortfall": "30.00",
    }
    assert_matches_contract("createTransaction", 409, rejected)


def test_insufficient_quantity_names_symbol(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "5", "price": "100.00", "fee": "5.00"})
    rejected = _post(client, portfolio, token, {"type": "sell", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "6", "price": "120.00", "fee": "1.00"})
    assert rejected.status_code == 409
    detail = _detail(rejected)
    assert _err(rejected)["code"] == "insufficient_quantity"
    assert detail["field"] == "quantity"
    assert detail["symbol"] == "DEMO"
    assert detail["shortfall"] == "1"
    assert_matches_contract("createTransaction", 409, rejected)


# ----------------------------------------------------------------- ánh xạ field của 409
def test_buy_insufficient_cash_maps_to_quantity(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    rejected = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "2", "price": "100.00"})
    assert rejected.status_code == 409
    assert _detail(rejected)["field"] == "quantity"
    assert _detail(rejected)["code"] == "insufficient_cash"


def test_fee_insufficient_cash_maps_to_amount(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "10.00")
    rejected = _post(client, portfolio, token, {"type": "fee", "trade_date": "2026-10-13", "amount": "50.00"})
    assert rejected.status_code == 409
    assert _detail(rejected)["field"] == "amount"


def test_sell_fee_larger_than_proceeds_maps_to_fee(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "10.00"})
    _post(client, portfolio, token, {"type": "withdrawal", "trade_date": "2026-10-13", "amount": "90.00"})
    rejected = _post(client, portfolio, token, {"type": "sell", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "1.00", "fee": "2.00"})
    assert rejected.status_code == 409
    assert _err(rejected)["code"] == "insufficient_cash"
    assert _detail(rejected)["field"] == "fee"
    assert _detail(rejected)["shortfall"] == "1.00"


# ----------------------------------------------------------------- ngày giao dịch và phiên
def test_labor_day_buy_is_non_trading_session(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-09-04", "1000.00")
    response = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-09-07", "symbol": "DEMO", "quantity": "1", "price": "100.00"})
    assert response.status_code == 422
    assert _detail(response)["code"] == "non_trading_session"
    assert _detail(response)["field"] == "trade_date"


def test_saturday_deposit_is_accepted_with_original_date(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    response = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-10-17", "amount": "500.00"})
    assert response.status_code == 201
    assert response.json()["trade_date"] == "2026-10-17"
    assert_matches_contract("createTransaction", 201, response)


def test_future_and_too_early_trade_dates_are_422(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    future = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-11-17", "amount": "1.00"})
    assert future.status_code == 422 and _detail(future)["code"] == "in_future"
    early = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2014-12-31", "amount": "1.00"})
    assert early.status_code == 422 and _detail(early)["code"] == "out_of_range"
    assert_matches_contract("createTransaction", 422, early)


def test_new_york_today_drives_in_future_and_default_as_of(
    new_client: Callable[..., TestClient], clock: FakeClock, seeded: None
) -> None:
    # 9:00 sáng ngày 20/10 giờ GMT+7 là 19/10 theo giờ New York.
    clock.now = datetime(2026, 10, 20, 2, 0, tzinfo=UTC)
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "NY", "base_currency": "USD"}, headers=csrf_headers(token))
    pid = str(created.json()["id"])
    assert _post(client, pid, token, {"type": "deposit", "trade_date": "2026-10-19", "amount": "1.00"}).status_code == 201
    tomorrow = _post(client, pid, token, {"type": "deposit", "trade_date": "2026-10-20", "amount": "1.00"})
    assert tomorrow.status_code == 422 and _detail(tomorrow)["code"] == "in_future"
    body = _holdings(client, pid).json()
    assert body["as_of"] == "2026-10-19"


# ----------------------------------------------------------------- giới hạn giá trị lệnh
def test_notional_below_minimum_is_out_of_range(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1.00")
    response = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "0.000001", "price": "0.0001"})
    assert response.status_code == 422
    assert _detail(response)["field"] == "quantity"
    assert _detail(response)["code"] == "out_of_range"
    assert_matches_contract("createTransaction", 422, response)


def test_notional_above_maximum_is_out_of_range(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    response = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "999999999999", "price": "999999999999"})
    assert response.status_code == 422
    assert _detail(response)["code"] == "out_of_range"
    assert _detail(response)["field"] == "quantity"


def test_notional_boundaries_are_inclusive(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1.00")
    low = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "0.01", "price": "1"})
    assert low.status_code == 201, low.text
    _deposit(client, portfolio, token, "2026-10-13", "999999999999.99")
    _deposit(client, portfolio, token, "2026-10-13", "0.01")
    high = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1000000", "price": "1000000"})
    assert high.status_code == 201, high.text


# ----------------------------------------------------------------- chữ số và kiểu trường
@pytest.mark.parametrize(
    ("body", "field", "code"),
    [
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1.1234567", "price": "1"}, "quantity", "too_many_decimals"),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "10.12345"}, "price", "too_many_decimals"),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "5.001"}, "amount", "too_many_decimals"),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "1", "fee": "0.001"}, "fee", "too_many_decimals"),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "0", "price": "1"}, "quantity", "out_of_range"),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "0"}, "price", "out_of_range"),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "0"}, "amount", "out_of_range"),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1234567890123", "price": "1"}, "quantity", "out_of_range"),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "-1.00"}, "amount", "invalid_format"),
        ({"type": "gift", "trade_date": "2026-10-13", "amount": "1.00"}, "type", "invalid_choice"),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00", "symbol": "DEMO"}, "symbol", "unknown_field"),
        ({"type": "dividend", "trade_date": "2026-10-13", "amount": "1.00", "quantity": "1"}, "quantity", "unknown_field"),
        ({"type": "buy", "trade_date": "2026-10-13", "quantity": "1", "price": "1"}, "symbol", "required"),
        ({"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "1", "amount": "1"}, "amount", "unknown_field"),
        ({"type": "dividend", "trade_date": "2026-10-13", "amount": "1.00", "symbol": "NOPE"}, "symbol", "unknown_symbol"),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00", "note": "a\u0000b"}, "note", "invalid_characters"),
        ({"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00", "bidi": "x"}, "bidi", "unknown_field"),
    ],
)
def test_input_rules_return_field_level_422(
    client_a: tuple[TestClient, str], portfolio: str, body: dict[str, Any], field: str, code: str
) -> None:
    client, token = client_a
    response = _post(client, portfolio, token, body)
    assert response.status_code == 422, response.text
    details = _err(response)["details"]
    assert any(d["field"] == field and d["code"] == code for d in details), details
    assert_matches_contract("createTransaction", 422, response)


def test_zero_fee_on_buy_is_allowed(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    response = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "10", "fee": "0.00"})
    assert response.status_code == 201
    assert response.json()["fee"] == "0.00"
    assert response.json()["price"] == "10.00"


# ----------------------------------------------------------------- khóa gửi lại
def test_same_key_same_body_replays_without_new_row(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    body = {"type": "deposit", "trade_date": "2026-10-13", "amount": "1000.00"}
    first = _post(client, portfolio, token, body, key="khoa-thu-nghiem-01")
    assert first.status_code == 201
    assert "idempotent-replayed" not in {k.lower() for k in first.headers}
    second = _post(client, portfolio, token, body, key="khoa-thu-nghiem-01")
    assert second.status_code == 201
    assert second.headers["Idempotent-Replayed"] == "true"
    assert second.json() == first.json()
    assert_matches_contract("createTransaction", 201, second)
    assert client.get(_path(portfolio, "/transactions")).json()["total"] == 1


def test_same_key_different_body_is_409(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    first = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-10-13", "amount": "10.00"}, key="khoa-thu-nghiem-02")
    assert first.status_code == 201
    other = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-10-13", "amount": "11.00"}, key="khoa-thu-nghiem-02")
    assert other.status_code == 409
    assert _err(other)["code"] == "idempotency_key_reused"
    assert_matches_contract("createTransaction", 409, other)


def test_numeric_string_forms_are_different_contents(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    one = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "10"}, key="khoa-thu-nghiem-03")
    assert one.status_code == 201
    other = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "10.00"}, key="khoa-thu-nghiem-03")
    assert other.status_code == 409 and _err(other)["code"] == "idempotency_key_reused"


def test_rejected_request_does_not_consume_key(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    poor = _post(client, portfolio, token, {"type": "withdrawal", "trade_date": "2026-10-13", "amount": "5.00"}, key="khoa-thu-nghiem-04")
    assert poor.status_code == 409
    later = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-10-13", "amount": "5.00"}, key="khoa-thu-nghiem-04")
    assert later.status_code == 201
    assert "Idempotent-Replayed" not in later.headers


def test_key_scope_is_per_portfolio(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = client_a
    first = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-10-13", "amount": "5.00"}, key="khoa-thu-nghiem-05")
    assert first.status_code == 201
    created = client.post("/api/v1/portfolios", json={"name": "Danh mục hai"}, headers=csrf_headers(token))
    other_pid = str(created.json()["id"])
    second = _post(client, other_pid, token, {"type": "deposit", "trade_date": "2026-10-13", "amount": "5.00"}, key="khoa-thu-nghiem-05")
    assert second.status_code == 201
    assert "Idempotent-Replayed" not in second.headers


@pytest.mark.parametrize("key", ["ngan", "x" * 65, "khoa co khoang trang", "khoa/sai/ky/tu"])
def test_malformed_idempotency_key_is_422(client_a: tuple[TestClient, str], portfolio: str, key: str) -> None:
    client, token = client_a
    response = _post(client, portfolio, token, {"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00"}, key=key)
    assert response.status_code == 422
    assert _detail(response)["field"] == "Idempotency-Key"
    assert _detail(response)["code"] == "invalid_format"


# ----------------------------------------------------------------- đồng thời trên PostgreSQL
def test_twenty_parallel_writes_get_unique_gapless_sequences(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], portfolio: str
) -> None:
    _client, token = client_a
    clients = []
    for _ in range(20):
        extra = new_client()
        clients.append((extra, _login_token(extra, EMAIL_A, PASSWORD_A)))

    def write(index: int) -> Any:
        extra, extra_token = clients[index]
        return _post(extra, portfolio, extra_token, {"type": "deposit", "trade_date": "2026-10-13", "amount": f"{index + 1}.00"})

    with ThreadPoolExecutor(max_workers=20) as pool:
        responses = list(pool.map(write, range(20)))
    assert all(r.status_code == 201 for r in responses), [r.text for r in responses if r.status_code != 201]
    sequences = sorted(r.json()["sequence"] for r in responses)
    assert sequences == list(range(1, 21))


def test_parallel_buys_with_cash_for_one_only_one_succeeds(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    clients = []
    for _ in range(2):
        extra = new_client()
        clients.append((extra, _login_token(extra, EMAIL_A, PASSWORD_A)))
    body = {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "1", "price": "60.00"}

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda c: _post(c[0], portfolio, c[1], body), clients))
    statuses = sorted(r.status_code for r in responses)
    assert statuses == [201, 409]
    loser = next(r for r in responses if r.status_code == 409)
    assert _err(loser)["code"] == "insufficient_cash"
    assert client.get(_path(portfolio, "/transactions")).json()["total"] == 2


def test_parallel_same_key_writes_one_row(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], portfolio: str, db_session: Session
) -> None:
    clients = []
    for _ in range(2):
        extra = new_client()
        clients.append((extra, _login_token(extra, EMAIL_A, PASSWORD_A)))
    body = {"type": "deposit", "trade_date": "2026-10-13", "amount": "250.00"}

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda c: _post(c[0], portfolio, c[1], body, key="khoa-song-song-01"), clients))
    assert [r.status_code for r in responses] == [201, 201]
    assert sorted(r.headers.get("Idempotent-Replayed", "false") for r in responses) == ["false", "true"]
    assert responses[0].json()["id"] == responses[1].json()["id"]
    rows = db_session.execute(text("select count(*) from transactions where idempotency_key = 'khoa-song-song-01'")).scalar_one()
    assert rows == 1


# ----------------------------------------------------------------- phân trang, nắm giữ, danh mục
def test_transaction_listing_pagination_and_bounds(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    for day in ("2026-10-13", "2026-10-14", "2026-10-15"):
        _deposit(client, portfolio, token, day, "1.00")
    page = client.get(_path(portfolio, "/transactions"), params={"limit": 2, "offset": 2}).json()
    assert page["total"] == 3 and page["limit"] == 2 and page["offset"] == 2
    assert [item["trade_date"] for item in page["items"]] == ["2026-10-15"]
    assert_matches_contract("listTransactions", 200, client.get(_path(portfolio, "/transactions")))
    for params, field, code in [
        ({"limit": 0}, "limit", "out_of_range"),
        ({"limit": 501}, "limit", "out_of_range"),
        ({"offset": -1}, "offset", "out_of_range"),
    ]:
        response = client.get(_path(portfolio, "/transactions"), params=params)
        assert response.status_code == 422
        assert _detail(response)["field"] == field and _detail(response)["code"] == code


def test_holdings_empty_portfolio_and_as_of_rules(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    empty = _holdings(client, portfolio, "2026-10-16").json()
    assert empty == {
        "portfolio_id": portfolio,
        "currency": "USD",
        "as_of": "2026-10-16",
        "cash": "0.00",
        "realized_pnl": "0.00",
        "positions": [],
    }
    assert_matches_contract("getHoldings", 200, _holdings(client, portfolio))
    future = _holdings(client, portfolio, "2026-11-17")
    assert future.status_code == 422 and _detail(future)["code"] == "in_future" and _detail(future)["field"] == "as_of"
    early = _holdings(client, portfolio, "2014-12-31")
    assert early.status_code == 422 and _detail(early)["code"] == "out_of_range"
    malformed = _holdings(client, portfolio, "2026-02-30")
    assert malformed.status_code == 422 and _detail(malformed)["code"] == "invalid_format"
    assert_matches_contract("getHoldings", 422, future)


def test_holdings_before_first_deposit_is_zero(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "500.00")
    body = _holdings(client, portfolio, "2026-10-12").json()
    assert body["cash"] == "0.00" and body["positions"] == []


def test_transaction_count_follows_writes(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    assert client.get(_path(portfolio)).json()["transaction_count"] == 0
    _deposit(client, portfolio, token, "2026-10-13", "1.00")
    _deposit(client, portfolio, token, "2026-10-14", "1.00")
    assert client.get(_path(portfolio)).json()["transaction_count"] == 2
    listed = client.get("/api/v1/portfolios").json()["items"]
    assert [item["transaction_count"] for item in listed] == [2]


def test_audit_entry_records_type_and_sequence_without_amount(
    client_a: tuple[TestClient, str], portfolio: str, db_session: Session
) -> None:
    client, token = client_a
    response = _deposit(client, portfolio, token, "2026-10-13", "7777.77")
    row = db_session.execute(
        text("select action, entity_id, details::text from audit_logs where action = 'transaction.created'")
    ).one()
    assert row[0] == "transaction.created"
    assert row[1] == response.json()["id"]
    assert "7777" not in row[2]
    assert '"sequence": 1' in row[2] or '"sequence":1' in row[2]


# ----------------------------------------------------------------- chèn lùi ngày gây âm trong sổ
def test_backdated_sell_quantity_violation_points_to_later_sell(
    client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-13", "symbol": "DEMO", "quantity": "5", "price": "100.00"})
    later_sell = _post(client, portfolio, token, {"type": "sell", "trade_date": "2026-10-15", "symbol": "DEMO", "quantity": "5", "price": "120.00"})
    assert later_sell.status_code == 201
    rejected = _post(client, portfolio, token, {"type": "sell", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "1", "price": "110.00"})
    assert rejected.status_code == 409
    detail = _detail(rejected)
    assert detail["field"] == "quantity"
    assert detail["code"] == "insufficient_quantity"
    assert detail["transaction_id"] == later_sell.json()["id"]
    assert detail["trade_date"] == "2026-10-15"
    assert detail["shortfall"] == "1"


def test_clock_fixture_is_the_only_now_source(client_a: tuple[TestClient, str], portfolio: str, clock: FakeClock) -> None:
    client, token = client_a
    assert clock.now.date().isoformat() == TODAY_IN_TESTS
    assert _deposit(client, portfolio, token, TODAY_IN_TESTS, "1.00").status_code == 201


# ----------------------------------------------------------------- nạp danh mục bằng lệnh CLI
def test_seed_assets_cli_is_idempotent(
    pg_schema: tuple[Engine, str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, "session_factory_for", lambda url: factory)

    class _Settings:
        def require_database_url(self) -> str:
            return "postgresql+psycopg://unused"

    monkeypatch.setattr(cli, "get_settings", lambda: _Settings())
    assert cli.main(["seed-assets", "--file", str(CATALOG)]) == 0
    assert cli.main(["seed-assets", "--file", str(CATALOG)]) == 0
    out = capsys.readouterr().out
    assert out.count("Đã nạp") == 2
    with engine.connect() as conn:
        count = conn.execute(text("select count(*) from assets")).scalar_one()
    assert count == len(load_seed_file(CATALOG))


def test_seed_assets_rejects_lowercase_symbol_without_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "xau.json"
    bad.write_text(
        '{"assets": [{"symbol": "abc", "name": "x", "asset_type": "stock", "sector": null, "currency": "USD", "exchange": "X"}]}',
        encoding="utf-8",
    )
    assert cli.main(["seed-assets", "--file", str(bad)]) == 1
    assert "viết hoa" in capsys.readouterr().err



MAU_GIAO_DICH = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau" / "giao-dich.json"
COMPARED_BODY_FIELDS = ("sequence", "trade_date", "type", "symbol", "quantity", "price", "amount", "fee", "note")


def test_mau_giao_dich_scenario_matches_the_real_app(client_a: tuple[TestClient, str], portfolio: str) -> None:
    """Chạy đúng kịch bản của mau/giao-dich.json trên app thật. Mỗi ví dụ: mã HTTP, mã lỗi, field và số liệu khớp.

    Id, thời điểm tạo và request_id không so sánh vì mau dùng giá trị cố định, còn app sinh giá trị mới.
    """
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    examples = json.loads(MAU_GIAO_DICH.read_text(encoding="utf-8"))["examples"]
    first_body: dict[str, Any] = {}
    real_buy_id = ""

    for example in examples:
        key = example.get("headers", {}).get("Idempotency-Key")
        headers = csrf_headers(token) | ({"Idempotency-Key": key} if key else {})
        response = client.post(_path(portfolio, "/transactions"), json=example["request"], headers=headers)
        label = example["name"]
        assert response.status_code == example["status"], (label, response.text)
        assert_matches_contract("createTransaction", example["status"], response)

        if example["status"] == 201:
            body = response.json()
            if example.get("headers", {}).get("Idempotent-Replayed") == "true":
                assert response.headers.get("Idempotent-Replayed") == "true", label
                assert body == first_body, label
                continue
            assert "Idempotent-Replayed" not in response.headers, label
            for field in COMPARED_BODY_FIELDS:
                assert body[field] == example["response"][field], (label, field)
            if not first_body:
                first_body = body
                real_buy_id = body["id"] if body["type"] == "buy" else ""
            continue

        expected = example["response"]["error"]
        got = _err(response)
        assert got["code"] == expected["code"], label
        assert [(d["field"], d["code"]) for d in got["details"]] == [(d["field"], d["code"]) for d in expected["details"]], label
        for got_detail, want in zip(got["details"], expected["details"]):
            for field in ("sequence", "trade_date", "shortfall"):
                if field in want:
                    assert got_detail[field] == want[field], (label, field)
            if "transaction_id" in want:
                if want["transaction_id"] is None:
                    assert got_detail["transaction_id"] is None, label
                else:
                    assert got_detail["transaction_id"] == real_buy_id, label


def test_offset_upper_bound_is_100000000(client_a: tuple[TestClient, str], portfolio: str) -> None:
    """QA-T03: offset tối đa 100000000. Vượt thì 422 validation_error, field offset, code out_of_range."""
    client, _ = client_a
    for offset, status in [(10**20, 422), (10**8 + 1, 422), (10**8, 200)]:
        response = client.get(_path(portfolio, "/transactions"), params={"offset": offset})
        assert response.status_code == status, (offset, response.text)
        if status == 422:
            assert _err(response)["code"] == "validation_error"
            assert _detail(response)["field"] == "offset" and _detail(response)["code"] == "out_of_range"
        else:
            assert response.json()["items"] == [] and response.json()["offset"] == 10**8


def test_buy_on_leap_day_after_clock_moves_forward(
    client_a: tuple[TestClient, str], portfolio: str, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """QA-T04: đồng hồ 2026-10-20 dựng lịch, rồi 2028-03-01 trong cùng tiến trình. Mua ngày 2028-02-29 phải 201."""
    monkeypatch.setattr(calendar_module, "_cache", None)  # lịch phải được dựng theo đồng hồ 2026 trước
    client, token = client_a
    clock.now = datetime(2026, 10, 20, 9, 0, tzinfo=UTC)
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    first = _post(client, portfolio, token, {"type": "buy", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "1", "price": "100.00"})
    assert first.status_code == 201, first.text
    clock.now = datetime(2028, 3, 1, 9, 0, tzinfo=UTC)
    token = _login_token(client, EMAIL_A, PASSWORD_A)  # phiên cũ đã hết hạn theo đồng hồ mới
    leap = _post(client, portfolio, token, {"type": "buy", "trade_date": "2028-02-29", "symbol": "DEMO", "quantity": "1", "price": "100.00"})
    assert leap.status_code == 201, leap.text
    assert_matches_contract("createTransaction", 201, leap)
