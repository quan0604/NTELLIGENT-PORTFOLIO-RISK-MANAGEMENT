"""Dependency dùng chung cho router: phiên, CSRF, Origin và cookie phiên.

Thứ tự kiểm tra: phiên (401) rồi CSRF (403) rồi nội dung yêu cầu (422). Dependency chỉ đi xuống:
api → services → db/core.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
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


def _auth_context(
    request: Request,
    db: Session,
    settings: Settings,
    now: datetime,
    *,
    touch: bool,
) -> AuthContext:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise ApiError(401, "unauthenticated", UNAUTHENTICATED_MESSAGE)
    resolved = resolve_session(db, settings=settings, token=token, now=now, touch=touch)
    csrf = csrf_token_for(settings.require_secret_key(), str(resolved.row.id))
    return AuthContext(user=resolved.user, session=resolved.row, csrf_token=csrf)


def get_current_auth(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    now: Annotated[datetime, Depends(get_now)],
) -> AuthContext:
    return _auth_context(request, db, settings, now, touch=True)


CurrentAuth = Annotated[AuthContext, Depends(get_current_auth)]


def get_read_only_auth(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    now: Annotated[datetime, Depends(get_now)],
) -> AuthContext:
    """Xác thực cho route chỉ đọc (What-if): kiểm đầy đủ như get_current_auth nhưng không làm mới last_seen_at."""
    return _auth_context(request, db, settings, now, touch=False)


ReadOnlyAuth = Annotated[AuthContext, Depends(get_read_only_auth)]


def _check_csrf(request: Request, auth: AuthContext, settings: Settings) -> AuthContext:
    presented = request.headers.get(CSRF_HEADER)
    if not csrf_matches(settings.require_secret_key(), str(auth.session.id), presented):
        raise ApiError(403, "csrf_failed", CSRF_MESSAGE)
    return auth


def require_csrf(
    request: Request,
    auth: CurrentAuth,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Dùng cho POST, PUT, PATCH, DELETE có phiên. Thiếu hoặc sai X-CSRF-Token trả 403."""
    return _check_csrf(request, auth, settings)


CsrfAuth = Annotated[AuthContext, Depends(require_csrf)]


def require_csrf_read_only(
    request: Request,
    auth: ReadOnlyAuth,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Như require_csrf nhưng xác thực chỉ đọc. Cùng một lượt request dùng chung kết quả với ReadOnlyAuth."""
    return _check_csrf(request, auth, settings)


ReadOnlyCsrfAuth = Annotated[AuthContext, Depends(require_csrf_read_only)]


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


# Chỗ băm mật khẩu của từng tiến trình uvicorn, khóa theo giới hạn đang dùng. Bộ đếm này chỉ sống
# trong một tiến trình, nên giới hạn hiệu dụng của container là WEB_CONCURRENCY × LOGIN_HASH_CONCURRENCY.
_hash_slots: dict[int, threading.BoundedSemaphore] = {}
_hash_slots_lock = threading.Lock()


def hash_slots_for(limit: int) -> threading.BoundedSemaphore:
    """Trả về semaphore dùng chung cho một giới hạn; tạo mới ở lần gọi đầu tiên."""
    with _hash_slots_lock:
        slots = _hash_slots.get(limit)
        if slots is None:
            slots = threading.BoundedSemaphore(limit)
            _hash_slots[limit] = slots
        return slots


@contextmanager
def login_slot(settings: Settings) -> Iterator[None]:
    """Giữ một chỗ băm mật khẩu của tiến trình cho tới khi yêu cầu đăng nhập trả xong.

    Mỗi lần băm Argon2id giữ khoảng 64 MiB, nên vài chục yêu cầu đăng nhập sai đồng thời có thể đẩy
    bộ nhớ vượt trần container; tiến trình uvicorn khi đó không kịp trả lời nhịp kiểm tra của tiến
    trình cha và bị thay thế giữa lúc đang phục vụ. Chỗ này được lấy ngay đầu thân endpoint, tức là
    trước khi phiên cơ sở dữ liệu chạm kết nối đầu tiên, nên yêu cầu đang chờ không giữ kết nối và
    không lấp hàng đợi kết nối. Lấy trong cùng luồng xử lý yêu cầu (không qua dependency riêng) để
    mỗi yêu cầu chỉ chiếm một luồng của threadpool.
    """
    slots = hash_slots_for(settings.login_hash_concurrency)
    slots.acquire()
    try:
        yield
    finally:
        slots.release()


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
