"""AI chat proxy (Luồng 1 · Task 2): chuyển tiếp chat tới server AI của nhóm qua backend.

Thứ tự kiểm: phiên (401), CSRF khi ghi (403), bật trợ lý (403 assistant_disabled),
kích thước thân (413), tham số (422), hạn mức theo tài khoản (429), rồi SSRF (503).

Mọi lưu lượng đều qua `get_ai_http_client` (timeout cấu hình server, không theo dõi
redirect). Khóa API và URL đầy đủ chỉ ở phía server; audit chỉ ghi metadata, không
bao giờ ghi prompt, mã script hay khóa.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Any
from urllib.parse import quote, urlparse

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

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
    AiChatStreamRequest,
)
from app.schemas.errors import error_response
from app.services import audit
from app.services.ai_chat_proxy import (
    SlidingWindowRateLimiter,
    build_upstream_stream_payload,
    sanitize_meta_payload,
    session_id_for,
    validate_upstream_url,
)

router = APIRouter(prefix="/ai-chat", tags=["ai-chat"])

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


def _render_sse_block(lines: list[str]) -> str:
    """Dựng lại một khối SSE; khối `meta` được làm sạch `suggested_action` trước khi trả.

    Khối `meta` có JSON hỏng cú pháp hoặc không phải dict (upstream lỗi) không bao giờ
    được đẩy nguyên văn xuống client: trả khối meta an toàn với `suggested_action: null`
    và giữ luồng SSE tiếp tục bình thường.
    """
    event = ""
    data_lines: list[str] = []
    for line in lines:
        if line.startswith("event:"):
            event = line[len("event:") :].strip()
        elif line.startswith("data:"):
            data_lines.append(line[len("data:") :].lstrip())
    if event == "meta":
        payload: Any = None
        if data_lines:
            try:
                payload = json.loads("\n".join(data_lines))
            except (TypeError, ValueError):
                payload = None
        if isinstance(payload, dict):
            cleaned = sanitize_meta_payload(payload)
            return f"event: meta\ndata: {json.dumps(cleaned, ensure_ascii=False)}\n\n"
        return _SAFE_META_BLOCK
    return "\n".join(lines) + "\n\n"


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

    base_url = _validated_base_url(settings)
    session_id = session_id_for(auth.user.id, req.channel)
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
        return _error_stream_response()

    async def _generate() -> AsyncIterator[str]:
        block_lines: list[str] = []
        try:
            async for line in upstream.aiter_lines():
                if line.strip() == "":
                    if block_lines:
                        yield _render_sse_block(block_lines)
                        block_lines = []
                else:
                    block_lines.append(line)
            if block_lines:
                yield _render_sse_block(block_lines)
        finally:
            await upstream.aclose()

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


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
    messages = [
        {"role": str(item.get("role", "")), "content": str(item.get("content", ""))}
        for item in raw_messages
        if isinstance(item, dict)
    ]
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
