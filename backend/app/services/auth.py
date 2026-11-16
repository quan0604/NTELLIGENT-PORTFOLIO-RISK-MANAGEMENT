"""Đăng ký, đăng nhập, khóa tạm, phiên và đăng xuất (D3 đến D9).

Hàm nhận session SQLAlchemy và đồng hồ (now) làm tham số, nên test không cần HTTP.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError, field_detail
from app.core.security import (
    burn_password_check,
    hash_password,
    hash_session_token,
    new_session_token,
    password_needs_rehash,
    verify_password,
)
from app.db.models import User, UserSession
from app.services import audit

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128
SESSION_TOUCH_INTERVAL = timedelta(minutes=1)
USER_AGENT_MAX_LENGTH = 512

INVALID_CREDENTIALS_MESSAGE = "Email hoặc mật khẩu không đúng."
UNAUTHENTICATED_MESSAGE = "Bạn cần đăng nhập."
SESSION_EXPIRED_MESSAGE = "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."


@dataclass(frozen=True)
class IssuedSession:
    row: UserSession
    token: str  # mã phiên thô, chỉ đặt vào cookie, không bao giờ ghi log hay DB


def normalize_email(email: str) -> str:
    return email.strip().lower()


def default_display_name(email: str) -> str:
    """Phần trước dấu @ của email đã chuẩn hóa, cắt tối đa 100 ký tự (D3)."""
    return normalize_email(email).split("@", 1)[0][:100] or "user"


def password_policy_details(password: str, email: str) -> list[dict[str, str]]:
    """Kiểm tra chính sách mật khẩu (D4). Dùng cho đăng ký và lệnh create-admin."""
    details: list[dict[str, str]] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        details.append(field_detail("password", "too_short", "Mật khẩu cần tối thiểu 10 ký tự."))
    elif len(password) > PASSWORD_MAX_LENGTH:
        details.append(field_detail("password", "too_long", "Mật khẩu tối đa 128 ký tự."))
    if password.lower() == normalize_email(email):
        details.append(field_detail("password", "same_as_email", "Mật khẩu không được trùng email."))
    return details


def _find_user_by_email(db: Session, email_normalized: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email_normalized))


def register_user(
    db: Session,
    *,
    email: str,
    password: str,
    display_name: str | None,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> User:
    email_normalized = normalize_email(email)
    details = password_policy_details(password, email_normalized)
    if details:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=details)

    if _find_user_by_email(db, email_normalized) is not None:
        raise ApiError(409, "email_already_registered", "Email này đã được đăng ký.")

    user = User(
        id=uuid.uuid4(),
        email=email_normalized,
        password_hash=hash_password(password),
        display_name=(display_name or default_display_name(email_normalized)).strip()[:100],
        role="user",
        is_active=True,
        failed_login_count=0,
        locked_until=None,
        last_login_at=None,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    try:
        # Ghi user trước để dòng audit tham chiếu tới user không bị ghi trước (khóa ngoại actor_user_id).
        db.flush()
        audit.record(
            db,
            action="auth.registered",
            now=now,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
        )
        db.commit()
    except IntegrityError as exc:
        # Hai yêu cầu đăng ký cùng email đồng thời: ràng buộc unique chặn bản thứ hai (QA-002).
        # Chỉ coi là trùng email khi đúng ràng buộc của email. Lỗi khác để nổi lên.
        db.rollback()
        if not _is_email_unique_violation(exc):
            raise
        raise ApiError(409, "email_already_registered", "Email này đã được đăng ký.") from None
    return user


EMAIL_UNIQUE_INDEX = "uq_users_email_lower"


def _is_email_unique_violation(exc: IntegrityError) -> bool:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None) == EMAIL_UNIQUE_INDEX


def create_session(
    db: Session,
    *,
    settings: Settings,
    user: User,
    now: datetime,
    user_agent: str | None,
    ip_address: str | None,
) -> IssuedSession:
    token = new_session_token()
    row = UserSession(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=hash_session_token(token),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=settings.session_absolute_hours),
        revoked_at=None,
        user_agent=user_agent[:USER_AGENT_MAX_LENGTH] if user_agent else None,
        ip_address=ip_address,
    )
    db.add(row)
    return IssuedSession(row=row, token=token)


@dataclass(frozen=True)
class LoginOutcome:
    user: User
    session: IssuedSession


def _locked_retry_seconds(user: User, now: datetime) -> int:
    assert user.locked_until is not None
    return max(1, math.ceil((user.locked_until - now).total_seconds()))


def login(
    db: Session,
    *,
    settings: Settings,
    email: str,
    password: str,
    now: datetime,
    user_agent: str | None,
    ip_address: str | None,
    request_id: str | None,
) -> LoginOutcome:
    email_normalized = normalize_email(email)
    user = _find_user_by_email(db, email_normalized)

    if user is None:
        # Không tạo bộ đếm cho email không tồn tại (D9). Vẫn chạy verify để thời gian gần nhau (D5).
        burn_password_check(password)
        audit.record(
            db,
            action="auth.login_failed",
            now=now,
            details={"reason": "unknown_email"},
            ip_address=ip_address,
            request_id=request_id,
        )
        db.commit()
        raise ApiError(401, "invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    # Khóa hàng người dùng cho đến khi commit hoặc rollback (QA-001). Các yêu cầu cùng email
    # xếp hàng ở đây, nên mỗi yêu cầu đọc bộ đếm và locked_until mới nhất, không ghi đè nhau.
    user = db.scalar(
        select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True)
    )

    # Hết thời gian khóa thì reset bộ đếm trước khi xét tiếp.
    if user.locked_until is not None and user.locked_until <= now:
        user.locked_until = None
        user.failed_login_count = 0

    if not user.is_active:
        # Vẫn chạy một lần verify để thời gian gần với sai mật khẩu (QA-003, D5).
        burn_password_check(password)
        audit.record(
            db,
            action="auth.login_failed",
            now=now,
            actor_user_id=user.id,
            details={"reason": "inactive"},
            ip_address=ip_address,
            request_id=request_id,
        )
        db.commit()
        raise ApiError(401, "invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    # Đang khóa thì từ chối cả khi nhập đúng mật khẩu (D9). Không cộng thêm bộ đếm.
    if user.locked_until is not None and user.locked_until > now:
        audit.record(
            db,
            action="auth.login_locked",
            now=now,
            actor_user_id=user.id,
            details={"reason": "attempt_while_locked"},
            ip_address=ip_address,
            request_id=request_id,
        )
        db.commit()
        raise ApiError(
            429,
            "too_many_attempts",
            "Đăng nhập sai quá nhiều lần. Thử lại sau.",
            retry_after_seconds=_locked_retry_seconds(user, now),
        )

    if not verify_password(user.password_hash, password):
        user.failed_login_count += 1
        user.updated_at = now
        audit.record(
            db,
            action="auth.login_failed",
            now=now,
            actor_user_id=user.id,
            details={"reason": "wrong_password", "failed_count": user.failed_login_count},
            ip_address=ip_address,
            request_id=request_id,
        )
        if user.failed_login_count >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
            audit.record(
                db,
                action="auth.login_locked",
                now=now,
                actor_user_id=user.id,
                details={"reason": "max_attempts_reached", "lock_minutes": settings.login_lock_minutes},
                ip_address=ip_address,
                request_id=request_id,
            )
        db.commit()
        raise ApiError(401, "invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    # Đăng nhập đúng: đặt lại bộ đếm, nâng cấp hash nếu tham số thư viện đã đổi.
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    user.updated_at = now
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    issued = create_session(
        db, settings=settings, user=user, now=now, user_agent=user_agent, ip_address=ip_address
    )
    audit.record(
        db,
        action="auth.login_succeeded",
        now=now,
        actor_user_id=user.id,
        entity_type="session",
        entity_id=str(issued.row.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    return LoginOutcome(user=user, session=issued)


@dataclass(frozen=True)
class ResolvedSession:
    user: User
    row: UserSession


def resolve_session(db: Session, *, settings: Settings, token: str, now: datetime) -> ResolvedSession:
    """Tra phiên từ mã thô trong cookie. Mọi trường hợp không dùng được đều là session_expired (D6)."""
    row = db.scalar(select(UserSession).where(UserSession.token_hash == hash_session_token(token)))
    if row is None:
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)

    idle_limit = row.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    if row.revoked_at is not None or row.expires_at <= now or idle_limit <= now:
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)

    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)

    if now - row.last_seen_at >= SESSION_TOUCH_INTERVAL:
        row.last_seen_at = now
        db.commit()
    return ResolvedSession(user=user, row=row)


def logout(db: Session, *, user: User, row: UserSession, now: datetime, request_id: str | None) -> None:
    row.revoked_at = now
    audit.record(
        db,
        action="auth.logout",
        now=now,
        actor_user_id=user.id,
        entity_type="session",
        entity_id=str(row.id),
        request_id=request_id,
    )
    db.commit()


def public_user_fields(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
    }
