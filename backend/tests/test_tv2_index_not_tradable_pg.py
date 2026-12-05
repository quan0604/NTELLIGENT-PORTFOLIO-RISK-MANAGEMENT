"""V2S-F · tài sản `asset_type = index` chỉ dùng làm chỉ số tham chiếu, không ghi được giao dịch.

Kiến trúc v2 (Ke_hoach_v2/01, bảng assets). Kiểm đủ bốn đường ghi: giao dịch v1 theo mã, giao dịch v2 theo
asset_id, nhập sao kê, lệnh giấy. Mỗi đường có đối chứng là cổ phiếu vẫn ghi được. Dữ liệu mô phỏng.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.imports import seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START, FakeClock
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

DAY = "2026-11-13"
HEADER = "external_id,trade_date,type,symbol,exchange,quantity,price,amount,fee,tax,currency,note"


def _asset(db: Session, symbol: str, asset_type: str, currency: str, exchange: str) -> int:
    asset_id = db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES (:s, :s, :t, :c, :e, true, 1) RETURNING id"
        ),
        {"s": symbol, "t": asset_type, "c": currency, "e": exchange},
    ).scalar_one()
    db.commit()
    return int(asset_id)


@pytest.fixture
def world(new_client: Callable[..., TestClient], clock: FakeClock, db_session: Session) -> dict[str, Any]:
    seed_market_demo(db_session, now=START)
    seed_import_templates(db_session)
    ids = {
        "vn_index": _asset(db_session, "IDXVN", "index", "VND", "XSTC"),
        "vn_stock": _asset(db_session, "STKVN", "stock", "VND", "XSTC"),
        "us_index": _asset(db_session, "IDXUS", "index", "USD", "XNYS"),
        "us_stock": _asset(db_session, "STKUS", "stock", "USD", "XNYS"),
    }
    client = new_client()
    token = register_and_login(client, "index.guard@example.com", PASSWORD_A)
    return {"client": client, "token": token, "ids": ids, "db": db_session}


def _post(world: dict[str, Any], path: str, body: dict[str, Any]) -> Any:
    return world["client"].post(path, json=body, headers=csrf_headers(world["token"]))


def _portfolio(world: dict[str, Any], currency: str) -> str:
    created = _post(world, "/api/v1/portfolios", {"name": f"P {currency}", "base_currency": currency})
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _trade_count(world: dict[str, Any]) -> int:
    world["db"].rollback()
    return int(world["db"].execute(text("select count(*) from transactions where type in ('buy','sell','dividend')")).scalar_one())


@pytest.mark.parametrize("kind", ["buy", "dividend"])
def test_v1_transaction_by_symbol_rejects_an_index(world: dict[str, Any], kind: str) -> None:
    pid = _portfolio(world, "USD")
    path = f"/api/v1/portfolios/{pid}/transactions"
    assert _post(world, path, {"type": "deposit", "trade_date": DAY, "amount": "100000"}).status_code == 201
    body: dict[str, Any] = {"type": kind, "trade_date": DAY, "symbol": "IDXUS"}
    body.update({"quantity": "1", "price": "10"} if kind == "buy" else {"amount": "5"})

    response = _post(world, path, body)

    assert response.status_code == 422, response.text
    assert [(d["field"], d["code"]) for d in response.json()["error"]["details"]] == [("symbol", "unknown_symbol")]
    assert _trade_count(world) == 0
    control = _post(world, path, {"type": "buy", "trade_date": DAY, "symbol": "STKUS", "quantity": "1", "price": "10"})
    assert control.status_code == 201, control.text


def test_v2_transaction_by_asset_id_rejects_an_index(world: dict[str, Any]) -> None:
    pid = _portfolio(world, "VND")
    path = f"/api/v1/portfolios/{pid}/transactions"
    deposit = _post(world, path, {"type": "deposit", "trade_date": DAY, "amount": "100000000", "currency": "VND"})
    assert deposit.status_code == 201, deposit.text

    def buy(asset_id: int) -> Any:
        return _post(world, path, {"type": "buy", "trade_date": DAY, "asset_id": str(asset_id), "quantity": "100", "price": "1000"})

    response = buy(world["ids"]["vn_index"])

    assert response.status_code == 422, response.text
    assert [(d["field"], d["code"]) for d in response.json()["error"]["details"]] == [("asset_id", "unknown_asset")]
    assert _trade_count(world) == 0
    control = buy(world["ids"]["vn_stock"])
    assert control.status_code == 201, control.text


def test_import_rejects_an_index_row(world: dict[str, Any]) -> None:
    pid = _portfolio(world, "VND")
    template_id = world["db"].execute(
        text("select id from import_templates where code = 'IPRM_STANDARD' and owner_user_id is null")
    ).scalar_one()
    csv = (
        f"{HEADER}\nR1,{DAY},deposit,,,,,100000000,,,VND,x\n"
        f"R2,{DAY},buy,IDXVN,XSTC,100,1000,,,,VND,x\n"
        f"R3,{DAY},buy,STKVN,XSTC,100,1000,,,,VND,x\n"
    )

    response = world["client"].post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": ("index.csv", csv.encode("utf-8"), "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(world["token"]),
    )

    assert response.status_code == 202, response.text
    body = response.json()
    # Số dòng đếm từ dòng dữ liệu đầu (R1 = 1): chỉ R2 (chỉ số) bị lỗi, cổ phiếu R3 hợp lệ.
    assert [(e["row"], e["code"]) for e in body["errors"]] == [(2, "unknown_symbol")], body


def test_paper_order_rejects_an_index(world: dict[str, Any], clock: FakeClock) -> None:
    group = _post(
        world,
        "/api/v1/paper-groups",
        {"name": "Lớp chỉ số", "start_cash": "100000000", "currency": "VND", "start_date": "2026-11-02", "end_date": "2026-12-31"},
    )
    assert group.status_code == 201, group.text
    path = f"/api/v1/portfolios/{group.json()['portfolio_id']}/paper-orders"

    response = _post(world, path, {"asset_id": str(world["ids"]["vn_index"]), "side": "buy", "quantity": "100"})

    assert response.status_code == 422, response.text
    assert [(d["field"], d["code"]) for d in response.json()["error"]["details"]] == [("asset_id", "unknown_asset")]
    world["db"].rollback()
    assert world["db"].execute(text("select count(*) from paper_orders")).scalar_one() == 0
    control = _post(world, path, {"asset_id": str(world["ids"]["vn_stock"]), "side": "buy", "quantity": "100"})
    assert control.status_code == 201, control.text
