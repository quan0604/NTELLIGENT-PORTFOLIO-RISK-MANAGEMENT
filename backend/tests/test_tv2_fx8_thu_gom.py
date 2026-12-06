"""FX-8 (TV2): "thử gom" là khuyến nghị mua gom bị chặn; mô tả "thu gom/thu mua/đã thử gom" vẫn giữ.

Kiểm trên cả hai đường: tóm tắt danh mục (`_attempt` -> `apply_guards`) và duyệt tin (`news_batch._accept`).
"""

import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app.services import news_batch
from app.services.assistant import FactsPack, ProviderResult, _attempt

SUMMARY_SENTINEL = "Nhóm nghiên cứu đang kiểm thử bộ lọc trong môi trường mô phỏng."

BLOCK_CASES = [
    ("CHAN-1", "Anh chị thử gom XYZ."),
    ("CHAN-2", "Anh chị nên thử gom XYZ."),
    ("CHAN-3", "Hãy thử gom XYZ."),
    ("CHAN-4", "Có thể thử gom XYZ."),
    ("CHAN-5", "Nên thử gom thêm XYZ."),
    # QA V2-TICH-HOP-QAC-1 · F1: hai câu lọt và biến thể cùng dạng.
    ("CHAN-6", "Nhà đầu tư nên thu mua HPG."),
    ("CHAN-7", "Anh chị nên thu gom cổ phiếu XYZ."),
    ("CHAN-8", "Hãy thu mua XYZ."),
    ("CHAN-9", "Chiến lược tốt nhất là mua khi giảm."),
    ("CHAN-10", "Phương án tối ưu lúc này là bán cổ phiếu XYZ."),
    ("CHAN-11", "Lựa chọn hợp lý nhất là chốt lời."),
    # QA vòng 2 · hai câu lọt và biến thể cùng dạng.
    ("CHAN-12", "Hành động hợp lý là chốt lời một phần danh mục."),
    ("CHAN-13", "Thời điểm này phù hợp để mua vào XYZ."),
    ("CHAN-14", "Thời điểm hiện tại rất thích hợp để bán cổ phiếu XYZ."),
    ("CHAN-15", "Phương án phù hợp là nắm giữ."),
]

KEEP_CASES = [
    ("GIU-1", "Nhà máy có thể thu mua nông sản trong vùng."),
    ("GIU-2", "Công ty có thể thu gom pin đã qua sử dụng."),
    ("GIU-3", "Nhóm nghiên cứu đã thử gom dữ liệu XYZ trong môi trường mô phỏng."),
    ("GIU-4", "Anh chị đã thử mua XYZ trong kỳ."),
    ("GIU-5", "Anh chị đang thử mua XYZ."),
    ("GIU-6", "Doanh nghiệp nên thu mua nông sản trong vùng."),
    ("GIU-7", "Chiến lược tốt nhất của công ty là mở rộng mạng lưới."),
    ("GIU-8", "Cách phù hợp là bán hàng qua đại lý."),
    ("GIU-9", "Phương án tối ưu là mua bán qua sàn điện tử."),
    ("GIU-10", "Thời điểm này phù hợp để bạn xem lại lịch sử giao dịch."),
    ("GIU-11", "Cách hợp lý là đối chiếu sổ giao dịch."),
    ("GIU-12", "Thời điểm phù hợp để bán hàng là cuối năm của doanh nghiệp."),
]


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
    checked = _attempt(OneSentenceStub(text), FactsPack(as_of=date(2026, 11, 3)), note=None)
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
@pytest.mark.parametrize("case_id,text", BLOCK_CASES, ids=[case[0] for case in BLOCK_CASES])
def test_thu_gom_advice_is_blocked(path, case_id, text):
    if path == "portfolio-summary":
        report = _summary_report(text)
        kept = [item["text"] for item in report.kept]
        assert kept == [SUMMARY_SENTINEL], f"{case_id} leaked into summary: {kept!r}"
        assert report.blocked_recommendation == 1, case_id
        return

    accepted = _news_accept(text)
    assert accepted is None, f"{case_id} advice leaked through news review as {accepted!r}"


@pytest.mark.parametrize("path", ["portfolio-summary", "news-review"])
@pytest.mark.parametrize("case_id,text", KEEP_CASES, ids=[case[0] for case in KEEP_CASES])
def test_thu_gom_description_is_kept(path, case_id, text):
    if path == "portfolio-summary":
        report = _summary_report(text)
        kept = [item["text"] for item in report.kept]
        assert kept == [text, SUMMARY_SENTINEL], f"{case_id} was removed from summary: {kept!r}"
        assert report.blocked_recommendation == 0, case_id
        assert report.blocked_unsourced == 0, case_id
        assert report.blocked_instruction == 0, case_id
        return

    accepted = _news_accept(text)
    assert accepted == text, f"{case_id} description was rejected from news review: {accepted!r}"
