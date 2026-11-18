"""Admin: đồng bộ giá Twelve Data, lịch sử lượt đồng bộ (T11-2), tài khoản và nhật ký vận hành (T14).

Thứ tự kiểm tra (khớp openapi.yaml):
- POST /admin/price-sync: phiên (401), CSRF (403), quyền admin (403), tham số (422), đang chạy (409), cấu hình (503).
- GET /admin/price-sync-runs: phiên (401), quyền admin (403), limit (422).
- GET /admin/users, /admin/audit-logs: phiên (401), quyền admin (403), tham số (422).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, CsrfAuth, CurrentAuth
from app.api.v1.transactions import UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.session import get_db, session_factory_for
from app.schemas.admin import AdminAuditLogListOut, AdminUserListOut
from app.schemas.errors import error_response
from app.schemas.price_sync import PriceSyncRequest, PriceSyncRunListOut, PriceSyncRunOut
from app.services import admin as admin_service
from app.services import price_sync as price_sync_service
from app.services.price_sync import ProviderHooks

router = APIRouter(prefix="/admin", tags=["admin"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]

FORBIDDEN_MESSAGE = "Bạn không có quyền thực hiện thao tác này."
FORBIDDEN = error_response("Đã đăng nhập nhưng không phải quản trị viên (`forbidden`).")
CSRF_OR_FORBIDDEN = error_response(
    "Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`), hoặc không phải quản trị viên (`forbidden`)."
)
CONFLICT = error_response("Đang có một lần đồng bộ `running` (`sync_already_running`). Không tạo lần mới.")
NOT_CONFIGURED = error_response("Chưa cấu hình khóa nhà cung cấp giá (`price_provider_not_configured`). Không tạo lần đồng bộ.")


def _ensure_admin(auth: AuthContext) -> AuthContext:
    if auth.user.role != "admin":
        raise ApiError(403, "forbidden", FORBIDDEN_MESSAGE)
    return auth


def require_admin(auth: CurrentAuth) -> AuthContext:
    """GET: phiên, rồi quyền admin. Không có CSRF vì không ghi."""
    return _ensure_admin(auth)


def require_admin_csrf(auth: CsrfAuth) -> AuthContext:
    """POST: CSRF (trong CsrfAuth) trước, rồi quyền admin."""
    return _ensure_admin(auth)


AdminAuth = Annotated[AuthContext, Depends(require_admin)]
AdminCsrfAuth = Annotated[AuthContext, Depends(require_admin_csrf)]


def provider_hooks() -> ProviderHooks:
    """Kênh gọi nhà cung cấp. Test ghi đè dependency này để dùng phản hồi mô phỏng."""
    return ProviderHooks()


Hooks = Annotated[ProviderHooks, Depends(provider_hooks)]


def price_sync_session_factory(settings: Settings = Depends(get_settings)) -> Callable[[], Session]:
    """Session riêng cho tác vụ nền. Test ghi đè để trỏ vào schema của test."""
    return session_factory_for(settings.require_database_url())


SessionFactory = Annotated[Callable[[], Session], Depends(price_sync_session_factory)]


def price_sync_clock(request: Request) -> Callable[[], datetime]:
    """Đồng hồ cho finished_at: đọc qua get_now. Nếu get_now bị ghi đè (test), dùng đúng bản ghi đè đó."""
    return request.app.dependency_overrides.get(get_now, get_now)


PriceSyncClock = Annotated[Callable[[], datetime], Depends(price_sync_clock)]


@router.post(
    "/price-sync",
    status_code=202,
    response_model=PriceSyncRunOut,
    operation_id="adminStartPriceSync",
    responses={
        401: UNAUTHENTICATED,
        403: CSRF_OR_FORBIDDEN,
        422: VALIDATION_ERROR,
        409: CONFLICT,
        503: NOT_CONFIGURED,
    },
)
def start_price_sync(
    auth: AdminCsrfAuth,
    body: PriceSyncRequest,
    db: DbSession,
    now: Now,
    hooks: Hooks,
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: SessionFactory,
    background: BackgroundTasks,
    clock: PriceSyncClock,
) -> PriceSyncRunOut:
    request = price_sync_service.validate_request(db, body, now=now)
    started = price_sync_service.start_run(
        db,
        request=request,
        triggered_by=auth.user.id,
        now=now,
        load_settings=lambda: price_sync_service.twelve_data_settings_from(settings),
    )
    # Phản hồi 202 gửi trước; lượt chạy tiếp trong tác vụ nền với session riêng và ghi kết quả vào cùng bản ghi.
    background.add_task(
        price_sync_service.run_in_background, sessions, started=started, hooks=hooks, now=now, clock=clock
    )
    return started.snapshot


@router.get(
    "/price-sync-runs",
    response_model=PriceSyncRunListOut,
    operation_id="adminListPriceSyncRuns",
    responses={401: UNAUTHENTICATED, 403: FORBIDDEN, 422: VALIDATION_ERROR},
)
def list_price_sync_runs(
    auth: AdminAuth,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PriceSyncRunListOut:
    return PriceSyncRunListOut(items=price_sync_service.list_runs(db, limit=limit))


@router.get(
    "/users",
    response_model=AdminUserListOut,
    operation_id="adminListUsers",
    responses={401: UNAUTHENTICATED, 403: FORBIDDEN, 422: VALIDATION_ERROR},
)
def list_users(
    auth: AdminAuth,
    db: DbSession,
    limit: Annotated[int, Query()] = 20,
    offset: Annotated[int, Query()] = 0,
    q: Annotated[str | None, Query()] = None,
    role: Annotated[str | None, Query()] = None,
    is_active: Annotated[str | None, Query()] = None,
) -> AdminUserListOut:
    return admin_service.list_users(
        db, limit=limit, offset=offset, q=q, role=role, is_active=is_active
    )


@router.get(
    "/audit-logs",
    response_model=AdminAuditLogListOut,
    operation_id="adminListAuditLogs",
    responses={401: UNAUTHENTICATED, 403: FORBIDDEN, 422: VALIDATION_ERROR},
)
def list_audit_logs(
    auth: AdminAuth,
    db: DbSession,
    limit: Annotated[int, Query()] = 50,
    offset: Annotated[int, Query()] = 0,
    action: Annotated[str | None, Query()] = None,
    actor_user_id: Annotated[str | None, Query()] = None,
    entity_type: Annotated[str | None, Query()] = None,
    occurred_from: Annotated[str | None, Query()] = None,
    occurred_to: Annotated[str | None, Query()] = None,
) -> AdminAuditLogListOut:
    return admin_service.list_audit_logs(
        db,
        limit=limit,
        offset=offset,
        action=action,
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        occurred_from=occurred_from,
        occurred_to=occurred_to,
    )
