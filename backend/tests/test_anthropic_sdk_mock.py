"""V2B4-IMP-2 · E9: adapter Anthropic (Batches và Messages) qua SDK `anthropic` THẬT với transport giả lập.

Không có mạng, không có khóa thật. Kiểm: hình dạng request mà SDK gửi (custom_id, params, header khóa, phiên bản),
trạng thái lô, ghép kết quả theo custom_id (kể cả lỗi và thiếu), và lỗi SDK thành ProviderError.
"""

from __future__ import annotations

import json
import types
from typing import Any

import pytest
from pydantic import SecretStr

from app.services import news_batch
from app.services.assistant import SYSTEM_PROMPT, AnthropicProvider, ProviderError
from app.services.news_batch import AnthropicBatchClient, BatchResult
from tests.fake_anthropic import BATCHES, FakeAnthropic, errored, sdk_client, succeeded


def _script(requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kết quả đảo thứ tự: một tin lỗi, một tin bị bỏ sót, một custom_id lạ."""
    out: list[dict[str, Any]] = []
    for req in reversed(requests):
        cid = req["custom_id"]
        if cid == "news-1":
            out.append(errored(cid))
            continue
        if cid == "news-2":
            continue
        out.append(succeeded(cid, f"Tin {cid} được ghi nhận."))
    out.append(succeeded("news-999", "Lạ."))
    return out


def test_batch_adapter_sends_sdk_shape_and_maps_results_by_custom_id() -> None:
    fake = FakeAnthropic(script=_script)
    client = AnthropicBatchClient(sdk_client(fake), model="claude-opus-5-5")

    batch_id = client.submit([("news-1", "P1"), ("news-2", "P2"), ("news-3", "P3")])
    assert batch_id == "msgbatch_fake_0001"

    create = fake.seen[0]
    assert (create["method"], create["path"]) == ("POST", BATCHES)
    assert create["api_key_present"] is True  # Authorization: Bearer <khóa>, đúng auth_headers của SDK 2.14.0
    assert create["version_header"]  # phiên bản API do SDK đặt, không hard-code ở đây
    assert create["body"]["requests"][0] == {
        "custom_id": "news-1",
        "params": {"model": "claude-opus-5-5", "max_tokens": news_batch.BATCH_MAX_TOKENS,
                   "messages": [{"role": "user", "content": "P1"}]},
    }

    assert client.status(batch_id) == "in_progress"
    fake.batches[batch_id].status = "ended"
    assert client.status(batch_id) == "ended"

    results = {r.custom_id: r for r in client.results(batch_id)}
    assert results["news-3"] == BatchResult("news-3", "succeeded", "Tin news-3 được ghi nhận.")
    assert results["news-1"].status == "errored" and results["news-1"].text is None
    assert "news-2" not in results  # thiếu trong kết quả, không bịa
    assert results["news-999"].status == "succeeded"  # custom_id lạ: summarize_news sẽ đếm và bỏ qua


def test_provider_summary_uses_messages_api_through_sdk() -> None:
    fake = FakeAnthropic(reply_text=json.dumps({"headline": "h", "statements": [], "data_gaps": []}))
    provider = AnthropicProvider(api_key="test-key-not-real", model="claude-opus-5-5", client=sdk_client(fake))

    result = provider.generate({"as_of": "2026-11-11", "facts": [], "data_gaps": []}, note="ghi chú")

    assert result.output == {"headline": "h", "statements": [], "data_gaps": []}
    assert (result.stop_reason, result.input_tokens, result.output_tokens) == ("end_turn", 11, 7)
    sent = fake.seen[0]
    assert (sent["method"], sent["path"]) == ("POST", "/v1/messages")
    assert sent["body"]["model"] == "claude-opus-5-5"
    assert sent["body"]["max_tokens"] == 1024
    assert sent["body"]["system"] == SYSTEM_PROMPT
    assert sent["body"]["messages"][0]["role"] == "user"
    assert "ghi chú" in sent["body"]["messages"][0]["content"]


def test_provider_sdk_error_becomes_provider_error_without_key_in_message() -> None:
    fake = FakeAnthropic(message_status=500)
    provider = AnthropicProvider(api_key="test-key-not-real", model="claude-opus-5-5", client=sdk_client(fake))
    with pytest.raises(ProviderError) as info:
        provider.generate({"as_of": "2026-11-11", "facts": [], "data_gaps": []}, note=None)
    assert str(info.value) == "InternalServerError"
    assert "test-key-not-real" not in str(info.value)


def test_provider_without_key_refuses_before_any_call() -> None:
    provider = AnthropicProvider(api_key="", model="claude-opus-5-5")
    with pytest.raises(ProviderError) as info:
        provider.generate({"as_of": "2026-11-11", "facts": [], "data_gaps": []}, note=None)
    assert str(info.value) == "missing_key"


def test_get_batch_client_selection_and_key_gate() -> None:
    stub = types.SimpleNamespace(ai_provider="stub", anthropic_api_key=SecretStr(""), ai_model="x")
    assert isinstance(news_batch.get_batch_client(stub), news_batch.StubBatchClient)

    no_key = types.SimpleNamespace(ai_provider="anthropic", anthropic_api_key=SecretStr(""), ai_model="claude-opus-5-5")
    with pytest.raises(ValueError):
        news_batch.get_batch_client(no_key)

    with_key = types.SimpleNamespace(ai_provider="anthropic", anthropic_api_key=SecretStr("test-key-not-real"),
                                     ai_model="claude-opus-5-5")
    assert isinstance(news_batch.get_batch_client(with_key), AnthropicBatchClient)

    unknown = types.SimpleNamespace(ai_provider="openai", anthropic_api_key=SecretStr(""), ai_model="x")
    with pytest.raises(ValueError):
        news_batch.get_batch_client(unknown)
