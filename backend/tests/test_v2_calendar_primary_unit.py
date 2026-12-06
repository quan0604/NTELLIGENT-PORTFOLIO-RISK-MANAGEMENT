"""D-T24-02: đúng carry-forward và thiếu giá khi calendar=primary, theo ba ca calendar_primary_cases của FX-3.

Chỉ kiểm hàm thuần (không DB). Đáp án nằm trong docs/tv3/v2/fixtures/fx3_nav_fx.json.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.analytics_v2 import primary_carry_fills

FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx3_nav_fx.json"
CASES = {item["id"]: item for item in json.loads(FIXTURE.read_text(encoding="utf-8"))["calendar_primary_cases"]}


def _inputs(case: dict) -> dict:
    held = {item["symbol"]: item["exchange"] for item in case["positions"]}
    sessions = {mic: frozenset(date.fromisoformat(d) for d in days) for mic, days in case["exchange_sessions"].items()}
    history: dict[str, list[tuple[date, Decimal]]] = {}
    real: set[tuple[str, date]] = set()
    for row in case["prices"]:
        day = date.fromisoformat(row["date"])
        history.setdefault(row["symbol"], []).append((day, Decimal(row["close"])))
        real.add((row["symbol"], day))
    for series in history.values():
        series.sort()
    return {"held": held, "sessions": sessions, "history": history, "real": real}


def test_one_exchange_has_no_carry_forward() -> None:
    case = CASES["one_exchange"]
    days = [date.fromisoformat(d) for d in case["expected"]["valuation_dates"]]
    fills = primary_carry_fills(days=days, primary=case["primary_exchange"], **_inputs(case))
    assert fills == {}
    assert case["expected"]["carry_forward"] == []


def test_multi_exchange_closed_exchange_carries_close_and_open_gap_is_not_carried() -> None:
    case = CASES["multi_exchange"]
    days = [date.fromisoformat(d) for d in case["expected"]["valuation_dates"]]
    fills = primary_carry_fills(days=days, primary=case["primary_exchange"], **_inputs(case))

    # XNYS nghỉ 11-03: carry-forward close 11-02 (100). XNYS mở 11-04 không có giá: không carry, để thành missing_prices.
    expected = case["expected"]
    assert len(expected["carry_forward"]) == 1 and len(expected["missing_prices"]) == 1
    carry = expected["carry_forward"][0]
    assert set(fills) == {(carry["symbol"], date.fromisoformat(carry["date"]))}
    price_date, close = fills[(carry["symbol"], date.fromisoformat(carry["date"]))]
    assert price_date == date.fromisoformat(carry["price_date"])
    assert close == Decimal(carry["close"])
    assert ("XYZ", date(2026, 11, 4)) not in fills
