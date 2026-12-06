"""V2B2 · FX-5 qua API trên PostgreSQL: getBenchmarkAnalytics và listBenchmarks.

Danh mục USD có một mã cổ phiếu mô phỏng. Tiền nạp đúng bằng giá mua, mua 1 đơn vị, nên giá trị danh mục bằng giá
mã và lợi suất ngày của danh mục đúng bằng chuỗi `portfolio_returns` của fixture FX-5. Chỉ số SPX (USD, cùng tiền)
có mức dựng từ `benchmark.returns`. Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import PriceHistory
from app.services.benchmark import seed_demo_benchmarks
from app.services.calendar import xnys_sessions_through
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "benchmark.fx5@example.com"
FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx5_benchmark.json"
BASE_LEVEL = Decimal("1000")
SESSIONS_NEEDED = 26  # ngày gốc + 25 lợi suất


@pytest.fixture(scope="module")
def fx5() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _sessions() -> list[date]:
    """26 phiên XNYS đầu tiên từ 2026-10-01, lấy từ cùng lịch mà analytics dùng (exchange_calendars)."""
    through = xnys_sessions_through(date(2026, 12, 31), START)
    return [day for day in through if day >= date(2026, 10, 1)][:SESSIONS_NEEDED]


def _level_series(returns: list[str]) -> list[Decimal]:
    """Mức 1000 ở ngày gốc, rồi nhân theo từng lợi suất. Có SESSIONS_NEEDED mức."""
    levels = [BASE_LEVEL]
    for item in returns:
        levels.append(levels[-1] * (Decimal("1") + Decimal(item)))
    return levels


@pytest.fixture
def fx5_market(db_session: Session, fx5: dict) -> dict[str, Any]:
    """Mã cổ phiếu mô phỏng (XNYS, USD) và chỉ số SPX, mỗi bên 26 phiên, giá theo fixture FX-5."""
    seed_market_demo(db_session, now=START)
    seed_demo_benchmarks(db_session)
    sessions = _sessions()
    assert len(sessions) == SESSIONS_NEEDED
    stock_id = int(
        db_session.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                " VALUES ('BMKFX5', 'Mã kiểm FX-5', 'stock', 'USD', 'XNYS', true, 1) RETURNING id"
            )
        ).scalar_one()
    )
    spx_id = int(db_session.execute(text("SELECT asset_id FROM benchmarks WHERE code = 'SPX'")).scalar_one())
    stock_levels = _level_series(fx5["portfolio_returns"])
    spx_levels = _level_series(fx5["benchmark"]["returns"])
    for asset_id, levels in ((stock_id, stock_levels), (spx_id, spx_levels)):
        for day, level in zip(sessions, levels):
            db_session.add(
                PriceHistory(asset_id=asset_id, session_date=day, close=level, source="fixture", is_simulated=True)
            )
    db_session.commit()
    return {"stock_id": stock_id, "sessions": sessions, "stock_levels": stock_levels}


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _portfolio(client_and_token: tuple[TestClient, str], market: dict[str, Any]) -> str:
    client, token = client_and_token
    created = client.post("/api/v1/portfolios", json={"name": "FX-5 SPX", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    day0 = market["sessions"][0].isoformat()
    _post(client, pid, token, {"type": "deposit", "trade_date": day0, "amount": "1000.00"})
    _post(
        client,
        pid,
        token,
        {
            "type": "buy",
            "trade_date": day0,
            "asset_id": str(market["stock_id"]),
            "quantity": "1",
            "price": "1000",
            "fee": "0",
        },
    )
    return pid


def test_list_benchmarks_returns_demo_indices(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    seed_market_demo(db_session, now=START)
    seed_demo_benchmarks(db_session)
    response = client.get("/api/v1/benchmarks")
    assert response.status_code == 200, response.text
    items = {item["code"]: item for item in response.json()["items"]}
    assert set(items) == {"VNINDEX", "VN30", "SPX"}
    assert items["SPX"]["currency"] == "USD" and items["VNINDEX"]["currency"] == "VND"
    assert all(item["is_simulated"] for item in items.values())


def test_fx5_benchmark_endpoint_matches_the_fixture_exactly(
    client_a: tuple[TestClient, str], fx5_market: dict[str, Any], fx5: dict
) -> None:
    client, _token = client_a
    pid = _portfolio(client_a, fx5_market)
    as_of = fx5_market["sessions"][-1].isoformat()
    response = client.get(f"/api/v1/portfolios/{pid}/benchmark", params={"code": "SPX", "period": "ALL", "as_of": as_of})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["benchmark"] == "SPX"
    assert body["base_currency"] == "USD"
    assert body["converted_currency"] is None
    assert body["observations"] == fx5["expect"]["observations"] == 25
    assert body["status"] == "ok" and body["reason"] is None
    assert body["beta"] == "1.20000000"
    assert body["alpha"] == "0.00504000"
    assert body["tracking_error"] == "0.03549648"
    assert body["information_ratio"] == "0.14198591"
    assert body["excess_return"] == "-0.00003996"
    assert body["twr_portfolio"] == "-0.00123930"
    assert body["twr_benchmark"] == "-0.00119934"
    assert body["beta_status"] == body["alpha_status"] == body["tracking_error_status"] == "ok"
    assert body["beta_reason"] is None and body["excess_return_reason"] is None
    assert len(body["series"]) == 25
    assert body["series"][0]["date"] == fx5_market["sessions"][1].isoformat()
    assert body["period"]["end"] == as_of


def test_default_code_follows_base_currency(client_a: tuple[TestClient, str], fx5_market: dict[str, Any]) -> None:
    client, _token = client_a
    pid = _portfolio(client_a, fx5_market)
    response = client.get(f"/api/v1/portfolios/{pid}/benchmark")
    assert response.status_code == 200, response.text
    assert response.json()["benchmark"] == "SPX"


def test_unknown_code_is_rejected_with_422(client_a: tuple[TestClient, str], fx5_market: dict[str, Any]) -> None:
    client, _token = client_a
    pid = _portfolio(client_a, fx5_market)
    response = client.get(f"/api/v1/portfolios/{pid}/benchmark", params={"code": "NOPE"})
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "code"


def test_other_users_portfolio_is_not_found(
    client_a: tuple[TestClient, str], fx5_market: dict[str, Any], new_client: Callable[..., TestClient]
) -> None:
    pid = _portfolio(client_a, fx5_market)
    other = new_client()
    register_and_login(other, "benchmark.other@example.com", PASSWORD_A)
    response = other.get(f"/api/v1/portfolios/{pid}/benchmark")
    assert response.status_code == 404, response.text


def test_seed_demo_benchmarks_is_idempotent(db_session: Session) -> None:
    seed_market_demo(db_session, now=START)
    first = seed_demo_benchmarks(db_session)
    second = seed_demo_benchmarks(db_session)
    assert first == {"assets": 3, "benchmarks": 3}
    assert second == {"assets": 0, "benchmarks": 0}
    count = db_session.execute(text("SELECT count(*) FROM benchmarks")).scalar_one()
    assert count == 3


def _replace_spx_levels(db_session: Session, market: dict[str, Any], levels: list[Decimal]) -> None:
    """Thay toàn bộ giá SPX bằng mức cho trước, theo đúng các phiên của fixture."""
    spx_id = int(db_session.execute(text("SELECT asset_id FROM benchmarks WHERE code = 'SPX'")).scalar_one())
    db_session.execute(text("DELETE FROM price_history WHERE asset_id = :a"), {"a": spx_id})
    for day, level in zip(market["sessions"], levels):
        db_session.add(PriceHistory(asset_id=spx_id, session_date=day, close=level, source="fixture", is_simulated=True))
    db_session.commit()


def test_flat_benchmark_with_25_pairs_is_ok_with_null_beta(
    client_a: tuple[TestClient, str], fx5_market: dict[str, Any], db_session: Session
) -> None:
    client, _token = client_a
    _replace_spx_levels(db_session, fx5_market, [BASE_LEVEL] * SESSIONS_NEEDED)
    pid = _portfolio(client_a, fx5_market)
    as_of = fx5_market["sessions"][-1].isoformat()
    response = client.get(f"/api/v1/portfolios/{pid}/benchmark", params={"code": "SPX", "period": "ALL", "as_of": as_of})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["observations"] == 25
    assert body["status"] == "ok" and body["reason"] is None
    assert body["beta"] is None and body["beta_status"] == "undefined"
    # Chỉ số phẳng làm beta không xác định; sai số theo dõi và tỷ lệ thông tin vẫn tính được (TE khác 0).
    assert body["beta_reason"] == "zero_variance" and body["information_ratio_reason"] is None
    assert body["tracking_error_reason"] is None
    assert body["alpha"] is None
    # Sai số theo dõi là độ lệch chuẩn của chênh lệch lợi suất, vẫn xác định khi chỉ số phẳng.
    assert body["tracking_error"] == "0.19115439" and body["tracking_error_status"] == "ok"
    # Tỷ lệ thông tin = chênh lệch trung bình / sai số theo dõi, xác định vì sai số khác 0.
    assert body["information_ratio"] == "0.02636612"


def test_short_benchmark_with_19_pairs_is_insufficient_data(
    client_a: tuple[TestClient, str], fx5_market: dict[str, Any], db_session: Session
) -> None:
    client, _token = client_a
    # 20 mức giá SPX cho 19 lợi suất; danh mục vẫn có 25 lợi suất, chỉ 19 cặp có chỉ số.
    _replace_spx_levels(db_session, fx5_market, [BASE_LEVEL * (Decimal("1") + Decimal(i) / 100) for i in range(20)])
    pid = _portfolio(client_a, fx5_market)
    as_of = fx5_market["sessions"][-1].isoformat()
    response = client.get(f"/api/v1/portfolios/{pid}/benchmark", params={"code": "SPX", "period": "ALL", "as_of": as_of})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["observations"] == 19
    assert body["status"] == "insufficient_data" and body["reason"] == "insufficient_observations"
    assert body["beta_reason"] == "insufficient_observations" and body["tracking_error_reason"] == "insufficient_observations"
    assert body["beta"] is None and body["alpha"] is None
    assert body["beta_status"] == "insufficient_data"
