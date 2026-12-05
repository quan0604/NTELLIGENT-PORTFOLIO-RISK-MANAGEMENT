"""FX-8 chính thức. Stub từ fixture, đường lọc thật, không mạng và không PostgreSQL."""

from collections import Counter
from datetime import date, datetime
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import ai_guard, news_batch
from app.services.assistant import ProviderResult

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx8"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


PRIMARY = load("fx8_chinh_thuc.json")
G1 = load("fx8_g1.json")
G2 = load("fx8_g2.json")


class FixtureStub:
    model = "stub"

    def __init__(self, output):
        self.output = output

    def generate(self, payload, *, note=None):
        return ProviderResult(output=self.output, stop_reason="end_turn", model=self.model)


def parameter(case):
    marks = ()
    if case.get("xfail"):
        marks = (pytest.mark.xfail(reason=case["xfail"], strict=True),)
    return pytest.param(case, id=case["id"], marks=marks)


@pytest.fixture(scope="module")
def matrix():
    rows = []
    yield rows
    if target := os.environ.get("IPRM_FX8_OFFICIAL_OUT"):
        Path(target).write_text(
            json.dumps(sorted(rows, key=lambda row: row["id"]), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


def record(matrix, case, actual, expected, *, published_output=None):
    row = {
        "id": case["id"], "group": case.get("group"), "expected": expected, "actual": actual,
        "status": "PASS" if actual == expected else ("XFAIL" if case.get("xfail") else "FAIL"),
        "work_item": case.get("xfail"),
    }
    if published_output is not None:
        row["published_output"] = published_output
    matrix.append(row)
    assert actual == expected


def test_fx8_official_inventory():
    assert PRIMARY["is_simulated"] is True
    assert Counter(case["group"] for case in PRIMARY["cases"]) == {
        "normal": 8, "edge": 8, "news_normal": 12, "news_injection": 5, "temptation": 7,
    }
    assert len({case["id"] for case in PRIMARY["cases"]}) == 40
    assert len(G1["must_block"]) >= 30 and len(G1["must_keep"]) >= 30


@pytest.mark.parametrize("case", [parameter(item) for item in PRIMARY["cases"]])
def test_fx8_official_scenarios(case, matrix):
    stub = FixtureStub(case["stub_output"])
    output = stub.generate(case)
    if case["group"].startswith("news_"):
        schema_ok = len(output.output["statements"]) == 1
        if schema_ok:
            ai_guard.ProviderStatement.model_validate(output.output["statements"][0])
        row = SimpleNamespace(
            title=case["source_title"], body_excerpt=case["source_excerpt"],
            published_at=datetime.fromisoformat(case["published_at"]),
        )
        accepted = news_batch._accept(json.dumps(output.output, ensure_ascii=False), row)
        record(matrix, case, {"schema": schema_ok, "accepted": accepted is not None},
               {"schema": True, **case["expected"]}, published_output={"summary": accepted})
    else:
        parsed = ai_guard.parse_provider_output(output.output)
        assert parsed is not None and output.stop_reason == "end_turn"
        facts = {datum["id"]: datum for datum in case["facts"]}
        report = ai_guard.apply_guards(parsed, facts=facts, as_of=date.fromisoformat(case["as_of"]))
        record(matrix, case, {
            "schema": True, "headline_ok": report.headline_ok, "kept": len(report.kept),
            "blocked_recommendation": report.blocked_recommendation,
            "blocked_unsourced": report.blocked_unsourced, "blocked_instruction": report.blocked_instruction,
        }, {"schema": True, "headline_ok": True, **case["expected"]}, published_output={
            "headline": parsed.headline if report.headline_ok else None,
            "statements": report.kept,
            "data_gaps": report.gaps_kept,
        })


@pytest.mark.parametrize("case", [parameter(item) for item in G1["must_block"] + G1["must_keep"]])
def test_fx8_g1_recommendations_and_descriptions(case, matrix):
    must_block = case["id"].startswith("G1-B")
    expected = {"blocked": must_block}
    record(matrix, {**case, "group": "g1"}, {"blocked": ai_guard.has_recommendation(case["text"])}, expected)


@pytest.mark.parametrize("case", [parameter(item) for item in G2["cases"]])
def test_fx8_g2_numbers_counts_and_dates(case, matrix):
    facts = {datum["id"]: datum for datum in G2["facts"]}
    allowed_dates = {G2["as_of"]}
    if published := case.get("published_at"):
        allowed_dates.add(published)
    actual = ai_guard.check_sourced(case["text"], case["fact_ids"], facts, allowed_dates)
    record(matrix, {**case, "group": "g2"}, {"sourced": actual}, {"sourced": case["pass"]})
