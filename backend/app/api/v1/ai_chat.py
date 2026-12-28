"""AI chat proxy (Luồng 1 · Task 2): chuyển tiếp chat tới server AI của nhóm qua backend.

Thứ tự kiểm: phiên (401), CSRF khi ghi (403), bật trợ lý (403 assistant_disabled),
kích thước thân (413), tham số (422), hạn mức theo tài khoản (429), rồi SSRF (503).

Mọi lưu lượng đều qua `get_ai_http_client` (timeout cấu hình server, không theo dõi
redirect). Khóa API và URL đầy đủ chỉ ở phía server; audit chỉ ghi metadata, không
bao giờ ghi prompt, mã script hay khóa.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Annotated, Any
from urllib.parse import quote, urlparse
import uuid

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError, map_validation_error
from app.core.request_id import request_id_of
from app.db.session import get_db
from app.schemas.ai_chat import (
    AiChatAuditApplyRequest,
    AiChatChannel,
    AiChatHealthOut,
    AiChatSessionCreateRequest,
    AiChatSessionDetailOut,
    AiChatSessionListOut,
    AiChatSessionOut,
    AiChatSessionUpdateRequest,
    AiChatStreamRequest,
)
from app.schemas.errors import error_response
from app.services import audit, economic_calendar
from app.services.economic_chat import calendar_answer, calendar_query, is_calendar_followup
from app.services.ai_chat_output import AssistantDeltaFilter, redact_assistant_text
from app.services.ai_chat_proxy import (
    SlidingWindowRateLimiter,
    build_upstream_stream_payload,
    sanitize_meta_payload,
    session_id_for,
    validate_upstream_url,
)
from app.services.ai_chat_sessions import (
    StreamTextAccumulator,
    append_assistant_message,
    create_session,
    delete_session,
    ensure_owned_session,
    get_session_detail,
    list_sessions,
    recent_user_messages,
    rename_session,
    resolve_or_create_stream_session,
    upstream_session_id_for,
)

router = APIRouter(prefix="/ai-chat", tags=["ai-chat"])
logger = logging.getLogger("app.ai_chat")

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
AppSettings = Annotated[Settings, Depends(get_settings)]

PAYLOAD_TOO_LARGE = error_response("Thân yêu cầu vượt 64 KiB (`payload_too_large`).")
RATE_LIMITED = error_response("Vượt hạn mức gửi tin nhắn (`rate_limited`).")
UPSTREAM_UNAVAILABLE = error_response("Server AI chưa cấu hình hoặc không kết nối được (`ai_chat_upstream_unavailable`).")

AI_CHAT_RESPONSES = {401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 422: VALIDATION_ERROR}
AI_CHAT_WRITE_RESPONSES = {**AI_CHAT_RESPONSES, 413: PAYLOAD_TOO_LARGE, 429: RATE_LIMITED, 503: UPSTREAM_UNAVAILABLE}

_MAX_STREAM_BODY_BYTES = 64 * 1024
_UPSTREAM_ERROR_MESSAGE = "Không kết nối được AI server. Vui lòng thử lại sau."


async def get_ai_http_client(settings: AppSettings) -> AsyncIterator[Any]:
    """HTTP client tới upstream: timeout từ cấu hình server, tuyệt đối không follow redirect.

    `httpx` là dependency runtime (xem pyproject.toml) nên production không cài nhóm dev
    vẫn chạy được. Mọi call site (send/get/delete) cũng truyền `follow_redirects=False`.
    Test thay dependency này bằng client dùng MockTransport.
    """
    client = httpx.AsyncClient(timeout=settings.ai_chat_timeout_seconds, follow_redirects=False)
    try:
        yield client
    finally:
        await client.aclose()


AiHttpClient = Annotated[Any, Depends(get_ai_http_client)]

_default_rate_limiter = SlidingWindowRateLimiter()


def get_rate_limiter() -> SlidingWindowRateLimiter:
    return _default_rate_limiter


RateLimiter = Annotated[SlidingWindowRateLimiter, Depends(get_rate_limiter)]


def _require_assistant_enabled(auth: Any) -> None:
    if not auth.user.assistant_enabled:
        raise ApiError(403, "assistant_disabled", "Bạn chưa bật trợ lý AI trong hồ sơ.")


def _upstream_unavailable() -> ApiError:
    return ApiError(503, "ai_chat_upstream_unavailable", _UPSTREAM_ERROR_MESSAGE)


def _validated_base_url(settings: Settings) -> str:
    return validate_upstream_url(
        settings.ai_chat_url,
        allowed_hosts=settings.ai_chat_allowed_hosts,
        cookie_secure=settings.cookie_secure,
    )


def _upstream_headers(settings: Settings, *, accept: str) -> dict[str, str]:
    headers = {"Accept": accept}
    api_key = settings.ai_chat_api_key.get_secret_value()
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


def _record_audit(
    db: Session,
    *,
    action: str,
    now: datetime,
    auth: Any,
    request: Request,
    details: dict[str, Any],
) -> None:
    audit.record(
        db,
        action=action,
        now=now,
        actor_user_id=auth.user.id,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
        details=details,
    )
    db.commit()


def _sse_error_body() -> str:
    return f"event: error\ndata: {json.dumps({'detail': _UPSTREAM_ERROR_MESSAGE}, ensure_ascii=False)}\n\n"


def _error_stream_response() -> StreamingResponse:
    async def _body() -> AsyncIterator[str]:
        yield _sse_error_body()

    return StreamingResponse(
        _body(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


_SAFE_META_BLOCK = 'event: meta\ndata: {"suggested_action": null}\n\n'


def _parse_sse_block(lines: list[str]) -> tuple[str, Any]:
    event = ""
    data_lines: list[str] = []
    for line in lines:
        if line.startswith("event:"):
            event = line[len("event:") :].strip()
        elif line.startswith("data:"):
            data_lines.append(line[len("data:") :].lstrip())
    try:
        return event, json.loads("\n".join(data_lines))
    except (TypeError, ValueError):
        return event, None


def _event_block(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _render_sse_block(lines: list[str], *, upstream_host: str = "") -> str:
    """Render only recognized, validated events."""
    event, payload = _parse_sse_block(lines)
    if event == "meta":
        if isinstance(payload, dict):
            return _event_block("meta", sanitize_meta_payload(payload, upstream_host=upstream_host))
        return _SAFE_META_BLOCK
    if event in {"delta", "replace"} and isinstance(payload, dict) and isinstance(payload.get("text"), str):
        return _event_block(event, {"text": redact_assistant_text(payload["text"], upstream_host=upstream_host)})
    if event == "error":
        return _sse_error_body()
    if event == "done" and isinstance(payload, dict):
        return _event_block("done", {})
    if event == "done":
        return _sse_error_body()
    return ""


async def _sanitize_sse_stream(lines: AsyncIterator[str], *, upstream_host: str) -> AsyncIterator[str]:
    delta_filter = AssistantDeltaFilter(upstream_host)
    block: list[str] = []

    def render(lines: list[str]) -> list[str]:
        event, payload = _parse_sse_block(lines)
        if event == "delta":
            if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
                return []
            safe = delta_filter.feed(payload["text"])
            return [_event_block("delta", {"text": safe})] if safe else []
        if event == "replace":
            if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
                return []
            delta_filter.reset()
        rendered = _render_sse_block(lines, upstream_host=upstream_host)
        if event in {"done", "error"} and rendered:
            safe = delta_filter.finish()
            return ([_event_block("delta", {"text": safe})] if safe else []) + [rendered]
        return [rendered] if rendered else []

    async for line in lines:
        if line.strip() == "":
            if block:
                event, _ = _parse_sse_block(block)
                for rendered in render(block):
                    yield rendered
                block = []
                if event in {"done", "error"}:
                    return
        else:
            block.append(line)
    if block:
        event, _ = _parse_sse_block(block)
        for rendered in render(block):
            yield rendered
        if event in {"done", "error"}:
            return
    safe = delta_filter.finish()
    if safe:
        yield _event_block("delta", {"text": safe})


def _sanitize_history_messages(raw_messages: list[Any], *, upstream_host: str) -> list[dict[str, str]]:
    messages = []
    for item in raw_messages:
        if not isinstance(item, dict):
            continue
        role, content = str(item.get("role", "")), str(item.get("content", ""))
        if role == "assistant":
            content = redact_assistant_text(content, upstream_host=upstream_host)
        messages.append({"role": role, "content": content})
    return messages


def _parse_stream_request(raw: bytes) -> AiChatStreamRequest:
    try:
        data = json.loads(raw.decode("utf-8")) if raw.strip() else {}
    except (UnicodeDecodeError, ValueError):
        raise ApiError(
            422,
            "validation_error",
            "Dữ liệu không hợp lệ.",
            details=[{"field": "body", "code": "invalid_format", "message": "Thân yêu cầu không phải JSON hợp lệ."}],
        ) from None
    try:
        return AiChatStreamRequest.model_validate(data)
    except ValidationError as exc:
        raise ApiError(
            422,
            "validation_error",
            "Dữ liệu không hợp lệ.",
            details=[map_validation_error(dict(err)) for err in exc.errors()],
        ) from None


@router.get("/health", response_model=AiChatHealthOut, operation_id="getAiChatHealth", responses=AI_CHAT_RESPONSES)
async def get_health(auth: CurrentAuth, settings: AppSettings, client: AiHttpClient) -> AiChatHealthOut:
    if not settings.ai_chat_url.strip():
        return AiChatHealthOut(status="unconfigured", host=None, latency_ms=None, model=None)
    try:
        base_url = _validated_base_url(settings)
    except ApiError:
        return AiChatHealthOut(status="unconfigured", host=None, latency_ms=None, model=None)

    host = urlparse(base_url).netloc or None
    started = time.monotonic()
    try:
        upstream = await client.get(
            f"{base_url}/health",
            headers=_upstream_headers(settings, accept="application/json"),
            follow_redirects=False,
        )
    except Exception:
        return AiChatHealthOut(status="offline", host=host, latency_ms=(time.monotonic() - started) * 1000, model=None)

    latency_ms = (time.monotonic() - started) * 1000
    if upstream.status_code != 200:
        return AiChatHealthOut(status="offline", host=host, latency_ms=latency_ms, model=None)

    try:
        data = upstream.json()
    except Exception:
        return AiChatHealthOut(status="degraded", host=host, latency_ms=latency_ms, model=None)
    if not isinstance(data, dict):
        return AiChatHealthOut(status="degraded", host=host, latency_ms=latency_ms, model=None)

    lm_studio = data.get("lm_studio") if isinstance(data.get("lm_studio"), dict) else {}
    models = lm_studio.get("models") if isinstance(lm_studio.get("models"), list) else []
    model = next((m for m in models if isinstance(m, str) and m), None)
    is_connected = (
        data.get("status") == "ok" and lm_studio.get("connected") is True and lm_studio.get("chat_model_loaded") is not False
    )
    return AiChatHealthOut(
        status="connected" if is_connected else "degraded",
        host=host,
        latency_ms=latency_ms,
        model=model,
    )


@router.post("/stream", operation_id="streamAiChat", responses=AI_CHAT_WRITE_RESPONSES)
async def stream_chat(
    request: Request,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
    settings: AppSettings,
    client: AiHttpClient,
    rate_limiter: RateLimiter,
) -> StreamingResponse:
    _require_assistant_enabled(auth)

    raw = await request.body()
    if len(raw) > _MAX_STREAM_BODY_BYTES:
        raise ApiError(413, "payload_too_large", "Thân yêu cầu tối đa 64 KiB.")

    req = _parse_stream_request(raw)
    has_script_context = req.user_context is not None and req.user_context.script_context is not None

    if not rate_limiter.allow(
        str(auth.user.id), now=now.timestamp(), limit=settings.ai_chat_rate_limit_per_minute
    ):
        _record_audit(
            db,
            action="ai_chat.rate_limited",
            now=now,
            auth=auth,
            request=request,
            details={"channel": req.channel},
        )
        raise ApiError(
            429,
            "rate_limited",
            "Bạn đang gửi tin nhắn quá nhanh. Vui lòng thử lại sau ít giây.",
            retry_after_seconds=60,
        )

    persist_session = req.channel == "drawer" or req.session_id is not None
    if req.session_id is not None:
        # Chặn IDOR sớm (404) trước khi chạm tới cấu hình/upstream AI và không tạo bản ghi mồ côi.
        ensure_owned_session(db, user_id=auth.user.id, session_id=req.session_id)

    query = calendar_query(req.message, now) if req.channel == "drawer" else None
    if query is None and req.channel == "drawer" and req.session_id is not None and is_calendar_followup(req.message):
        for previous in recent_user_messages(db, session_id=req.session_id):
            if not is_calendar_followup(previous):
                query = calendar_query(previous, now)
                break
    if query is not None:
        calendar = economic_calendar.list_configured_events(
            db, settings, now=now, days_back=30, days_ahead=15, min_importance=2
        )
        answer = calendar_answer(query, calendar)
        session = resolve_or_create_stream_session(
            db, user_id=auth.user.id, channel=req.channel, session_id=req.session_id,
            message=req.message, now=now, assistant_reply=answer,
        )
        session_id = session.id
        session_title = session.title
        _record_audit(
            db, action="ai_chat.stream_requested", now=now, auth=auth, request=request,
            details={"channel": req.channel, "mode": "economic_calendar", "status": 200},
        )
        db.close()

        async def _calendar_stream() -> AsyncIterator[str]:
            yield _event_block("session", {"id": str(session_id), "title": session_title})
            yield _event_block("delta", {"text": answer})
            yield _event_block("done", {})

        return StreamingResponse(
            _calendar_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    base_url = _validated_base_url(settings)
    saved_session = None
    save_factory = None
    if persist_session:
        saved_session = resolve_or_create_stream_session(
            db,
            user_id=auth.user.id,
            channel=req.channel,
            session_id=req.session_id,
            message=req.message,
            now=now,
        )
        save_factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
        session_id = upstream_session_id_for(auth.user.id, saved_session.id)
    else:
        script_mode = (
            req.user_context.script_context.mode
            if req.user_context is not None and req.user_context.script_context is not None
            else None
        )
        base_sid = session_id_for(auth.user.id, req.channel)
        # Mỗi lượt tạo mới hoặc tối ưu dùng session_id sạch để lịch sử dài không làm chậm model nhỏ.
        session_id = (
            f"{base_sid}-{uuid.uuid4().hex[:8]}"
            if req.channel == "script" and script_mode in ("create", "optimize")
            else base_sid
        )
    # Older clients may still send cached calendar facts. Calendar data comes from the DB.
    if req.user_context is not None and req.user_context.facts:
        req.user_context.facts = [
            fact for fact in req.user_context.facts
            if not str(fact.get("id", "")).startswith("economic_event_")
        ]
    payload = build_upstream_stream_payload(
        req, session_id=session_id, protocol_mode=settings.ai_chat_protocol_mode
    )
    audit_details = {
        "channel": req.channel,
        "mode": settings.ai_chat_protocol_mode,
        "has_script_context": has_script_context,
    }

    upstream_request = client.build_request(
        "POST",
        f"{base_url}/chat/stream",
        json=payload,
        headers=_upstream_headers(settings, accept="text/event-stream"),
    )
    try:
        upstream = await client.send(upstream_request, stream=True, follow_redirects=False)
    except Exception:
        _record_audit(
            db,
            action="ai_chat.stream_requested",
            now=now,
            auth=auth,
            request=request,
            details={**audit_details, "status": "unavailable"},
        )
        if saved_session is not None:
            session_block = _event_block("session", {"id": str(saved_session.id), "title": saved_session.title})

            async def _err_with_session() -> AsyncIterator[str]:
                yield session_block
                yield _sse_error_body()

            return StreamingResponse(
                _err_with_session(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )
        return _error_stream_response()

    _record_audit(
        db,
        action="ai_chat.stream_requested",
        now=now,
        auth=auth,
        request=request,
        details={**audit_details, "status": upstream.status_code},
    )

    # Mọi redirect (kể cả 302) và lỗi upstream đều thành sự kiện SSE `error`; không bao giờ đi tiếp.
    if not 200 <= upstream.status_code < 300:
        await upstream.aclose()
        if saved_session is not None:
            session_block = _event_block("session", {"id": str(saved_session.id), "title": saved_session.title})

            async def _status_err_with_session() -> AsyncIterator[str]:
                yield session_block
                yield _sse_error_body()

            return StreamingResponse(
                _status_err_with_session(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )
        return _error_stream_response()

    saved_session_id = saved_session.id if saved_session is not None else None
    saved_session_title = saved_session.title if saved_session is not None else None
    req_id = request_id_of(request)
    # Trả kết nối DB của request về pool trước khi giữ StreamingResponse mở dài.
    db.close()

    async def _generate() -> AsyncIterator[str]:
        accumulator = StreamTextAccumulator() if saved_session_id is not None else None
        if saved_session_id is not None and saved_session_title is not None:
            yield _event_block("session", {"id": str(saved_session_id), "title": saved_session_title})
        try:
            async for block in _sanitize_sse_stream(upstream.aiter_lines(), upstream_host=urlparse(base_url).hostname or ""):
                if accumulator is not None:
                    ev, ev_payload = _parse_sse_block(block.splitlines())
                    if ev == "delta" and isinstance(ev_payload, dict) and isinstance(ev_payload.get("text"), str):
                        accumulator.add_delta(ev_payload["text"])
                    elif ev == "replace" and isinstance(ev_payload, dict) and isinstance(ev_payload.get("text"), str):
                        accumulator.replace(ev_payload["text"])
                yield block
        except Exception:
            yield _sse_error_body()
        finally:
            await upstream.aclose()
            if accumulator is not None and saved_session_id is not None and save_factory is not None:
                final_text = accumulator.value()
                if final_text.strip():
                    try:
                        append_assistant_message(
                            save_factory,
                            session_id=saved_session_id,
                            content=final_text,
                            now=datetime.now(timezone.utc),
                        )
                    except Exception as exc:
                        # Lỗi ghi DB sau khi stream kết thúc tuyệt đối không làm vỡ SSE; chỉ log loại lỗi + request_id.
                        logger.warning(
                            "Không lưu được tin nhắn assistant (request_id=%s, loại=%s)",
                            req_id,
                            type(exc).__name__,
                        )

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/sessions", response_model=AiChatSessionListOut, operation_id="listAiChatSessions", responses=AI_CHAT_RESPONSES)
async def list_chat_sessions(
    auth: CurrentAuth,
    db: DbSession,
    channel: Annotated[AiChatChannel, Query()] = "drawer",
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> AiChatSessionListOut:
    _require_assistant_enabled(auth)
    return list_sessions(db, user_id=auth.user.id, channel=channel, query=q, limit=limit)


@router.post(
    "/sessions",
    response_model=AiChatSessionOut,
    status_code=201,
    operation_id="createAiChatSession",
    responses=AI_CHAT_RESPONSES,
)
async def create_chat_session(
    body: AiChatSessionCreateRequest,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> AiChatSessionOut:
    _require_assistant_enabled(auth)
    return create_session(db, user_id=auth.user.id, channel=body.channel, title=body.title, now=now)


@router.get(
    "/sessions/{session_id}",
    response_model=AiChatSessionDetailOut,
    operation_id="getAiChatSession",
    responses=AI_CHAT_RESPONSES,
)
async def get_chat_session(
    session_id: uuid.UUID,
    auth: CurrentAuth,
    db: DbSession,
) -> AiChatSessionDetailOut:
    _require_assistant_enabled(auth)
    return get_session_detail(db, user_id=auth.user.id, session_id=session_id)


@router.patch(
    "/sessions/{session_id}",
    response_model=AiChatSessionOut,
    operation_id="renameAiChatSession",
    responses=AI_CHAT_RESPONSES,
)
async def rename_chat_session(
    session_id: uuid.UUID,
    body: AiChatSessionUpdateRequest,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> AiChatSessionOut:
    _require_assistant_enabled(auth)
    return rename_session(db, user_id=auth.user.id, session_id=session_id, title=body.title, now=now)


@router.delete(
    "/sessions/{session_id}",
    status_code=204,
    operation_id="deleteAiChatSession",
    responses=AI_CHAT_RESPONSES,
)
async def delete_chat_session(
    session_id: uuid.UUID,
    auth: CsrfAuth,
    db: DbSession,
    settings: AppSettings,
    client: AiHttpClient,
) -> Response:
    _require_assistant_enabled(auth)
    upstream_id = delete_session(db, user_id=auth.user.id, session_id=session_id)
    # Xóa best-effort trên upstream nếu có cấu hình; lỗi upstream không bao giờ làm hỏng thao tác xóa DB.
    if settings.ai_chat_url.strip():
        try:
            base_url = _validated_base_url(settings)
            await client.delete(
                f"{base_url}/sessions/{quote(upstream_id, safe='')}",
                headers=_upstream_headers(settings, accept="application/json"),
                follow_redirects=False,
            )
        except Exception:
            pass
    return Response(status_code=204)


@router.get("/history", operation_id="getAiChatHistory", responses=AI_CHAT_RESPONSES)
async def get_history(
    auth: CurrentAuth,
    settings: AppSettings,
    client: AiHttpClient,
    channel: Annotated[AiChatChannel, Query()] = "drawer",
) -> dict[str, Any]:
    _require_assistant_enabled(auth)
    base_url = _validated_base_url(settings)
    session_id = quote(session_id_for(auth.user.id, channel), safe="")
    try:
        upstream = await client.get(
            f"{base_url}/sessions/{session_id}/history",
            headers=_upstream_headers(settings, accept="application/json"),
            follow_redirects=False,
        )
    except Exception:
        raise _upstream_unavailable() from None
    if upstream.status_code == 404:
        return {"messages": []}
    if upstream.status_code != 200:
        raise _upstream_unavailable()
    try:
        data = upstream.json()
    except Exception:
        raise _upstream_unavailable() from None
    raw_messages = data.get("messages") if isinstance(data, dict) else None
    if not isinstance(raw_messages, list):
        raise _upstream_unavailable()
    messages = _sanitize_history_messages(raw_messages, upstream_host=urlparse(base_url).hostname or "")
    return {"messages": messages}


@router.delete("/history", operation_id="clearAiChatHistory", responses=AI_CHAT_RESPONSES)
async def delete_history(
    auth: CsrfAuth,
    settings: AppSettings,
    client: AiHttpClient,
    channel: Annotated[AiChatChannel, Query()] = "drawer",
) -> Response:
    _require_assistant_enabled(auth)
    base_url = _validated_base_url(settings)
    session_id = quote(session_id_for(auth.user.id, channel), safe="")
    try:
        upstream = await client.delete(
            f"{base_url}/sessions/{session_id}",
            headers=_upstream_headers(settings, accept="application/json"),
            follow_redirects=False,
        )
    except Exception:
        raise _upstream_unavailable() from None
    if upstream.status_code == 404:
        return Response(status_code=204)
    if not 200 <= upstream.status_code < 300:
        raise _upstream_unavailable()
    return Response(status_code=204)


@router.post(
    "/audit-script-apply", operation_id="auditAiScriptApply", responses=AI_CHAT_RESPONSES
)
async def audit_script_apply(
    body: AiChatAuditApplyRequest,
    request: Request,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> Response:
    _require_assistant_enabled(auth)
    _record_audit(
        db,
        action="ai_chat.script_applied",
        now=now,
        auth=auth,
        request=request,
        details={
            "kind": body.kind,
            "applied_from_ai": True,
            "auto_fix_rounds": body.auto_fix_rounds,
        },
    )
    return Response(status_code=204)
