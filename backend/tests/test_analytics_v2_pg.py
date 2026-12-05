"""T24 / B1 V2 trên PostgreSQL: định giá, hiệu suất, phân bổ, rủi ro theo tiền cơ sở VND (FX-1/2/3).

Kịch bản FX-3 của docs/tv3/v2/fixtures/fx3_nav_fx.json, chạy qua API thật:
- danh mục VND (đường đa tiền tệ); nạp 254000000 VND; đổi sang 10000 USD theo tỷ giá 25400;
- mua 50 XYZ giá 100 USD; giá XYZ 100 (11-02), 110 (11-03), 120 (11-11);
- tỷ giá USD/VND 25400 (11-02), 25900 (11-03), không có ngày 11-11 (quá hạn 5 ngày).

Kỳ vọng từ answers_v2.json (cases FX-3): NAV D1 254000000, NAV D2 271950000, TWR D2 7,07%, D8 missing_fx.
Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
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

from app.db.models import FxRate, PriceHistory
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "fx3.analytics@example.com"
D1, D2, D8 = "2026-11-02", "2026-11-03", "2026-11-11"


@pytest.fixture
def world(db_session: Session) -> Session:
    """Mã XYZ trên XNYS (USD), giá đóng cửa theo fixture FX-3, tỷ giá USD/VND của hai ngày đầu."""
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) VALUES"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1)"
        )
    )
    asset_id = int(db_session.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    # Giá theo mọi phiên XNYS từ 11-02 đến 11-11, để chuỗi NAV không đứt vì thiếu giá; ngày 11-11 giá 120.
    prices = [("2026-11-02", "100"), ("2026-11-03", "110"), ("2026-11-04", "110"), ("2026-11-05", "110"),
              ("2026-11-06", "110"), ("2026-11-09", "110"), ("2026-11-10", "110"), ("2026-11-11", "120")]
    for session_date, close in ((date.fromisoformat(d), c) for d, c in prices):
        db_session.add(
            PriceHistory(
                asset_id=asset_id, session_date=session_date, close=Decimal(close), source="fixture", is_simulated=True
            )
        )
    db_session.add(FxRate(base="USD", quote="VND", rate_date=date(2026, 11, 2), rate=Decimal("25400")))
    db_session.add(FxRate(base="USD", quote="VND", rate_date=date(2026, 11, 3), rate=Decimal("25900")))
    db_session.commit()
    return db_session


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _vnd_portfolio(client: TestClient, token: str) -> str:
    created = client.post(
        "/api/v1/portfolios", json={"name": "FX-3 VND", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    assert created.json()["base_currency"] == "VND"
    return str(created.json()["id"])


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


@pytest.fixture
def fx3(client_a: tuple[TestClient, str], world: Session) -> str:
    """Danh mục FX-3 đã ghi đủ ba giao dịch."""
    client, token = client_a
    pid = _vnd_portfolio(client, token)
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "254000000"})
    _post(
        client,
        pid,
        token,
        {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD", "amount": "254000000", "fx_rate": "25400"},
    )
    _post(client, pid, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"})
    return pid


def _get(client_and_token: tuple[TestClient, str], pid: str, path: str) -> Any:
    client, _token = client_and_token
    return client.get(f"/api/v1/portfolios/{pid}/{path}")


# ----------------------------------------------------------------- FX-3: NAV theo ngày, cơ sở VND
def test_valuation_d1_nav_is_254m_vnd(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "valuation?as_of=" + D1).json()
    assert body["currency"] == "VND" and body["base_currency"] == "VND"
    assert body["data_status"] == "ok" and body["data_reason"] is None
    assert body["nav"] == "254000000"
    assert body["positions_value"] == "127000000"
    assert body["cash_total_base"] == "127000000"
    assert body["cash_by_currency"] == [{"currency": "USD", "amount": "5000.00", "amount_base": "127000000"}]
    assert body["missing_fx"] == []


def test_valuation_d2_nav_and_pnl_split(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "valuation?as_of=" + D2).json()
    assert body["nav"] == "271950000"
    assert body["unrealized_pnl"] == "17950000"  # 12950000 giá + 2500000 FX vị thế + 2500000 FX tiền
    # Hai trường cấp response (V2B1-IMP-4 D2): lãi giá và lãi FX trên vị thế, không gồm tiền mặt.
    assert body["unrealized_price_gain_base"] == "12950000"
    assert body["unrealized_fx_gain_base"] == "2500000"
    # Lãi FX tiền mặt tách riêng (contract): 5000 USD × (25900 − 25400) = 2500000; không cộng vào lãi FX vị thế.
    assert body["cash_fx_gain_base"] == "2500000"
    assert body["positions"][0]["symbol"] == "XYZ" and body["positions"][0]["currency"] == "USD"
    assert body["positions"][0]["market_value"] == "142450000"
    # F2: vị thế theo tiền cơ sở VND, chuỗi số nguyên (không có phần thập phân).
    assert body["positions"][0]["cost_basis"] == "127000000"
    assert body["positions"][0]["unrealized_pnl"] == "15450000"


def test_valuation_d8_is_missing_fx_with_no_nav(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "valuation?as_of=" + D8).json()
    assert body["data_status"] == "missing_fx" and body["data_reason"] == "missing_fx"
    assert body["nav"] is None and body["cash_total_base"] is None
    assert body["cash_fx_gain_base"] is None
    assert body["unrealized_price_gain_base"] is None and body["unrealized_fx_gain_base"] is None
    assert body["missing_fx"] == [{"base": "USD", "quote": "VND", "date": D8}]


def test_valuation_gains_are_null_when_price_missing(client_a: tuple[TestClient, str], fx3: str, world: Session) -> None:
    """Thiếu giá tại ngày chốt (tỷ giá còn đủ): hai trường lãi trả null, không đoán từ giá khác ngày."""
    world.execute(text("DELETE FROM price_history WHERE session_date = :d"), {"d": date.fromisoformat(D2)})
    world.commit()
    body = _get(client_a, fx3, "valuation?as_of=" + D2).json()
    assert body["data_status"] == "missing_prices"
    assert body["missing_prices_total"] == 1
    assert body["unrealized_price_gain_base"] is None and body["unrealized_fx_gain_base"] is None
    assert body["positions"][0]["market_value"] is None
    assert body["cash_fx_gain_base"] == "2500000"  # đủ tỷ giá: 5000 USD × (25900 − 25400)


def test_allocation_cash_is_reported_when_price_missing(client_a: tuple[TestClient, str], fx3: str, world: Session) -> None:
    """6a: thiếu giá làm NAV rỗng, nhưng tiền mặt vẫn là số dư thật (5000 USD × 25900), không về 0."""
    world.execute(text("DELETE FROM price_history WHERE session_date = :d"), {"d": date.fromisoformat(D2)})
    world.commit()
    body = _get(client_a, fx3, "allocation?dimension=symbol&as_of=" + D2).json()
    assert body["nav"] is None
    assert body["cash"]["value"] == "129500000"
    assert body["cash"]["weight"]["value"] is None


def test_allocation_cash_is_null_when_fx_missing(client_a: tuple[TestClient, str], fx3: str) -> None:
    """6a: thiếu tỷ giá của tiền mặt còn số dư thì tiền mặt quy đổi là null, không đoán."""
    body = _get(client_a, fx3, "allocation?dimension=symbol&as_of=" + D8).json()
    assert body["nav"] is None
    assert body["cash"]["value"] is None
    assert body["cash"]["weight"]["value"] is None


# ----------------------------------------------------------------- CA-T24-01: lãi FX tiền mặt khi thiếu giá
def _seed_case(client: TestClient, token: str, world: Session, *, bought: str = "5") -> str:
    """Số liệu ca seed đa tiền của DO TV3: nạp 300000000 VND, đổi 25400000 VND sang 1000 USD, mua cổ phiếu giá 100."""
    pid = _vnd_portfolio(client, token)
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "300000000"})
    _post(
        client,
        pid,
        token,
        {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD", "amount": "25400000", "fx_rate": "25400"},
    )
    _post(client, pid, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": bought, "price": "100"})
    return pid


def _drop_prices(world: Session, day: str) -> None:
    world.execute(text("DELETE FROM price_history WHERE session_date = :d"), {"d": date.fromisoformat(day)})
    world.commit()


@pytest.mark.parametrize(
    ("day", "cash_total", "cash_gain"),
    [
        (D1, "287300000", "0"),  # tỷ giá ngày chốt bằng giá vốn 25400
        (D2, "287550000", "250000"),  # 500 USD × (25900 − 25400)
    ],
)
def test_cash_fx_gain_is_reported_when_price_missing(
    client_a: tuple[TestClient, str], world: Session, day: str, cash_total: str, cash_gain: str
) -> None:
    client, token = client_a
    pid = _seed_case(client, token, world)
    _drop_prices(world, day)
    body = _get(client_a, pid, "valuation?as_of=" + day).json()
    assert body["data_status"] == "missing_prices" and body["data_reason"] == "missing_prices"
    assert body["missing_fx"] == [] and body["missing_prices_total"] == 1
    assert body["cash_total_base"] == cash_total
    assert body["cash_fx_gain_base"] == cash_gain
    assert body["nav"] is None and body["unrealized_pnl"] is None
    assert body["unrealized_price_gain_base"] is None and body["unrealized_fx_gain_base"] is None


@pytest.mark.parametrize("day", [D1, D8])
def test_cash_fx_gain_is_zero_without_a_foreign_balance(
    client_a: tuple[TestClient, str], world: Session, day: str
) -> None:
    """Không còn số dư USD: lãi FX tiền mặt là 0, kể cả khi thiếu giá (D1) hoặc thiếu tỷ giá cho vị thế (D8)."""
    client, token = client_a
    pid = _seed_case(client, token, world, bought="10")
    if day == D1:
        _drop_prices(world, day)
    body = _get(client_a, pid, "valuation?as_of=" + day).json()
    assert body["data_status"] == ("missing_prices" if day == D1 else "missing_fx")
    assert body["cash_fx_gain_base"] == "0"
    assert body["nav"] is None and body["unrealized_fx_gain_base"] is None


# ----------------------------------------------------------------- hiệu suất: TWR chuỗi theo phiên
def test_performance_twr_d2_matches_fixture(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "performance?as_of=" + D2 + "&period=ALL").json()
    assert body["currency"] == "VND"
    assert body["baseline"] == {"date": D1, "nav": "254000000"}
    assert body["twr"]["value"] == "7.07"  # 0,07066929… theo fixture; hiển thị hai chữ số
    assert body["twr"]["observations"] == 1
    assert body["net_cash_flow_total"] == "254000000"


def test_performance_stops_twr_when_fx_missing(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "performance?as_of=" + D8 + "&period=ALL").json()
    assert body["twr"]["value"] is None
    assert body["twr"]["status"] == "missing_fx"
    assert body["data_status"] == "missing_fx"
    # Tỷ giá 25900 ngày 11-03 quá hạn từ 11-09 (ngày thứ sáu): đây là điểm đứt đầu tiên, khớp fx_staleness.
    assert body["twr"]["reason"] == "missing_fx"
    assert {"base": "USD", "quote": "VND", "date": "2026-11-09"} in body["missing_fx"]
    assert {"base": "USD", "quote": "VND", "date": D8} in body["missing_fx"]


# ----------------------------------------------------------------- phân bổ
def test_allocation_by_symbol_on_base_currency(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "allocation?dimension=symbol&as_of=" + D2).json()
    assert body["nav"] == "271950000"
    assert body["items"][0] == {
        "key": "XYZ",
        "label": "XYZ",
        "value": "142450000",
        "weight": {"value": "52.38", "unit": "percent"},
    }
    assert body["cash"]["value"] == "129500000"
    assert body["cash"]["weight"]["value"] == "47.62"


# ----------------------------------------------------------------- rủi ro
def test_risk_returns_concentration_on_base_currency(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "risk?as_of=" + D2 + "&period=ALL").json()
    assert body["concentration"]["largest_position_symbol"] == "XYZ"
    assert body["concentration"]["largest_position"]["value"] == "52.38"
    assert body["metrics"]["max_drawdown"]["value"] == "0.00"
    assert body["parameters"] == {"annualization_days": 252, "risk_free_rate": "0.00"}


# ----------------------------------------------------------------- đường USD v1 không đổi
def test_usd_portfolio_stays_on_v1_path(client_a: tuple[TestClient, str], world: Session) -> None:
    client, token = client_a
    created = client.post("/api/v1/portfolios", json={"name": "USD v1", "base_currency": "USD"}, headers=csrf_headers(token))
    pid = str(created.json()["id"])
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "amount": "1000.00"})
    body = _get(client_a, pid, "valuation?as_of=" + D1).json()
    # Đường v1 không có các trường đa tiền tệ.
    assert body["currency"] == "USD"
    assert "cash_by_currency" not in body
    assert "unrealized_price_gain_base" not in body and "unrealized_fx_gain_base" not in body
    assert body["nav"] == "1000.00"


# ----------------------------------------------------------------- POST /portfolios: tiền cơ sở khi tạo
def test_create_portfolio_base_currency_defaults_by_account_and_accepts_explicit(client_a: tuple[TestClient, str]) -> None:
    """D-V2-01: tài khoản chưa có danh mục thì VND; đã có danh mục v1 thì USD; lựa chọn tường minh luôn được tôn trọng."""
    client, token = client_a
    first = client.post("/api/v1/portfolios", json={"name": "Đầu tiên"}, headers=csrf_headers(token))
    assert first.status_code == 201 and first.json()["base_currency"] == "VND"
    second = client.post("/api/v1/portfolios", json={"name": "Thứ hai"}, headers=csrf_headers(token))
    assert second.status_code == 201 and second.json()["base_currency"] == "USD"
    explicit = client.post("/api/v1/portfolios", json={"name": "Tường minh", "base_currency": "VND"}, headers=csrf_headers(token))
    assert explicit.status_code == 201 and explicit.json()["base_currency"] == "VND"
    vnd = client.post("/api/v1/portfolios", json={"name": "VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert vnd.status_code == 201 and vnd.json()["base_currency"] == "VND"
    fetched = client.get(f"/api/v1/portfolios/{vnd.json()['id']}")
    assert fetched.json()["base_currency"] == "VND"


def test_create_portfolio_rejects_other_currency(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a
    response = client.post("/api/v1/portfolios", json={"name": "EUR", "base_currency": "EUR"}, headers=csrf_headers(token))
    assert response.status_code == 422


# ----------------------------------------------------------------- holdings đa tiền tệ (FX-3 tại D2)
def test_holdings_fx3_cash_and_position_on_base_currency(client_a: tuple[TestClient, str], fx3: str) -> None:
    body = _get(client_a, fx3, "holdings?as_of=" + D2).json()
    assert body["currency"] == "VND" and body["base_currency"] == "VND"
    assert body["data_status"] == "ok"
    assert body["cash_total_base"] == "129500000"  # 5000 USD × 25900
    assert body["cash_by_currency"] == [{"currency": "USD", "amount": "5000.00", "amount_base": "129500000"}]
    assert body["realized_pnl"] == "0"
    assert len(body["positions"]) == 1
    position = body["positions"][0]
    assert position["symbol"] == "XYZ" and position["currency"] == "USD"
    assert position["quantity"] == "50"
    assert position["average_cost"] == "100.00"
    assert position["cost_basis"] == "5000.00"
    assert position["market_value_base"] == "142450000"
    assert position["unrealized_price_gain_base"] == "12950000"
    assert position["unrealized_fx_gain_base"] == "2500000"
    assert position["fx_rate"] == "25900.00"
    assert position["exchange"] == "XNYS"
