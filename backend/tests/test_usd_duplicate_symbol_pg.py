"""V2B1-IMP-4 D1 trên PostgreSQL: danh mục USD có hai tài sản cùng symbol ở hai sàn (định danh theo asset_id).

Tái lập ca QA: danh mục USD, nạp 5000.00, mua AAPL XNYS 10 × 100 và AAPL XNAS 5 × 200 (phí 0). Trước khi sửa, các API
phân tích trả 422 duplicate_price_key và holdings gộp thành một vị thế.

Giá giữ cố định theo sàn (XNYS 100, XNAS 200) trên mọi phiên trong kỳ, nên NAV, lãi/lỗ và TWR xác định:
- cash 3000.00, tổng vị thế 2000.00, NAV 5000.00;
- mỗi vị thế: quantity 10 và 5, giá vốn 1000.00, giá bình quân 100.00 và 200.00.

Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import PriceHistory
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login
from tests.test_price_sync_pg import get_runs, post_sync, run_rows, sync_env, use_provider  # noqa: F401 - sync_env là fixture của ca đồng bộ giá

pytestmark = pytest.mark.postgres

EMAIL = "dup.symbol@example.com"
D1, D2 = "2026-11-02", "2026-11-03"
SESSIONS = ("2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10", "2026-11-11")
CLOSE = {"XNYS": "100", "XNAS": "200"}


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


@pytest.fixture
def listings(db_session: Session) -> dict[str, int]:
    """Hai tài sản AAPL ở XNYS và XNAS, mỗi mã có giá cố định trên mọi phiên. Trả về asset_id theo sàn."""
    ids: dict[str, int] = {}
    # Lịch XNAS nạp qua luồng seed chuẩn (seed_market_demo), không chèn phiên riêng trong test.
    seed_market_demo(db_session, now=START)
    for exchange in ("XNYS", "XNAS"):
        ids[exchange] = int(
            db_session.execute(
                text(
                    "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                    " VALUES ('AAPL', 'Apple', 'stock', 'USD', :x, true, 1) RETURNING id"
                ),
                {"x": exchange},
            ).scalar_one()
        )
    for exchange, asset_id in ids.items():
        for day in SESSIONS:
            db_session.add(
                PriceHistory(
                    asset_id=asset_id,
                    session_date=date.fromisoformat(day),
                    close=Decimal(CLOSE[exchange]),
                    source="fixture",
                    is_simulated=True,
                )
            )
    db_session.commit()
    return ids


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def dup_portfolio(client_a: tuple[TestClient, str], listings: dict[str, int]) -> str:
    """Danh mục USD: nạp 5000.00, mua AAPL XNYS 10 × 100 và AAPL XNAS 5 × 200, phí 0."""
    client, token = client_a
    created = client.post(
        "/api/v1/portfolios", json={"name": "USD trùng symbol", "base_currency": "USD"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    assert created.json()["base_currency"] == "USD"
    pid = str(created.json()["id"])
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "amount": "5000.00"})
    _post(
        client,
        pid,
        token,
        {"type": "buy", "trade_date": D1, "asset_id": str(listings["XNYS"]), "quantity": "10", "price": "100", "fee": "0"},
    )
    _post(
        client,
        pid,
        token,
        {"type": "buy", "trade_date": D1, "asset_id": str(listings["XNAS"]), "quantity": "5", "price": "200", "fee": "0"},
    )
    return pid


def _get(client_and_token: tuple[TestClient, str], pid: str, path: str) -> Any:
    client, _token = client_and_token
    return client.get(f"/api/v1/portfolios/{pid}/{path}")


def _by_exchange(positions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["exchange"]: item for item in positions}


# ----------------------------------------------------------------- holdings: hai vị thế, không gộp
def test_holdings_lists_one_position_per_listing(client_a: tuple[TestClient, str], dup_portfolio: str) -> None:
    response = _get(client_a, dup_portfolio, "holdings?as_of=" + D2)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["cash"] == "3000.00"
    assert len(body["positions"]) == 2
    positions = _by_exchange(body["positions"])
    assert set(positions) == {"XNYS", "XNAS"}
    assert positions["XNYS"]["symbol"] == "AAPL" and positions["XNYS"]["quantity"] == "10"
    assert positions["XNYS"]["average_cost"] == "100.00" and positions["XNYS"]["cost_basis"] == "1000.00"
    assert positions["XNAS"]["symbol"] == "AAPL" and positions["XNAS"]["quantity"] == "5"
    assert positions["XNAS"]["average_cost"] == "200.00" and positions["XNAS"]["cost_basis"] == "1000.00"


# ----------------------------------------------------------------- valuation: giá theo từng sàn
def test_valuation_prices_each_listing_and_nav(client_a: tuple[TestClient, str], dup_portfolio: str) -> None:
    response = _get(client_a, dup_portfolio, "valuation?as_of=" + D2)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data_status"] == "ok"
    assert body["cash"] == "3000.00"
    assert body["positions_value"] == "2000.00"
    assert body["nav"] == "5000.00"
    assert body["unrealized_price_gain_base"] == "0.00"
    assert body["unrealized_fx_gain_base"] == "0.00"
    market_values = sorted(item["market_value"] for item in body["positions"])
    assert market_values == ["1000.00", "1000.00"]
    assert all(item["symbol"] == "AAPL" for item in body["positions"])
    assert sorted(item["exchange"] for item in body["positions"]) == ["XNAS", "XNYS"]


# ----------------------------------------------------------------- performance: lịch sử có cả hai tài sản
def test_performance_uses_both_listings_history(client_a: tuple[TestClient, str], dup_portfolio: str) -> None:
    response = _get(client_a, dup_portfolio, "performance?as_of=" + D2 + "&period=ALL")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data_status"] == "ok"
    assert body["baseline"] == {"date": D1, "nav": "5000.00"}
    assert body["net_cash_flow_total"] == "5000.00"
    assert body["twr"]["value"] == "0.00"


# ----------------------------------------------------------------- allocation: theo symbol, giá từng sàn
def test_allocation_by_symbol_sums_listings_at_their_own_prices(client_a: tuple[TestClient, str], dup_portfolio: str) -> None:
    response = _get(client_a, dup_portfolio, "allocation?dimension=symbol&as_of=" + D2)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["nav"] == "5000.00"
    assert body["items"] == [
        {"key": "AAPL", "label": "AAPL", "value": "2000.00", "weight": {"value": "40.00", "unit": "percent"}}
    ]
    assert body["cash"]["value"] == "3000.00"


# ----------------------------------------------------------------- risk: chạy được với hai listing cùng symbol
def test_risk_runs_with_two_listings_of_one_symbol(client_a: tuple[TestClient, str], dup_portfolio: str) -> None:
    response = _get(client_a, dup_portfolio, "risk?as_of=" + D2 + "&period=ALL")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data_status"] == "ok"
    assert body["concentration"]["largest_position_symbol"] == "AAPL"
    assert body["concentration"]["largest_position"]["value"] == "40.00"


# ----------------------------------------------------------------- lịch sử sau khi bán hết một listing
def test_history_keeps_both_listings_after_full_sale_of_one(
    client_a: tuple[TestClient, str], dup_portfolio: str, listings: dict[str, int]
) -> None:
    client, token = client_a
    _post(
        client,
        dup_portfolio,
        token,
        {"type": "sell", "trade_date": D2, "asset_id": str(listings["XNAS"]), "quantity": "5", "price": "200", "fee": "0"},
    )
    now = _by_exchange(_get(client_a, dup_portfolio, "holdings?as_of=" + D2).json()["positions"])
    assert set(now) == {"XNYS"}
    assert now["XNYS"]["quantity"] == "10"

    past = _get(client_a, dup_portfolio, "valuation?as_of=" + D1).json()
    assert past["data_status"] == "ok"
    assert sorted(item["market_value"] for item in past["positions"]) == ["1000.00", "1000.00"]

    history = _get(client_a, dup_portfolio, "performance?as_of=" + D2 + "&period=ALL").json()
    assert history["data_status"] == "ok"
    assert history["twr"]["value"] == "0.00"


# ----------------------------------------------------------------- đường USD thường không đổi
def test_plain_usd_portfolio_keeps_v1_shape(client_a: tuple[TestClient, str], listings: dict[str, int]) -> None:
    client, token = client_a
    created = client.post("/api/v1/portfolios", json={"name": "USD thường", "base_currency": "USD"}, headers=csrf_headers(token))
    pid = str(created.json()["id"])
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "amount": "1000.00"})
    body = _get(client_a, pid, "valuation?as_of=" + D1).json()
    assert body["currency"] == "USD"
    assert "cash_by_currency" not in body
    assert "unrealized_price_gain_base" not in body
    assert "unrealized_fx_gain_base" not in body
    assert body["nav"] == "1000.00"


def _aaa_response() -> bytes:
    """Phản hồi nhà cung cấp cho AAA (một sàn, XNYS) trên năm phiên 2026-10-13..19 của cửa sổ đồng bộ."""
    values = [
        {"datetime": day, "close": f"{10 + index}.00"}
        for index, day in enumerate(["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16", "2026-10-19"])
    ]
    body = {"meta": {"symbol": "AAA", "interval": "1day", "exchange_timezone": "America/New_York", "exchange": "NYSE"}, "values": values}
    return json.dumps(body).encode("utf-8")


# ----------------------------------------------------------------- price sync: mã mơ hồ bị từ chối trước khi tạo lượt
def _price_rows(db: Session) -> int:
    return int(db.execute(text("SELECT count(*) FROM price_history")).scalar_one())


def test_price_sync_rejects_ambiguous_symbol_before_creating_a_run(sync_env: dict[str, Any], db_session: Session) -> None:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true, 1)"
        )
    )
    db_session.commit()
    before_runs = len(run_rows(db_session))
    before_prices = _price_rows(db_session)
    response = post_sync(sync_env, {"symbols": ["AAPL"], "start": D1, "end": D1})
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["error"]["code"] == "ambiguous_symbol"
    assert [(item["field"], item["code"]) for item in body["error"]["details"]] == [("symbols", "ambiguous_symbol")]
    assert len(run_rows(db_session)) == before_runs
    assert _price_rows(db_session) == before_prices


def test_price_sync_unique_symbol_still_runs_next_to_ambiguous_catalog(sync_env: dict[str, Any], db_session: Session) -> None:
    """Mã chỉ có một sàn vẫn đồng bộ bình thường khi danh mục có mã trùng ở sàn khác (format request không đổi)."""
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true, 1)"
        )
    )
    db_session.commit()
    use_provider(sync_env, {"AAA": _aaa_response()})
    before_runs = len(run_rows(db_session))
    accepted = post_sync(sync_env, {"symbols": ["AAA"], "start": "2026-10-13", "end": "2026-10-19"})
    assert accepted.status_code == 202, accepted.text
    assert len(run_rows(db_session)) == before_runs + 1
    assert get_runs(sync_env).json()["items"][0]["status"] == "success"


def test_price_sync_default_scope_is_refused_while_a_symbol_is_ambiguous(sync_env: dict[str, Any], db_session: Session) -> None:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true, 1)"
        )
    )
    db_session.commit()
    before_runs = len(run_rows(db_session))
    before_prices = _price_rows(db_session)
    response = post_sync(sync_env, {})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "ambiguous_symbol"
    assert len(run_rows(db_session)) == before_runs
    assert _price_rows(db_session) == before_prices


# ----------------------------------------------------------------- lịch XNAS từ luồng seed chuẩn
def test_xnas_sessions_endpoint_lists_seeded_days(client_a: tuple[TestClient, str], listings: dict[str, int]) -> None:
    client, _token = client_a
    response = client.get("/api/v1/exchanges/XNAS/sessions", params={"from": D1, "to": "2026-11-11"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["calendar_id"] == "XNAS"
    assert [item["session_date"] for item in body["items"]] == list(SESSIONS)


def test_buy_on_xnas_asset_outside_session_is_rejected(
    client_a: tuple[TestClient, str], dup_portfolio: str, listings: dict[str, int]
) -> None:
    client, token = client_a
    response = client.post(
        f"/api/v1/portfolios/{dup_portfolio}/transactions",
        json={"type": "buy", "trade_date": "2026-11-07", "asset_id": str(listings["XNAS"]), "quantity": "1", "price": "200", "fee": "0"},
        headers=csrf_headers(token),
    )
    assert response.status_code == 422, response.text
    assert [(item["field"], item["code"]) for item in response.json()["error"]["details"]] == [
        ("trade_date", "non_trading_session")
    ]


def test_xnas_calendar_seed_is_idempotent(db_session: Session) -> None:
    def xnas_rows() -> int:
        return int(
            db_session.execute(text("SELECT count(*) FROM trading_calendars WHERE calendar_id = 'XNAS'")).scalar_one()
        )

    seed_market_demo(db_session, now=START)
    db_session.commit()
    first = xnas_rows()
    assert first > 0
    seed_market_demo(db_session, now=START)
    db_session.commit()
    assert xnas_rows() == first


# ----------------------------------------------------------------- valuation: exchange phân biệt hai vị thế cùng giá trị
@pytest.fixture
def equal_listings(db_session: Session) -> dict[str, int]:
    """AAPL ở XNYS và XNAS cùng giá 100 mọi phiên, để hai vị thế có cùng quantity và market value. Chỉ sàn khác nhau."""
    seed_market_demo(db_session, now=START)
    ids: dict[str, int] = {}
    for exchange in ("XNYS", "XNAS"):
        ids[exchange] = int(
            db_session.execute(
                text(
                    "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                    " VALUES ('AAPL', 'Apple', 'stock', 'USD', :x, true, 1) RETURNING id"
                ),
                {"x": exchange},
            ).scalar_one()
        )
        for day in SESSIONS:
            db_session.add(
                PriceHistory(
                    asset_id=ids[exchange],
                    session_date=date.fromisoformat(day),
                    close=Decimal("100"),
                    source="fixture",
                    is_simulated=True,
                )
            )
    db_session.commit()
    return ids


def test_valuation_positions_carry_exchange_for_same_symbol_listings(
    client_a: tuple[TestClient, str], equal_listings: dict[str, int]
) -> None:
    client, token = client_a
    created = client.post("/api/v1/portfolios", json={"name": "Cùng giá", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "amount": "2000.00"})
    _post(
        client,
        pid,
        token,
        {"type": "buy", "trade_date": D1, "asset_id": str(equal_listings["XNYS"]), "quantity": "10", "price": "100", "fee": "0"},
    )
    _post(
        client,
        pid,
        token,
        {"type": "buy", "trade_date": D1, "asset_id": str(equal_listings["XNAS"]), "quantity": "10", "price": "100", "fee": "0"},
    )
    body = _get(client_a, pid, "valuation?as_of=" + D2).json()
    assert body["data_status"] == "ok"
    assert [(item["symbol"], item["exchange"], item["quantity"], item["market_value"]) for item in body["positions"]] == [
        ("AAPL", "XNAS", "10", "1000.00"),
        ("AAPL", "XNYS", "10", "1000.00"),
    ]
