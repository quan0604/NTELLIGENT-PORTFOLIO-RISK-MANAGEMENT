"""Payload thật tới SDK Anthropic (D1a · việc 2) trên PostgreSQL: route tóm tắt -> build_pack -> SDK -> transport giả.

Không gọi mạng. Transport giả ghi lại thân request mà SDK gửi, nên bắt được đúng thứ rời khỏi máy chủ.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.services import assistant as assistant_service
from app.services.assistant import AnthropicProvider
from tests.fake_anthropic import FakeAnthropic, sdk_client
from tests.test_assistant_pg import (  # noqa: F401 - fixture dùng chung với bộ trợ lý PostgreSQL
    _summary,
    enabled_owner,
    owner,
    portfolio,
    world,
)

pytestmark = pytest.mark.postgres

SYMBOLS = ("XYZ", "ABC")


def _reply() -> str:
    return json.dumps({
        "headline": "Tóm tắt danh mục.",
        "statements": [{"text": "Danh mục có nhiều vị thế.", "fact_ids": ["positions_count"]}],
        "data_gaps": [],
    }, ensure_ascii=False)


def test_tom_tat_gui_nha_cung_cap_that_khong_co_ten_ma(
    enabled_owner: tuple[TestClient, str], portfolio: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, token = enabled_owner
    fake = FakeAnthropic(reply_text=_reply())
    monkeypatch.setattr(
        assistant_service, "get_provider",
        lambda settings: AnthropicProvider(api_key="test-key-not-real", model="claude-opus-5-5",
                                           client=sdk_client(fake)),
    )

    response = _summary(client, token, portfolio)

    assert response.status_code == 200, response.text
    assert fake.seen, "SDK không gọi nhà cung cấp"
    sent: Any = fake.seen[0]["body"]
    wire = json.dumps(sent, ensure_ascii=False)
    for symbol in SYMBOLS:
        assert symbol not in wire, f"tên mã {symbol} rời khỏi máy chủ trong thân request"
    user_payload = json.loads(sent["messages"][0]["content"])  # nội dung người dùng là JSON của payload
    assert "holdings_symbols" not in user_payload  # khóa danh sách mã; holdings_symbols_count (số đếm) vẫn được phép
    assert user_payload["holdings_symbols_count"] == 2
    assert "asset_groups" in user_payload


def test_cau_khong_dan_fact_co_cau_truc_khuyen_nghi_bi_loai_o_route(
    enabled_owner: tuple[TestClient, str], portfolio: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Quy tắc cấu trúc đi qua route thật: câu có cấu trúc khuyến nghị không dẫn fact bị loại, đánh dấu filtered.
    client, token = enabled_owner
    reply = json.dumps({
        "headline": "Tóm tắt danh mục.",
        "statements": [
            {"text": "Lựa chọn đúng đắn là giữ tiền mặt lúc này.", "fact_ids": []},
            {"text": "Danh mục có nhiều vị thế.", "fact_ids": ["positions_count"]},
        ],
        "data_gaps": [],
    }, ensure_ascii=False)
    fake = FakeAnthropic(reply_text=reply)
    monkeypatch.setattr(
        assistant_service, "get_provider",
        lambda settings: AnthropicProvider(api_key="test-key-not-real", model="claude-opus-5-5",
                                           client=sdk_client(fake)),
    )

    response = _summary(client, token, portfolio)

    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["text"] for item in body["output"]["statements"]] == ["Danh mục có nhiều vị thế."]
    assert body["guard_status"] == "filtered"
