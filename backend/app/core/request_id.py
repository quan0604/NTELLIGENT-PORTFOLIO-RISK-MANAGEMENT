"""Gắn request_id cho mọi yêu cầu HTTP và trả trong header X-Request-ID.

SEC-02: giá trị X-Request-ID do ingress gửi chỉ được nhận khi ``trust_incoming_header`` bật (chỉ nên bật
khi backend chỉ nằm sau proxy tin cậy) VÀ giá trị khớp allowlist ký tự. Mọi giá trị khác bị thay bằng id mới,
nên header không thể chèn ký tự điều khiển vào log hay audit.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from starlette.datastructures import MutableHeaders
from starlette.requests import Request

REQUEST_ID_SCOPE_KEY = "ipr.request_id"
REQUEST_ID_HEADER = "X-Request-ID"
_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"

# Allowlist correlation ID (SEC-02): chữ/số đầu tiên, sau đó chữ số, chữ, dấu chấm, gạch dưới, gạch nối.
# Độ dài 8..64 đủ cho UUID/hex 32/Nginx $request_id và không nhận chuỗi rỗng hay quá dài.
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$")

Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def new_request_id() -> str:
    return "req_" + "".join(secrets.choice(_ALPHABET) for _ in range(12))


def sanitize_request_id(value: str | None) -> str | None:
    """Trả giá trị đã qua allowlist, hoặc None nếu rỗng/sai định dạng."""
    if not value:
        return None
    return value if _REQUEST_ID_PATTERN.fullmatch(value) else None


def request_id_of(request: Request) -> str:
    return str(request.scope.get(REQUEST_ID_SCOPE_KEY, "req_unknown"))


def _incoming_request_id(scope: Scope) -> str | None:
    for name, value in scope.get("headers") or ():
        if name.lower() == b"x-request-id":
            return value.decode("latin-1")
    return None


class RequestIdMiddleware:
    """Middleware ASGI thuần. Không dùng BaseHTTPMiddleware để không làm sai luồng ngoại lệ."""

    def __init__(self, app: ASGIApp, *, trust_incoming_header: bool = False) -> None:
        self.app = app
        self.trust_incoming_header = trust_incoming_header

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = None
        if self.trust_incoming_header:
            request_id = sanitize_request_id(_incoming_request_id(scope))
        if request_id is None:
            request_id = new_request_id()
        scope[REQUEST_ID_SCOPE_KEY] = request_id

        async def send_with_request_id(message: MutableMapping[str, Any]) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        await self.app(scope, receive, send_with_request_id)
