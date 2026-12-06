"""V2B3 · E5 trên PostgreSQL: tỷ trọng và sụt giảm đọc đúng ngày đánh giá (`as_of`), danh mục giấy và danh mục thật.

Tái lập qua API quản trị `POST /api/v1/admin/alerts/evaluate`, đường dùng quan sát từ cơ sở dữ liệu. Sổ có giao dịch
TRƯỚC và SAU ngày đánh giá: giao dịch sau ngày đó được khớp (danh mục giấy) hoặc ghi (danh mục thật) sau khi đánh giá.
Đáp án được tính độc lập từ các dòng sổ có `trade_date <= as_of`, không dùng lại hàm đang kiểm.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import PriceHistory
from app.services import alert_evaluation, paper_trading
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, PASSWORD_B, START, FakeClock
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

VN = ZoneInfo("Asia/Ho_Chi_Minh")
EVAL_DAY = date(2026, 11, 4)
OWNER_EMAIL = "asof.owner@example.com"
ADMIN_EMAIL = "asof.admin@example.com"
GROUPS = "/api/v1/paper-groups"
RULES = "/api/v1/alert-rules"
PORTFOLIOS = "/api/v1/portfolios"
ADMIN_EVALUATE = "/api/v1/admin/alerts/evaluate"


def _at(day: str, hhmm: str) -> datetime:
    return datetime.combine(date.fromisoformat(day), time.fromisoformat(hhmm), tzinfo=VN)


@pytest.fixture
def people(new_client: Callable[..., TestClient], db_session: Session) -> dict[str, dict[str, Any]]:
    """Chủ danh mục và quản trị viên đánh giá. Quản trị viên được nâng quyền trực tiếp trong DB, như test E5 khác."""
    seed_market_demo(db_session, now=START)
    owner = new_client()
    owner_token = register_and_login(owner, OWNER_EMAIL, PASSWORD_A)
    admin = new_client()
    admin_token = register_and_login(admin, ADMIN_EMAIL, PASSWORD_B)
    db_session.execute(text("UPDATE users SET role = 'admin' WHERE email = :e"), {"e": ADMIN_EMAIL})
    db_session.commit()
    return {"owner": {"client": owner, "token": owner_token}, "admin": {"client": admin, "token": admin_token}}


def _asset(db: Session, symbol: str, exchange: str, currency: str, lot: int, prices: list[tuple[str, str]]) -> int:
    db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " SELECT :s, :s || ' demo', 'stock', :c, :x, true, :lot"
            " WHERE NOT EXISTS (SELECT 1 FROM assets WHERE symbol = :s AND exchange = :x)"
        ),
        {"s": symbol, "c": currency, "x": exchange, "lot": lot},
    )
    asset_id = int(db.execute(text("SELECT id FROM assets WHERE symbol = :s AND exchange = :x"),
                              {"s": symbol, "x": exchange}).scalar_one())
    for day, close in prices:
        db.add(PriceHistory(asset_id=asset_id, session_date=date.fromisoformat(day), close=Decimal(close),
                            source="fixture", is_simulated=True))
    db.commit()
    return asset_id


def _create_rule(client: TestClient, token: str, body: dict[str, Any]) -> int:
    response = client.post(RULES, json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def _admin_evaluate(people: dict[str, dict[str, Any]]) -> dict[str, Any]:
    admin = people["admin"]
    response = admin["client"].post(ADMIN_EVALUATE, headers=csrf_headers(admin["token"]))
    assert response.status_code == 202, response.text
    return response.json()


def _events(db: Session) -> list[Any]:
    return db.execute(
        text(
            "SELECT r.kind, e.observed_value, e.session_date, e.status, e.dedupe_key"
            " FROM alert_events e JOIN alert_rules r ON r.id = e.rule_id ORDER BY e.id"
        )
    ).all()


def _oracle_paper_state(db: Session, portfolio_id: str, asset_id: int, as_of: date) -> tuple[Decimal, Decimal, Decimal]:
    """Tiền, số lượng và giá trị vị thế của danh mục giấy tại `as_of`, chỉ từ các dòng sổ có trade_date <= as_of."""
    rows = db.execute(
        text(
            "SELECT type, quantity, price, fee, tax, amount, asset_id FROM transactions"
            " WHERE portfolio_id = CAST(:p AS uuid) AND trade_date <= :d ORDER BY sequence"
        ),
        {"p": portfolio_id, "d": as_of},
    ).all()
    cash = Decimal("0")
    qty = Decimal("0")
    for kind, quantity, price, fee, tax, amount, _asset in rows:
        if kind == "deposit":
            cash += amount or Decimal("0")
        elif kind == "buy":
            cash -= (quantity or Decimal("0")) * (price or Decimal("0")) + (fee or Decimal("0"))
            qty += quantity or Decimal("0")
        elif kind == "sell":
            cash += (quantity or Decimal("0")) * (price or Decimal("0")) - (fee or Decimal("0")) - (tax or Decimal("0"))
            qty -= quantity or Decimal("0")
    close = db.scalar(
        text("SELECT close FROM price_history WHERE asset_id = :a AND session_date = :d"),
        {"a": asset_id, "d": as_of},
    )
    return cash, qty, qty * close


def _pct(part: Decimal, total: Decimal) -> Decimal:
    return (part / total * Decimal("100")).quantize(Decimal("0.01"))


def _paper_world(people: dict[str, dict[str, Any]], db: Session, clock: FakeClock) -> dict[str, Any]:
    # Giá trước phiên đầu chỉ để có giá tham chiếu (QĐ 22 Điều 33 khoản 2); cùng mức với phiên đầu, không ảnh hưởng tỷ trọng.
    asset = _asset(db, "ABC", "XSTC", "VND", 100, [(f"2026-10-{d:02d}", "10000") for d in range(20, 32)] + [
        ("2026-11-01", "10000"), ("2026-11-02", "10000"), ("2026-11-03", "10000"), ("2026-11-04", "10000"),
        ("2026-11-05", "10000"),
    ])
    owner = people["owner"]
    clock.now = _at("2026-11-02", "09:00")
    created = owner["client"].post(
        GROUPS,
        json={"name": "Lớp asof", "start_cash": "10000000", "currency": "VND", "start_date": "2026-11-02",
              "end_date": "2026-12-31"},
        headers=csrf_headers(owner["token"]),
    )
    assert created.status_code == 201, created.text
    pid = str(created.json()["portfolio_id"])

    def place_and_match(day: str, hhmm: str, quantity: str) -> None:
        clock.now = _at(day, hhmm)
        response = owner["client"].post(
            f"{PORTFOLIOS}/{pid}/paper-orders",
            json={"asset_id": str(asset), "side": "buy", "quantity": quantity},
            headers=csrf_headers(owner["token"]),
        )
        assert response.status_code == 201, response.text
        paper_trading.match_pending_orders(db, as_of=date.fromisoformat(day), now=clock.now)

    place_and_match("2026-11-02", "09:00", "100")  # trước ngày đánh giá
    place_and_match("2026-11-05", "10:00", "500")  # sau ngày đánh giá: có trong sổ khi đánh giá
    return {"portfolio_id": pid, "asset_id": asset}


def test_paper_weight_reads_only_trades_on_or_before_as_of(
    people: dict[str, dict[str, Any]], db_session: Session, clock: FakeClock
) -> None:
    world = _paper_world(people, db_session, clock)
    owner = people["owner"]
    low = _create_rule(owner["client"], owner["token"], {
        "kind": "weight_above", "threshold": "5", "channels": ["in_app"], "portfolio_id": world["portfolio_id"],
    })
    high = _create_rule(owner["client"], owner["token"], {
        "kind": "weight_above", "threshold": "50", "channels": ["in_app"], "portfolio_id": world["portfolio_id"],
    })

    # Đúng tại 04/11: 100 cổ phiếu giá 10 000 trên tiền còn lại sau lệnh 02/11 → tỷ trọng ~10%.
    # Nếu tính cả lệnh 05/11 (500 cổ phiếu): ~60%. Ngưỡng 50 nằm giữa hai giá trị này.
    cash, qty, value = _oracle_paper_state(db_session, world["portfolio_id"], world["asset_id"], EVAL_DAY)
    expected = _pct(value, cash + value)
    ledger_after = db_session.scalar(
        text("SELECT count(*) FROM transactions WHERE portfolio_id = CAST(:p AS uuid) AND trade_date > :d"),
        {"p": world["portfolio_id"], "d": EVAL_DAY},
    )
    assert ledger_after == 1, "kịch bản phải có giao dịch sau ngày đánh giá"
    assert qty == Decimal("100")
    # Giá trị sai nếu đọc cả sổ (đến 05/11) nhưng vẫn định giá theo giá 04/11.
    full_cash, full_qty, _full_value = _oracle_paper_state(
        db_session, world["portfolio_id"], world["asset_id"], date(2026, 11, 5)
    )
    close_eval = Decimal("10000")
    with_future = _pct(full_qty * close_eval, full_cash + full_qty * close_eval)
    assert expected < Decimal("50") < with_future, (expected, with_future)

    # Đọc tiền và vị thế tại ngày đánh giá chỉ dùng sổ đến `as_of`.
    state = paper_trading._ledger_state(db_session, uuid.UUID(world["portfolio_id"]), as_of=EVAL_DAY)
    assert state.cash == cash
    assert state.positions == {str(world["asset_id"]): qty}
    fills, _start_cash = alert_evaluation._paper_fills(db_session, uuid.UUID(world["portfolio_id"]), EVAL_DAY)
    assert [(fill.side, fill.quantity) for fill in fills] == [("buy", Decimal("100"))]

    clock.now = _at("2026-11-04", "18:00")
    summary = _admin_evaluate(people)
    events = _events(db_session)

    assert summary["as_of"] == EVAL_DAY.isoformat()
    assert [(kind, Decimal(str(value)), session, key) for kind, value, session, _status, key in events] == [
        ("weight_above", expected, EVAL_DAY, f"{low}:{EVAL_DAY.isoformat()}"),
    ], events
    assert not any(key.startswith(f"{high}:") for *_rest, key in events), "ngưỡng 50 không được bắn"


def test_real_portfolio_weight_and_drawdown_fire_with_correct_values_and_no_duplicates(
    people: dict[str, dict[str, Any]], db_session: Session, clock: FakeClock
) -> None:
    xyz = _asset(db_session, "XYZ", "XNYS", "USD", 1, [
        ("2026-11-02", "100"), ("2026-11-03", "110"), ("2026-11-04", "80"), ("2026-11-05", "90"),
    ])
    owner = people["owner"]
    clock.now = _at("2026-11-02", "09:00")
    created = owner["client"].post(PORTFOLIOS, json={"name": "Thật asof", "base_currency": "USD"},
                                   headers=csrf_headers(owner["token"]))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])

    def tx(body: dict[str, Any]) -> None:
        response = owner["client"].post(f"{PORTFOLIOS}/{pid}/transactions", json=body,
                                        headers=csrf_headers(owner["token"]))
        assert response.status_code == 201, response.text

    tx({"type": "deposit", "trade_date": "2026-11-02", "currency": "USD", "amount": "10000"})
    tx({"type": "buy", "trade_date": "2026-11-02", "asset_id": str(xyz), "quantity": "50", "price": "100"})
    # Sau ngày đánh giá: giao dịch ghi lúc đồng hồ 06/11, không được ảnh hưởng số đọc tại 04/11.
    clock.now = _at("2026-11-06", "10:00")
    tx({"type": "deposit", "trade_date": "2026-11-05", "currency": "USD", "amount": "20000"})
    tx({"type": "buy", "trade_date": "2026-11-05", "asset_id": str(xyz), "quantity": "100", "price": "90"})

    def rule(body: dict[str, Any]) -> int:
        return _create_rule(owner["client"], owner["token"], {"channels": ["in_app"], "portfolio_id": pid, **body})

    # Tại 04/11: XYZ 50 × 80 = 4 000; tiền 5 000; NAV 9 000 → tỷ trọng 44,44%.
    # Chỉ số TWR: 10 000 → 10 500 → 9 000 (chỉ số 1,05 → 0,90). MDD = 0,15 / 1,05 = 14,29%.
    weight_40 = rule({"kind": "weight_above", "threshold": "40"})
    weight_equal = rule({"kind": "weight_above", "threshold": "44.44"})
    drawdown_10 = rule({"kind": "drawdown_below", "threshold": "10"})

    clock.now = _at("2026-11-04", "18:00")
    first = _admin_evaluate(people)
    events = _events(db_session)
    by_key = {key: (kind, Decimal(str(value)), session, status) for kind, value, session, status, key in events}

    assert first["fired"] == 2, first
    assert by_key == {
        f"{weight_40}:{EVAL_DAY.isoformat()}": ("weight_above", Decimal("44.44"), EVAL_DAY, "sent"),
        f"{drawdown_10}:{EVAL_DAY.isoformat()}": ("drawdown_below", Decimal("14.29"), EVAL_DAY, "sent"),
    }, by_key
    assert not any(key.startswith(f"{weight_equal}:") for key in by_key), "ngưỡng bằng 44,44 không được bắn"

    # Gọi lại với cùng ngày đánh giá: không thêm sự kiện.
    second = _admin_evaluate(people)
    assert second["fired"] == 0, second
    assert len(_events(db_session)) == 2
