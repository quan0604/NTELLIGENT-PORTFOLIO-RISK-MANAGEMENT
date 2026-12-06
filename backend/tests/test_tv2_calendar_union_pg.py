"""D-T24-02 trên PostgreSQL: calendar=union carry-forward khi sàn của mã nghỉ mà sàn khác trong danh mục mở.

Năm ca nghiệm thu do DO TV3 chốt (FX-3, lịch mô phỏng trong DB, không gọi nhà cung cấp):
1. Ngày 11-03: sàn của XYZ (XTUS, USD) nghỉ, XSTC mở, XYZ có close 100 ngày 11-02 → 11-03 nằm trong chuỗi NAV,
   carry_forward (date 11-03, price_date 11-02), XYZ không vào missing_prices ngày đó.
2. Ngày 11-04: XTUS mở, XYZ thiếu close → missing_prices đúng XYZ/11-04, không dùng lại close 11-02.
3. Hai sàn đều có vị thế, ngày chỉ một sàn mở: union gồm ngày đó và carry mã của sàn nghỉ; primary = sàn thứ nhất
   (HSTC, nghỉ 11-03) loại ngày đó khỏi chuỗi định giá.
4. Sàn nghỉ và chưa có close trước ngày định giá: giá vẫn thiếu, không lấy giá tương lai, không điền 0.
5. Bỏ tham số calendar và calendar=union trên cùng dữ liệu: cùng kết quả.

Ánh xạ vai trò: XNYS trong ca của DO TV3 là sàn USD nghỉ ngày 11-03. Lịch XNYS trong code là lịch thư viện (không đọc
từ bảng trading_calendars), nên ca này dùng sàn USD mô phỏng XTUS với lịch trong DB để có ngày nghỉ.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Portfolio
from app.services import analytics as analytics_service
from app.services import analytics_v2
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "calendar.union@example.com"
D2, D3, D4, D5 = "2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05"

# Lịch trong DB: XSTC mở cả bốn ngày; HSTC và XTUS nghỉ 11-03.
CALENDARS = {"XSTC": (D2, D3, D4, D5), "HSTC": (D2, D4, D5), "XTUS": (D2, D4, D5)}


@pytest.fixture
def world(db_session: Session) -> Session:
    db_session.execute(
        text(
            "INSERT INTO exchanges (mic, name, country, timezone, currency, calendar_id, close_time, default_lot_size,"
            " is_legacy_placeholder, is_simulated)"
            " VALUES ('XTUS', 'Sàn USD mô phỏng (vai XNYS)', 'US', 'America/New_York', 'USD', 'XTUS', '16:00', 1, false, true)"
        )
    )
    for mic, days in CALENDARS.items():
        for day in days:
            db_session.execute(
                text("INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES (:c, :d, false)"),
                {"c": mic, "d": date.fromisoformat(day)},
            )
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) VALUES"
            " ('ABC', 'Demo ABC', 'stock', 'VND', 'XSTC', true, 1),"
            " ('DEF', 'Demo DEF', 'stock', 'VND', 'HSTC', true, 1),"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XTUS', true, 1),"
            " ('QQQ', 'Demo QQQ', 'stock', 'USD', 'XTUS', true, 1)"
        )
    )
    prices = {
        "ABC": {D2: "10000", D3: "10100", D4: "10200"},
        "DEF": {D2: "1000", D4: "1050", D5: "1100"},
        # XYZ chỉ có close 11-02: 11-04 thiếu giá (ca 2), không có giá tương lai nào.
        "XYZ": {D2: "100"},
        # QQQ chỉ có giá tương lai 11-05 (ca 4): ngày 11-03 không được dùng giá này.
        "QQQ": {D5: "60"},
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
    for day, rate in ((D2, "25400"), (D3, "25900")):
        db_session.execute(
            text("INSERT INTO fx_rates (base, quote, rate_date, rate, source, is_simulated) VALUES ('USD', 'VND', :d, :r, 'fixture', true)"),
            {"d": date.fromisoformat(day), "r": rate},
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


def _asset_id(world: Session, symbol: str) -> str:
    return str(world.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())


def _new_portfolio(client_and_token: tuple[TestClient, str], name: str) -> str:
    client, token = client_and_token
    created = client.post(
        "/api/v1/portfolios", json={"name": name, "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


@pytest.fixture
def portfolio(client_a: tuple[TestClient, str], world: Session) -> str:
    """VND: 100 ABC (XSTC), 100 DEF (HSTC), 5 XYZ (XTUS, USD) mua 11-02; đổi 12.700.000 VND lấy 500 USD."""
    client, token = client_a
    pid = _new_portfolio(client_a, "Lịch union")
    _post(client, pid, token, {"type": "deposit", "trade_date": D2, "currency": "VND", "amount": "100000000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": _asset_id(world, "ABC"), "quantity": "100", "price": "10000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": _asset_id(world, "DEF"), "quantity": "100", "price": "1000"})
    _post(
        client, pid, token,
        {"type": "fx_exchange", "trade_date": D2, "fx_from": "VND", "fx_to": "USD", "amount": "12700000", "fx_rate": "25400"},
    )
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": _asset_id(world, "XYZ"), "quantity": "5", "price": "100"})
    return pid


def _get(client_and_token: tuple[TestClient, str], pid: str, path: str):
    client, _token = client_and_token
    return client.get(f"/api/v1/portfolios/{pid}/{path}")


def _position(body: dict, symbol: str) -> dict:
    return next(item for item in body["positions"] if item["symbol"] == symbol)


def _carry(body: dict, symbol: str, day: str) -> list[dict]:
    return [item for item in body["carry_forward"] if item["symbol"] == symbol and item["date"] == day]


# ----------------------------------------------------------------- ca 1: FX-3 ngày 11-03
def test_union_carries_closed_exchange_on_day_other_exchange_is_open(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"performance?period=ALL&as_of={D4}").json()
    assert body["calendar"] == "union"
    series = {item["date"]: item for item in body["series"]}
    assert D3 in series, "11-03 phải có trong chuỗi NAV: XSTC mở"
    assert series[D3]["nav"] == "100260000"
    assert _carry(body, "XYZ", D3) == [
        {"symbol": "XYZ", "exchange": "XTUS", "date": D3, "price_date": D2, "close": "100.00"}
    ]
    assert {"symbol": "XYZ", "date": D3} not in body["missing_prices"]


def test_union_valuation_on_carry_day_uses_previous_close_and_that_day_fx(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"valuation?as_of={D3}").json()
    assert body["as_of"] == D3
    assert body["data_status"] == "ok" and body["missing_prices"] == []
    assert body["nav"] == "100260000"
    xyz = _position(body, "XYZ")
    assert xyz["price"] == "100.00" and xyz["price_date"] == D2
    assert xyz["market_value"] == "12950000"  # 5 × 100 USD × 25.900: giá từ phiên trước, tỷ giá của 11-03
    assert _position(body, "DEF")["price_date"] == D2


# ----------------------------------------------------------------- ca 2: FX-3 ngày 11-04
def test_union_open_exchange_without_close_is_missing_and_not_carried(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"performance?period=ALL&as_of={D4}").json()
    assert {"symbol": "XYZ", "date": D4} in body["missing_prices"]
    assert body["data_status"] == "missing_prices"
    assert _carry(body, "XYZ", D4) == [], "không dùng lại close 11-02 cho ngày 11-04"
    assert all(item["date"] != D4 for item in body["carry_forward"])

    valuation = _get(client_a, portfolio, f"valuation?as_of={D4}").json()
    assert _position(valuation, "XYZ")["price"] is None
    assert valuation["nav"] is None


# ----------------------------------------------------------------- ca 3: hai sàn, một sàn mở
def test_union_keeps_day_when_one_exchange_is_open_and_carries_the_closed_one(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"performance?period=ALL&as_of={D4}").json()
    assert [item["date"] for item in body["series"]] == [D2, D3, D4]
    assert _carry(body, "DEF", D3) == [
        {"symbol": "DEF", "exchange": "HSTC", "date": D3, "price_date": D2, "close": "1000.00"}
    ]


def test_primary_first_exchange_drops_day_it_is_closed_from_valuation_series(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"performance?period=ALL&as_of={D4}&calendar=primary&primary_exchange=HSTC").json()
    assert body["calendar"] == "primary" and body["primary_exchange"] == "HSTC"
    assert [item["date"] for item in body["series"]] == [D2, D4]


# ----------------------------------------------------------------- ca 4: sàn nghỉ, chưa có close trước
def test_closed_exchange_without_earlier_close_stays_missing_and_is_not_zero(
    client_a, world: Session
) -> None:
    pid = _new_portfolio(client_a, "Không có close trước")
    client, token = client_a
    _post(client, pid, token, {"type": "deposit", "trade_date": D2, "currency": "USD", "amount": "1000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": _asset_id(world, "QQQ"), "quantity": "10", "price": "50"})

    body = _get(client_a, pid, f"valuation?as_of={D3}").json()
    assert body["data_status"] == "missing_prices"
    assert {"symbol": "QQQ", "date": D3} in body["missing_prices"]
    assert _carry(body, "QQQ", D3) == []
    qqq = _position(body, "QQQ")
    assert qqq["price"] is None and qqq["market_value"] is None
    assert body["nav"] is None


# ----------------------------------------------------------------- ca 5: bỏ tham số và calendar=union giống nhau
@pytest.mark.parametrize("path", [f"valuation?as_of={D4}", f"performance?period=ALL&as_of={D4}"])
def test_omitted_calendar_equals_calendar_union(client_a, portfolio: str, path: str) -> None:
    omitted = _get(client_a, portfolio, path)
    explicit = _get(client_a, portfolio, f"{path}&calendar=union")
    assert omitted.status_code == explicit.status_code == 200
    assert omitted.json() == explicit.json()


def test_report_period_starting_on_a_holiday_of_the_held_exchange(
    client_a: tuple[TestClient, str], world: Session
) -> None:
    """Kỳ tự chọn bắt đầu 11-03 (XNYS mở, HSTC nghỉ): mốc TWR là cuối ngày 11-03, giá carry, cùng "NAV đầu kỳ".

    Nạp 1.000.000, mua 100 DEF giá 1.000 ngày 11-02; close 11-04 là 1.050.
    """
    pid = _new_portfolio(client_a, "Chỉ HSTC")
    client, token = client_a
    _post(client, pid, token, {"type": "deposit", "trade_date": D2, "currency": "VND", "amount": "1000000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D2, "asset_id": _asset_id(world, "DEF"), "quantity": "100", "price": "1000"})
    start = _get(client_a, pid, f"valuation?as_of={D3}").json()
    end = _get(client_a, pid, f"valuation?as_of={D4}").json()
    expected = analytics_service.percent_or_none((Decimal(end["nav"]) - Decimal(start["nav"])) / Decimal(start["nav"]))

    world.expire_all()
    result = analytics_v2.performance(
        world, portfolio=world.get(Portfolio, uuid.UUID(pid)), period="ALL", as_of=D4, now=START,
        since=date.fromisoformat(D3),
    )

    assert (result.period.start, result.series[0].date) == (date.fromisoformat(D3), date.fromisoformat(D3))
    assert result.series[0].nav == start["nav"]
    assert (result.twr.status, result.twr.value, result.twr.observations) == ("ok", expected, 1)
