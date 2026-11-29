"""T26 / B1 API v2 trên PostgreSQL: POST /transactions với thân v2 (tiền mặt đa tiền tệ, fx_exchange, stock_dividend).

Kiểm: FX-3 chuyển đổi một lần ROUND_HALF_UP (10000 USD × 25400 = 254000000 VND); thiếu tỷ giá quá 5 ngày lịch;
số dư USD âm trả 409 với details[0].currency; danh mục của người khác trả 404; trùng mã ở hai sàn trả 422
ambiguous_symbol; phí và thuế VND theo biểu phí sàn; Idempotency-Key cho thân v2.

Dữ liệu mô phỏng (fixture). Không gọi nhà cung cấp thật. Giao dịch v2 chưa có trong openapi v1 nên không đối chiếu
contract ở đây; phản hồi v1 vẫn đối chiếu như cũ.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import FxRate
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "lan.v2.fx@example.com"
EMAIL_B = "minh.v2.fx@example.com"
DAY = "2026-10-13"  # thứ Ba: phiên XNYS và XSTC, không phải ngày nghỉ
USD_VND_RATE = "25400"


@pytest.fixture
def world(db_session: Session) -> Session:
    """Nạp demo VN, thêm mã XNYS và AAPL trùng ở XNAS, cùng tỷ giá USD/VND cho DAY."""
    seed_market_demo(db_session, now=START)
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) VALUES"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1),"
            " ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true, 1),"
            " ('AAPL', 'Apple (Nasdaq)', 'stock', 'USD', 'XNAS', true, 1)"
        )
    )
    db_session.add(FxRate(base="USD", quote="VND", rate_date=date(2026, 10, 13), rate=Decimal(USD_VND_RATE)))
    db_session.commit()
    return db_session


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str]:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    return client, token


@pytest.fixture
def pid(client_a: tuple[TestClient, str]) -> str:
    client, token = client_a
    created = client.post(
        "/api/v1/portfolios", json={"name": "Danh mục v2", "base_currency": "USD"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any], key: str | None = None) -> Any:
    headers = csrf_headers(token)
    if key is not None:
        headers["Idempotency-Key"] = key
    return client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=headers)


def _asset_id(db: Session, symbol: str, exchange: str) -> int:
    return int(
        db.execute(text("SELECT id FROM assets WHERE symbol = :s AND exchange = :e"), {"s": symbol, "e": exchange}).scalar_one()
    )


def _deposit_usd(client: TestClient, pid: str, token: str, amount: str) -> None:
    # Thân không có trường v2 nên đi đường v1 (USD mặc định).
    response = _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "amount": amount})
    assert response.status_code == 201, response.text


def _detail(response: Any, index: int = 0) -> dict[str, Any]:
    return response.json()["error"]["details"][index]


# ----------------------------------------------------------------- FX-3: quy đổi một lần, làm tròn ở biên
def test_fx_exchange_usd_to_vnd_is_source_amount_times_rate(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "10000")
    response = _post(
        client, pid, token,
        {"type": "fx_exchange", "trade_date": DAY, "fx_from": "USD", "fx_to": "VND", "amount": "10000", "fx_rate": USD_VND_RATE},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["type"] == "fx_exchange"
    assert body["currency"] == "USD"
    assert body["amount"] == "10000.00"
    assert body["fx_to"] == "VND"
    assert "fx_to_currency" not in body
    assert body["fx_to_amount"] == "254000000"
    assert body["fx_rate"] == "25400.00000000"


def test_fx_exchange_vnd_to_usd_divides_once_and_rounds_at_target(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    deposit = _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "VND", "amount": "254000000"})
    assert deposit.status_code == 201, deposit.text
    response = _post(
        client, pid, token,
        {"type": "fx_exchange", "trade_date": DAY, "fx_from": "VND", "fx_to": "USD", "amount": "254000000", "fx_rate": USD_VND_RATE},
    )
    assert response.status_code == 201, response.text
    assert response.json()["fx_to_amount"] == "10000.00"
    assert response.json()["currency"] == "VND"


def test_fx_exchange_fee_is_in_source_currency(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "10000")
    response = _post(
        client, pid, token,
        {"type": "fx_exchange", "trade_date": DAY, "fx_from": "USD", "fx_to": "VND", "amount": "1000", "fee": "5.00", "fx_rate": USD_VND_RATE},
    )
    assert response.status_code == 201, response.text
    assert response.json()["fee"] == "5.00"
    assert response.json()["fx_to_amount"] == "25400000"


# ----------------------------------------------------------------- tiền mặt đa tiền tệ và số dư âm
def test_vnd_deposit_on_usd_base_needs_rate_and_converts_at_base(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    response = _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "VND", "amount": "254000000"})
    assert response.status_code == 201, response.text
    assert response.json()["currency"] == "VND"
    assert response.json()["amount"] == "254000000"


def test_missing_fx_beyond_five_calendar_days_is_422(client_a: tuple[TestClient, str], pid: str) -> None:
    """Tỷ giá ngày 13/10. Ngày 18/10 (5 ngày) còn hợp lệ, ngày 19/10 (6 ngày) trả missing_fx khi ghi."""
    client, token = client_a
    ok = _post(client, pid, token, {"type": "deposit", "trade_date": "2026-10-18", "currency": "VND", "amount": "1000000"})
    assert ok.status_code == 201, ok.text
    late = _post(client, pid, token, {"type": "deposit", "trade_date": "2026-10-19", "currency": "VND", "amount": "1000000"})
    assert late.status_code == 422, late.text
    assert late.json()["error"]["code"] == "validation_error"
    detail = _detail(late)
    assert detail["code"] == "missing_fx"
    assert detail["field"] == "trade_date"
    assert "USD/VND" in detail["message"] or "VND/USD" in detail["message"]


def test_usd_negative_cash_is_409_with_currency_and_shortfall(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "100")
    response = _post(client, pid, token, {"type": "withdrawal", "trade_date": DAY, "currency": "USD", "amount": "150"})
    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "insufficient_cash"
    detail = error["details"][0]
    assert detail["currency"] == "USD"
    assert detail["field"] == "amount"
    assert detail["shortfall"] == "50.00"
    assert detail["sequence"] is None
    assert detail["code"] == "insufficient_cash"


def test_insufficient_quantity_names_real_symbol_not_engine_key(
    client_a: tuple[TestClient, str], pid: str, world: Session
) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "10000")
    xyz = _asset_id(world, "XYZ", "XNYS")
    bought = _post(client, pid, token, {"type": "buy", "trade_date": DAY, "asset_id": str(xyz), "quantity": "50", "price": "100"})
    assert bought.status_code == 201, bought.text
    response = _post(client, pid, token, {"type": "sell", "trade_date": DAY, "asset_id": str(xyz), "quantity": "60", "price": "100"})
    assert response.status_code == 409, response.text
    detail = _detail(response)
    assert detail["code"] == "insufficient_quantity"
    assert detail["field"] == "quantity"
    assert detail["symbol"] == "XYZ"
    assert "asset:" not in str(detail)
    assert Decimal(detail["shortfall"]) == Decimal("10")


# ----------------------------------------------------------------- mã theo asset_id và cổ tức cổ phiếu
def test_stock_dividend_adds_quantity_and_keeps_listing_currency(
    client_a: tuple[TestClient, str], pid: str, world: Session
) -> None:
    client, token = client_a
    _deposit_usd(client, pid, token, "10000")
    xyz = _asset_id(world, "XYZ", "XNYS")
    assert _post(client, pid, token, {"type": "buy", "trade_date": DAY, "asset_id": str(xyz), "quantity": "50", "price": "100"}).status_code == 201
    response = _post(client, pid, token, {"type": "stock_dividend", "trade_date": DAY, "asset_id": str(xyz), "quantity": "5"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["type"] == "stock_dividend"
    assert body["symbol"] == "XYZ"
    assert body["exchange_mic"] == "XNYS"
    assert body["currency"] == "USD"
    assert Decimal(body["quantity"]) == Decimal("5")
    assert body["fee"] == "0.00"


def test_vnd_buy_and_sell_use_fee_schedule_and_round_at_boundary(
    client_a: tuple[TestClient, str], pid: str, world: Session
) -> None:
    """Biểu phí DEMO XSTC: phí mua 0,15%, phí bán 0,15%, thuế bán 0,1%. Phí và thuế làm tròn 0 chữ số (VND)."""
    client, token = client_a
    deposit = _post(client, pid, token, {"type": "deposit", "trade_date": DAY, "currency": "VND", "amount": "100000000"})
    assert deposit.status_code == 201, deposit.text
    msa = _asset_id(world, "MSA", "XSTC")
    bought = _post(client, pid, token, {"type": "buy", "trade_date": DAY, "asset_id": str(msa), "quantity": "100", "price": "10000"})
    assert bought.status_code == 201, bought.text
    assert bought.json()["fee"] == "1500"
    assert bought.json()["currency"] == "VND"
    sold = _post(client, pid, token, {"type": "sell", "trade_date": DAY, "asset_id": str(msa), "quantity": "100", "price": "11000"})
    assert sold.status_code == 201, sold.text
    assert sold.json()["fee"] == "1650"
    assert sold.json()["tax"] == "1100"


# ----------------------------------------------------------------- quyền, hình dạng, idempotency, trùng mã
def test_other_users_portfolio_is_404_before_validation(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], pid: str
) -> None:
    other = new_client()
    token_b = register_and_login(other, EMAIL_B, PASSWORD_A)
    response = _post(other, pid, token_b, {"type": "fx_exchange", "trade_date": DAY})
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "not_found"


def test_fx_exchange_missing_rate_and_same_currency_are_422(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    missing = _post(
        client, pid, token,
        {"type": "fx_exchange", "trade_date": DAY, "fx_from": "USD", "fx_to": "VND", "amount": "10"},
    )
    assert missing.status_code == 422, missing.text
    assert _detail(missing)["field"] == "fx_rate"
    assert _detail(missing)["code"] == "required"
    same = _post(
        client, pid, token,
        {"type": "fx_exchange", "trade_date": DAY, "fx_from": "USD", "fx_to": "USD", "amount": "10", "fx_rate": "1"},
    )
    assert same.status_code == 422, same.text
    assert _detail(same)["code"] == "same_currency"


def test_v2_only_field_on_cash_type_is_not_allowed(client_a: tuple[TestClient, str], pid: str, world: Session) -> None:
    client, token = client_a
    response = _post(
        client, pid, token,
        {"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "1", "asset_id": str(_asset_id(world, "XYZ", "XNYS"))},
    )
    assert response.status_code == 422, response.text
    assert any(d["field"] == "asset_id" and d["code"] == "not_allowed" for d in response.json()["error"]["details"])


def test_v2_same_key_same_body_replays_and_different_body_is_409(client_a: tuple[TestClient, str], pid: str) -> None:
    client, token = client_a
    body = {"type": "deposit", "trade_date": DAY, "currency": "USD", "amount": "25"}
    first = _post(client, pid, token, body, key="v2-replay-0001")
    assert first.status_code == 201, first.text
    again = _post(client, pid, token, body, key="v2-replay-0001")
    assert again.status_code == 201, again.text
    assert again.headers.get("Idempotent-Replayed") == "true"
    assert again.json()["id"] == first.json()["id"]
    other = _post(client, pid, token, {**body, "amount": "26"}, key="v2-replay-0001")
    assert other.status_code == 409, other.text
    assert other.json()["error"]["code"] == "idempotency_key_reused"


def test_duplicate_symbol_across_exchanges_is_422_with_candidates(client_a: tuple[TestClient, str], pid: str) -> None:
    """Đường v1 (symbol) với AAPL ở XNYS và XNAS: 422 ambiguous_symbol, mỗi sàn một chi tiết."""
    client, token = client_a
    response = _post(client, pid, token, {"type": "buy", "trade_date": DAY, "symbol": "AAPL", "quantity": "1", "price": "100"})
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "ambiguous_symbol"
    messages = sorted(item["message"] for item in error["details"])
    assert len(messages) == 2
    assert "XNAS" in messages[0] and "XNYS" in messages[1]
