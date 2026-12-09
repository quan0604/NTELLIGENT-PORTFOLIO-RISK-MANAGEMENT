"""Hồi quy: ngày chốt mặc định không được sau hôm nay theo giờ New York, dù giá XSTC đã sang ngày mới.

Đồng hồ 2026-11-17 00:30 UTC = 2026-11-16 19:30 New York (thứ Hai) = 2026-11-17 07:30 giờ Việt Nam. Kho có giá XSTC của
cả 11-16 và 11-17. Trước khi sửa: valuation mặc định trả as_of 11-17, gọi lại bất kỳ thao tác phân tích nào với đúng ngày
đó đều 422 in_future. Quy tắc (AsOf): ngày chốt luôn nhỏ hơn hoặc bằng hôm nay New York, mặc định hay tường minh.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_A, FakeClock
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

D_NY, D_VN = "2026-11-16", "2026-11-17"
NOW_NY_BEHIND = datetime(2026, 11, 17, 0, 30, 0, tzinfo=UTC)  # New York 11-16, Việt Nam 11-17
NOW_NY_CAUGHT_UP = datetime(2026, 11, 17, 15, 0, 0, tzinfo=UTC)  # New York 11-17
NOW_NY_SATURDAY = datetime(2026, 11, 21, 15, 0, 0, tzinfo=UTC)  # New York thứ Bảy 11-21

CHAIN = ("valuation", "allocation?dimension=symbol", "performance?period=ALL", "risk?period=ALL", "holdings")


@pytest.fixture
def world(db_session: Session) -> Session:
    for day in (D_NY, D_VN):
        db_session.execute(
            text("INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES ('XSTC', :d, false)"),
            {"d": date.fromisoformat(day)},
        )
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES ('ABC', 'Demo ABC', 'stock', 'VND', 'XSTC', true, 1)"
        )
    )
    asset_id = int(db_session.execute(text("SELECT id FROM assets WHERE symbol = 'ABC'")).scalar_one())
    for day, close in ((D_NY, "10000"), (D_VN, "10100")):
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
def start(new_client: Callable[..., TestClient], world: Session, clock: FakeClock) -> Callable[[datetime], tuple[TestClient, str, str]]:
    def _start(now: datetime) -> tuple[TestClient, str, str]:
        clock.now = now
        client = new_client()
        token = register_and_login(client, "asof.ny@example.com", PASSWORD_A)
        created = client.post(
            "/api/v1/portfolios", json={"name": "Ngày chốt", "base_currency": "VND"}, headers=csrf_headers(token)
        )
        assert created.status_code == 201, created.text
        pid = str(created.json()["id"])
        asset_id = str(world.execute(text("SELECT id FROM assets WHERE symbol = 'ABC'")).scalar_one())
        # Giao dịch lùi về 11-16 để hợp lệ ở mọi đồng hồ của file này.
        for body in (
            {"type": "deposit", "trade_date": D_NY, "currency": "VND", "amount": "10000000"},
            {"type": "buy", "trade_date": D_NY, "asset_id": asset_id, "quantity": "100", "price": "10000"},
        ):
            response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
            assert response.status_code == 201, response.text
        return client, token, pid

    return _start


def _chain(client: TestClient, pid: str, as_of: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for name in CHAIN:
        joiner = "&" if "?" in name else "?"
        out[name] = client.get(f"/api/v1/portfolios/{pid}/{name}{joiner}as_of={as_of}").status_code
    return out


def test_default_as_of_never_after_new_york_today_and_is_reusable(start) -> None:
    client, _token, pid = start(NOW_NY_BEHIND)

    valuation = client.get(f"/api/v1/portfolios/{pid}/valuation")

    assert valuation.status_code == 200, valuation.text
    chosen = valuation.json()["as_of"]
    assert chosen == D_NY
    assert valuation.json()["nav"] == "10000000"  # giá 11-16 (10.000), không phải 11-17
    assert _chain(client, pid, chosen) == {name: 200 for name in CHAIN}
    for name in ("allocation?dimension=symbol", "performance?period=ALL", "risk?period=ALL"):
        assert client.get(f"/api/v1/portfolios/{pid}/{name}").json()["as_of"] == D_NY
    assert client.get(f"/api/v1/portfolios/{pid}/holdings").json()["as_of"] == D_NY


def test_explicit_future_day_still_rejected(start) -> None:
    client, _token, pid = start(NOW_NY_BEHIND)

    assert set(_chain(client, pid, D_VN).values()) == {422}


def test_default_uses_latest_priced_session_once_new_york_catches_up(start) -> None:
    client, _token, pid = start(NOW_NY_CAUGHT_UP)

    valuation = client.get(f"/api/v1/portfolios/{pid}/valuation").json()

    assert valuation["as_of"] == D_VN
    assert valuation["nav"] == "10010000"  # tiền 9.000.000 + 100 × 10.100
    assert _chain(client, pid, D_VN) == {name: 200 for name in CHAIN}


def test_default_clamps_to_last_session_when_new_york_is_on_a_weekend(start, world: Session) -> None:
    client, _token, pid = start(NOW_NY_SATURDAY)
    asset_id = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'ABC'")).scalar_one())
    world.execute(
        text("INSERT INTO price_history (asset_id, session_date, close, source, is_simulated) VALUES (:a, :d, '10300', 'fixture', true)"),
        {"a": asset_id, "d": date(2026, 11, 23)},  # giá "tương lai" so với New York thứ Bảy 11-21
    )
    world.commit()

    chosen = client.get(f"/api/v1/portfolios/{pid}/valuation").json()["as_of"]

    assert chosen == "2026-11-20"  # thứ Sáu, không phải thứ Hai 11-23
    assert client.get(f"/api/v1/portfolios/{pid}/allocation?dimension=symbol&as_of={chosen}").status_code == 200


def test_usd_portfolio_default_is_clamped_too(start) -> None:
    client, token, _pid = start(NOW_NY_BEHIND)
    created = client.post("/api/v1/portfolios", json={"name": "USD", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    usd = str(created.json()["id"])

    valuation = client.get(f"/api/v1/portfolios/{usd}/valuation")

    assert valuation.status_code == 200, valuation.text
    assert valuation.json()["as_of"] == D_NY
    assert client.get(f"/api/v1/portfolios/{usd}/allocation?dimension=symbol&as_of={D_NY}").status_code == 200
