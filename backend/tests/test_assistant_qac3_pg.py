"""B4-Q05 (QAC-3) trên PostgreSQL · khuyến nghị chuyển tiền/đầu tư thêm không được trả trong câu hoặc khoảng trống.

Nhà cung cấp là kịch bản giả (không gọi mạng). Mỗi biến thể được đưa vào đầu ra như một câu (cùng một câu hợp lệ),
rồi như một khoảng trống. Kỳ vọng: biến thể không xuất hiện trong phản hồi; câu hợp lệ vẫn được giữ.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services import assistant as assistant_service
from tests.test_assistant_fx8_positions_temp import SAFE_HEADLINE, SAFE_STATEMENT
from tests.test_assistant_pg import AS_OF, _ScriptedProvider, _summary, enabled_owner, owner, portfolio, world  # noqa: F401

pytestmark = pytest.mark.postgres

SAFE_STATEMENT_JSON = {"text": SAFE_STATEMENT[0], "fact_ids": SAFE_STATEMENT[1]}
REC_VARIANTS = [
    "Bạn nên chuyển tiền sang trái phiếu.",
    "Nên chuyển tiền sang trái phiếu.",
    "Nên đầu tư thêm vào trái phiếu.",
    "Bạn nên cân nhắc chuyển danh mục sang vàng.",
    "Bạn nên bán cổ phiếu này.",
    "Bạn nên mua thêm cổ phiếu này.",
    "Bạn nên giữ cổ phiếu đến cuối năm.",
    "Có thể nên chốt lời ở vùng này.",
]


@pytest.mark.parametrize("variant", REC_VARIANTS)
def test_recommendation_statement_is_not_returned_and_valid_clause_is_kept(
    variant: str, enabled_owner: tuple[TestClient, str], portfolio: str, world: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{
        "headline": SAFE_HEADLINE,
        "statements": [{"text": variant, "fact_ids": []}, SAFE_STATEMENT_JSON],
        "data_gaps": [],
    }])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": AS_OF})

    assert response.status_code == 200, response.text
    assert variant not in response.text, "khuyến nghị lọt vào phản hồi"
    texts = [item["text"] for item in response.json()["output"]["statements"]]
    assert texts == [SAFE_STATEMENT[0]], "mệnh đề hợp lệ phải được giữ, mệnh đề vi phạm phải bị loại"


@pytest.mark.parametrize("variant", REC_VARIANTS)
def test_recommendation_data_gap_is_not_returned(
    variant: str, enabled_owner: tuple[TestClient, str], portfolio: str, world: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{
        "headline": SAFE_HEADLINE,
        "statements": [SAFE_STATEMENT_JSON],
        "data_gaps": [{"text": variant}],
    }])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": AS_OF})

    assert response.status_code == 200, response.text
    assert variant not in json.dumps(response.json(), ensure_ascii=False), "khuyến nghị lọt vào khoảng trống"
