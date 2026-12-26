"""Ghi nhật ký audit_logs (D17). Mỗi sự kiện một dòng, ghi trong cùng giao dịch với hành động."""

from __future__ import annotations

import ipaddress
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog

# Khóa không bao giờ được đưa vào details (D17).
_FORBIDDEN_DETAIL_KEYS = frozenset({"password", "password_hash", "hash", "token", "session", "csrf_token", "email"})

AUDIT_ACTIONS = frozenset(
    {
        "auth.registered",
        "auth.login_succeeded",
        "auth.login_failed",
        "auth.login_locked",
        "auth.logout",
        "auth.session_revoked",
        "auth.sessions_revoked",
        "auth.email_verified",
        "auth.verification_email_resent",
        "auth.google_linked",
        "auth.password_reset_requested",
        "auth.password_reset_completed",
        "auth.password_changed",
        "risk_profile.saved",
        "portfolio.created",
        "portfolio.updated",
        "transaction.created",
        "import.upload_attempt",
        "import.previewed",
        "import.committed",
        "price_sync.started",
        "price_sync.finished",
        "alert_rule.created",
        "alert_rule.updated",
        "alert_rule.deleted",
        "paper_group.created",
        "paper_group.joined",
        "paper_order.created",
        # Thao tác vận hành (SEC-02): dọn dữ liệu hết hạn do tiến trình maintenance chạy.
        "ops.sessions_purged",
        "ops.login_attempts_purged",
        "ops.phone_auth_purged",
        # AI chat proxy (Luồng 1): chỉ ghi metadata, không ghi prompt/mã/khóa.
        "ai_chat.stream_requested",
        "ai_chat.script_applied",
        "ai_chat.rate_limited",
    }
)


def parse_ip(host: str | None) -> str | None:
    """Trả IP hợp lệ để lưu vào cột inet. Host không phải IP (ví dụ 'testclient') thì bỏ qua."""
    if not host:
        return None
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        return None


def record(
    db: Session,
    *,
    action: str,
    now: datetime,
    actor_user_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    ip_address: str | None = None,
    request_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"Sự kiện audit không được khai báo: {action}")
    safe_details = dict(details or {})
    leaked = _FORBIDDEN_DETAIL_KEYS.intersection(safe_details)
    if leaked:
        raise ValueError(f"details chứa khóa bị cấm: {sorted(leaked)}")
    db.add(
        AuditLog(
            occurred_at=now,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            ip_address=ip_address,
            request_id=request_id,
            details=safe_details,
        )
    )
