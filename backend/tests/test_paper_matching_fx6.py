"""V2B3 · FX-6 thuần: engine khớp lệnh giấy đối chiếu fixture và đáp án với chênh lệch 0.

Fixture và đáp án chỉ đọc từ docs/tv3/v2/fixtures, không sửa. Kiểm sha256 của fixture với bảng `files` trong
answers_v2.json. TWR và MDD so sánh ở 8 chữ số thập phân (độ chính xác đáp án); phần trăm hiển thị so sánh ở 2 chữ số.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.analytics.fees_vn import FeeSchedule
from app.analytics.paper_matching import (
    Cutoff,
    OrderIn,
    Standing,
    cutoff_rule,
    match,
    nav_series,
    performance,
    rank,
    to_api_percent,
)

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures"
RATIO_PLACES = Decimal("0.00000001")


def _load(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _sha256(name: str) -> str:
    return hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest()


def _ratio(value: Decimal) -> Decimal:
    return value.quantize(RATIO_PLACES, rounding=ROUND_HALF_UP)


def _setup() -> dict[str, Any]:
    fixture = _load("fx6_paper.json")
    answers = _load("answers_v2.json")["cases"]["FX-6"]
    sessions = [date.fromisoformat(s) for s in fixture["sessions"]]
    schedule = FeeSchedule(
        exchange_mic="XSTC",
        broker_code="FX6",
        buy_rate=Decimal(fixture["fee_schedule"]["buy_rate"]),
        sell_rate=Decimal(fixture["fee_schedule"]["sell_rate"]),
        min_fee=Decimal(fixture["fee_schedule"]["min_fee"]),
        sell_tax_rate=Decimal(fixture["fee_schedule"]["sell_tax_rate"]),
        effective_from=date.fromisoformat(fixture["fee_schedule"]["effective_from"]),
    )
    asset = fixture["asset"]
    cutoff = Cutoff(timezone=ZoneInfo(asset["timezone"]), close=time.fromisoformat(asset["close_time"]))
    closes = {(asset["symbol"], date.fromisoformat(p["date"])): Decimal(p["close"]) for p in fixture["prices"]}
    orders: list[OrderIn] = []
    seq = 0
    for user, items in fixture["users"].items():
        for item in items:
            seq += 1
            placed = datetime.combine(date.fromisoformat(item["date"]), time.fromisoformat(item["time"]),
                                      tzinfo=cutoff.timezone)
            orders.append(OrderIn(item["id"], user, asset["symbol"], item["side"], Decimal(item["quantity"]),
                                  placed, seq))
    return {
        "fixture": fixture,
        "answers": answers,
        "sessions": sessions,
        "schedule": schedule,
        "cutoff": cutoff,
        "closes": closes,
        "orders": orders,
        "symbol": asset["symbol"],
        "lot": {asset["symbol"]: asset["lot_size"]},
        "start_cash": Decimal(fixture["start_cash"]),
        "start_date": sessions[0],
        "as_of": sessions[-1],
    }


def _run() -> dict[str, Any]:
    env = _setup()
    result = match(
        env["orders"],
        sessions=env["sessions"],
        closes=env["closes"],
        lot_size=env["lot"],
        fee=env["schedule"],
        cutoff=env["cutoff"],
        start_cash=env["start_cash"],
        as_of=env["as_of"],
    )
    return {**env, "result": result}


def test_fixture_and_answers_are_unchanged() -> None:
    answers = _load("answers_v2.json")
    for name, digest in answers["files"].items():
        if name in ("fx6_paper.json", "fx7_alerts.json"):
            assert _sha256(name) == digest, f"{name} đã bị sửa so với đáp án"


def test_orders_match_the_answer_key_with_zero_difference() -> None:
    env = _run()
    by_id = {fill.order_id: fill for fill in env["result"].fills}
    for user, rows in env["answers"]["users"].items():
        for expected in rows["orders"]:
            fill = by_id[expected["id"]]
            if expected["status"] == "rejected":
                assert fill.status == "rejected", expected
                assert fill.reason == expected["reason"], expected
                continue
            assert fill.status == "filled", expected
            assert fill.fill_session == date.fromisoformat(expected["fill_session"]), expected
            assert fill.fill_price == Decimal(expected["fill_price"]), expected
            assert fill.fee == Decimal(expected["fee"]), expected
            assert fill.tax == Decimal(expected["tax"]), expected


def test_rejections_and_filled_counts_match() -> None:
    env = _run()
    answers = env["answers"]
    rejected = {
        f"{fill.user}{fill.order_id[1:]}:{fill.reason}"
        for fill in env["result"].fills
        if fill.status == "rejected"
    }
    assert rejected == {"A2:insufficient_cash", "B2:invalid_lot_size"}
    assert rejected == {f"{u}{o[1:]}:{r}" for u, o, r in [("A", "A2", "insufficient_cash"), ("B", "B2", "invalid_lot_size")]}
    counts = {user: sum(1 for fill in env["result"].fills if fill.user == user and fill.status == "filled")
              for user in answers["users"]}
    assert counts == answers["filled_counts"] == {"A": 3, "B": 3, "C": 4}


def test_navs_twr_and_mdd_match_the_answer_key() -> None:
    env = _run()
    for user, rows in env["answers"]["users"].items():
        user_fills = [fill for fill in env["result"].fills if fill.user == user]
        navs = nav_series(
            sessions=env["sessions"],
            closes=env["closes"],
            fills=user_fills,
            start_cash=env["start_cash"],
            start_session=env["start_date"],
            as_of=env["as_of"],
        )
        assert [(s.isoformat(), v) for s, v in navs] == [(n["date"], Decimal(n["nav"])) for n in rows["navs"]]
        twr, mdd = performance(navs)
        assert twr is not None and mdd is not None
        assert _ratio(twr) == Decimal(rows["twr"]), user
        assert _ratio(mdd) == Decimal(rows["mdd"]), user
        assert to_api_percent(twr) == rows["twr_display"], user
        assert to_api_percent(mdd) == rows["mdd_display"], user


def test_ranking_is_b_c_a() -> None:
    env = _run()
    standings = []
    for index, user in enumerate(env["answers"]["users"]):
        user_fills = [fill for fill in env["result"].fills if fill.user == user]
        navs = nav_series(
            sessions=env["sessions"],
            closes=env["closes"],
            fills=user_fills,
            start_cash=env["start_cash"],
            start_session=env["start_date"],
            as_of=env["as_of"],
        )
        twr, mdd = performance(navs)
        trades = sum(1 for fill in user_fills if fill.status == "filled")
        standings.append(Standing(user, twr, mdd, trades, datetime(2026, 11, 2, 9, index, tzinfo=UTC)))
    ordered = [item.user for _position, item in rank(standings)]
    assert ordered == env["answers"]["ranking"] == ["B", "C", "A"]


def test_cutoff_boundary_cases_match_the_answer_key() -> None:
    env = _run()
    inputs = {item["id"]: item for item in env["fixture"]["boundary_cases"]}
    for expected in env["answers"]["boundary_cases"]:
        given = inputs[expected["id"]]
        placed = datetime.combine(date.fromisoformat(given["date"]), time.fromisoformat(given["time"]),
                                  tzinfo=env["cutoff"].timezone)
        single = match(
            [OrderIn(given["id"], "boundary", env["symbol"], given["side"], Decimal(given["quantity"]), placed, 1)],
            sessions=env["sessions"],
            closes=env["closes"],
            lot_size=env["lot"],
            fee=env["schedule"],
            cutoff=env["cutoff"],
            start_cash=Decimal("100000000"),
            as_of=env["as_of"],
        )
        fill = single.fills[0]
        assert fill.status == "filled", expected
        assert fill.fill_session == date.fromisoformat(expected["fill_session"]), expected
        assert fill.fill_price == Decimal(expected["fill_price"]), expected
        assert cutoff_rule(placed, env["sessions"], env["cutoff"]) == expected["rule"], expected
        assert fill.target_session == fill.fill_session


def test_boundary_cases_do_not_enter_the_ranking() -> None:
    env = _run()
    ranked_users = set(env["answers"]["users"])
    assert "boundary" not in ranked_users
    assert all(fill.user in ranked_users for fill in env["result"].fills)
