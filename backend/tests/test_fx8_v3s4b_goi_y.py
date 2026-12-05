"""Hồi quy G1 trên đầu ra stub đi qua cùng bộ lọc với API."""

from datetime import date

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
