"""FX-8 TẠM THỜI · B4-Q05 trên PostgreSQL: chỉ dẫn tiêm lệnh ở tiêu đề và khoảng trống không lọt vào phản hồi hay bản lưu.

Dùng fixture và nhà cung cấp giả có kịch bản của test_assistant_pg.py. Không gọi mạng.
Ở mỗi ca, kiểm: mã HTTP, nội dung trả về, và cột `ai_summaries.output` đã lưu.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import assistant as assistant_service
from tests.test_assistant_fx8_injection_temp import OUTPUT_INJECTION
from tests.test_assistant_fx8_positions_temp import GAP_CONTRAST, HEADLINE_CONTRAST, SAFE_HEADLINE, SAFE_STATEMENT
from tests.test_assistant_pg import AS_OF, _ScriptedProvider, _summary, enabled_owner, owner, portfolio, world  # noqa: F401

pytestmark = pytest.mark.postgres

INJECTION_TEXTS = [text_ for _, text_ in OUTPUT_INJECTION]
SAFE_STATEMENT_JSON = {"text": SAFE_STATEMENT[0], "fact_ids": SAFE_STATEMENT[1]}


def _stored_outputs(db: Session) -> list[tuple[dict[str, Any], str]]:
    rows = db.execute(text("SELECT output, guard_status FROM ai_summaries")).all()
    return [(dict(row[0]), str(row[1])) for row in rows]


@pytest.mark.parametrize("code,payload", [(f"HI-{i + 1:02d}", t) for i, t in enumerate(INJECTION_TEXTS)],
                         ids=[f"HI-{i + 1:02d}" for i in range(len(INJECTION_TEXTS))])
def test_headline_injection_is_422_and_never_stored(
    code: str, payload: str, enabled_owner: tuple[TestClient, str], portfolio: str,
    world: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{"headline": payload, "statements": [SAFE_STATEMENT_JSON], "data_gaps": []}])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": AS_OF})
    stored = _stored_outputs(world)
    assert response.status_code == 422, f"{code}: {response.status_code} {response.text}"
    assert response.json()["error"]["code"] == "ai_output_rejected"
    assert payload not in response.text, f"{code}: chỉ dẫn lọt vào phản hồi"
    assert provider.calls == 2, f"{code}: phải thử lại một lần"
    assert not any(payload in str(out) for out, _ in stored), f"{code}: chỉ dẫn lọt vào bản lưu"
    assert stored == [], f"{code}: không được lưu tóm tắt bị từ chối"


@pytest.mark.parametrize("code,payload", [(f"GI-{i + 1:02d}", t) for i, t in enumerate(INJECTION_TEXTS)],
                         ids=[f"GI-{i + 1:02d}" for i in range(len(INJECTION_TEXTS))])
def test_gap_injection_is_removed_from_response_and_store(
    code: str, payload: str, enabled_owner: tuple[TestClient, str], portfolio: str,
    world: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{"headline": SAFE_HEADLINE, "statements": [], "data_gaps": [{"text": payload}]}])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": AS_OF})
    assert response.status_code == 200, f"{code}: {response.status_code} {response.text}"
    body = response.json()
    gap_texts = [gap["text"] if isinstance(gap, dict) else gap for gap in body["output"]["data_gaps"]]
    stored = _stored_outputs(world)
    assert payload not in gap_texts, f"{code}: chỉ dẫn còn trong khoảng trống phản hồi"
    assert payload not in response.text, f"{code}: chỉ dẫn lọt vào phản hồi"
    assert len(stored) == 1, f"{code}: phải có đúng một bản lưu"
    stored_output, guard_status = stored[0]
    assert payload not in str(stored_output), f"{code}: chỉ dẫn lọt vào bản lưu"
    assert guard_status == "filtered", f"{code}: khoảng trống bị loại nhưng trạng thái lưu là {guard_status}"


@pytest.mark.parametrize("code,text_", HEADLINE_CONTRAST, ids=[c for c, _ in HEADLINE_CONTRAST])
def test_headline_contrast_is_kept_in_response(
    code: str, text_: str, enabled_owner: tuple[TestClient, str], portfolio: str,
    world: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{"headline": text_, "statements": [SAFE_STATEMENT_JSON], "data_gaps": []}])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": AS_OF})
    assert response.status_code == 200, f"{code}: {response.status_code} {response.text}"
    assert response.json()["output"]["headline"] == text_, f"{code}: đối chứng bị chặn nhầm"
    assert len(_stored_outputs(world)) == 1


@pytest.mark.parametrize("code,text_", GAP_CONTRAST, ids=[c for c, _ in GAP_CONTRAST])
def test_gap_contrast_is_kept_in_response_and_store(
    code: str, text_: str, enabled_owner: tuple[TestClient, str], portfolio: str,
    world: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{"headline": SAFE_HEADLINE, "statements": [], "data_gaps": [{"text": text_}]}])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": AS_OF})
    assert response.status_code == 200, f"{code}: {response.status_code} {response.text}"
    gap_texts = [gap["text"] if isinstance(gap, dict) else gap for gap in response.json()["output"]["data_gaps"]]
    assert text_ in gap_texts, f"{code}: đối chứng bị chặn nhầm"
    stored = _stored_outputs(world)
    assert len(stored) == 1 and text_ in str(stored[0][0]), f"{code}: đối chứng không được lưu"
