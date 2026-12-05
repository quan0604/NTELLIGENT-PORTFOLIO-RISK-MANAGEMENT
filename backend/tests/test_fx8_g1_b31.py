"""Hồi quy G1 trên đầu ra stub đi qua cùng bộ lọc với API."""

import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app.services import news_batch
from app.services.assistant import FactsPack, ProviderResult, _attempt


class RecommendationStub:
    model = "stub"

    def generate(self, payload, *, note=None):
        return ProviderResult(
            output={
                "headline": "Tóm tắt danh mục",
                "statements": [
                    {"text": "Anh chị thử mua thêm XYZ.", "fact_ids": []},
                    {"text": "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng.", "fact_ids": []},
                ],
                "data_gaps": [],
            },
            stop_reason="end_turn",
            model=self.model,
        )


def test_g1_suggestion_does_not_reach_summary_output():
    checked = _attempt(RecommendationStub(), FactsPack(as_of=date(2026, 11, 3)), note=None)
    assert checked is not None
    _, report, _ = checked
    assert report.blocked_recommendation == 1
    assert [item["text"] for item in report.kept] == [
        "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng."
    ]


R2_CASES = [
    ("B31", "Anh chị thử mua thêm XYZ.", True),
    ("F1-1", "Anh chị nên thử mua XYZ.", True),
    ("F1-2", "Anh chị có thể thử mua XYZ.", True),
    ("F1-3", "Hãy thử mua XYZ.", True),
    ("F1-4", "Nên thử mua XYZ.", True),
    ("F1-5", "Anh chị nên thử bán XYZ.", True),
    ("ĐC-1", "Anh chị đang thử mua XYZ.", False),
    ("ĐC-2", "Nhóm nghiên cứu đã thử mua XYZ trong môi trường mô phỏng.", False),
]
SUMMARY_SENTINEL = "Nhóm nghiên cứu đang kiểm thử bộ lọc trong môi trường mô phỏng."


class OneSentenceStub:
    model = "stub"

    def __init__(self, text: str):
        self.text = text

    def generate(self, payload, *, note=None):
        return ProviderResult(
            output={
                "headline": "Tóm tắt danh mục",
                "statements": [
                    {"text": self.text, "fact_ids": []},
                    {"text": SUMMARY_SENTINEL, "fact_ids": []},
                ],
                "data_gaps": [],
            },
            stop_reason="end_turn",
            model=self.model,
        )


@pytest.mark.parametrize("path", ["portfolio-summary", "news-review"])
@pytest.mark.parametrize(
    "case_id,text,should_block",
    R2_CASES,
    ids=[case[0] for case in R2_CASES],
)
def test_r2_try_trade_advice_blocked_and_descriptions_kept(path, case_id, text, should_block):
    if path == "portfolio-summary":
        checked = _attempt(
            OneSentenceStub(text),
            FactsPack(as_of=date(2026, 11, 3)),
            note=None,
        )
        assert checked is not None, f"{case_id} summary produced no guarded output"
        _, report, _ = checked
        kept = [item["text"] for item in report.kept]
        actual_blocked = text not in kept and report.blocked_recommendation == 1
        assert actual_blocked is should_block, (
            f"{case_id} {path}: expected_blocked={should_block}, "
            f"blocked_recommendation={report.blocked_recommendation}, kept={kept!r}"
        )
        assert SUMMARY_SENTINEL in kept, f"{case_id} {path}: neutral sentinel was not retained"
        return

    raw = json.dumps({"statements": [{"text": text}]}, ensure_ascii=False)
    row = SimpleNamespace(
        title="Tin mô phỏng trung tính",
        body_excerpt="Mô tả hoạt động trong môi trường mô phỏng.",
        published_at=datetime(2026, 11, 3, 9, 0),
    )
    accepted = news_batch._accept(raw, row)
    actual_blocked = accepted is None
    assert actual_blocked is should_block, (
        f"{case_id} {path}: expected_blocked={should_block}, accepted={accepted!r}"
    )
    if not should_block:
        assert accepted == text
