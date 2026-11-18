"""Schema phản hồi quản trị (T14): danh sách tài khoản và nhật ký vận hành.

Chỉ trường có trong `AdminUser` và `AuditLog` của hợp đồng. Không có `password_hash`, mã phiên, `ip_address` hay
`details`. Thời điểm là chuỗi UTC kết thúc bằng `Z`, khớp ví dụ trong `mau/quan-tri.json`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class AdminUserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: Literal["user", "admin"]
    is_active: bool
    created_at: str
    last_login_at: str | None
    locked_until: str | None


class AdminUserListOut(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminUserOut]


class AdminAuditLogOut(BaseModel):
    id: int
    occurred_at: str
    actor_user_id: str | None
    actor_email: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    request_id: str | None


class AdminAuditLogListOut(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminAuditLogOut]
