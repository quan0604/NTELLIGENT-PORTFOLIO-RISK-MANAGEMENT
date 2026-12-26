"""Đặt lại mật khẩu tự phục vụ (forgot / reset password).

- Chỉ lưu SHA-256 (64 ký tự hex) của mã đặt lại trong `password_reset_tokens`.
- Gửi email qua `app.services.mailer.send_mail` với `max_attempts=1` để tránh treo request
  vượt timeout 30s của Nginx và không giữ transaction DB mở lâu.
- Tái dùng `config_problem` từ `app.services.price_alert_mail` để kiểm cấu hình SMTP.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from urllib.parse import urlencode

from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.security import hash_password
from app.db.models import AuditLog, PasswordResetToken, User, UserSession
from app.services import audit
from app.services.auth import has_usable_password, normalize_email, password_policy_details
from app.services.mailer import MailError, send_mail
from app.services.price_alert_mail import config_problem

logger = logging.getLogger(__name__)

FORGOT_PASSWORD_MESSAGE = (
    "Nếu email tồn tại trong hệ thống, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. "
    "Vui lòng kiểm tra hộp thư (kể cả thư rác)."
)
INVALID_RESET_TOKEN_MESSAGE = "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."
SMTP_NOT_CONFIGURED_MESSAGE = "Hệ thống gửi email chưa được cấu hình. Vui lòng thử lại sau."
RESET_EMAIL_SUBJECT = "Đặt lại mật khẩu tài khoản IPRM"
GOOGLE_ONLY_EMAIL_SUBJECT = "Hướng dẫn đăng nhập tài khoản IPRM"

SendFn = Callable[..., int]


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def build_reset_url(settings: Settings, raw_token: str) -> str:
    base = settings.public_base_url.rstrip("/")
    return f"{base}/#/dat-lai-mat-khau?{urlencode({'token': raw_token})}"


def _build_login_url(settings: Settings) -> str:
    base = settings.public_base_url.rstrip("/")
    return f"{base}/#/dang-nhap"


def require_smtp_ready(settings: Settings) -> None:
    if not settings.smtp_url.strip():
        logger.warning("Đặt lại mật khẩu được gọi nhưng thiếu IPRM_SMTP_URL.")
        raise ApiError(503, "email_provider_not_configured", SMTP_NOT_CONFIGURED_MESSAGE)
    problem = config_problem(settings)
    if problem is not None:
        logger.warning("Cấu hình SMTP chưa dùng được cho đặt lại mật khẩu (%s).", problem)
        raise ApiError(503, "email_provider_not_configured", SMTP_NOT_CONFIGURED_MESSAGE)


def invalidate_open_tokens(db: Session, *, user_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )


def _send_email(
    *,
    settings: Settings,
    recipient: str,
    subject: str,
    body: str,
    send: SendFn,
) -> None:
    username = settings.smtp_user or None
    password = settings.smtp_password.get_secret_value() or None
    send(
        smtp_url=settings.smtp_url,
        sender=settings.smtp_from,
        recipient=recipient,
        subject=subject,
        body=body,
        username=username,
        password=password,
        starttls=settings.smtp_starttls,
        max_attempts=1,
    )


def _is_valid_reset_user(user: User | None) -> bool:
    return user is not None and user.is_active and user.role != "admin" and has_usable_password(user)


def _is_valid_reset_token(token_row: PasswordResetToken | None, now: datetime) -> bool:
    return token_row is not None and token_row.used_at is None and token_row.expires_at > now


def request_reset(
    db: Session,
    *,
    email: str,
    settings: Settings,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
    send: SendFn | None = None,
) -> None:
    require_smtp_ready(settings)
    sender_fn = send if send is not None else send_mail
    normalized = normalize_email(email)

    user = db.scalar(select(User).where(func.lower(User.email) == normalized).with_for_update())
    if user is None or not user.is_active or user.role == "admin":
        return

    cooldown = timedelta(seconds=settings.password_reset_cooldown_seconds)

    if not has_usable_password(user):
        latest_audit_at = db.scalar(
            select(AuditLog.occurred_at)
            .where(
                AuditLog.actor_user_id == user.id,
                AuditLog.action == "auth.password_reset_requested",
            )
            .order_by(desc(AuditLog.occurred_at))
            .limit(1)
        )
        if latest_audit_at is not None and now - latest_audit_at < cooldown:
            return

        login_url = _build_login_url(settings)
        body = (
            "Xin chào,\n\n"
            "Tài khoản IPRM của bạn được tạo bằng đăng nhập Google nên không sử dụng mật khẩu cục bộ.\n"
            "Vui lòng quay lại trang đăng nhập và chọn Tiếp tục với Google:\n"
            f"{login_url}\n\n"
            "Nếu bạn không gửi yêu cầu này, vui lòng bỏ qua email.\n"
        )
        try:
            _send_email(
                settings=settings,
                recipient=user.email,
                subject=GOOGLE_ONLY_EMAIL_SUBJECT,
                body=body,
                send=sender_fn,
            )
        except MailError as exc:
            logger.warning("Gửi email nhắc đăng nhập Google thất bại (%s).", exc.code)
            db.rollback()
            return

        audit.record(
            db,
            action="auth.password_reset_requested",
            now=now,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
            details={"delivery": "google_only_reminder"},
        )
        db.commit()
        return

    latest_created_at = db.scalar(
        select(PasswordResetToken.created_at)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(desc(PasswordResetToken.created_at))
        .limit(1)
    )
    if latest_created_at is not None and now - latest_created_at < cooldown:
        return

    invalidate_open_tokens(db, user_id=user.id, now=now)
    raw_token, token_hash = generate_token()
    row = PasswordResetToken(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=token_hash,
        expires_at=now + timedelta(minutes=settings.password_reset_ttl_minutes),
        used_at=None,
        created_at=now,
    )
    db.add(row)
    db.flush()

    reset_url = build_reset_url(settings, raw_token)
    body = (
        "Xin chào,\n\n"
        "Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản IPRM của bạn.\n"
        "Vui lòng mở liên kết dưới đây để tạo mật khẩu mới:\n"
        f"{reset_url}\n\n"
        f"Liên kết có hiệu lực trong {settings.password_reset_ttl_minutes} phút và chỉ sử dụng được một lần.\n"
        "Nếu bạn không yêu cầu đặt lại mật khẩu, vui lòng bỏ qua email này.\n"
    )
    try:
        _send_email(
            settings=settings,
            recipient=user.email,
            subject=RESET_EMAIL_SUBJECT,
            body=body,
            send=sender_fn,
        )
    except MailError as exc:
        logger.warning("Gửi email đặt lại mật khẩu thất bại (%s).", exc.code)
        db.rollback()
        return

    audit.record(
        db,
        action="auth.password_reset_requested",
        now=now,
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
        request_id=request_id,
        details={"delivery": "reset_link"},
    )
    db.commit()


def reset_password(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> User:
    cleaned = raw_token.strip()
    if not cleaned:
        raise ApiError(400, "invalid_or_expired_token", INVALID_RESET_TOKEN_MESSAGE)

    token_row = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(cleaned))
    )
    if not _is_valid_reset_token(token_row, now):
        db.rollback()
        raise ApiError(400, "invalid_or_expired_token", INVALID_RESET_TOKEN_MESSAGE)
    assert token_row is not None

    user = db.scalar(select(User).where(User.id == token_row.user_id))
    if not _is_valid_reset_user(user):
        db.rollback()
        raise ApiError(400, "invalid_or_expired_token", INVALID_RESET_TOKEN_MESSAGE)
    assert user is not None

    details = password_policy_details(new_password, user.email)
    if details:
        remapped = [{**detail, "field": "new_password"} for detail in details]
        db.rollback()
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=remapped)

    token_id = token_row.id
    user_id = user.id
    db.rollback()

    new_hash = hash_password(new_password)

    # Khóa User trước rồi mới khóa PasswordResetToken để giữ thứ tự khóa nhất quán.
    user = db.scalar(
        select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True)
    )
    token_row = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.id == token_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not _is_valid_reset_user(user) or not _is_valid_reset_token(token_row, now):
        db.rollback()
        raise ApiError(400, "invalid_or_expired_token", INVALID_RESET_TOKEN_MESSAGE)
    assert user is not None
    assert token_row is not None

    user.password_hash = new_hash
    user.failed_login_count = 0
    user.locked_until = None
    if user.email_verified_at is None:
        user.email_verified_at = now
    user.updated_at = now

    token_row.used_at = now
    invalidate_open_tokens(db, user_id=user.id, now=now)
    from app.services import phone_challenges

    phone_challenges.invalidate_open_sms_challenges(db, user_id=user.id, now=now)

    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit.record(
        db,
        action="auth.password_reset_completed",
        now=now,
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    return user
