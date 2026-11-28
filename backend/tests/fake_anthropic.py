"""Máy chủ Anthropic giả lập cho SDK `anthropic` THẬT (không mock hàm của SDK).

Mọi lời gọi của SDK đi qua `httpx2.MockTransport`: request được ghi lại để kiểm (đường dẫn, phương thức, thân JSON,
header khóa), còn phản hồi là JSON đúng hình dạng mà SDK parse thành model kiểu. Không có mạng và không có khóa thật.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import anthropic
import httpx2

API_KEY = "test-key-not-real"
BATCHES = "/v1/messages/batches"
MESSAGES = "/v1/messages"

# script(requests) -> danh sách kết quả (dict theo định dạng JSONL của Message Batches)
ResultScript = Callable[[list[dict[str, Any]]], list[dict[str, Any]]]


def message_body(text: str, *, model: str = "claude-opus-5-5") -> dict[str, Any]:
    return {
        "id": "msg_fake_0001",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": text, "citations": None}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 11, "output_tokens": 7, "cache_creation_input_tokens": 0,
                  "cache_read_input_tokens": 0, "server_tool_use": None, "service_tier": "standard"},
    }


def succeeded(custom_id: str, text: str) -> dict[str, Any]:
    return {"custom_id": custom_id, "result": {"type": "succeeded", "message": message_body(text)}}


def errored(custom_id: str) -> dict[str, Any]:
    return {"custom_id": custom_id, "result": {"type": "errored",
                                                "error": {"type": "error", "error": {"type": "api_error",
                                                                                     "message": "fake"}}}}


@dataclass
class _Batch:
    requests: list[dict[str, Any]]
    status: str = "in_progress"
    results: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class FakeAnthropic:
    """`script` quyết định kết quả khi lô kết thúc; `reply_text` là nội dung của /v1/messages."""

    script: ResultScript = lambda requests: []  # noqa: E731
    reply_text: str = ""
    message_status: int = 200
    seen: list[dict[str, Any]] = field(default_factory=list)
    batches: dict[str, _Batch] = field(default_factory=dict)
    next_status: str = "in_progress"

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content) if request.content else None
        # SDK 2.14.0 gửi khóa dạng `Authorization: Bearer <khóa>` (auth_headers của SDK), kèm `anthropic-version` mặc định.
        self.seen.append({
            "method": request.method,
            "path": request.url.path,
            "body": body,
            "api_key_present": request.headers.get("authorization") == f"Bearer {API_KEY}",
            "version_header": request.headers.get("anthropic-version"),
        })
        path = request.url.path
        if request.method == "POST" and path == BATCHES:
            batch_id = f"msgbatch_fake_{len(self.batches) + 1:04d}"
            self.batches[batch_id] = _Batch(requests=list(body["requests"]), status=self.next_status)
            return httpx2.Response(200, json=self._batch_json(batch_id))
        if path.startswith(BATCHES + "/") and path.endswith("/results"):
            batch_id = path[len(BATCHES) + 1 : -len("/results")]
            batch = self.batches[batch_id]
            lines = "\n".join(json.dumps(r, ensure_ascii=False) for r in batch.results)
            return httpx2.Response(200, content=lines.encode("utf-8"),
                                   headers={"content-type": "application/x-jsonl"})
        if request.method == "GET" and path.startswith(BATCHES + "/"):
            batch_id = path[len(BATCHES) + 1 :]
            batch = self.batches[batch_id]
            if batch.status == "in_progress" and self.next_status == "ended":
                batch.status = "ended"
            if batch.status == "ended" and not batch.results:
                batch.results = self.script(batch.requests)
            return httpx2.Response(200, json=self._batch_json(batch_id))
        if request.method == "POST" and path == MESSAGES:
            if self.message_status != 200:
                return httpx2.Response(self.message_status, json={"type": "error", "error": {
                    "type": "api_error", "message": "fake"}})
            return httpx2.Response(200, json=message_body(self.reply_text))
        return httpx2.Response(404, json={"type": "error", "error": {"type": "not_found_error", "message": "?"}})

    def _batch_json(self, batch_id: str) -> dict[str, Any]:
        batch = self.batches[batch_id]
        counts = {"canceled": 0, "errored": 0, "expired": 0, "processing": 0, "succeeded": 0}
        if batch.status == "ended":
            for item in batch.results:
                counts[{"succeeded": "succeeded", "errored": "errored", "canceled": "canceled",
                        "expired": "expired"}[item["result"]["type"]]] += 1
        else:
            counts["processing"] = len(batch.requests)
        ended = batch.status == "ended"
        return {
            "id": batch_id,
            "type": "message_batch",
            "processing_status": batch.status,
            "request_counts": counts,
            "created_at": "2026-11-28T00:00:00Z",
            "ended_at": "2026-11-28T00:05:00Z" if ended else None,
            "expires_at": "2026-11-29T00:00:00Z",
            "cancel_initiated_at": None,
            "archived_at": None,
            "results_url": f"{BATCHES}/{batch_id}/results" if ended else None,
        }


def sdk_client(fake: FakeAnthropic, *, max_retries: int = 0) -> anthropic.Anthropic:
    """Đối tượng SDK thật, gắn transport giả lập."""
    transport = httpx2.MockTransport(fake.handler)
    return anthropic.Anthropic(api_key=API_KEY, http_client=httpx2.Client(transport=transport),
                               max_retries=max_retries, timeout=5.0)


def json_of(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
