"""Gắn request_id cho mọi yêu cầu HTTP và trả trong header X-Request-ID."""

from __future__ import annotations

import secrets
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from starlette.datastructures import MutableHeaders
from starlette.requests import Request

REQUEST_ID_SCOPE_KEY = "ipr.request_id"
REQUEST_ID_HEADER = "X-Request-ID"
_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"

Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def new_request_id() -> str:
    return "req_" + "".join(secrets.choice(_ALPHABET) for _ in range(12))


def request_id_of(request: Request) -> str:
    return str(request.scope.get(REQUEST_ID_SCOPE_KEY, "req_unknown"))


class RequestIdMiddleware:
    """Middleware ASGI thuần. Không dùng BaseHTTPMiddleware để không làm sai luồng ngoại lệ."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = new_request_id()
        scope[REQUEST_ID_SCOPE_KEY] = request_id

        async def send_with_request_id(message: MutableMapping[str, Any]) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        await self.app(scope, receive, send_with_request_id)
