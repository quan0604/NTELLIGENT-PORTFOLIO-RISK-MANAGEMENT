"""E2-A trên PostgreSQL: phân bổ theo sàn (dimension=exchange) và theo tiền tệ niêm yết (dimension=currency).

Đáp án tính tay (dữ liệu mô phỏng, ngày 02/11/2026, một ngày giá D1 duy nhất):
- Danh mục VND đa tiền (đường v2): nạp 200.000.000 VND; đổi 25.400.000 VND lấy 1.000 USD (25400); mua 100 ABC
  (XSTC, VND, 10.000), 100 DEF (HSTC, VND, 1.000), 5 XYZ (XNYS, USD, 100). Tiền VND 173.500.000; USD 500 (=12.700.000 VND).
  Vị thế: ABC 1.000.000, DEF 100.000, XYZ 12.700.000. NAV 200.000.000.
  Sàn: XNYS 6,35%, XSTC 0,50%, HSTC 0,05%. Tiền tệ: USD 6,35%, VND 0,55%. Tiền mặt 93,10%. Tổng 100,00%.
- Danh mục USD thường (đường v1): nạp 10.000 USD; mua 10 AAA (XNYS, 100), 5 BBB (ARCX, 50). Giá D1: AAA 100, BBB 50.
  NAV 10.000: XNYS 1.000 (10,00%), ARCX 250 (2,50%), tiền 8.750 (87,50%). Tiền tệ USD 1.250 (12,50%).
- Thiếu giá: danh mục VND gồm ABC và QQQ (ARCX, USD, không có giá lần nào): nhóm ARCX và USD là null, không điền 0.
  Danh mục USD gồm AAA và CCC (XNYS, không có giá): nhóm XNYS là null.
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

EMAIL = "e2a.allocation@example.com"
D1 = "2026-11-02"
CALENDAR_DAYS = ("2026-11-02", "2026-11-03", "2026-11-04")


@pytest.fixture
def world(db_session: Session) -> Session:
    for calendar in ("XNYS", "XSTC", "HSTC"):
        for day in CALENDAR_DAYS:
            db_session.execute(
                text(
                    "INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES (:c, :d, false)"
                    " ON CONFLICT DO NOTHING"
                ),
                {"c": calendar, "d": date.fromisoformat(day)},
            )
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
            " ('ABC', 'Demo ABC', 'stock', 'VND', 'XSTC', true, 1, 'Công nghệ'),"
            " ('DEF', 'Demo DEF', 'stock', 'VND', 'HSTC', true, 1, NULL),"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1, 'Tài chính'),"
            " ('QQQ', 'Demo QQQ', 'etf', 'USD', 'ARCX', true, 1, NULL),"
            " ('AAA', 'Demo AAA', 'stock', 'USD', 'XNYS', true, 1, 'Công nghệ'),"
            " ('BBB', 'Demo BBB', 'etf', 'USD', 'ARCX', true, 1, NULL),"
            " ('CCC', 'Demo CCC', 'stock', 'USD', 'XNYS', true, 1, NULL)"
        )
    )
    # Giá chỉ có ngày D1. QQQ và CCC không có giá nào (ca thiếu giá).
    for symbol, close in (("ABC", "10000"), ("DEF", "1000"), ("XYZ", "100"), ("AAA", "100"), ("BBB", "50")):
        db_session.execute(
            text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated)"
                " SELECT id, :d, :c, 'fixture', true FROM assets WHERE symbol = :s"
            ),
            {"d": date.fromisoformat(D1), "c": close, "s": symbol},
        )
    db_session.execute(
        text("INSERT INTO fx_rates (base, quote, rate_date, rate, source, is_simulated) VALUES ('USD', 'VND', :d, 25400, 'fixture', true)"),
        {"d": date.fromisoformat(D1)},
    )
    db_session.commit()
    return db_session


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _asset_id(world: Session, symbol: str) -> str:
    return str(world.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())


def _new_portfolio(client_and_token: tuple[TestClient, str], name: str, base: str) -> str:
    client, token = client_and_token
    created = client.post("/api/v1/portfolios", json={"name": name, "base_currency": base}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _post(client_and_token: tuple[TestClient, str], pid: str, body: dict) -> None:
    client, token = client_and_token
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _allocation(client_and_token: tuple[TestClient, str], pid: str, dimension: str, as_of: str = D1):
    client, _token = client_and_token
    return client.get(f"/api/v1/portfolios/{pid}/allocation", params={"dimension": dimension, "as_of": as_of})


def _rows(body: dict) -> list[tuple[str, str | None, str | None]]:
    return [(item["key"], item["value"], item["weight"]["value"]) for item in body["items"]]


@pytest.fixture
def vnd_portfolio(client_a: tuple[TestClient, str], world: Session) -> str:
    """Đa tiền tệ (đường v2): ABC (XSTC), DEF (HSTC), XYZ (XNYS, USD)."""
    pid = _new_portfolio(client_a, "E2A VND", "VND")
    _post(client_a, pid, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "200000000"})
    _post(client_a, pid, {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD",
                          "amount": "25400000", "fx_rate": "25400"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "ABC"), "quantity": "100", "price": "10000"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "DEF"), "quantity": "100", "price": "1000"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "XYZ"), "quantity": "5", "price": "100"})
    return pid


@pytest.fixture
def vnd_missing_portfolio(client_a: tuple[TestClient, str], world: Session) -> str:
    """ABC có giá; QQQ (ARCX, USD) không có giá nào nên thiếu giá ngày D1."""
    pid = _new_portfolio(client_a, "E2A VND thiếu giá", "VND")
    _post(client_a, pid, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "10000000"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "ABC"), "quantity": "100", "price": "10000"})
    _post(client_a, pid, {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD",
                          "amount": "3048000", "fx_rate": "25400"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "QQQ"), "quantity": "2", "price": "60"})
    return pid


@pytest.fixture
def usd_portfolio(client_a: tuple[TestClient, str], world: Session) -> str:
    """Danh mục USD thường (đường v1): AAA (XNYS) và BBB (ARCX)."""
    pid = _new_portfolio(client_a, "E2A USD", "USD")
    _post(client_a, pid, {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "AAA"), "quantity": "10", "price": "100"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "BBB"), "quantity": "5", "price": "50"})
    return pid


@pytest.fixture
def usd_missing_portfolio(client_a: tuple[TestClient, str], world: Session) -> str:
    """AAA có giá; CCC (XNYS) không có giá nên nhóm XNYS thiếu giá."""
    pid = _new_portfolio(client_a, "E2A USD thiếu giá", "USD")
    _post(client_a, pid, {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "AAA"), "quantity": "10", "price": "100"})
    _post(client_a, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "CCC"), "quantity": "1", "price": "10"})
    return pid


# ----------------------------------------------------------------- đường v2 (đa tiền tệ)
def test_vnd_portfolio_exchange_groups_sum_with_cash(client_a, vnd_portfolio: str) -> None:
    response = _allocation(client_a, vnd_portfolio, "exchange")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["dimension"] == "exchange"
    assert body["nav"] == "200000000"
    assert body["data_status"] == "ok" and body["missing_prices"] == []
    assert _rows(body) == [("XNYS", "12700000", "6.35"), ("XSTC", "1000000", "0.50"), ("HSTC", "100000", "0.05")]
    assert body["cash"]["value"] == "186200000" and body["cash"]["weight"]["value"] == "93.10"
    total = sum(float(item["weight"]["value"]) for item in body["items"]) + float(body["cash"]["weight"]["value"])
    assert round(total, 2) == 100.00


def test_vnd_portfolio_currency_groups_use_listing_currency(client_a, vnd_portfolio: str) -> None:
    body = _allocation(client_a, vnd_portfolio, "currency").json()

    assert body["dimension"] == "currency"
    assert _rows(body) == [("USD", "12700000", "6.35"), ("VND", "1100000", "0.55")]
    assert body["cash"]["value"] == "186200000" and body["cash"]["weight"]["value"] == "93.10"


def test_v2_exchange_and_currency_have_the_same_shape_as_symbol(client_a, vnd_portfolio: str) -> None:
    symbol = _allocation(client_a, vnd_portfolio, "symbol").json()
    for dimension in ("exchange", "currency"):
        body = _allocation(client_a, vnd_portfolio, dimension).json()
        assert set(body) == set(symbol), dimension
        assert set(body["items"][0]) == set(symbol["items"][0]), dimension


def test_v2_missing_price_group_is_null_not_zero(client_a, vnd_missing_portfolio: str) -> None:
    body = _allocation(client_a, vnd_missing_portfolio, "exchange").json()

    assert body["data_status"] == "missing_prices"
    assert body["nav"] is None
    assert {"symbol": "QQQ", "date": D1} in [{"symbol": m["symbol"], "date": m["date"]} for m in body["missing_prices"]]
    values = {item["key"]: item["value"] for item in body["items"]}
    assert values == {"XSTC": "1000000", "ARCX": None}
    assert all(item["weight"]["value"] is None for item in body["items"])

    currency = _allocation(client_a, vnd_missing_portfolio, "currency").json()
    assert {item["key"]: item["value"] for item in currency["items"]} == {"VND": "1000000", "USD": None}


# ----------------------------------------------------------------- đường v1 (danh mục USD thường)
def test_usd_portfolio_exchange_groups_v1(client_a, usd_portfolio: str) -> None:
    response = _allocation(client_a, usd_portfolio, "exchange")

    assert response.status_code == 200, response.text
    body = response.json()
    assert "base_currency" not in body
    assert body["currency"] == "USD" and body["dimension"] == "exchange"
    assert body["nav"] == "10000.00"
    assert _rows(body) == [("XNYS", "1000.00", "10.00"), ("ARCX", "250.00", "2.50")]
    assert body["cash"]["value"] == "8750.00" and body["cash"]["weight"]["value"] == "87.50"


def test_usd_portfolio_currency_groups_v1(client_a, usd_portfolio: str) -> None:
    body = _allocation(client_a, usd_portfolio, "currency").json()

    assert body["dimension"] == "currency"
    assert _rows(body) == [("USD", "1250.00", "12.50")]
    assert body["cash"]["weight"]["value"] == "87.50"


def test_usd_missing_price_group_is_null_v1(client_a, usd_missing_portfolio: str) -> None:
    body = _allocation(client_a, usd_missing_portfolio, "exchange").json()

    assert body["data_status"] == "missing_prices"
    assert body["nav"] is None
    assert [item for item in body["missing_prices"] if item["symbol"] == "CCC"]
    assert _rows(body) == [("XNYS", None, None)]
    assert body["cash"]["value"] == "8990.00" and body["cash"]["weight"]["value"] is None


# ----------------------------------------------------------------- tham số và hợp đồng
@pytest.mark.parametrize("dimension", ["ticker", "EXCHANGE", "exchange_mic", "Currency", ""])
def test_unknown_dimension_is_still_422(client_a, vnd_portfolio: str, dimension: str) -> None:
    response = _allocation(client_a, vnd_portfolio, dimension)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["details"][0]["field"] == "dimension"


DIMENSION_MESSAGE = "Phân bổ phải là symbol, asset_type, sector, exchange hoặc currency."


@pytest.mark.parametrize("portfolio_fixture", ["usd_portfolio", "vnd_portfolio"])
def test_unknown_dimension_message_lists_all_five_on_both_engines(client_a, request, portfolio_fixture: str) -> None:
    # usd_portfolio chạy đường v1, vnd_portfolio (đa tiền tệ) chạy đường v2; cả hai dùng chung check_dimension.
    pid = request.getfixturevalue(portfolio_fixture)
    response = _allocation(client_a, pid, "ticker")

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"
    detail = response.json()["error"]["details"][0]
    assert detail["field"] == "dimension" and detail["code"] == "invalid_choice"
    assert detail["message"] == DIMENSION_MESSAGE


def test_existing_dimensions_keep_their_keys(client_a, vnd_portfolio: str) -> None:
    body = _allocation(client_a, vnd_portfolio, "symbol").json()

    assert _rows(body) == [("XYZ", "12700000", "6.35"), ("ABC", "1000000", "0.50"), ("DEF", "100000", "0.05")]


@pytest.mark.parametrize("dimension", ["exchange", "currency"])
def test_mau_v2_examples_match_live_output(new_client, db_session: Session, clock, dimension: str) -> None:
    """Ví dụ getAllocation trong mau/v2.json (kịch bản T11 mã DEMO, 15/10/2026) khớp đầu ra thật của cả hai đường."""
    import json
    import uuid

    from app.db.models import Portfolio
    from app.services import analytics_v2
    from tests.test_analytics_t11_pg import PRICES_A, World, scenario_a
    from tests.conftest import BACKEND_DIR

    examples = json.loads((BACKEND_DIR.parent / "docs" / "hop-dong" / "mau" / "v2.json").read_text(encoding="utf-8"))["examples"]
    expected = next(e for e in examples if e["name"] == f"getAllocation · dimension {dimension}")["response"]

    world = World(new_client, db_session, clock)
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    keys = ("data_status", "data_reason", "price_source", "is_simulated", "nav", "items", "cash", "missing_prices", "missing_prices_total")

    live_v1 = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension={dimension}&as_of=2026-10-15").json()
    assert {key: live_v1[key] for key in keys} == {key: expected[key] for key in keys}

    portfolio = db_session.get(Portfolio, uuid.UUID(pid))
    live_v2 = analytics_v2.allocation(db_session, portfolio=portfolio, dimension=dimension, as_of="2026-10-15", now=clock()).model_dump(mode="json")
    assert {key: live_v2[key] for key in keys} == {key: expected[key] for key in keys}
    assert live_v2["base_currency"] == expected["base_currency"] == "USD"


def test_openapi_contract_lists_exchange_and_currency_as_implemented() -> None:
    import yaml

    from tests.conftest import BACKEND_DIR

    contract = yaml.safe_load((BACKEND_DIR.parent / "docs" / "hop-dong" / "openapi.yaml").read_text(encoding="utf-8"))
    operation = contract["paths"]["/api/v1/portfolios/{portfolio_id}/allocation"]["get"]
    assert operation["operationId"] == "getAllocation"
    dimension = next(p for p in operation["parameters"] if p.get("name") == "dimension")
    assert dimension["schema"]["enum"] == ["symbol", "asset_type", "sector", "exchange", "currency"]
    assert "planned" not in operation["description"] and "planned" not in dimension["description"]
    assert "x-v2" in dimension
