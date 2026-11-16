"""Dependency dùng chung cho router: phiên, CSRF, Origin và cookie phiên.

Thứ tự kiểm tra: phiên (401) rồi CSRF (403) rồi nội dung yêu cầu (422). Dependency chỉ đi xuống:
api → services → db/core.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.core.security import csrf_matches, csrf_token_for
from app.db.models import User, UserSession
from app.db.session import get_db
from app.services import audit
from app.services.auth import UNAUTHENTICATED_MESSAGE, resolve_session

SESSION_COOKIE_NAME = "ipr_session"
CSRF_HEADER = "X-CSRF-Token"
CSRF_MESSAGE = "Yêu cầu bị từ chối vì thiếu mã CSRF."
ORIGIN_MESSAGE = "Yêu cầu bị từ chối vì nguồn không được phép."


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession
    csrf_token: str


def get_current_auth(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    now: Annotated[datetime, Depends(get_now)],
) -> AuthContext:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise ApiError(401, "unauthenticated", UNAUTHENTICATED_MESSAGE)
    resolved = resolve_session(db, settings=settings, token=token, now=now)
    csrf = csrf_token_for(settings.require_secret_key(), str(resolved.row.id))
    return AuthContext(user=resolved.user, session=resolved.row, csrf_token=csrf)


CurrentAuth = Annotated[AuthContext, Depends(get_current_auth)]


def require_csrf(
    request: Request,
    auth: CurrentAuth,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Dùng cho POST, PUT, PATCH, DELETE có phiên. Thiếu hoặc sai X-CSRF-Token trả 403."""
    presented = request.headers.get(CSRF_HEADER)
    if not csrf_matches(settings.require_secret_key(), str(auth.session.id), presented):
        raise ApiError(403, "csrf_failed", CSRF_MESSAGE)
    return auth


CsrfAuth = Annotated[AuthContext, Depends(require_csrf)]


def enforce_allowed_origin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Đăng ký và đăng nhập chưa có phiên. Nếu có header Origin thì phải thuộc ALLOWED_ORIGINS (D8)."""
    origin = request.headers.get("origin")
    if origin is None:
        return
    if origin.rstrip("/") not in settings.allowed_origin_set:
        raise ApiError(403, "csrf_failed", ORIGIN_MESSAGE)


def client_ip(request: Request) -> str | None:
    return audit.parse_ip(request.client.host if request.client else None)


def user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


def set_session_cookie(response: Response, *, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.session_absolute_hours * 3600,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def clear_session_cookie(response: Response, *, settings: Settings) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
