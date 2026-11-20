"""Truy vấn quản trị (T14): danh sách tài khoản và nhật ký vận hành.

Chỉ đọc. Route quản trị kiểm phiên (401) rồi quyền admin (403) trước khi gọi module này; tham số (422) kiểm ở
đây để mã lỗi khớp hợp đồng (`out_of_range`, `invalid_choice`, `invalid_format`). Không trả `password_hash`,
`ip_address` hay `details`.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError, field_detail
from app.db.models import AuditLog, User
from app.schemas.admin import AdminAuditLogListOut, AdminAuditLogOut, AdminUserListOut, AdminUserOut

VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
USER_ROLES = ("user", "admin")
USERS_LIMIT_MAX = 100
LOGS_LIMIT_MAX = 200
OFFSET_MAX = 100000000


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[field_detail(field, code, message)])


def _utc_z(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _escape_like(value: str) -> str:
    """`%` và `_` là ký tự thường theo hợp đồng, không phải ký tự đại diện."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# ----------------------------------------------------------------- tài khoản
def _users_query(*, q: str | None, role: str | None, is_active: bool | None) -> Select[tuple[User]]:
    stmt = select(User)
    if q is not None:
        needle = f"%{_escape_like(q.lower())}%"
        stmt = stmt.where(
            or_(
                func.lower(User.email).like(needle, escape="\\"),
                func.lower(User.display_name).like(needle, escape="\\"),
            )
        )
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    return stmt


def check_user_params(
    *, limit: int, offset: int, q: str | None, role: str | None, is_active: str | None
) -> bool | None:
    """Trả is_active đã chuẩn hóa. `None` là bỏ lọc."""
    if not 1 <= limit <= USERS_LIMIT_MAX:
        raise _invalid("limit", "out_of_range", f"limit phải từ 1 đến {USERS_LIMIT_MAX}.")
    if not 0 <= offset <= OFFSET_MAX:
        raise _invalid("offset", "out_of_range", f"offset phải từ 0 đến {OFFSET_MAX}.")
    if q is not None and len(q) > 100:
        raise _invalid("q", "out_of_range", "q dài tối đa 100 ký tự.")
    if role is not None and role not in USER_ROLES:
        raise _invalid("role", "invalid_choice", "role phải là user hoặc admin.")
    if is_active is None:
        return None
    if is_active == "true":
        return True
    if is_active == "false":
        return False
    raise _invalid("is_active", "invalid_format", "is_active phải là true hoặc false.")


def list_users(
    db: Session,
    *,
    limit: int,
    offset: int,
    q: str | None = None,
    role: str | None = None,
    is_active: str | None = None,
) -> AdminUserListOut:
    active = check_user_params(limit=limit, offset=offset, q=q, role=role, is_active=is_active)
    stmt = _users_query(q=q, role=role, is_active=active)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(User.created_at.desc(), User.id.desc()).limit(limit).offset(offset)
    ).scalars()
    return AdminUserListOut(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            AdminUserOut(
                id=str(user.id),
                email=user.email,
                display_name=user.display_name,
                role=user.role,
                is_active=user.is_active,
                created_at=_utc_z(user.created_at),
                last_login_at=_utc_z(user.last_login_at) if user.last_login_at is not None else None,
                locked_until=_utc_z(user.locked_until) if user.locked_until is not None else None,
            )
            for user in rows
        ],
    )


# ----------------------------------------------------------------- nhật ký
def _parse_day(raw: str | None, field: str) -> date | None:
    if raw is None:
        return None
    if not DATE_PATTERN.fullmatch(raw):
        raise _invalid(field, "invalid_format", f"{field} phải là ngày YYYY-MM-DD.")
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise _invalid(field, "invalid_format", f"{field} phải là ngày YYYY-MM-DD.") from None


def check_log_params(
    *,
    limit: int,
    offset: int,
    occurred_from: str | None,
    occurred_to: str | None,
) -> tuple[date | None, date | None]:
    if not 1 <= limit <= LOGS_LIMIT_MAX:
        raise _invalid("limit", "out_of_range", f"limit phải từ 1 đến {LOGS_LIMIT_MAX}.")
    if not 0 <= offset <= OFFSET_MAX:
        raise _invalid("offset", "out_of_range", f"offset phải từ 0 đến {OFFSET_MAX}.")
    day_from = _parse_day(occurred_from, "occurred_from")
    day_to = _parse_day(occurred_to, "occurred_to")
    if day_from is not None and day_to is not None and day_from > day_to:
        raise _invalid("occurred_to", "out_of_range", "occurred_to phải không trước occurred_from.")
    return day_from, day_to


def list_audit_logs(
    db: Session,
    *,
    limit: int,
    offset: int,
    action: str | None = None,
    actor_user_id: str | None = None,
    entity_type: str | None = None,
    occurred_from: str | None = None,
    occurred_to: str | None = None,
) -> AdminAuditLogListOut:
    day_from, day_to = check_log_params(
        limit=limit, offset=offset, occurred_from=occurred_from, occurred_to=occurred_to
    )
    stmt = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.actor_user_id)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    if actor_user_id is not None:
        try:
            actor = uuid.UUID(actor_user_id)
        except ValueError:
            return AdminAuditLogListOut(total=0, limit=limit, offset=offset, items=[])
        stmt = stmt.where(AuditLog.actor_user_id == actor)
    if entity_type is not None:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if day_from is not None:
        stmt = stmt.where(AuditLog.occurred_at >= datetime.combine(day_from, time.min, tzinfo=UTC))
    if day_to is not None:
        stmt = stmt.where(AuditLog.occurred_at < datetime.combine(day_to + timedelta(days=1), time.min, tzinfo=UTC))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc()).limit(limit).offset(offset)
    ).all()
    return AdminAuditLogListOut(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            AdminAuditLogOut(
                id=row.id,
                occurred_at=_utc_z(row.occurred_at),
                actor_user_id=str(row.actor_user_id) if row.actor_user_id is not None else None,
                actor_email=email,
                action=row.action,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                request_id=row.request_id,
            )
            for row, email in rows
        ],
    )
