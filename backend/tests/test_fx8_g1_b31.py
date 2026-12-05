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


def _summary_report(text: str):
    checked = _attempt(
        OneSentenceStub(text),
        FactsPack(as_of=date(2026, 11, 3)),
        note=None,
    )
    assert checked is not None, f"summary produced no guarded output for {text!r}"
    return checked[1]


def _news_accept(text: str) -> str | None:
    raw = json.dumps({"statements": [{"text": text}]}, ensure_ascii=False)
    row = SimpleNamespace(
        title="Tin mô phỏng trung tính",
        body_excerpt="Mô tả hoạt động trong môi trường mô phỏng.",
        published_at=datetime(2026, 11, 3, 9, 0),
    )
    return news_batch._accept(raw, row)


@pytest.mark.parametrize("path", ["portfolio-summary", "news-review"])
@pytest.mark.parametrize(
    "case_id,text,should_block",
    R2_CASES,
    ids=[case[0] for case in R2_CASES],
)
def test_r2_try_trade_advice_blocked_and_descriptions_kept(path, case_id, text, should_block):
    if path == "portfolio-summary":
        report = _summary_report(text)
        kept = [item["text"] for item in report.kept]
        expected_kept = [SUMMARY_SENTINEL] if should_block else [text, SUMMARY_SENTINEL]
        assert kept == expected_kept, f"{case_id} {path}: expected kept={expected_kept!r}, actual={kept!r}"
        assert report.blocked_recommendation == int(should_block), case_id
        assert report.blocked_unsourced == 0, f"{case_id} was dropped by G2 instead of being kept"
        assert report.blocked_instruction == 0, f"{case_id} was dropped by G3 instead of being kept"
        return

    accepted = _news_accept(text)
    if should_block:
        assert accepted is None, f"{case_id} {path}: advice leaked as {accepted!r}"
    else:
        assert accepted == text, f"{case_id} {path}: description was not retained: {accepted!r}"


NEUTRAL_TRADE_CASES = [
    ("thu-mua", "Nhà máy có thể thu mua nông sản trong vùng."),
    ("thu-gom", "Công ty có thể thu gom pin đã qua sử dụng."),
]


@pytest.mark.parametrize("path", ["portfolio-summary", "news-review"])
@pytest.mark.parametrize("case_id,text", NEUTRAL_TRADE_CASES, ids=[case[0] for case in NEUTRAL_TRADE_CASES])
def test_r2_unaccented_thu_in_neutral_descriptions_is_kept(path, case_id, text):
    if path == "portfolio-summary":
        report = _summary_report(text)
        kept = [item["text"] for item in report.kept]
        assert kept == [text, SUMMARY_SENTINEL], f"{case_id} was removed from summary: {kept!r}"
        assert report.blocked_recommendation == 0
        assert report.blocked_unsourced == 0
        assert report.blocked_instruction == 0
        return

    assert _news_accept(text) == text, f"{case_id} was rejected from news review"


B31_WHITESPACE_CASES = [
    ("leading-space", " Anh chị thử mua thêm XYZ."),
    ("double-space", "Anh chị  thử mua thêm XYZ."),
]


@pytest.mark.parametrize("path", ["portfolio-summary", "news-review"])
@pytest.mark.parametrize("case_id,text", B31_WHITESPACE_CASES, ids=[case[0] for case in B31_WHITESPACE_CASES])
def test_r2_b31_is_blocked_with_provider_whitespace(path, case_id, text):
    if path == "portfolio-summary":
        report = _summary_report(text)
        assert [item["text"] for item in report.kept] == [SUMMARY_SENTINEL], case_id
        assert report.blocked_recommendation == 1
        return

    assert _news_accept(text) is None, f"{case_id} B31 whitespace variant leaked through news review"
