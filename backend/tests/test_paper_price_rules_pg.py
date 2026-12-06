"""V2-T31 · quy tắc giá lệnh giấy XSTC trên PostgreSQL: migration 0010 seed đúng, và lệnh bị từ chối có mã lý do
trên API (`reject_reason`) khi khớp lệnh qua service `match_pending_orders`.

Giá đóng cửa là dữ liệu mô phỏng do ca tự nạp. Đồng hồ là FakeClock. Không dùng sleep.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import paper_trading
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START, FakeClock
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

VN = ZoneInfo("Asia/Ho_Chi_Minh")
GROUPS = "/api/v1/paper-groups"


def _at(day: str, hhmm: str) -> datetime:
    return datetime.combine(date.fromisoformat(day), time.fromisoformat(hhmm), tzinfo=VN)


def _seed_asset(db: Session, closes: dict[str, str]) -> int:
    seed_market_demo(db, now=START)
    db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " SELECT 'ABC', 'ABC demo', 'stock', 'VND', 'XSTC', true, 100"
            " WHERE NOT EXISTS (SELECT 1 FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC')"
        )
    )
    asset_id = int(db.execute(text("SELECT id FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC'")).scalar_one())
    for day, close in closes.items():
        db.execute(
            text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency)"
                " VALUES (:asset, :day, :close, 'fixture', true, 'VND')"
                " ON CONFLICT (asset_id, session_date) DO NOTHING"
            ),
            {"asset": asset_id, "day": date.fromisoformat(day), "close": Decimal(close)},
        )
    db.commit()
    return asset_id


def test_migration_0010_seeds_xstc_stock_and_etf_rules(db_session: Session) -> None:
    rules = db_session.execute(
        text(
            "SELECT asset_type, lot_size, band_pct, effective_from, effective_to FROM price_rule_sets"
            " WHERE exchange_mic = 'XSTC' ORDER BY asset_type"
        )
    ).all()
    assert [(r.asset_type, r.lot_size, Decimal(r.band_pct), r.effective_from, r.effective_to) for r in rules] == [
        ("etf", 100, Decimal("0.07"), date(2026, 3, 16), None),
        ("stock", 100, Decimal("0.07"), date(2026, 3, 16), None),
    ]
    bands = db_session.execute(
        text(
            "SELECT rs.asset_type, b.min_price, b.tick FROM price_tick_bands b"
            " JOIN price_rule_sets rs ON rs.id = b.rule_set_id ORDER BY rs.asset_type, b.min_price"
        )
    ).all()
    assert [(r.asset_type, Decimal(r.min_price), Decimal(r.tick)) for r in bands] == [
        ("etf", Decimal("0"), Decimal("10")),
        ("stock", Decimal("0"), Decimal("10")),
        ("stock", Decimal("10000"), Decimal("50")),
        ("stock", Decimal("50000"), Decimal("100")),
    ]


@pytest.fixture
def new_group(new_client: Callable[..., TestClient], clock: FakeClock, db_session: Session) -> Callable[..., Any]:
    def build(closes: dict[str, str]) -> dict[str, Any]:
        asset_id = _seed_asset(db_session, closes)
        client = new_client()
        token = register_and_login(client, "t31.price@example.com", PASSWORD_A)
        clock.now = _at("2026-11-02", "08:00")
        created = client.post(
            GROUPS,
            json={
                "name": "T31 giá",
                "start_cash": "100000000",
                "currency": "VND",
                "start_date": "2026-11-02",
                "end_date": "2026-12-31",
            },
            headers=csrf_headers(token),
        )
        assert created.status_code == 201, created.text
        return {"client": client, "token": token, "portfolio_id": created.json()["portfolio_id"], "asset_id": asset_id}

    return build


def _place(world: dict[str, Any], clock: FakeClock, *, day: str, hhmm: str, quantity: str = "100") -> str:
    clock.now = _at(day, hhmm)
    response = world["client"].post(
        f"/api/v1/portfolios/{world['portfolio_id']}/paper-orders",
        json={"asset_id": str(world["asset_id"]), "side": "buy", "quantity": quantity},
        headers=csrf_headers(world["token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _orders(world: dict[str, Any]) -> dict[str, dict[str, Any]]:
    response = world["client"].get(f"/api/v1/portfolios/{world['portfolio_id']}/paper-orders")
    assert response.status_code == 200, response.text
    return {item["id"]: item for item in response.json()["items"]}


def test_wrong_tick_and_out_of_band_closes_are_rejected_with_reason_on_api(
    new_group: Callable[..., Any], clock: FakeClock, db_session: Session
) -> None:
    world = new_group({"2026-11-02": "10000", "2026-11-03": "10101", "2026-11-04": "11000"})
    wrong_tick = _place(world, clock, day="2026-11-02", hhmm="15:00")
    out_of_band = _place(world, clock, day="2026-11-03", hhmm="15:00")
    clock.now = _at("2026-11-04", "15:30")
    paper_trading.match_pending_orders(db_session, as_of=date(2026, 11, 4), now=clock.now)
    db_session.commit()

    by_id = _orders(world)
    assert (by_id[wrong_tick]["status"], by_id[wrong_tick]["reject_reason"]) == ("rejected", "invalid_price_tick")
    assert (by_id[out_of_band]["status"], by_id[out_of_band]["reject_reason"]) == (
        "rejected",
        "price_out_of_band",
    )


def test_exact_ceiling_close_fills_on_api(
    new_group: Callable[..., Any], clock: FakeClock, db_session: Session
) -> None:
    world = new_group({"2026-11-02": "10000", "2026-11-03": "10700"})
    order_id = _place(world, clock, day="2026-11-02", hhmm="15:00")
    clock.now = _at("2026-11-03", "15:30")
    paper_trading.match_pending_orders(db_session, as_of=date(2026, 11, 3), now=clock.now)
    db_session.commit()

    order = _orders(world)[order_id]
    assert (order["status"], order["reject_reason"]) == ("filled", None)


def test_missing_reference_close_is_rejected_with_reason(
    new_group: Callable[..., Any], clock: FakeClock, db_session: Session
) -> None:
    # Không có giá phiên 02/11, nên không có giá tham chiếu cho phiên 03/11: từ chối, không đoán.
    world = new_group({"2026-11-03": "10100"})
    order_id = _place(world, clock, day="2026-11-02", hhmm="15:00")
    clock.now = _at("2026-11-03", "15:30")
    paper_trading.match_pending_orders(db_session, as_of=date(2026, 11, 3), now=clock.now)
    db_session.commit()

    order = _orders(world)[order_id]
    assert (order["status"], order["reject_reason"]) == ("rejected", "missing_reference_price")
