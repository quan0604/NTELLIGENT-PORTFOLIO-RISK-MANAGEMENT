"""Số liệu đa tiền tệ trên PostgreSQL: giá theo tài sản và tương quan quy về tiền cơ sở.

1. Hai mã AAPL ở XNYS và XNAS có giá khác nhau; định giá đường v2 dùng đúng giá của từng sàn (không theo symbol).
2. Tương quan giữa hai mã USD được tính từ lợi suất trên giá đã quy về VND (giá × tỷ giá từng ngày). Kiểm bằng một
   phép tính độc lập trong test (statistics.correlation) trên cùng dữ liệu; khác biệt với tương quan theo giá USD
   đủ lớn để chứng minh đường đã đổi.
Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import FxRate, PriceHistory
from app.services.calendar import xnys_sessions_through
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "keys.v2@example.com"


def _asset(db: Session, symbol: str, exchange: str, currency: str = "USD") -> int:
    db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES (:s, :s, 'stock', :c, :e, true, 1)"
        ),
        {"s": symbol, "c": currency, "e": exchange},
    )
    return int(
        db.execute(text("SELECT id FROM assets WHERE symbol = :s AND exchange = :e"), {"s": symbol, "e": exchange}).scalar_one()
    )


def _price(db: Session, asset_id: int, day: date, close: str) -> None:
    db.add(PriceHistory(asset_id=asset_id, session_date=day, close=Decimal(close), source="fixture", is_simulated=True))


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], db_session: Session) -> tuple[TestClient, str, Session]:
    seed_market_demo(db_session, now=START)
    # Lịch demo không có phiên XNAS (lịch "XNAS" trống). Nasdaq theo lịch phiên NYSE; gán lại trong test để có phiên.
    db_session.execute(text("UPDATE exchanges SET calendar_id = 'XNYS' WHERE mic = 'XNAS'"))
    db_session.commit()
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A), db_session


def _vnd(client: TestClient, token: str) -> str:
    created = client.post("/api/v1/portfolios", json={"name": "Khóa tài sản", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


# ----------------------------------------------------------------- giá theo tài sản, không theo symbol
def test_same_symbol_on_two_exchanges_values_with_its_own_price(client_a: tuple[TestClient, str, Session]) -> None:
    client, token, db = client_a
    day = date(2026, 10, 13)  # phiên của cả XNYS và XNAS trong lịch demo
    nyse = _asset(db, "AAPL", "XNYS")
    nasdaq = _asset(db, "AAPL", "XNAS")
    _price(db, nyse, day, "100")
    _price(db, nasdaq, day, "200")
    db.add(FxRate(base="USD", quote="VND", rate_date=day, rate=Decimal("25400")))
    db.commit()
    pid = _vnd(client, token)
    d = day.isoformat()
    _post(client, pid, token, {"type": "deposit", "trade_date": d, "currency": "USD", "amount": "5000"})
    _post(client, pid, token, {"type": "buy", "trade_date": d, "asset_id": str(nyse), "quantity": "10", "price": "100"})
    _post(client, pid, token, {"type": "buy", "trade_date": d, "asset_id": str(nasdaq), "quantity": "5", "price": "200"})

    body = client.get(f"/api/v1/portfolios/{pid}/valuation?as_of={d}").json()
    prices = sorted(item["price"] for item in body["positions"])
    assert prices == ["100.00", "200.00"]
    market = sorted(item["market_value"] for item in body["positions"])
    assert market == ["25400000", "25400000"]


# ----------------------------------------------------------------- tương quan trên giá quy về VND
def _sessions(count: int) -> list[date]:
    """count phiên XNYS gần nhất đến 2026-11-13; đồng hồ test là 2026-11-16 nên không dùng ngày tương lai."""
    sessions = xnys_sessions_through(date(2026, 11, 13), datetime(2026, 11, 16, 9, 0))
    return sessions[-count:]


def _series(sessions: list[date]) -> tuple[list[float], list[float], list[float]]:
    """Giá USD của A và B, và tỷ giá USD/VND. Số liệu tổng hợp có xu hướng và dao động để tương quan khác 1."""
    usd_a = [100 + 1.3 * (t % 5) + 0.2 * t for t in range(len(sessions))]
    usd_b = [50 + 0.9 * ((t * 7) % 5) + 0.15 * t for t in range(len(sessions))]
    fx = [25000 + 500 * ((t % 3) - 1) + 40 * t for t in range(len(sessions))]
    return usd_a, usd_b, fx


def _returns(values: list[float]) -> list[float]:
    return [values[i] / values[i - 1] - 1 for i in range(1, len(values))]


def test_correlation_uses_returns_in_base_currency(client_a: tuple[TestClient, str, Session]) -> None:
    client, token, db = client_a
    sessions = _sessions(25)
    usd_a, usd_b, fx = _series(sessions)
    a = _asset(db, "ABC", "XNYS")
    b = _asset(db, "DEF", "XNYS")
    for i, day in enumerate(sessions):
        _price(db, a, day, f"{usd_a[i]:.4f}")
        _price(db, b, day, f"{usd_b[i]:.4f}")
        db.add(FxRate(base="USD", quote="VND", rate_date=day, rate=Decimal(f"{fx[i]:.4f}")))
    db.commit()
    pid = _vnd(client, token)
    first = sessions[0].isoformat()
    _post(client, pid, token, {"type": "deposit", "trade_date": first, "currency": "USD", "amount": "100000"})
    _post(client, pid, token, {"type": "buy", "trade_date": first, "asset_id": str(a), "quantity": "10", "price": f"{usd_a[0]:.4f}"})
    _post(client, pid, token, {"type": "buy", "trade_date": first, "asset_id": str(b), "quantity": "20", "price": f"{usd_b[0]:.4f}"})

    as_of = sessions[-1].isoformat()
    response = client.get(f"/api/v1/portfolios/{pid}/risk?as_of={as_of}&period=ALL")
    body = response.json()
    assert response.status_code == 200, response.text
    cell = body["correlation"]["matrix"][0][1]
    assert cell["status"] == "ok", cell
    got = float(cell["value"])

    base_a = [x * f for x, f in zip(usd_a, fx)]
    base_b = [x * f for x, f in zip(usd_b, fx)]
    expected_base = statistics.correlation(_returns(base_a), _returns(base_b))
    expected_usd = statistics.correlation(_returns(usd_a), _returns(usd_b))
    assert abs(expected_base - expected_usd) > 0.02, "dữ liệu phải làm khác biệt đủ lớn để kiểm chứng"
    assert math.isclose(got, expected_base, abs_tol=0.01)
    assert not math.isclose(got, expected_usd, abs_tol=0.01)
