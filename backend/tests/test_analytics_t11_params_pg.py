"""T11 trên PostgreSQL, phần 2: tham số (422), quyền sở hữu (404), 401, trạng thái giá và hiệu năng sơ bộ.

Dùng lại World và kịch bản của tests/test_analytics_t11_pg.py (đối chiếu mẫu). Chỉ báo số hiệu năng, không đặt ngưỡng.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from tests.test_analytics_t11_pg import (  # noqa: F401 - fixture world, anonymous
    CSV,
    FIXTURE,
    MISSING_ID,
    PRICES_A,
    World,
    anonymous,
    scenario_a,
    world,
)

pytestmark = pytest.mark.postgres


def _routes(pid: str) -> list[str]:
    return [
        f"/api/v1/portfolios/{pid}/valuation",
        f"/api/v1/portfolios/{pid}/performance",
        f"/api/v1/portfolios/{pid}/allocation?dimension=symbol",
    ]


# ----------------------------------------------------------------- 401, 404
def test_anonymous_requests_are_401_on_every_route(anonymous: TestClient) -> None:
    for path in [*_routes(MISSING_ID), "/api/v1/prices/status"]:
        response = anonymous.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "unauthenticated", path


def test_unknown_or_other_users_portfolio_is_404_on_every_route(
    world: World, new_client: Callable[..., TestClient]
) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    other = world.other_client(new_client)
    for path in _routes(pid):
        response = other.get(path)
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "not_found", path
    for path in _routes(MISSING_ID):
        response = world.get(path)
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "not_found", path


def test_404_wins_over_422_for_other_users_bad_parameters(
    world: World, new_client: Callable[..., TestClient]
) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    other = world.other_client(new_client)
    assert other.get(f"/api/v1/portfolios/{pid}/performance?period=WEEK&as_of=2026-99-99").status_code == 404
    assert other.get(f"/api/v1/portfolios/{pid}/allocation").status_code == 404


# ----------------------------------------------------------------- 422: period, as_of, dimension
@pytest.mark.parametrize(
    ("query", "field", "code"),
    [
        ("period=WEEK", "period", "invalid_choice"),
        ("period=all", "period", "invalid_choice"),
        ("as_of=2026/10/15", "as_of", "invalid_format"),
        ("as_of=20261015", "as_of", "invalid_format"),
        ("as_of=2026-13-01", "as_of", "invalid_format"),
        ("as_of=2026-10-15T00:00", "as_of", "invalid_format"),
        ("as_of=%EF%BC%92%EF%BC%90%EF%BC%92%EF%BC%96-10-15", "as_of", "invalid_format"),
        ("as_of=2026-10-16", "as_of", "in_future"),
        ("as_of=2014-12-31", "as_of", "out_of_range"),
    ],
)
def test_bad_period_and_as_of_are_422_on_performance(world: World, query: str, field: str, code: str) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    response = world.get(f"/api/v1/portfolios/{pid}/performance?{query}")
    assert response.status_code == 422, response.text
    details = response.json()["error"]["details"]
    assert details[0]["field"] == field and details[0]["code"] == code, details


@pytest.mark.parametrize(
    ("query", "code"),
    [
        ("", "required"),
        ("dimension=", "invalid_choice"),
        ("dimension=sector_name", "invalid_choice"),
        ("dimension=Symbol", "invalid_choice"),
        ("dimension=symbol&as_of=2026-10-16", "in_future"),
        ("dimension=symbol&as_of=2026-1015", "invalid_format"),
        ("dimension=symbol&as_of=2014-12-31", "out_of_range"),
    ],
)
def test_bad_dimension_or_as_of_is_422_on_allocation(world: World, query: str, code: str) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?{query}")
    assert response.status_code == 422, response.text
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["details"][0]["code"] == code, body


@pytest.mark.parametrize("query", ["as_of=2026/10/15", "as_of=2026-10-16", "as_of=2026-10-15T00:00"])
def test_bad_as_of_is_422_on_valuation(world: World, query: str) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?{query}")
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"


def test_no_500_for_any_bad_input_on_three_routes(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    queries = [
        "valuation?as_of=",
        "valuation?as_of=%00",
        "performance?period=",
        "performance?period=1m",
        "performance?as_of=2015-01-01&period=ALL",
        "allocation?dimension=symbol&as_of=2015-01-01",
        "allocation?dimension=%00",
    ]
    for query in queries:
        response = world.get(f"/api/v1/portfolios/{pid}/{query}")
        assert response.status_code < 500, (query, response.text)


# ----------------------------------------------------------------- trạng thái giá (ngoài mẫu)
def test_as_of_defaults_to_latest_priced_session(world: World) -> None:
    world.at("2026-10-19")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    assert world.get(f"/api/v1/portfolios/{pid}/valuation").json()["as_of"] == "2026-10-15"


def test_weekend_as_of_steps_back_to_previous_session(world: World) -> None:
    world.at("2026-10-19")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    body = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-17").json()
    assert body["as_of"] == "2026-10-16"
    assert body["data_status"] == "missing_prices"


def test_empty_store_default_as_of_is_today_session(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    body = world.get(f"/api/v1/portfolios/{pid}/valuation").json()
    assert body["as_of"] == "2026-10-15"
    assert body["data_status"] == "no_data"
    assert body["data_reason"] == "no_transactions"


def test_holiday_as_of_steps_back_to_previous_session(world: World) -> None:
    """Thứ Hai 07/09/2026 là Lễ Lao động (NYSE đóng cửa): as_of rơi về phiên thứ Sáu 04/09."""
    world.at("2026-09-08")
    pid = world.portfolio()
    world.deposit(pid, "2026-09-01", "1000.00")
    world.buy(pid, "2026-09-02", "DEMO", "5", "100.00", "2.00")
    world.prices(
        [
            ("DEMO", "2026-09-02", "100.00", FIXTURE, True),
            ("DEMO", "2026-09-04", "110.00", FIXTURE, True),
        ]
    )
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-09-07")
    assert response.status_code == 200
    assert response.json()["as_of"] == "2026-09-04"
    assert world.get(f"/api/v1/portfolios/{pid}/valuation").json()["as_of"] == "2026-09-04"


def test_today_without_price_keeps_latest_priced_default_and_explicit_today(world: World) -> None:
    """Hôm nay (phiên 15/10) chưa có giá: mặc định lùi về phiên có giá gần nhất; as_of tường minh vẫn là hôm nay."""
    world.at("2026-10-15")
    pid = world.portfolio()
    world.deposit(pid, "2026-10-13", "1000.00")
    world.buy(pid, "2026-10-14", "DEMO", "5", "100.00", "2.00")
    world.prices([("DEMO", "2026-10-14", "100.00", FIXTURE, True)])
    assert world.get(f"/api/v1/portfolios/{pid}/valuation").json()["as_of"] == "2026-10-14"
    explicit = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-15").json()
    assert explicit["as_of"] == "2026-10-15"
    assert explicit["data_status"] == "missing_prices"


def test_price_status_latest_on_expected_day_is_not_stale(world: World) -> None:
    world.at("2026-10-15")
    world.prices([PRICES_A[0]])
    body = world.get("/api/v1/prices/status").json()
    assert body["latest_session_date"] == "2026-10-14"
    assert body["expected_session_date"] == "2026-10-14"
    assert body["is_stale"] is False
    assert body["last_sync"] is None


def test_price_status_reports_mixed_when_latest_day_has_two_sources(world: World) -> None:
    world.at("2026-10-15")
    world.prices(
        [
            ("DEMO", "2026-10-15", "120.00", FIXTURE, True),
            ("DEMO-B", "2026-10-15", "55.00", CSV, False),
        ]
    )
    body = world.get("/api/v1/prices/status").json()
    assert body["price_source"] == "mixed"


def test_price_status_failed_run_has_no_error_text(world: World) -> None:
    world.at("2026-10-15")
    world.sync_run(status="failed", finished=datetime(2026, 10, 15, 22, 5, tzinfo=UTC))
    body = world.get("/api/v1/prices/status").json()
    assert body["last_sync"] == {"status": "failed", "finished_at": "2026-10-15T22:05:00Z"}
    assert "last_error" not in body["last_sync"]


# ----------------------------------------------------------------- hiệu năng sơ bộ (chỉ báo số, không đặt ngưỡng)
def _long_ledger(w: World, pid: str, transactions: int, sessions: int) -> None:
    """Nạp lớn ở phiên đầu cửa sổ, rồi mua/bán luân phiên 1 DEMO trên các phiên cách đều. Có giá mọi phiên."""
    from app.services.calendar import xnys_sessions_through

    window = xnys_sessions_through(date(2026, 10, 15), datetime(2026, 10, 15, 20, tzinfo=UTC))[-sessions:]
    w.deposit(pid, window[0].isoformat(), "1000000.00")
    w.prices([("DEMO", day.isoformat(), f"{100 + index % 7}.00", FIXTURE, True) for index, day in enumerate(window)])
    step = max(1, len(window) // transactions)
    days = [window[1 + i * step] for i in range(transactions - 1) if 1 + i * step < len(window)]
    for position, day in enumerate(days):
        if position % 2 == 0:
            w.buy(pid, day.isoformat(), "DEMO", "1", "100.00", "0.00")
        else:
            w.sell(pid, day.isoformat(), "DEMO", "1", "100.00", "0.00")


@pytest.mark.parametrize(("transactions", "sessions"), [(50, 252), (200, 252)])
def test_performance_all_timing_is_reported(world: World, transactions: int, sessions: int) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    _long_ledger(world, pid, transactions, sessions)
    started = time.perf_counter()
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=ALL")
    elapsed = time.perf_counter() - started
    assert response.status_code == 200, response.text
    print(
        f"\nPERF performance ALL: {transactions} giao dịch x {sessions} phiên: "
        f"{elapsed:.2f} s, {len(response.json()['series'])} điểm"
    )
