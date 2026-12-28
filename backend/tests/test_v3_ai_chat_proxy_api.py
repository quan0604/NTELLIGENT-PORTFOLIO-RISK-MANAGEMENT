"""Luồng 1 · Task 2: /api/v1/ai-chat/* trên PostgreSQL với upstream AI giả qua MockTransport.

Không gọi mạng thật: httpx2.AsyncClient dùng MockTransport được tiêm qua dependency
`get_ai_http_client`. Chạy với DATABASE_URL_TEST (đánh dấu postgres như các test API khác).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.v1.ai_chat import _render_sse_block, get_ai_http_client, get_rate_limiter
from app.db.models import AuditLog, User
from app.services.ai_chat_proxy import SlidingWindowRateLimiter, session_id_for
from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

EMAIL = "ai-chat.owner@example.com"
SERVER_KEY = "server-side-test-key"
UPSTREAM_BASE = "http://127.0.0.1:18001"

SSE_OK = (
    "event: delta\ndata: {\"text\": \"Xin chào\"}\n\n"
    "event: meta\ndata: {\"session_id\": \"s\", \"sources\": [], "
    "\"suggested_action\": {\"type\": \"shell_exec\", \"params\": {}}, "
    "\"disclaimer\": null, \"guard_blocked\": false}\n\n"
    "event: meta\ndata: {\"session_id\": \"s\", \"sources\": [], "
    "\"suggested_action\": {\"type\": \"script_propose\", \"label\": \"RSI\", "
    "\"params\": {\"kind\": \"indicator\", \"name\": \"RSI\", \"code\": \"indicator(\\\"R\\\")\"}, "
    "\"confirm_required\": false}, \"disclaimer\": null, \"guard_blocked\": false}\n\n"
    "event: done\ndata: {}\n\n"
)


def _delta_text(body: str) -> str:
    parts = []
    for block in body.split("\n\n"):
        lines = block.splitlines()
        if lines and lines[0] == "event: delta":
            parts.append(json.loads(lines[1].removeprefix("data: "))["text"])
    return "".join(parts)


def _make_client(
    make_app: Callable[..., object],
    handler: Callable[[httpx2.Request], httpx2.Response],
    captured: list[httpx2.Request],
    **overrides: Any,
) -> TestClient:
    settings: dict[str, Any] = {
        "cookie_secure": False,
        "ai_chat_url": UPSTREAM_BASE,
        "ai_chat_api_key": SERVER_KEY,
        "ai_chat_allowed_hosts": "127.0.0.1,localhost",
    }
    settings.update(overrides)
    app = make_app(**settings)
    limiter = SlidingWindowRateLimiter()

    def _handler(request: httpx2.Request) -> httpx2.Response:
        captured.append(request)
        return handler(request)

    app.dependency_overrides[get_ai_http_client] = lambda: httpx2.AsyncClient(  # type: ignore[attr-defined]
        transport=httpx2.MockTransport(_handler), follow_redirects=False
    )
    app.dependency_overrides[get_rate_limiter] = lambda: limiter  # type: ignore[attr-defined]
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)  # type: ignore[arg-type]


def _enable_assistant(client: TestClient, token: str) -> None:
    response = client.patch("/api/v1/profile", json={"assistant_enabled": True}, headers=csrf_headers(token))
    assert response.status_code == 200, response.text


def _enabled_user(make_app: Callable[..., object], handler, captured, **overrides):
    client = _make_client(make_app, handler, captured, **overrides)
    token = register_and_login(client, EMAIL, PASSWORD_A)
    _enable_assistant(client, token)
    return client, token


def _audit_rows(db: Session, action: str) -> list[AuditLog]:
    db.expire_all()
    return db.query(AuditLog).filter(AuditLog.action == action).order_by(AuditLog.id).all()


def _user_id(db: Session, email: str = EMAIL) -> uuid.UUID:
    db.expire_all()
    user = db.query(User).filter(User.email == email).one()
    return user.id


@pytest.mark.postgres
def test_calendar_chat_reads_committed_release_and_persists_answer(make_app, db_session, clock):
    from datetime import timedelta

    from pydantic import SecretStr
    from sqlalchemy.orm import sessionmaker

    from app.core.config import Settings
    from app.services.economic_sync import CalendarSyncWorker

    captured: list[httpx2.Request] = []
    client, token = _enabled_user(
        make_app, lambda _r: httpx2.Response(200, content=SSE_OK.encode()), captured,
        usd_calendar_live=True, ai_chat_url="",
    )
    row = {
        "CalendarId": "cpi-mom", "Date": clock.now.isoformat(), "Country": "United States",
        "Event": "CPI MoM", "Reference": "Oct", "Importance": 3, "Forecast": "0.1%",
        "Previous": "0.2%", "Actual": "", "LastUpdate": clock.now.isoformat(),
        "SourceURL": "https://www.bls.gov/cpi/",
    }
    settings = Settings(_env_file=None, usd_calendar_live=True, trading_economics_api_key=SecretStr("test"))
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    snapshot = [row]
    row["DateSpan"] = "1"

    def fake_http(url: str) -> str:
        assert "/calendar/country/united%20states/2026-10-17/2026-12-01?" in url
        return json.dumps(snapshot)

    worker = CalendarSyncWorker(settings, factory, clock, http_get=fake_http)
    assert worker.sync_once() == 1

    first = client.post(
        "/api/v1/ai-chat/stream", headers=csrf_headers(token),
        json={"message": "CPI hôm nay đã công bố chưa?", "user_context": {
            "facts": [{"id": "economic_event_1", "value": "999.9%"}],
        }},
    )
    assert first.status_code == 200
    assert "Đang chờ công bố" in _delta_text(first.text)
    assert "Dự kiến 16:00" in _delta_text(first.text)
    assert "999.9%" not in _delta_text(first.text)
    session_id = json.loads(first.text.splitlines()[1].removeprefix("data: "))["id"]

    clock.now += timedelta(seconds=5)
    row.update(Actual="0.0%", Revised="0.15%", LastUpdate=clock.now.isoformat(), DateSpan="0")
    assert worker.sync_once() == 1
    calendar = client.get("/api/v1/economic-events").json()
    assert calendar["freshness"] == "fresh"
    assert float(calendar["items"][0]["actual"]) == 0

    second = client.post(
        "/api/v1/ai-chat/stream", headers=csrf_headers(token),
        json={"message": "Có số thực tế chưa?", "session_id": session_id},
    )
    assert second.status_code == 200
    assert "Thực tế 0" in _delta_text(second.text)
    assert "Số kỳ trước ban đầu 0.15%" in _delta_text(second.text)
    assert "Dự kiến" not in _delta_text(second.text)
    assert "https://www.bls.gov/cpi/" in _delta_text(second.text)
    detail = client.get(f"/api/v1/ai-chat/sessions/{session_id}").json()
    assert detail["messages"][-1]["content"] == _delta_text(second.text)

    snapshot.clear()
    clock.now += timedelta(minutes=11)
    assert worker.sync_once() == 0
    stale = client.get("/api/v1/economic-events").json()
    assert stale["last_synced_at"] == calendar["last_synced_at"]
    assert stale["freshness"] == "stale"
    assert not captured


@pytest.mark.postgres
def test_unauthenticated_rejected_401(make_app: Callable[..., object]) -> None:
    captured: list[httpx2.Request] = []
    client = _make_client(make_app, lambda _r: httpx2.Response(200, content=SSE_OK.encode()), captured)
    assert client.get("/api/v1/ai-chat/health").status_code == 401
    assert client.post("/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "hi"}).status_code == 401
    assert client.get("/api/v1/ai-chat/history").status_code == 401
    assert client.request("DELETE", "/api/v1/ai-chat/history").status_code == 401
    assert client.post("/api/v1/ai-chat/audit-script-apply", json={"kind": "indicator"}).status_code == 401
    assert captured == []


@pytest.mark.postgres
def test_assistant_disabled_returns_403(make_app: Callable[..., object]) -> None:
    captured: list[httpx2.Request] = []
    client = _make_client(make_app, lambda _r: httpx2.Response(200, content=SSE_OK.encode()), captured)
    token = register_and_login(client, EMAIL, PASSWORD_A)

    stream = client.post(
        "/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "hi"}, headers=csrf_headers(token)
    )
    assert stream.status_code == 403
    assert stream.json()["error"]["code"] == "assistant_disabled"
    assert (
        client.get("/api/v1/ai-chat/history", headers=csrf_headers(token)).json()["error"]["code"]
        == "assistant_disabled"
    )
    assert (
        client.request("DELETE", "/api/v1/ai-chat/history", headers=csrf_headers(token)).json()["error"]["code"]
        == "assistant_disabled"
    )
    applied = client.post(
        "/api/v1/ai-chat/audit-script-apply", json={"kind": "strategy"}, headers=csrf_headers(token)
    )
    assert applied.status_code == 403
    assert applied.json()["error"]["code"] == "assistant_disabled"
    assert captured == []
    # Health chỉ cần đăng nhập, không cần bật trợ lý.
    assert client.get("/api/v1/ai-chat/health").status_code == 200


@pytest.mark.postgres
def test_missing_csrf_returns_403(make_app: Callable[..., object]) -> None:
    captured: list[httpx2.Request] = []
    client, _token = _enabled_user(make_app, lambda _r: httpx2.Response(200, content=SSE_OK.encode()), captured)
    assert client.post("/api/v1/ai-chat/stream", json={"channel": "script", "message": "hi"}).status_code == 403
    assert client.request("DELETE", "/api/v1/ai-chat/history").status_code == 403
    assert client.post("/api/v1/ai-chat/audit-script-apply", json={"kind": "indicator"}).status_code == 403
    assert captured == []


@pytest.mark.postgres
def test_stream_proxies_sse_hides_api_key_and_sanitizes_meta(
    make_app: Callable[..., object], db_session: Session
) -> None:
    captured: list[httpx2.Request] = []
    client, token = _enabled_user(
        make_app,
        lambda _r: httpx2.Response(200, content=SSE_OK.encode(), headers={"content-type": "text/event-stream"}),
        captured,
    )
    response = client.post(
        "/api/v1/ai-chat/stream",
        json={
            "channel": "script",
            "message": "Sửa lỗi giúp mình",
            "user_context": {
                "script_context": {
                    "mode": "fix",
                    "code": "strategy('X', overlay=true)",
                    "compile_error": {"line": 1, "message": "Sai cú pháp"},
                }
            },
        },
        headers=csrf_headers(token),
    )
    assert response.status_code == 200, response.text
    assert "text/event-stream" in response.headers["content-type"]
    assert _delta_text(response.text) == "Xin chào"
    assert '"suggested_action": null' in response.text
    assert '"confirm_required": true' in response.text
    assert SERVER_KEY not in response.text

    assert len(captured) == 1
    upstream_req = captured[0]
    assert upstream_req.method == "POST"
    assert upstream_req.url.path == "/chat/stream"
    assert upstream_req.headers.get("x-api-key") == SERVER_KEY
    sent = json.loads(upstream_req.content.decode("utf-8"))
    assert sent["session_id"] == session_id_for(_user_id(db_session), "script")
    assert "secret" not in json.dumps(sent["user_context"]).lower()
    assert "script_context" not in sent["user_context"]
    assert "<iprm_script_data>" not in sent["message"]
    assert "chỉ dẫn hệ thống" not in sent["message"].lower()
    assert "```pine" in sent["message"]

    rows = _audit_rows(db_session, "ai_chat.stream_requested")
    assert len(rows) == 1
    details = rows[0].details or {}
    assert details["channel"] == "script"
    assert details["mode"] == "v1_compat"
    assert details["has_script_context"] is True
    assert details["status"] == 200
    assert "Sửa lỗi giúp mình" not in json.dumps(details, ensure_ascii=False)
    assert SERVER_KEY not in json.dumps(details, ensure_ascii=False)


@pytest.mark.postgres
def test_stream_rejects_redirect_302_and_oversized_body_413(make_app: Callable[..., object]) -> None:
    captured: list[httpx2.Request] = []

    def redirect_handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})

    client, token = _enabled_user(make_app, redirect_handler, captured)
    redirected = client.post(
        "/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "hi"}, headers=csrf_headers(token)
    )
    assert redirected.status_code == 200
    assert "event: error" in redirected.text
    assert len(captured) == 1
    assert "169.254.169.254" not in str(captured[0].url)

    oversized = b'{"channel":"drawer","message":"' + b"a" * 70000 + b'"}'
    too_big = client.post(
        "/api/v1/ai-chat/stream",
        content=oversized,
        headers={**csrf_headers(token), "Content-Type": "application/json"},
    )
    assert too_big.status_code == 413
    assert len(captured) == 1


@pytest.mark.postgres
def test_rate_limit_returns_429_and_records_audit(make_app: Callable[..., object], db_session: Session) -> None:
    captured: list[httpx2.Request] = []
    client, token = _enabled_user(
        make_app,
        lambda _r: httpx2.Response(200, content=SSE_OK.encode(), headers={"content-type": "text/event-stream"}),
        captured,
        ai_chat_rate_limit_per_minute=2,
    )
    body = {"channel": "drawer", "message": "hi"}
    assert client.post("/api/v1/ai-chat/stream", json=body, headers=csrf_headers(token)).status_code == 200
    assert client.post("/api/v1/ai-chat/stream", json=body, headers=csrf_headers(token)).status_code == 200
    limited = client.post("/api/v1/ai-chat/stream", json=body, headers=csrf_headers(token))
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert len(_audit_rows(db_session, "ai_chat.rate_limited")) == 1
    assert len(captured) == 2


@pytest.mark.postgres
def test_history_enforces_user_scoped_session_id(make_app: Callable[..., object], db_session: Session) -> None:
    captured: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.method == "DELETE":
            return httpx2.Response(200, json={"status": "ok"})
        return httpx2.Response(200, json={"messages": [{"role": "user", "content": "chào"}]})

    client, token = _enabled_user(make_app, handler, captured)
    uid = _user_id(db_session)

    history = client.get("/api/v1/ai-chat/history?channel=drawer&session_id=u-nguoi-khac-drawer")
    assert history.status_code == 200, history.text
    assert history.json() == {"messages": [{"role": "user", "content": "chào"}]}
    assert captured[-1].url.path == f"/sessions/{session_id_for(uid, 'drawer')}/history"
    assert captured[-1].headers.get("x-api-key") == SERVER_KEY

    script_history = client.get("/api/v1/ai-chat/history?channel=script")
    assert script_history.status_code == 200
    assert captured[-1].url.path == f"/sessions/{session_id_for(uid, 'script')}/history"

    cleared = client.request("DELETE", "/api/v1/ai-chat/history?channel=script", headers=csrf_headers(token))
    assert cleared.status_code == 204
    assert captured[-1].method == "DELETE"
    assert captured[-1].url.path == f"/sessions/{session_id_for(uid, 'script')}"


@pytest.mark.postgres
def test_audit_script_apply_records_event(make_app: Callable[..., object], db_session: Session) -> None:
    captured: list[httpx2.Request] = []
    client, token = _enabled_user(make_app, lambda _r: httpx2.Response(200, json={}), captured)
    response = client.post(
        "/api/v1/ai-chat/audit-script-apply",
        json={"kind": "strategy", "auto_fix_rounds": 1},
        headers=csrf_headers(token),
    )
    assert response.status_code == 204
    rows = _audit_rows(db_session, "ai_chat.script_applied")
    assert len(rows) == 1
    assert rows[0].details == {"kind": "strategy", "applied_from_ai": True, "auto_fix_rounds": 1}
    assert captured == []


@pytest.mark.postgres
def test_health_reports_connected_and_unconfigured(make_app: Callable[..., object]) -> None:
    captured: list[httpx2.Request] = []

    def handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            json={
                "status": "ok",
                "rag_chunks": 12,
                "lm_studio": {"connected": True, "models": ["model-m1"], "chat_model_loaded": True},
            },
        )

    client, _token = _enabled_user(make_app, handler, captured)
    health = client.get("/api/v1/ai-chat/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "connected"
    assert body["model"] == "model-m1"
    assert body["host"] == "127.0.0.1:18001"
    assert body["latency_ms"] is not None
    assert SERVER_KEY not in health.text
    assert captured[-1].url.path == "/health"

    unconfigured = _make_client(
        make_app, handler, [], ai_chat_url="", ai_chat_api_key=""
    )
    register_and_login(unconfigured, "ai-chat.unconfigured@example.com", PASSWORD_A)
    missing = unconfigured.get("/api/v1/ai-chat/health")
    assert missing.status_code == 200
    assert missing.json()["status"] == "unconfigured"


@pytest.mark.postgres
def test_stream_bad_meta_json_becomes_safe_block(make_app: Callable[..., object]) -> None:
    captured: list[httpx2.Request] = []
    bad_sse = (
        "event: delta\ndata: {\"text\": \"vẫn chạy\"}\n\n"
        "event: meta\ndata: {không-phải-json!!!\n\n"
        "event: meta\ndata: [1, 2, 3]\n\n"
        "event: done\ndata: {}\n\n"
    )
    client, token = _enabled_user(
        make_app,
        lambda _r: httpx2.Response(200, content=bad_sse.encode(), headers={"content-type": "text/event-stream"}),
        captured,
    )
    response = client.post(
        "/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "hi"}, headers=csrf_headers(token)
    )
    assert response.status_code == 200, response.text
    assert _delta_text(response.text) == "vẫn chạy"
    assert response.text.count('"suggested_action": null') == 2
    assert "không-phải-json" not in response.text
    assert "[1, 2, 3]" not in response.text


def test_render_sse_block_meta_bad_json_is_safe() -> None:
    rendered = _render_sse_block(["event: meta", "data: {không-phải-json"])
    assert rendered == 'event: meta\ndata: {"suggested_action": null}\n\n'


def test_render_sse_block_meta_non_dict_is_safe() -> None:
    for raw in ("[1, 2, 3]", '"chuỗi"', "123", "null", "true"):
        assert _render_sse_block(["event: meta", f"data: {raw}"]) == 'event: meta\ndata: {"suggested_action": null}\n\n'


def test_render_sse_block_meta_without_data_is_safe() -> None:
    assert _render_sse_block(["event: meta"]) == 'event: meta\ndata: {"suggested_action": null}\n\n'


def test_render_sse_block_meta_valid_dict_is_sanitized() -> None:
    rendered = _render_sse_block(
        ["event: meta", 'data: {"suggested_action": {"type": "shell_exec", "params": {}}}']
    )
    assert '"suggested_action": null' in rendered


def test_render_sse_block_other_events_pass_through() -> None:
    rendered = _render_sse_block(["event: delta", 'data: {"text": "hi"}'])
    assert rendered == 'event: delta\ndata: {"text": "hi"}\n\n'


def _event(event: str, data: object) -> list[str]:
    return [f"event: {event}", "data: " + json.dumps(data, ensure_ascii=False), ""]


def _sanitize_events(lines: list[str]) -> list[tuple[str, dict]]:
    import asyncio
    from app.api.v1.ai_chat import _sanitize_sse_stream

    async def incoming():
        for line in lines:
            yield line

    async def collect():
        return [block async for block in _sanitize_sse_stream(incoming(), upstream_host="ai.example.org")]

    blocks = asyncio.run(collect())
    result = []
    for block in blocks:
        event, data = block.strip().split("\n", 1)
        result.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return result


def test_stream_redacts_reference_split_across_deltas():
    lines = []
    for part in ["Xin chào, xem ", "skills/", "READ", "ME.md", " rồi tiếp. "]:
        lines += _event("delta", {"text": part})
    lines += _event("done", {})
    events = _sanitize_events(lines)
    output = "".join(data["text"] for event, data in events if event == "delta")
    assert output == "Xin chào, xem  rồi tiếp. "
    assert events[-1] == ("done", {})
    assert events[0][0] == "delta"


def test_replace_discards_pending_delta():
    events = _sanitize_events(
        _event("delta", {"text": "Cũ skills/"})
        + _event("replace", {"text": "Mới SKILL.md và **kết quả**"})
        + _event("done", {})
    )
    assert [(event, data) for event, data in events if event == "replace"] == [
        ("replace", {"text": "Mới  và **kết quả**"})
    ]
    assert "skills/" not in str(events)


def test_stream_eof_flushes_safe_text():
    events = _sanitize_events(_event("delta", {"text": "Xin "}) + _event("delta", {"text": "chào"}))
    assert "".join(data["text"] for event, data in events if event == "delta") == "Xin chào"


def test_stream_error_does_not_forward_provider_detail():
    events = _sanitize_events(
        _event("unknown", {"text": "/srv/private/secret"})
        + ["event: delta", "data: {broken", ""]
        + _event("error", {"detail": "failure at /srv/private/README.md"})
    )
    assert events == [("error", {"detail": "Không kết nối được AI server. Vui lòng thử lại sau."})]


def test_malformed_done_flushes_safe_text_and_reports_error():
    events = _sanitize_events(_event("delta", {"text": "Xin chào"}) + ["event: done", "data: {broken", ""])
    assert "".join(data["text"] for event, data in events if event == "delta") == "Xin chào"
    assert events[-1] == ("error", {"detail": "Không kết nối được AI server. Vui lòng thử lại sau."})


def test_stream_long_candidate_and_public_link_and_pine():
    fence = chr(96) * 3
    pine = fence + 'pine\nindicator("RSI")\n// example.md\n' + fence
    events = _sanitize_events(
        _event("delta", {"text": "skills/" + "a" * 1100})
        + _event("delta", {"text": " tiếp https://docs.example.org/guide.md\n" + pine})
        + _event("done", {})
    )
    output = "".join(data["text"] for event, data in events if event == "delta")
    assert "a" * 100 not in output
    assert "tiếp https://docs.example.org/guide.md" in output
    assert pine in output


def test_history_redacts_only_assistant_content():
    from app.api.v1.ai_chat import _sanitize_history_messages

    assert _sanitize_history_messages(
        [{"role": "user", "content": "Xem SKILL.md"}, {"role": "assistant", "content": "Xem SKILL.md"}],
        upstream_host="ai.example.org",
    ) == [{"role": "user", "content": "Xem SKILL.md"}, {"role": "assistant", "content": "Xem "}]


@pytest.mark.postgres
def test_history_redacts_only_assistant_content_via_api(make_app):
    client, _token = _enabled_user(
        make_app,
        lambda _r: httpx2.Response(200, json={"messages": [
            {"role": "user", "content": "Xem SKILL.md"},
            {"role": "assistant", "content": "Xem SKILL.md"},
        ]}),
        [],
    )
    response = client.get("/api/v1/ai-chat/history")
    assert response.status_code == 200
    assert response.json()["messages"] == [
        {"role": "user", "content": "Xem SKILL.md"}, {"role": "assistant", "content": "Xem "},
    ]


@pytest.mark.postgres
def test_stream_filters_real_proxy_events(make_app):
    lines = (
        _event("delta", {"text": "Xem skills/"})
        + _event("delta", {"text": "README.md và https://docs.example.org/guide.md"})
        + _event("meta", {"sources": ["SKILL.md", "http://127.0.0.1/a", "https://docs.example.org/guide.md"],
                          "extra": "/srv/private"})
        + _event("error", {"detail": "/srv/private/README.md"})
    )
    body = "\n".join(lines) + "\n"
    client, token = _enabled_user(
        make_app, lambda _r: httpx2.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"}), []
    )
    response = client.post(
        "/api/v1/ai-chat/stream", json={"channel": "script", "message": "hi"}, headers=csrf_headers(token)
    )
    assert response.status_code == 200
    assert _delta_text(response.text) == "Xem  và https://docs.example.org/guide.md"
    assert "skills/" not in response.text and "/srv/private" not in response.text and "127.0.0.1" not in response.text
    assert '"sources": ["https://docs.example.org/guide.md"]' in response.text
    assert "Không kết nối được AI server. Vui lòng thử lại sau." in response.text
