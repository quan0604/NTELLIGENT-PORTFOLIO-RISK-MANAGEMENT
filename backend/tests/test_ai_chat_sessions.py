"""Unit and API tests for persistent AI chat sessions, full-content search, IDOR guards, and stream saving."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, ForeignKey, MetaData, String, Table, Text, create_engine
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_auth, require_csrf
from app.api.v1 import ai_chat as ai_chat_api
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError, register_exception_handlers
from app.db.models import AiChatMessage, AiChatSession
from app.db.session import get_db
from app.services.ai_chat_proxy import SlidingWindowRateLimiter, session_id_for
from app.services.ai_chat_sessions import (
    StreamTextAccumulator,
    append_assistant_message,
    create_session,
    delete_session,
    derive_session_title,
    escape_like,
    extract_match_snippet,
    get_session_detail,
    list_sessions,
    rename_session,
    resolve_or_create_stream_session,
    upstream_session_id_for,
)


@compiles(PG_UUID, "sqlite")
def _compile_pg_uuid_sqlite(_type, _compiler, **_kw):
    return "CHAR(36)"


def _make_sqlite_session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    meta = MetaData()
    Table("users", meta, Column("id", PG_UUID(as_uuid=True), primary_key=True))
    Table(
        "ai_chat_sessions",
        meta,
        Column("id", PG_UUID(as_uuid=True), primary_key=True),
        Column("user_id", PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("channel", String(16), nullable=False),
        Column("title", String(160), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False),
        CheckConstraint("channel IN ('drawer', 'script')", name="ck_ai_chat_sessions_channel"),
    )
    Table(
        "ai_chat_messages",
        meta,
        Column("id", BigInteger().with_variant(BigInteger(), "postgresql"), primary_key=True, autoincrement=True),
        Column("session_id", PG_UUID(as_uuid=True), ForeignKey("ai_chat_sessions.id", ondelete="CASCADE"), nullable=False),
        Column("role", String(16), nullable=False),
        Column("content", Text, nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_ai_chat_messages_role"),
    )
    # SQLite requires INTEGER PRIMARY KEY for autoincrement; adjust column type for sqlite DDL.
    with engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON")
        conn.exec_driver_sql("CREATE TABLE users (id CHAR(36) PRIMARY KEY)")
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_chat_sessions (
                id CHAR(36) PRIMARY KEY,
                user_id CHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                channel VARCHAR(16) NOT NULL DEFAULT 'drawer',
                title VARCHAR(160) NOT NULL,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id CHAR(36) NOT NULL REFERENCES ai_chat_sessions(id) ON DELETE CASCADE,
                role VARCHAR(16) NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME NOT NULL
            )
            """
        )
    return sessionmaker(bind=engine, expire_on_commit=False)


def _seed_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        AiChatSession.__table__.metadata.tables.get("users")
        if False
        else __import__("sqlalchemy").text("INSERT INTO users (id) VALUES (:uid)"),
        {"uid": user_id.hex},
    )
    db.commit()


def test_derive_session_title_trims_truncates_and_falls_back() -> None:
    assert derive_session_title("   \n\t  ") == "Đoạn chat mới"
    assert derive_session_title("  Phân tích   BTCUSDT\nkhung 1h  ") == "Phân tích BTCUSDT khung 1h"
    long_prompt = "A" * 100
    titled = derive_session_title(long_prompt)
    assert len(titled) <= 72
    assert titled.endswith("…")


def test_escape_like_escapes_wildcards_and_backslash() -> None:
    assert escape_like(r"50%_off\now") == r"50\%\_off\\now"


def test_extract_match_snippet_case_insensitive_around_match() -> None:
    content = ("Lorem ipsum dolor sit amet " * 4) + "Tỷ lệ VaR 95% của BTCUSDT tăng nhẹ" + (" consectetur adipiscing" * 4)
    snippet = extract_match_snippet(content, "btcusdt", radius=20)
    assert snippet is not None
    assert "BTCUSDT" in snippet
    assert snippet.startswith("…")
    assert snippet.endswith("…")
    assert extract_match_snippet(content, "không-tồn-tại") is None
    assert extract_match_snippet(content, "   ") is None


def test_upstream_session_id_for_is_url_safe() -> None:
    uid = uuid.UUID("11111111-2222-3333-4444-555555555555")
    sid = uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    upstream = upstream_session_id_for(uid, sid)
    assert upstream == "u-11111111222233334444555555555555-aaaaaaaabbbbccccddddeeeeeeeeeeee"
    assert ":" not in upstream


def test_stream_text_accumulator_handles_delta_and_replace() -> None:
    acc = StreamTextAccumulator()
    acc.add_delta("Xin ")
    acc.add_delta("chào")
    assert acc.value() == "Xin chào"
    acc.replace("Nội dung đã thay thế")
    assert acc.value() == "Nội dung đã thay thế"
    acc.add_delta(" thêm")
    assert acc.value() == "Nội dung đã thay thế thêm"


def test_service_crud_search_like_escape_and_idor() -> None:
    factory = _make_sqlite_session_factory()
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    t0 = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)

    with factory() as db:
        _seed_user(db, user_a)
        _seed_user(db, user_b)

        s1 = resolve_or_create_stream_session(
            db,
            user_id=user_a,
            channel="drawer",
            session_id=None,
            message="Phân tích biên độ 50% của BTCUSDT",
            now=t0,
        )
        append_assistant_message(
            factory,
            session_id=s1.id,
            content="BTCUSDT hiện biến động 50% so với đáy tháng trước.",
            now=t0 + timedelta(seconds=5),
        )

        s2 = resolve_or_create_stream_session(
            db,
            user_id=user_a,
            channel="drawer",
            session_id=None,
            message="Tổng quan danh mục 500 triệu VND",
            now=t0 + timedelta(minutes=1),
        )

        # Listing orders by updated_at DESC
        listed = list_sessions(db, user_id=user_a, channel="drawer", query=None, limit=30)
        assert [item.id for item in listed.items] == [s2.id, s1.id]
        assert listed.items[1].message_count == 2

        # LIKE wildcard escaping: "50%" must only match s1, NOT s2 ("500")
        searched = list_sessions(db, user_id=user_a, channel="drawer", query="50%", limit=30)
        assert [item.id for item in searched.items] == [s1.id]
        assert searched.items[0].match_snippet is not None
        assert "50%" in searched.items[0].match_snippet

        # Rename & detail
        renamed = rename_session(db, user_id=user_a, session_id=s1.id, title="Kịch bản BTC", now=t0 + timedelta(minutes=2))
        assert renamed.title == "Kịch bản BTC"
        detail = get_session_detail(db, user_id=user_a, session_id=s1.id)
        assert len(detail.messages) == 2
        assert detail.messages[0].role == "user"
        assert detail.messages[1].role == "assistant"

        # IDOR guards: user_b gets 404 on every operation
        for fn in (
            lambda: get_session_detail(db, user_id=user_b, session_id=s1.id),
            lambda: rename_session(db, user_id=user_b, session_id=s1.id, title="Hack", now=t0),
            lambda: delete_session(db, user_id=user_b, session_id=s1.id),
            lambda: resolve_or_create_stream_session(
                db, user_id=user_b, channel="drawer", session_id=s1.id, message="hi", now=t0
            ),
        ):
            with pytest.raises(ApiError) as exc:
                fn()
            assert exc.value.status_code == 404
            assert exc.value.code == "not_found"

        # Delete by owner succeeds and returns upstream session id
        upstream_id = delete_session(db, user_id=user_a, session_id=s1.id)
        assert upstream_id == upstream_session_id_for(user_a, s1.id)
        with pytest.raises(ApiError) as exc_after:
            get_session_detail(db, user_id=user_a, session_id=s1.id)
        assert exc_after.value.status_code == 404


def _make_route_client(
    factory: sessionmaker[Session],
    *,
    user_id: uuid.UUID,
    ai_chat_url: str = "",
    upstream_handler=None,
) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(ai_chat_api.router, prefix="/api/v1")

    auth = SimpleNamespace(user=SimpleNamespace(id=user_id, assistant_enabled=True))
    now_dt = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
    settings = Settings(
        database_url="sqlite:///:memory:",
        cookie_secure=False,
        ai_chat_url=ai_chat_url,
        ai_chat_allowed_hosts="127.0.0.1,localhost",
    )
    limiter = SlidingWindowRateLimiter()

    def _get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    async def _get_http():
        transport = httpx.MockTransport(
            upstream_handler or (lambda _req: httpx.Response(503, json={"detail": "offline"}))
        )
        client = httpx.AsyncClient(transport=transport, follow_redirects=False)
        try:
            yield client
        finally:
            await client.aclose()

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_auth] = lambda: auth
    app.dependency_overrides[require_csrf] = lambda: auth
    app.dependency_overrides[get_now] = lambda: now_dt
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[ai_chat_api.get_rate_limiter] = lambda: limiter
    app.dependency_overrides[ai_chat_api.get_ai_http_client] = _get_http
    return TestClient(app, raise_server_exceptions=False)


def test_routes_work_offline_without_upstream_ai() -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    with factory() as db:
        _seed_user(db, uid)

    client = _make_route_client(factory, user_id=uid, ai_chat_url="")

    created = client.post("/api/v1/ai-chat/sessions", json={"channel": "drawer", "title": "Phiên offline"})
    assert created.status_code == 201, created.text
    sid = created.json()["id"]

    listed = client.get("/api/v1/ai-chat/sessions", params={"channel": "drawer", "q": "offline"})
    assert listed.status_code == 200
    assert [it["id"] for it in listed.json()["items"]] == [sid]

    detail = client.get(f"/api/v1/ai-chat/sessions/{sid}")
    assert detail.status_code == 200
    assert detail.json()["session"]["title"] == "Phiên offline"

    renamed = client.patch(f"/api/v1/ai-chat/sessions/{sid}", json={"title": "Đã đổi tên"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Đã đổi tên"

    deleted = client.delete(f"/api/v1/ai-chat/sessions/{sid}")
    assert deleted.status_code == 204


def test_stream_persists_replaced_redacted_text_and_isolates_db_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    with factory() as db:
        _seed_user(db, uid)

    captured_payloads: list[dict] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(json.loads(request.content.decode("utf-8")))
        sse = (
            'event: delta\ndata: {"text": "Nháp cũ "}\n\n'
            'event: replace\ndata: {"text": "Kết quả chuẩn xem C:\\\\secret\\\\internal.md"}\n\n'
            "event: done\ndata: {}\n\n"
        )
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"Content-Type": "text/event-stream"})

    monkeypatch.setattr(ai_chat_api, "_record_audit", lambda *a, **kw: None)
    client = _make_route_client(factory, user_id=uid, ai_chat_url="http://127.0.0.1:18001", upstream_handler=_handler)

    res = client.post("/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "Phân tích ETHUSDT"})
    assert res.status_code == 200
    body = res.text
    assert "event: session\n" in body
    assert "event: done\n" in body

    # Extract session id from SSE event: session
    session_event_id = None
    for block in body.split("\n\n"):
        lines = block.splitlines()
        if lines and lines[0] == "event: session":
            session_event_id = json.loads(lines[1].removeprefix("data: "))["id"]
    assert session_event_id is not None

    # Upstream received u-{uid_hex}-{sid_hex}
    expected_upstream = upstream_session_id_for(uid, uuid.UUID(session_event_id))
    assert captured_payloads[0]["session_id"] == expected_upstream

    # Persisted assistant message has replaced + redacted text (no "Nháp cũ", no secret path)
    detail = client.get(f"/api/v1/ai-chat/sessions/{session_event_id}")
    assert detail.status_code == 200
    msgs = detail.json()["messages"]
    assert len(msgs) == 2
    assert msgs[0]["content"] == "Phân tích ETHUSDT"
    assert "Nháp cũ" not in msgs[1]["content"]
    assert "internal.md" not in msgs[1]["content"]
    assert "Kết quả chuẩn" in msgs[1]["content"]

    # DB failure on final assistant save must NOT break SSE stream
    def _boom(*_a, **_kw):
        raise RuntimeError("db down")

    monkeypatch.setattr(ai_chat_api, "append_assistant_message", _boom)
    res2 = client.post(
        "/api/v1/ai-chat/stream",
        json={"channel": "drawer", "session_id": session_event_id, "message": "Câu tiếp theo"},
    )
    assert res2.status_code == 200
    assert "event: done\n" in res2.text


def test_stream_script_channel_without_session_id_keeps_legacy_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    with factory() as db:
        _seed_user(db, uid)

    captured_payloads: list[dict] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(json.loads(request.content.decode("utf-8")))
        sse = 'event: delta\ndata: {"text": "indicator(\\"RSI\\")"}\n\nevent: done\ndata: {}\n\n'
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"Content-Type": "text/event-stream"})

    monkeypatch.setattr(ai_chat_api, "_record_audit", lambda *a, **kw: None)
    client = _make_route_client(factory, user_id=uid, ai_chat_url="http://127.0.0.1:18001", upstream_handler=_handler)

    res = client.post("/api/v1/ai-chat/stream", json={"channel": "script", "message": "Tạo RSI"})
    assert res.status_code == 200
    assert "event: session\n" not in res.text
    assert captured_payloads[0]["session_id"] == session_id_for(uid, "script")

    # No DB session created for legacy script stream
    with factory() as db:
        assert db.query(AiChatSession).count() == 0
        assert db.query(AiChatMessage).count() == 0


def test_stream_idor_returns_404_without_calling_upstream() -> None:
    factory = _make_sqlite_session_factory()
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    with factory() as db:
        _seed_user(db, user_a)
        _seed_user(db, user_b)
        s_a = create_session(
            db, user_id=user_a, channel="drawer", title="Riêng tư A", now=datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
        )

    called = False

    def _handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, content=b"event: done\ndata: {}\n\n")

    client_b = _make_route_client(factory, user_id=user_b, ai_chat_url="http://127.0.0.1:18001", upstream_handler=_handler)
    res = client_b.post("/api/v1/ai-chat/stream", json={"channel": "drawer", "session_id": str(s_a.id), "message": "Đọc trộm"})
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"
    assert called is False


def test_create_session_preserves_explicit_title_up_to_160_chars() -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    t0 = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
    title_110 = "Phân tích danh mục " + ("X" * 91)
    assert len(title_110) == 110
    with factory() as db:
        _seed_user(db, uid)
        created = create_session(db, user_id=uid, channel="drawer", title=title_110, now=t0)
    assert created.title == title_110


def test_list_sessions_escapes_underscore_and_backslash_wildcards() -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    t0 = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
    with factory() as db:
        _seed_user(db, uid)
        s_under = resolve_or_create_stream_session(
            db, user_id=uid, channel="drawer", session_id=None, message="Mã foo_bar đặc biệt", now=t0
        )
        resolve_or_create_stream_session(
            db,
            user_id=uid,
            channel="drawer",
            session_id=None,
            message="Mã fooXbar khác",
            now=t0 + timedelta(seconds=1),
        )
        s_slash = resolve_or_create_stream_session(
            db,
            user_id=uid,
            channel="drawer",
            session_id=None,
            message=r"Ký tự C:\data nội bộ",
            now=t0 + timedelta(seconds=2),
        )

        res_under = list_sessions(db, user_id=uid, channel="drawer", query="foo_bar", limit=30)
        assert [it.id for it in res_under.items] == [s_under.id]

        res_slash = list_sessions(db, user_id=uid, channel="drawer", query=r"C:\data", limit=30)
        assert [it.id for it in res_slash.items] == [s_slash.id]


def test_stream_closes_request_db_before_streaming_and_logs_save_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    with factory() as db:
        _seed_user(db, uid)

    closed_before_stream = {"value": False}
    tracked_db: dict[str, Session] = {}

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(ai_chat_api.router, prefix="/api/v1")

    auth = SimpleNamespace(user=SimpleNamespace(id=uid, assistant_enabled=True))
    now_dt = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
    settings = Settings(
        database_url="sqlite:///:memory:",
        cookie_secure=False,
        ai_chat_url="http://127.0.0.1:18001",
        ai_chat_allowed_hosts="127.0.0.1,localhost",
    )
    limiter = SlidingWindowRateLimiter()

    def _get_db():
        db = factory()
        orig_close = db.close

        def _wrapped_close():
            closed_before_stream["value"] = True
            orig_close()

        db.close = _wrapped_close  # type: ignore[method-assign]
        tracked_db["db"] = db
        try:
            yield db
        finally:
            orig_close()

    def _handler(_request: httpx.Request) -> httpx.Response:
        sse = 'event: delta\ndata: {"text": "Trả lời"}\n\nevent: done\ndata: {}\n\n'
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"Content-Type": "text/event-stream"})

    async def _get_http():
        client = httpx.AsyncClient(transport=httpx.MockTransport(_handler), follow_redirects=False)
        try:
            yield client
        finally:
            await client.aclose()

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_auth] = lambda: auth
    app.dependency_overrides[require_csrf] = lambda: auth
    app.dependency_overrides[get_now] = lambda: now_dt
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[ai_chat_api.get_rate_limiter] = lambda: limiter
    app.dependency_overrides[ai_chat_api.get_ai_http_client] = _get_http

    monkeypatch.setattr(ai_chat_api, "_record_audit", lambda *a, **kw: None)

    def _boom(*_a, **_kw):
        raise RuntimeError("secret-db-param-do-not-log")

    monkeypatch.setattr(ai_chat_api, "append_assistant_message", _boom)

    with caplog.at_level("WARNING", logger="app.ai_chat"):
        client = TestClient(app, raise_server_exceptions=False)
        res = client.post("/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "Kiểm tra pool"})

    assert res.status_code == 200
    assert "event: done\n" in res.text
    assert closed_before_stream["value"] is True
    assert any("RuntimeError" in rec.getMessage() for rec in caplog.records)
    assert all("secret-db-param-do-not-log" not in rec.getMessage() for rec in caplog.records)


@pytest.mark.parametrize("length", [1024, 1025])
def test_stream_persists_long_valid_assistant_text(monkeypatch: pytest.MonkeyPatch, length: int) -> None:
    factory = _make_sqlite_session_factory()
    uid = uuid.uuid4()
    with factory() as db:
        _seed_user(db, uid)

    payload_text = "a" * length

    def _handler(_request: httpx.Request) -> httpx.Response:
        sse = f"event: delta\ndata: {json.dumps({'text': payload_text})}\n\nevent: done\ndata: {{}}\n\n"
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"Content-Type": "text/event-stream"})

    monkeypatch.setattr(ai_chat_api, "_record_audit", lambda *a, **kw: None)
    client = _make_route_client(factory, user_id=uid, ai_chat_url="http://127.0.0.1:18001", upstream_handler=_handler)

    res = client.post("/api/v1/ai-chat/stream", json={"channel": "drawer", "message": "Kiểm tra dài"})
    assert res.status_code == 200
    assert "event: done\n" in res.text

    session_id = None
    delta_parts: list[str] = []
    for block in res.text.split("\n\n"):
        lines = block.splitlines()
        if not lines:
            continue
        if lines[0] == "event: session":
            session_id = json.loads(lines[1].removeprefix("data: "))["id"]
        elif lines[0] == "event: delta":
            delta_parts.append(json.loads(lines[1].removeprefix("data: "))["text"])

    assert session_id is not None
    assert "".join(delta_parts) == payload_text
    detail = client.get(f"/api/v1/ai-chat/sessions/{session_id}")
    assert detail.status_code == 200
    msgs = detail.json()["messages"]
    assert len(msgs) == 2
    assert msgs[1]["content"] == payload_text


