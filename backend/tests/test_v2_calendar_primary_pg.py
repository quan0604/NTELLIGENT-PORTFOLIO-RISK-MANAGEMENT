"""D-T24-02 trên PostgreSQL: valuation và performance với calendar=union|primary qua API thật.

Lịch mô phỏng trong DB (không gọi nhà cung cấp):
- XSTC (HOSE, VND) mở 11-02, 11-03, 11-04. ABC giá 10000, 10100, 10200.
- HSTC (HNX, VND) mở 11-02, 11-04, 11-05 và nghỉ 11-03. DEF giá 1000 (11-02), 1050 (11-04), 1100 (11-05).
Danh mục VND: nạp 10.000.000; mua 100 ABC và 100 DEF ngày 11-02. Tiền mặt còn 8.900.000.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "calendar.primary@example.com"
D2, D3, D4, D5 = "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05"


@pytest.fixture
def world(db_session: Session) -> Session:
    for mic, days in (("XSTC", (D2, D3, D4)), ("HSTC", (D2, D4, D5))):
        for day in days:
            db_session.execute(
                text("INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES (:c, :d, false)"),
                {"c": mic, "d": date.fromisoformat(day)},
            )
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) VALUES"
            " ('ABC', 'Demo ABC', 'stock', 'VND', 'XSTC', true, 1),"
            " ('DEF', 'Demo DEF', 'stock', 'VND', 'HSTC', true, 1)"
        )
    )
    prices = {
        "ABC": {D2: "10000", D3: "10100", D4: "10200"},
        "DEF": {D2: "1000", D4: "1050", D5: "1100"},
    }
    for symbol, by_day in prices.items():
        asset_id = int(db_session.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())
        for day, close in by_day.items():
            db_session.execute(
                text(
                    "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated)"
                    " VALUES (:a, :d, :c, 'fixture', true)"
                ),
                {"a": asset_id, "d": date.fromisoformat(day), "c": close},
            )
    db_session.commit()
    return db_session


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _post(client: TestClient, pid: str, token: str, body: dict) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


@pytest.fixture
def portfolio(client_a: tuple[TestClient, str], world: Session) -> str:
    client, token = client_a
    created = client.post(
        "/api/v1/portfolios", json={"name": "Lịch primary", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    ids = {s: int(world.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": s}).scalar_one()) for s in ("ABC", "DEF")}
    _post(client, pid, token, {"type": "deposit", "trade_date": D2, "currency": "VND", "amount": "10000000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": str(ids["ABC"]), "quantity": "100", "price": "10000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": str(ids["DEF"]), "quantity": "100", "price": "1000"})
    return pid


def _get(client_and_token: tuple[TestClient, str], pid: str, path: str):
    client, _token = client_and_token
    return client.get(f"/api/v1/portfolios/{pid}/{path}")


def _position(body: dict, symbol: str) -> dict:
    return next(item for item in body["positions"] if item["symbol"] == symbol)


# ----------------------------------------------------------------- union: mặc định giữ kết quả cũ
def test_default_union_keeps_numbers_and_reports_calendar(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"valuation?as_of={D2}").json()
    assert body["nav"] == "10000000"
    assert body["data_status"] == "ok"
    assert body["calendar"] == "union"
    assert body["primary_exchange"] is None
    assert body["carry_forward"] == []


def test_default_union_carries_closed_exchange_close(client_a, portfolio: str) -> None:
    """D-T24-02 (TV2, V2S-D-T24-02-UNION): HSTC nghỉ 11-03 trong khi XSTC mở thì union carry-forward DEF từ 11-02."""
    body = _get(client_a, portfolio, f"valuation?as_of={D3}").json()
    assert body["data_status"] == "ok"
    assert body["missing_prices"] == []
    assert body["carry_forward"] == [
        {"symbol": "DEF", "exchange": "HSTC", "date": D3, "price_date": D2, "close": "1000.00"}
    ]
    assert body["nav"] == "10010000"


def test_default_union_performance_keeps_union_dates(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"performance?period=ALL&as_of={D5}").json()
    assert body["calendar"] == "union"
    assert [item["date"] for item in body["series"]] == [D2, D3, D4, D5]


# ----------------------------------------------------------------- primary: 422 khi thiếu sàn chính
def test_primary_without_exchange_is_422_primary_exchange_required(client_a, portfolio: str) -> None:
    for path in (f"valuation?as_of={D3}&calendar=primary", f"performance?period=ALL&as_of={D3}&calendar=primary"):
        response = _get(client_a, portfolio, path)
        assert response.status_code == 422, path
        assert response.json()["error"]["code"] == "primary_exchange_required", path


def test_primary_unknown_exchange_is_422(client_a, portfolio: str) -> None:
    response = _get(client_a, portfolio, f"valuation?as_of={D3}&calendar=primary&primary_exchange=ZZZZ")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


# ----------------------------------------------------------------- primary: lịch và carry-forward
def test_primary_valuation_carries_closed_exchange_close(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"valuation?as_of={D3}&calendar=primary&primary_exchange=XSTC").json()
    assert body["calendar"] == "primary" and body["primary_exchange"] == "XSTC"
    assert body["as_of"] == D3
    assert body["data_status"] == "ok" and body["missing_prices"] == []
    assert body["carry_forward"] == [
        {"symbol": "DEF", "exchange": "HSTC", "date": D3, "price_date": D2, "close": "1000.00"}
    ]
    # 8.900.000 tiền + 100 × 10.100 + 100 × 1.000 (carry-forward, không phải thiếu giá)
    assert body["nav"] == "10010000"
    assert _position(body, "DEF")["market_value"] == "100000"
    assert _position(body, "DEF")["price_date"] == D2


def test_primary_valuation_open_exchange_without_close_is_missing_not_carried(
    client_a, portfolio: str, world: Session
) -> None:
    world.execute(
        text("DELETE FROM price_history WHERE asset_id = (SELECT id FROM assets WHERE symbol = 'DEF') AND session_date = :d"),
        {"d": date.fromisoformat(D4)},
    )
    world.commit()
    body = _get(client_a, portfolio, f"valuation?as_of={D4}&calendar=primary&primary_exchange=XSTC").json()
    assert body["data_status"] == "missing_prices"
    assert body["missing_prices"] == [{"symbol": "DEF", "date": D4}]
    assert body["carry_forward"] == []
    assert body["nav"] is None


def test_primary_as_of_snaps_back_to_primary_session(client_a, portfolio: str) -> None:
    """11-05 là phiên của HSTC nhưng không phải phiên của HOSE: ngày định giá lùi về 11-04."""
    body = _get(client_a, portfolio, f"valuation?as_of={D5}&calendar=primary&primary_exchange=XSTC").json()
    assert body["as_of"] == D4
    assert body["data_status"] == "ok"
    assert body["nav"] == "10025000"  # 8.900.000 + 100 × 10.200 + 100 × 1.050, DEF có giá 11-04 nên không carry
    assert body["carry_forward"] == []


def test_primary_performance_uses_primary_sessions_only(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"performance?period=ALL&as_of={D5}&calendar=primary&primary_exchange=XSTC").json()
    assert body["calendar"] == "primary" and body["primary_exchange"] == "XSTC"
    assert body["period"]["end"] == D4
    assert [item["date"] for item in body["series"]] == [D2, D3, D4]
    assert [item["nav"] for item in body["series"]] == ["10000000", "10010000", "10025000"]
    assert body["carry_forward"] == [
        {"symbol": "DEF", "exchange": "HSTC", "date": D3, "price_date": D2, "close": "1000.00"}
    ]
    assert body["missing_prices"] == []
    assert body["data_status"] == "ok"


# ----------------------------------------------------------------- primary trên danh mục USD (đường v1 trước đây)
def test_primary_request_on_usd_portfolio_reports_primary(client_a) -> None:
    client, token = client_a
    created = client.post("/api/v1/portfolios", json={"name": "USD primary", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    response = _get(client_a, pid, f"valuation?as_of={D3}&calendar=primary&primary_exchange=XNYS")
    assert response.status_code == 200, response.text
    assert response.json()["calendar"] == "primary" and response.json()["primary_exchange"] == "XNYS"


# ----------------------------------------------------------------- primary thiếu sàn: mọi trạng thái danh mục đều 422 (DO TV3, 2a)
@pytest.mark.parametrize("holdings", ["empty", "cash_only", "single_exchange"])
def test_primary_without_exchange_is_422_for_every_holding_state(client_a, world: Session, holdings: str) -> None:
    """Không suy sàn chính từ vị thế: danh mục trống, chỉ tiền mặt, hoặc chỉ có vị thế trên một sàn đều trả 422."""
    client, token = client_a
    created = client.post(
        "/api/v1/portfolios", json={"name": f"no-primary {holdings}", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    if holdings in ("cash_only", "single_exchange"):
        _post(client, pid, token, {"type": "deposit", "trade_date": D2, "currency": "VND", "amount": "10000000"})
    if holdings == "single_exchange":
        abc = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'ABC'")).scalar_one())
        _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": str(abc), "quantity": "100", "price": "10000"})
    for path in (f"valuation?as_of={D3}&calendar=primary", f"performance?period=ALL&as_of={D3}&calendar=primary"):
        response = _get((client, token), pid, path)
        assert response.status_code == 422, (holdings, path, response.text)
        assert response.json()["error"]["code"] == "primary_exchange_required", (holdings, path)
