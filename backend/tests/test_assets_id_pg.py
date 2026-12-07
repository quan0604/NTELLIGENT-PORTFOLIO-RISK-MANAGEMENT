"""DOT6 · GET /assets trả `id` (chuỗi số dương) để giao diện gửi `asset_id` cho giao dịch v2 trên PostgreSQL.

Bối cảnh: cùng một mã niêm yết ở hai sàn (AAPL ở XNYS và XNAS) không phân biệt được chỉ bằng `symbol`. Trước sửa,
GET /assets không trả `id` nên client không có `asset_id` để gửi. Sau sửa, mỗi mục có `id = str(Asset.id)`.

Kiểm:
(a) hai mục cùng mã có hai `id` khác nhau, đúng mẫu ^[1-9][0-9]{0,17}$, khớp khóa trong DB;
(b) `id` lấy từ /assets gửi được giao dịch v2 vào đúng tài sản và đúng sàn;
(c) client v1 chỉ gửi `symbol` (mã duy nhất) vẫn tạo giao dịch như cũ;
(d) `symbol` trùng ở hai sàn gửi qua v1 vẫn trả 422 ambiguous_symbol như hành vi hiện có;
(e) `q` và `asset_type` vẫn lọc đúng và mọi mục đều có `id`.

Dữ liệu tự tạo trong test (không dùng seed). Không gọi nhà cung cấp thật.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.markets import seed_xnas_calendar_demo
from tests.conftest import PASSWORD_A
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "asset.id.owner@example.com"
DAY = "2026-10-13"  # thứ Ba: phiên XNYS và XNAS, không phải ngày nghỉ
ASSET_ID_PATTERN = re.compile(r"^[1-9][0-9]{0,17}$")


@pytest.fixture
def world(db_session: Session) -> Session:
    """AAPL niêm yết ở XNYS và XNAS (cùng mã, khác sàn); XYZ chỉ ở XNYS; một ETF để kiểm bộ lọc asset_type."""
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, sector, currency, exchange, is_active, lot_size) VALUES"
            " ('AAPL', 'Apple', 'stock', 'Information Technology', 'USD', 'XNYS', true, 1),"
            " ('AAPL', 'Apple (Nasdaq)', 'stock', 'Information Technology', 'USD', 'XNAS', true, 1),"
            " ('XYZ', 'Demo XYZ', 'stock', NULL, 'USD', 'XNYS', true, 1),"
            " ('GLDX', 'Gold ETF test', 'gold_etf', NULL, 'USD', 'XNYS', true, 1)"
        )
    )
    # Lịch phiên XNAS (mô phỏng) để lệnh mua AAPL ở XNAS trong ngày DAY được chấp nhận.
    seed_xnas_calendar_demo(db_session)
    db_session.commit()
    return db_session


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str]:
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    return client, token


@pytest.fixture
def pid(client_a: tuple[TestClient, str]) -> str:
    client, token = client_a
    created = client.post(
        "/api/v1/portfolios", json={"name": "Danh mục asset id", "base_currency": "USD"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> Any:
    return client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))


def _db_asset_ids(db: Session, symbol: str) -> dict[str, int]:
    """Khóa trong DB theo sàn cho một mã."""
    rows = db.execute(text("SELECT exchange, id FROM assets WHERE symbol = :s"), {"s": symbol}).all()
    return {str(exchange): int(asset_id) for exchange, asset_id in rows}


def _assert_inline_200_matches(op_id: str, response: Any) -> None:
    """listAssets khai báo schema 200 nội tuyến (không $ref): đối chiếu bằng con trỏ JSON tới schema đó."""
    from jsonschema import Draft202012Validator

    from tests.contract import BASE, _registry, contract

    for path, item in contract()["paths"].items():
        for method, op in item.items():
            if isinstance(op, dict) and op.get("operationId") == op_id:
                pointer = f"/paths/{path.replace('~', '~0').replace('/', '~1')}/{method}/responses/200/content/application~1json/schema"
                validator = Draft202012Validator({"$ref": f"{BASE}#{pointer}"}, registry=_registry())
                errors = list(validator.iter_errors(response.json()))
                assert not errors, [e.message for e in errors]
                return
    raise KeyError(op_id)


def _listed(client: TestClient, **params: str) -> list[dict[str, Any]]:
    response = client.get("/api/v1/assets", params=params)
    assert response.status_code == 200, response.text
    return list(response.json()["items"])


def _deposit_usd(client: TestClient, pid: str, token: str, amount: str) -> None:
    # Thân không có trường v2 nên đi đường v1 (USD mặc định của danh mục).
    response = _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": amount})
    assert response.status_code == 201, response.text


# ----------------------------------------------------------------- (a) id khác nhau cho cùng mã ở hai sàn
def test_same_symbol_on_two_exchanges_gets_two_distinct_ids(client_a: tuple[TestClient, str], world: Session) -> None:
    client, _ = client_a
    items = _listed(client, q="aapl")
    assert len(items) == 2
    assert {item["exchange"] for item in items} == {"XNYS", "XNAS"}
    ids = [item["id"] for item in items]
    assert all(isinstance(value, str) and ASSET_ID_PATTERN.fullmatch(value) for value in ids), ids
    assert len(set(ids)) == 2, "hai sàn phải có hai id khác nhau"
    db_ids = _db_asset_ids(world, "AAPL")
    for item in items:
        assert int(item["id"]) == db_ids[item["exchange"]], "id phải là str(Asset.id) của đúng sàn"


def test_every_listed_item_has_id_and_matches_contract(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    response = client.get("/api/v1/assets")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert items
    for item in items:
        assert isinstance(item["id"], str) and ASSET_ID_PATTERN.fullmatch(item["id"]), item
    _assert_inline_200_matches("listAssets", response)


# ----------------------------------------------------------------- (b) id từ /assets gửi được giao dịch v2
def test_asset_id_from_listing_books_to_the_right_listing(
    client_a: tuple[TestClient, str], pid: str, world: Session
) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "100000")
    for item in _listed(client, q="aapl"):
        response = _post(
            client,
            pid,
            token,
            {"type": "buy", "trade_date": DAY, "asset_id": item["id"], "quantity": "10", "price": "100"},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["asset_id"] == item["id"]
        assert body["symbol"] == "AAPL"
        assert body["exchange_mic"] == item["exchange"], "giao dịch phải ghi đúng sàn của id đã chọn"
    # Hai lệnh đi vào hai tài sản khác nhau trong DB, không gộp vào một.
    booked = {
        row[0]: row[1]
        for row in world.execute(
            text("SELECT a.exchange, t.asset_id FROM transactions t JOIN assets a ON a.id = t.asset_id WHERE a.symbol = 'AAPL'")
        ).all()
    }
    assert booked == {exchange: asset_id for exchange, asset_id in _db_asset_ids(world, "AAPL").items()}


# ----------------------------------------------------------------- (c) v1 chỉ gửi symbol (mã duy nhất)
def test_v1_symbol_only_still_books_unique_symbol(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "10000")
    response = _post(
        client, pid, token, {"type": "buy", "trade_date": DAY, "symbol": "XYZ", "quantity": "5", "price": "100"}
    )
    assert response.status_code == 201, response.text
    assert response.json()["symbol"] == "XYZ"
    assert_matches_contract("createTransaction", 201, response)


# ----------------------------------------------------------------- (d) symbol trùng hai sàn qua v1: vẫn mơ hồ
def test_v1_symbol_on_two_exchanges_stays_ambiguous(client_a: tuple[TestClient, str], pid: str, world: Session) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "10000")
    response = _post(
        client, pid, token, {"type": "buy", "trade_date": DAY, "symbol": "AAPL", "quantity": "5", "price": "100"}
    )
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "ambiguous_symbol"
    assert sorted(detail["code"] for detail in error["details"]) == ["ambiguous_symbol", "ambiguous_symbol"]
    assert all(detail["field"] == "symbol" for detail in error["details"])
    # Chi tiết nhắc asset_id đúng của từng sàn, để người dùng chọn lại.
    db_ids = _db_asset_ids(world, "AAPL")
    for detail in error["details"]:
        exchange = "XNYS" if "XNYS" in detail["message"] else "XNAS"
        assert str(db_ids[exchange]) in detail["message"]


# ----------------------------------------------------------------- (e) q và asset_type vẫn lọc đúng
def test_filters_still_work_and_every_item_has_id(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    by_q = _listed(client, q="aapl")
    assert {item["symbol"] for item in by_q} == {"AAPL"}
    assert all("id" in item for item in by_q)

    by_type = _listed(client, asset_type="gold_etf")
    assert [item["symbol"] for item in by_type] == ["GLDX"]
    assert all("id" in item for item in by_type)

    by_both_empty = _listed(client, q="xyz", asset_type="gold_etf")
    assert by_both_empty == []
