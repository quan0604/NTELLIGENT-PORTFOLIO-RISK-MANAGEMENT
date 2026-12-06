"""V2B3 · FX-6 trên PostgreSQL: lệnh giấy qua API, khớp lệnh, sổ `source='paper'` và bảng xếp hạng.

Dữ liệu và đáp án chỉ đọc từ docs/tv3/v2/fixtures và answers_v2.json; không sửa. Đồng hồ là FakeClock: thời điểm đặt
lệnh được gán bằng giờ trong fixture (giờ Việt Nam). Khớp lệnh chạy qua service `match_pending_orders`, đúng đường mà
job `match-paper-orders` gọi. Lô mốc cutoff nằm trong nhóm riêng để không lẫn vào bảng xếp hạng chính.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import paper_trading
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, PASSWORD_B, START, FakeClock
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures"
FIXTURE = json.loads((FIXTURES / "fx6_paper.json").read_text(encoding="utf-8"))
ANSWERS = json.loads((FIXTURES / "answers_v2.json").read_text(encoding="utf-8"))["cases"]["FX-6"]
VN = ZoneInfo("Asia/Ho_Chi_Minh")
GROUPS = "/api/v1/paper-groups"
MATCH_DAY = date(2026, 11, 13)
PRIOR_REFERENCE_DAYS = [date(2026, 10, d) for d in range(20, 32)] + [date(2026, 11, 1)]
SIDE_BY_ID = {item["id"]: item["side"] for items in FIXTURE["users"].values() for item in items}


def _at(day: str, hhmm: str) -> datetime:
    return datetime.combine(date.fromisoformat(day), time.fromisoformat(hhmm), tzinfo=VN)


def _seed_asset(db: Session) -> int:
    seed_market_demo(db, now=START)
    db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " SELECT 'ABC', 'ABC demo', 'stock', 'VND', 'XSTC', true, 100"
            " WHERE NOT EXISTS (SELECT 1 FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC')"
        )
    )
    asset_id = int(db.execute(text("SELECT id FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC'")).scalar_one())
    for price in FIXTURE["prices"]:
        db.execute(
            text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency)"
                " VALUES (:asset, :day, :close, 'fixture', true, 'VND')"
                " ON CONFLICT (asset_id, session_date) DO NOTHING"
            ),
            {"asset": asset_id, "day": date.fromisoformat(price["date"]), "close": Decimal(price["close"])},
        )
    # Giá tham chiếu của phiên khớp đầu tiên (QĐ 22 Điều 33 khoản 2) không có trong fixture. Ca thêm giá trước phiên
    # đầu bằng giá phiên đầu của fixture để có mốc tham chiếu. Fixture và đáp án không đổi.
    first_close = Decimal(FIXTURE["prices"][0]["close"])
    for day in PRIOR_REFERENCE_DAYS:
        db.execute(
            text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency)"
                " VALUES (:asset, :day, :close, 'fixture', true, 'VND')"
                " ON CONFLICT (asset_id, session_date) DO NOTHING"
            ),
            {"asset": asset_id, "day": day, "close": first_close},
        )
    db.commit()
    return asset_id


def _paper_rows(db: Session, portfolio_id: str) -> list[Any]:
    return db.execute(
        text(
            "SELECT type, price, fee, tax, trade_date, source FROM transactions"
            " WHERE portfolio_id = CAST(:p AS uuid) AND source = 'paper' AND type IN ('buy', 'sell')"
            " ORDER BY sequence"
        ),
        {"p": portfolio_id},
    ).all()


def _create_group(client: TestClient, token: str, name: str) -> dict[str, Any]:
    response = client.post(
        GROUPS,
        json={
            "name": name,
            "start_cash": FIXTURE["start_cash"],
            "currency": "VND",
            "start_date": "2026-11-02",
            "end_date": "2026-12-31",
        },
        headers=csrf_headers(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def world(new_client: Callable[..., TestClient], clock: FakeClock, db_session: Session) -> dict[str, Any]:
    asset_id = _seed_asset(db_session)
    people: dict[str, dict[str, Any]] = {}
    for name, email, password in (
        ("A", "fx6.a@example.com", PASSWORD_A),
        ("B", "fx6.b@example.com", PASSWORD_B),
        ("C", "fx6.c@example.com", PASSWORD_B),
    ):
        client = new_client()
        people[name] = {"client": client, "token": register_and_login(client, email, password)}

    clock.now = _at("2026-11-02", "09:00")
    group = _create_group(people["A"]["client"], people["A"]["token"], "Lớp FX-6")
    people["A"]["portfolio_id"] = group["portfolio_id"]
    for minute, name in (("01", "B"), ("02", "C")):
        # Mỗi người tham gia vào một thời điểm khác nhau: nhãn A, B, C theo thứ tự tham gia phải xác định.
        clock.now = _at("2026-11-02", f"09:{minute}")
        joined = people[name]["client"].post(
            f"{GROUPS}/join", json={"join_code": group["join_code"]}, headers=csrf_headers(people[name]["token"])
        )
        assert joined.status_code == 200, joined.text
        people[name]["portfolio_id"] = joined.json()["portfolio_id"]
    return {"group_id": group["id"], "asset_id": asset_id, "people": people, "clock": clock}


def _place(world: dict[str, Any], name: str, *, asset_id: int, day: str, hhmm: str, side: str, quantity: str,
           portfolio_id: str | None = None) -> Any:
    person = world["people"][name]
    world["clock"].now = _at(day, hhmm)
    return person["client"].post(
        f"/api/v1/portfolios/{portfolio_id or person['portfolio_id']}/paper-orders",
        json={"asset_id": str(asset_id), "side": side, "quantity": quantity},
        headers=csrf_headers(person["token"]),
    )


def _place_fixture_orders(world: dict[str, Any]) -> dict[str, str]:
    ids: dict[str, str] = {}
    for user, items in FIXTURE["users"].items():
        for item in items:
            response = _place(world, user, asset_id=world["asset_id"], day=item["date"], hhmm=item["time"],
                              side=item["side"], quantity=item["quantity"])
            assert response.status_code == 201, response.text
            ids[item["id"]] = response.json()["id"]
    return ids


def _order_list(world: dict[str, Any], name: str) -> dict[str, dict[str, Any]]:
    person = world["people"][name]
    response = person["client"].get(f"/api/v1/portfolios/{person['portfolio_id']}/paper-orders")
    assert response.status_code == 200, response.text
    return {item["id"]: item for item in response.json()["items"]}


def test_orders_are_recorded_and_invalid_lot_is_rejected_at_creation(world: dict[str, Any]) -> None:
    ids = _place_fixture_orders(world)
    by_id = _order_list(world, "B")

    b2 = by_id[ids["B2"]]
    assert b2["status"] == "rejected"
    assert b2["reject_reason"] == "invalid_lot_size"
    assert b2["fill_session"] is None and b2["transaction_id"] is None
    assert Decimal(b2["quantity"]) == Decimal("150")
    assert all(item["status"] == "pending" for item_id, item in by_id.items() if item_id != ids["B2"])


def test_outsider_and_real_portfolio_get_404(world: dict[str, Any], new_client: Callable[..., TestClient],
                                             db_session: Session) -> None:
    outsider = new_client()
    token = register_and_login(outsider, "fx6.out@example.com", PASSWORD_B)
    pid = world["people"]["A"]["portfolio_id"]
    response = outsider.post(
        f"/api/v1/portfolios/{pid}/paper-orders",
        json={"asset_id": str(world["asset_id"]), "side": "buy", "quantity": "100"},
        headers=csrf_headers(token),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"

    owner = world["people"]["A"]
    real = owner["client"].post("/api/v1/portfolios", json={"name": "Thật VND", "base_currency": "VND"},
                                headers=csrf_headers(owner["token"]))
    assert real.status_code == 201, real.text
    rejected = owner["client"].post(
        f"/api/v1/portfolios/{real.json()['id']}/paper-orders",
        json={"asset_id": str(world["asset_id"]), "side": "buy", "quantity": "100"},
        headers=csrf_headers(owner["token"]),
    )
    assert rejected.status_code == 404
    assert rejected.json()["error"]["code"] == "not_found"
    count = db_session.execute(
        text("SELECT count(*) FROM paper_orders WHERE portfolio_id = CAST(:p AS uuid)"), {"p": real.json()["id"]}
    ).scalar_one()
    assert count == 0


def test_fx6_matching_matches_the_answer_key_and_writes_one_paper_transaction_per_fill(
    world: dict[str, Any], db_session: Session
) -> None:
    ids = _place_fixture_orders(world)
    world["clock"].now = _at("2026-11-13", "16:00")
    assert paper_trading.match_pending_orders(db_session, as_of=MATCH_DAY, now=world["clock"].now) is not None

    for user, rows in ANSWERS["users"].items():
        pid = world["people"][user]["portfolio_id"]
        by_id = _order_list(world, user)
        paper = _paper_rows(db_session, pid)
        filled = [expected for expected in rows["orders"] if expected["status"] == "filled"]
        assert len(paper) == len(filled) == ANSWERS["filled_counts"][user]
        for expected in rows["orders"]:
            order = by_id[ids[expected["id"]]]
            if expected["status"] == "rejected":
                assert order["status"] == "rejected", expected
                assert order["reject_reason"] == expected["reason"], expected
                continue
            assert order["status"] == "filled", expected
            assert order["fill_session"] == expected["fill_session"], expected
            assert Decimal(order["fill_price"]) == Decimal(expected["fill_price"]), expected
            assert order["transaction_id"] is not None, expected
        for expected, row in zip(filled, paper, strict=True):
            tx_type, price, fee, tax, trade_date, source = row
            assert source == "paper"
            assert tx_type == SIDE_BY_ID[expected["id"]], expected
            assert trade_date == date.fromisoformat(expected["fill_session"]), expected
            assert price == Decimal(expected["fill_price"]), expected
            assert fee == Decimal(expected["fee"]), expected
            assert tax == Decimal(expected["tax"]), expected

    rerun = paper_trading.match_pending_orders(db_session, as_of=MATCH_DAY, now=world["clock"].now)
    assert rerun is not None
    for user in ANSWERS["users"]:
        pid = world["people"][user]["portfolio_id"]
        assert len(_paper_rows(db_session, pid)) == ANSWERS["filled_counts"][user]


def test_leaderboard_ranks_b_c_a_with_answer_key_values(world: dict[str, Any], db_session: Session) -> None:
    _place_fixture_orders(world)
    world["clock"].now = _at("2026-11-13", "16:00")
    paper_trading.match_pending_orders(db_session, as_of=MATCH_DAY, now=world["clock"].now)

    response = world["people"]["A"]["client"].get(
        f"{GROUPS}/{world['group_id']}/leaderboard", params={"as_of": "2026-11-13"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["group_id"] == world["group_id"]
    assert body["as_of"] == "2026-11-13"
    items = body["items"]
    assert [item["display_name"] for item in items] == ANSWERS["ranking"] == ["B", "C", "A"], items
    assert [item["rank"] for item in items] == [1, 2, 3]
    for item in items:
        expected = ANSWERS["users"][item["display_name"]]
        assert item["twr"] == expected["twr_display"], item
        assert item["mdd"] == expected["mdd_display"], item
        assert item["trades"] == ANSWERS["filled_counts"][item["display_name"]], item
        assert item["unit"] == "percent"


def test_leaderboard_is_404_for_outsiders_and_bad_as_of_is_422(
    world: dict[str, Any], new_client: Callable[..., TestClient]
) -> None:
    outsider = new_client()
    register_and_login(outsider, "fx6.lb.out@example.com", PASSWORD_B)
    hidden = outsider.get(f"{GROUPS}/{world['group_id']}/leaderboard")
    assert hidden.status_code == 404
    assert hidden.json()["error"]["code"] == "not_found"

    member = world["people"]["B"]["client"]
    future = member.get(f"{GROUPS}/{world['group_id']}/leaderboard", params={"as_of": "2030-01-01"})
    assert future.status_code == 422
    assert future.json()["error"]["details"][0]["code"] == "in_future"
    malformed = member.get(f"{GROUPS}/{world['group_id']}/leaderboard", params={"as_of": "13/11/2026"})
    assert malformed.status_code == 422
    assert malformed.json()["error"]["details"][0]["code"] == "invalid_format"


def test_boundary_cases_fill_by_cutoff_in_their_own_group_outside_the_ranking(
    world: dict[str, Any], db_session: Session
) -> None:
    _place_fixture_orders(world)
    owner = world["people"]["A"]
    group = _create_group(owner["client"], owner["token"], "Lớp mốc cutoff")

    boundary_ids: dict[str, str] = {}
    for case in ANSWERS["boundary_cases"]:
        given = next(item for item in FIXTURE["boundary_cases"] if item["id"] == case["id"])
        response = _place(world, "A", asset_id=world["asset_id"], day=given["date"], hhmm=given["time"],
                          side=given["side"], quantity=given["quantity"], portfolio_id=group["portfolio_id"])
        assert response.status_code == 201, response.text
        boundary_ids[case["id"]] = response.json()["id"]
    world["clock"].now = _at("2026-11-13", "16:00")
    paper_trading.match_pending_orders(db_session, as_of=MATCH_DAY, now=world["clock"].now)

    listed = owner["client"].get(f"/api/v1/portfolios/{group['portfolio_id']}/paper-orders").json()["items"]
    by_id = {item["id"]: item for item in listed}
    for case in ANSWERS["boundary_cases"]:
        order = by_id[boundary_ids[case["id"]]]
        assert order["status"] == "filled", case
        assert order["fill_session"] == case["fill_session"], case
        assert Decimal(order["fill_price"]) == Decimal(case["fill_price"]), case
        assert order["cutoff_rule"] == case["rule"], case

    main = owner["client"].get(f"{GROUPS}/{world['group_id']}/leaderboard", params={"as_of": "2026-11-13"}).json()
    assert [item["display_name"] for item in main["items"]] == ["B", "C", "A"]
    own = owner["client"].get(f"{GROUPS}/{group['id']}/leaderboard", params={"as_of": "2026-11-13"}).json()
    assert [item["display_name"] for item in own["items"]] == ["A"]
