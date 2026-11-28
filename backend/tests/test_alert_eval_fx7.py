"""V2B3 · FX-7 thuần: engine cảnh báo đối chiếu fixture và đáp án với chênh lệch 0.

Đọc fixture và đáp án từ docs/tv3/v2/fixtures, không sửa. Kiểm đủ năm loại quy tắc, biên bằng ngưỡng, chống lặp
(trùng dedupe_key, cooldown, hysteresis) và thứ tự sự kiện.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.analytics.alert_eval import (
    REASON_COOLDOWN,
    REASON_DUPLICATE,
    AlertInputError,
    Observation,
    Rule,
    RuleState,
    evaluate,
    is_active,
)

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures"


def _fixture() -> dict:
    return json.loads((FIXTURES / "fx7_alerts.json").read_text(encoding="utf-8"))


def _answers() -> dict:
    return json.loads((FIXTURES / "answers_v2.json").read_text(encoding="utf-8"))["cases"]["FX-7"]


def _rules(fixture: dict) -> list[Rule]:
    return [Rule(item["id"], item["kind"], Decimal(item["threshold"])) for item in fixture["rules"]]


def _observations(fixture: dict) -> list[Observation]:
    return [Observation(item["rule_id"], date.fromisoformat(item["date"]), item["value"])
            for item in fixture["observations"]]


def test_events_match_the_answer_key_in_order_with_zero_difference() -> None:
    fixture = _fixture()
    events, _states = evaluate(_rules(fixture), _observations(fixture), {}, cooldown_hours=fixture["cooldown_hours"])
    expected = _answers()["events"]
    assert len(events) == len(expected) == 19
    for event, want in zip(events, expected, strict=True):
        assert event.rule_id == want["rule_id"]
        assert event.session.isoformat() == want["date"]
        assert event.value == want["value"]
        assert event.status == want["status"]
        assert event.reason == want["reason"]


def test_nine_fired_and_two_suppressed() -> None:
    fixture = _fixture()
    events, _states = evaluate(_rules(fixture), _observations(fixture), {}, cooldown_hours=fixture["cooldown_hours"])
    fired = [e.dedupe_key for e in events if e.status == "fired"]
    suppressed = [(e.dedupe_key, e.reason) for e in events if e.status == "suppressed"]
    assert len(fired) == 9
    assert fired == [
        "W-OVER:2026-11-02",
        "DD-EQ:2026-11-02",
        "DD-OVER:2026-11-02",
        "P-EQ:2026-11-02",
        "P-OVER:2026-11-02",
        "M-YES:2026-11-02",
        "S-PART:2026-11-02",
        "S-FAIL:2026-11-02",
        "W-OVER:2026-11-04",
    ]
    assert suppressed == [
        ("W-OVER:2026-11-02", REASON_DUPLICATE),
        ("W-OVER:2026-11-03", REASON_COOLDOWN),
    ]


def test_boundary_values_follow_the_spec() -> None:
    assert not is_active("weight_above", Decimal("20"), "20.00")
    assert is_active("weight_above", Decimal("20"), "20.01")
    assert is_active("drawdown_below", Decimal("5"), "5.00")
    assert not is_active("drawdown_below", Decimal("5"), "4.99")
    assert is_active("price_change", Decimal("3"), "-3.01")
    assert not is_active("price_change", Decimal("3"), "2.99")
    assert not is_active("missing_price", Decimal("1"), "false")
    assert is_active("missing_price", Decimal("1"), "true")
    assert not is_active("sync_failed", Decimal("1"), "success")
    assert is_active("sync_failed", Decimal("1"), "partial")


def test_rerun_with_the_returned_state_creates_no_new_fired_events() -> None:
    fixture = _fixture()
    rules = _rules(fixture)
    observations = _observations(fixture)
    first, states = evaluate(rules, observations, {}, cooldown_hours=fixture["cooldown_hours"])
    second, _states = evaluate(rules, observations, states, cooldown_hours=fixture["cooldown_hours"])
    assert sum(1 for e in first if e.status == "fired") == 9
    assert [e for e in second if e.status == "fired"] == []


def test_unknown_rule_and_bad_values_are_rejected() -> None:
    rules = [Rule("R1", "weight_above", Decimal("20"))]
    with pytest.raises(AlertInputError):
        evaluate(rules, [Observation("R2", date(2026, 11, 2), "1")], {}, cooldown_hours=24)
    with pytest.raises(AlertInputError):
        evaluate(rules, [Observation("R1", date(2026, 11, 2), "abc")], {}, cooldown_hours=24)
    with pytest.raises(AlertInputError):
        is_active("unknown", Decimal("1"), "1")


def test_state_is_not_mutated_by_evaluate() -> None:
    rules = [Rule("R1", "missing_price", Decimal("1"))]
    before: dict[str, RuleState] = {}
    evaluate(rules, [Observation("R1", date(2026, 11, 2), "true")], before, cooldown_hours=24)
    assert before == {}
