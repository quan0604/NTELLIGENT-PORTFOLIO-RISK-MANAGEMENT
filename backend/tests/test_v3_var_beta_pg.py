"""Task 36A trên PostgreSQL: kiểm cả hai nhánh getRisk (services/risk.py cho USD và analytics_v2.risk cho VND)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analytics.risk import historical_var
from app.db.models import PriceHistory
from app.services.benchmark import seed_demo_benchmarks
from app.services.calendar import xnys_sessions_through
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, PASSWORD_B, FakeClock, TEST_ORIGIN
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "var.beta.a@example.com"
EMAIL_B = "var.beta.b@example.com"


def _sessions(count: int, *, end: date = date(2026, 11, 13)) -> list[date]:
    all_sessions = xnys_sessions_through(end, datetime(2026, 11, 16, 9, 0, tzinfo=timezone.utc))
    return all_sessions[-count:]


def _level_series(returns: list[Decimal], start_price: Decimal = Decimal("100")) -> list[Decimal]:
    levels = [start_price]
    for ret in returns:
        levels.append(levels[-1] * (Decimal("1") + ret))
    return levels


def _create_asset(db: Session, *, symbol: str, currency: str, exchange: str = "XNYS") -> int:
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


def _insert_prices(db: Session, asset_id: int, sessions: list[date], closes: list[Decimal]) -> None:
    for day, close in zip(sessions, closes, strict=True):
        db.add(PriceHistory(asset_id=asset_id, session_date=day, close=close, source="fixture", is_simulated=True))
    db.commit()


def _create_portfolio(client: TestClient, token: str, *, name: str, base_currency: str) -> str:
    resp = client.post(
        "/api/v1/portfolios",
        json={"name": name, "base_currency": base_currency},
        headers=csrf_headers(token),
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["id"])


def _buy_all(
    client: TestClient,
    token: str,
    pid: str,
    *,
    day: date,
    currency: str,
    asset_id: int,
    price: Decimal,
) -> None:
    d = day.isoformat()
    dep = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={"type": "deposit", "trade_date": d, "currency": currency, "amount": str(price)},
        headers=csrf_headers(token),
    )
    assert dep.status_code == 201, dep.text
    buy = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json={
            "type": "buy",
            "trade_date": d,
            "asset_id": str(asset_id),
            "quantity": "1",
            "price": str(price),
            "fee": "0",
        },
        headers=csrf_headers(token),
    )
    assert buy.status_code == 201, buy.text


def _setup_world(new_client: Callable[..., TestClient], db: Session, clock: FakeClock) -> tuple[TestClient, str]:
    clock.now = datetime(2026, 11, 16, 9, 0, tzinfo=timezone.utc)
    seed_market_demo(db, now=clock.now)
    seed_demo_benchmarks(db)
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    return client, token


def test_get_risk_usd_branch_var_beta_threshold_zero_var_misaligned_and_404(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    """Nhánh 1 (services/risk.py): danh mục USD qua fixture `SPX` + `USDBETA`."""
    client, token = _setup_world(new_client, db_session, clock)
    sessions = _sessions(65)  # 64 lợi suất
    bench_returns = [Decimal("0.008") if i % 2 == 0 else Decimal("-0.004") for i in range(64)]
    port_returns = [r * Decimal("2") for r in bench_returns]

    spx_id = int(db_session.execute(text("SELECT asset_id FROM benchmarks WHERE code = 'SPX'")).scalar_one())
    stock_id = _create_asset(db_session, symbol="USDBETA", currency="USD")
    _insert_prices(db_session, spx_id, sessions, _level_series(bench_returns, Decimal("1000")))
    _insert_prices(db_session, stock_id, sessions, _level_series(port_returns, Decimal("100")))

    pid = _create_portfolio(client, token, name="USD VaR Beta", base_currency="USD")
    _buy_all(client, token, pid, day=sessions[0], currency="USD", asset_id=stock_id, price=Decimal("100"))

    # Mốc 59 lợi suất (< 60) -> null insufficient_data
    day_59 = sessions[59].isoformat()
    r59 = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={day_59}")
    assert r59.status_code == 200, r59.text
    assert_matches_contract("getRisk", 200, r59)
    b59 = r59.json()
    assert b59["benchmark_code"] == "SPX"
    assert b59["metrics"]["var_95_1d"]["status"] == "insufficient_data"
    assert b59["metrics"]["var_95_1d"]["observations"] == 59
    assert b59["metrics"]["var_95_1d"]["value"] is None
    assert b59["metrics"]["beta_benchmark"]["status"] == "insufficient_data"
    assert b59["metrics"]["beta_benchmark"]["observations"] == 59

    # Mốc 60 lợi suất -> ok, beta = 2.00
    day_60 = sessions[60].isoformat()
    r60 = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={day_60}")
    assert r60.status_code == 200, r60.text
    assert_matches_contract("getRisk", 200, r60)
    b60 = r60.json()
    assert b60["benchmark_code"] == "SPX"
    assert b60["metrics"]["var_95_1d"]["status"] == "ok"
    assert b60["metrics"]["var_95_1d"]["observations"] == 60
    expected_var = historical_var(port_returns[:60])
    assert expected_var is not None
    assert Decimal(b60["metrics"]["var_95_1d"]["value"]) == expected_var.quantize(Decimal("0.000001"))
    assert b60["metrics"]["beta_benchmark"]["status"] == "ok"
    assert b60["metrics"]["beta_benchmark"]["value"] == "2.00"
    assert b60["metrics"]["beta_benchmark"]["observations"] == 60
    assert len(b60["drawdown_series"]) == 61
    assert b60["drawdown_series"][0] == {"date": sessions[0].isoformat(), "value": "0.00"}
    assert max(Decimal(p["value"]) for p in b60["drawdown_series"]) == Decimal(b60["metrics"]["max_drawdown"]["value"])
    # Giữ trường cũ
    assert b60["metrics"]["volatility"]["status"] == "ok"
    assert b60["metrics"]["sharpe"]["status"] == "ok"
    assert b60["metrics"]["max_drawdown"]["status"] == "ok"

    # Lệch ngày: xóa 10 phiên đầu của SPX -> chỉ còn 54 cặp khớp < 60 -> beta insufficient_data, VaR vẫn ok
    db_session.execute(
        text("DELETE FROM price_history WHERE asset_id = :aid AND session_date <= :cutoff"),
        {"aid": spx_id, "cutoff": sessions[10]},
    )
    db_session.commit()
    r_mis = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={day_60}")
    assert r_mis.status_code == 200
    assert_matches_contract("getRisk", 200, r_mis)
    bmis = r_mis.json()
    assert bmis["metrics"]["var_95_1d"]["status"] == "ok"
    assert bmis["metrics"]["beta_benchmark"]["status"] == "insufficient_data"
    assert bmis["metrics"]["beta_benchmark"]["observations"] < 60

    # Benchmark phương sai bằng 0 -> beta undefined / zero_variance
    db_session.execute(text("DELETE FROM price_history WHERE asset_id = :aid"), {"aid": spx_id})
    db_session.commit()
    _insert_prices(db_session, spx_id, sessions, [Decimal("1000")] * len(sessions))
    r_flat = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={day_60}")
    assert r_flat.status_code == 200
    assert_matches_contract("getRisk", 200, r_flat)
    bflat = r_flat.json()
    assert bflat["metrics"]["beta_benchmark"]["status"] == "undefined"
    assert bflat["metrics"]["beta_benchmark"]["reason"] == "zero_variance"
    assert bflat["metrics"]["beta_benchmark"]["value"] is None

    # Danh mục người khác trả 404
    other = new_client()
    register(other, EMAIL_B, PASSWORD_B, origin=TEST_ORIGIN)
    login(other, EMAIL_B, PASSWORD_B, origin=TEST_ORIGIN)
    r404 = other.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={day_60}")
    assert r404.status_code == 404


def test_get_risk_vnd_branch_via_analytics_v2(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    """Nhánh 2 (analytics_v2.risk): danh mục VND qua fixture `VNINDEX` + `VNDBETA`."""
    client, token = _setup_world(new_client, db_session, clock)
    sessions = _sessions(65)
    bench_returns = [Decimal("0.010") if i % 3 != 0 else Decimal("-0.008") for i in range(64)]
    port_returns = [r * Decimal("2") for r in bench_returns]

    vni_id = int(db_session.execute(text("SELECT asset_id FROM benchmarks WHERE code = 'VNINDEX'")).scalar_one())
    stock_id = _create_asset(db_session, symbol="VNDBETA", currency="VND")
    _insert_prices(db_session, vni_id, sessions, _level_series(bench_returns, Decimal("1200")))
    _insert_prices(db_session, stock_id, sessions, _level_series(port_returns, Decimal("50000")))

    pid = _create_portfolio(client, token, name="VND VaR Beta", base_currency="VND")
    _buy_all(client, token, pid, day=sessions[0], currency="VND", asset_id=stock_id, price=Decimal("50000"))

    as_of = sessions[-1].isoformat()
    # Kiểm tra thiếu dữ liệu trên nhánh VND (< 60 quan sát)
    day_20 = sessions[20].isoformat()
    resp_short = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={day_20}")
    assert resp_short.status_code == 200, resp_short.text
    assert_matches_contract("getRisk", 200, resp_short)
    short_body = resp_short.json()
    assert short_body["benchmark_code"] == "VNINDEX"
    assert short_body["metrics"]["var_95_1d"]["status"] == "insufficient_data"
    assert short_body["metrics"]["var_95_1d"]["value"] is None
    assert short_body["metrics"]["beta_benchmark"]["status"] == "insufficient_data"
    assert short_body["metrics"]["beta_benchmark"]["value"] is None

    resp = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={as_of}")
    assert resp.status_code == 200, resp.text
    assert_matches_contract("getRisk", 200, resp)
    body = resp.json()
    assert body["benchmark_code"] == "VNINDEX"
    assert body["metrics"]["var_95_1d"]["status"] == "ok"
    assert body["metrics"]["var_95_1d"]["observations"] == 64
    assert body["metrics"]["beta_benchmark"]["status"] == "ok"
    assert body["metrics"]["beta_benchmark"]["value"] == "2.00"
    assert body["metrics"]["beta_benchmark"]["observations"] == 64
    assert len(body["drawdown_series"]) == 65
    assert max(Decimal(p["value"]) for p in body["drawdown_series"]) == Decimal(body["metrics"]["max_drawdown"]["value"])


def test_get_risk_drawdown_series_caps_at_260_points(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    """Chuỗi dài > 260 phiên được lấy mẫu về tối đa 260 điểm."""
    client, token = _setup_world(new_client, db_session, clock)
    sessions = _sessions(280)
    returns = [Decimal("-0.02") if i % 10 == 5 else Decimal("0.004") for i in range(279)]
    stock_id = _create_asset(db_session, symbol="LONG280", currency="USD")
    _insert_prices(db_session, stock_id, sessions, _level_series(returns, Decimal("100")))

    pid = _create_portfolio(client, token, name="Long 280", base_currency="USD")
    _buy_all(client, token, pid, day=sessions[0], currency="USD", asset_id=stock_id, price=Decimal("100"))

    as_of = sessions[-1].isoformat()
    resp = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of={as_of}")
    assert resp.status_code == 200, resp.text
    assert_matches_contract("getRisk", 200, resp)
    body = resp.json()
    assert len(body["drawdown_series"]) == 260
    assert body["drawdown_series"][0]["date"] == sessions[0].isoformat()
    assert body["drawdown_series"][-1]["date"] == as_of
    assert max(Decimal(p["value"]) for p in body["drawdown_series"]) == Decimal(body["metrics"]["max_drawdown"]["value"])
