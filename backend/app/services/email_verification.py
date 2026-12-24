"""Xác thực email khi đăng ký tài khoản bằng mật khẩu.

- Chỉ lưu SHA-256 (64 ký tự hex) của mã xác thực trong `email_verification_tokens`.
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
from app.db.models import EmailVerificationToken, User
from app.services import audit
from app.services.mailer import MailError, send_mail
from app.services.price_alert_mail import config_problem

logger = logging.getLogger(__name__)

INVALID_TOKEN_MESSAGE = "Liên kết xác thực không hợp lệ hoặc đã hết hạn."
SMTP_NOT_CONFIGURED_MESSAGE = "Hệ thống gửi email xác thực chưa được cấu hình. Vui lòng thử lại sau."
DELIVERY_FAILED_MESSAGE = "Chưa gửi được email xác thực. Vui lòng thử lại sau."
EMAIL_SUBJECT = "Xác thực email tài khoản IPRM"

SendFn = Callable[..., int]


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def build_verification_url(settings: Settings, raw_token: str) -> str:
    base = settings.public_base_url.rstrip("/")
    return f"{base}/#/xac-thuc-email?{urlencode({'token': raw_token})}"


def require_smtp_ready(settings: Settings) -> None:
    if not settings.smtp_url.strip():
        logger.warning("Xác thực email đang bật nhưng thiếu IPRM_SMTP_URL.")
        raise ApiError(503, "email_provider_not_configured", SMTP_NOT_CONFIGURED_MESSAGE)
    problem = config_problem(settings)
    if problem is not None:
        logger.warning("Cấu hình SMTP chưa dùng được cho xác thực email (%s).", problem)
        raise ApiError(503, "email_provider_not_configured", SMTP_NOT_CONFIGURED_MESSAGE)


def _invalidate_open_tokens(db: Session, *, user_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(EmailVerificationToken)
        .where(
            EmailVerificationToken.user_id == user_id,
            EmailVerificationToken.used_at.is_(None),
        )
        .values(used_at=now)
    )


def _send_verification_email(
    *,
    settings: Settings,
    recipient: str,
    url: str,
    send: SendFn,
) -> None:
    body = (
        "Xin chào,\n\n"
        "Vui lòng mở liên kết dưới đây để xác thực email tài khoản IPRM của bạn:\n"
        f"{url}\n\n"
        f"Liên kết có hiệu lực trong {settings.email_verification_ttl_hours} giờ và chỉ sử dụng được một lần.\n"
        "Nếu bạn không yêu cầu tạo tài khoản này, vui lòng bỏ qua email.\n"
    )
    username = settings.smtp_user or None
    password = settings.smtp_password.get_secret_value() or None
    try:
        send(
            smtp_url=settings.smtp_url,
            sender=settings.smtp_from,
            recipient=recipient,
            subject=EMAIL_SUBJECT,
            body=body,
            username=username,
            password=password,
            starttls=settings.smtp_starttls,
            max_attempts=1,
        )
    except MailError as exc:
        logger.warning("Gửi email xác thực thất bại (%s).", exc.code)
        raise ApiError(503, "email_delivery_failed", DELIVERY_FAILED_MESSAGE) from None


def issue_and_send(
    db: Session,
    *,
    user: User,
    settings: Settings,
    now: datetime,
    send: SendFn | None = None,
) -> EmailVerificationToken:
    sender_fn = send if send is not None else send_mail
    _invalidate_open_tokens(db, user_id=user.id, now=now)
    raw_token, token_hash = generate_token()
    row = EmailVerificationToken(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=token_hash,
        expires_at=now + timedelta(hours=settings.email_verification_ttl_hours),
        used_at=None,
        created_at=now,
    )
    db.add(row)
    db.flush()
    _send_verification_email(
        settings=settings,
        recipient=user.email,
        url=build_verification_url(settings, raw_token),
        send=sender_fn,
    )
    return row


def verify_token(
    db: Session,
    *,
    raw_token: str,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> User:
    cleaned = raw_token.strip()
    if not cleaned:
        raise ApiError(400, "invalid_or_expired_token", INVALID_TOKEN_MESSAGE)

    token_row = db.scalar(
        select(EmailVerificationToken)
        .where(EmailVerificationToken.token_hash == hash_token(cleaned))
        .with_for_update()
    )
    if token_row is None or token_row.used_at is not None or token_row.expires_at <= now:
        raise ApiError(400, "invalid_or_expired_token", INVALID_TOKEN_MESSAGE)

    user = db.scalar(select(User).where(User.id == token_row.user_id).with_for_update())
    if user is None or not user.is_active:
        raise ApiError(400, "invalid_or_expired_token", INVALID_TOKEN_MESSAGE)

    token_row.used_at = now
    if user.email_verified_at is None:
        user.email_verified_at = now
        user.updated_at = now
    _invalidate_open_tokens(db, user_id=user.id, now=now)
    audit.record(
        db,
        action="auth.email_verified",
        now=now,
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    return user


def resend_for_email(
    db: Session,
    *,
    email: str,
    settings: Settings,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
    send: SendFn | None = None,
) -> None:
    normalized = email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == normalized).with_for_update())
    if user is None or not user.is_active or user.email_verified_at is not None:
        return

    latest_created_at = db.scalar(
        select(EmailVerificationToken.created_at)
        .where(EmailVerificationToken.user_id == user.id)
        .order_by(desc(EmailVerificationToken.created_at))
        .limit(1)
    )
    if latest_created_at is not None:
        cooldown = timedelta(seconds=settings.email_verification_resend_cooldown_seconds)
        if now - latest_created_at < cooldown:
            return

    try:
        require_smtp_ready(settings)
        issue_and_send(db, user=user, settings=settings, now=now, send=send)
    except ApiError as exc:
        # Không trả 503 riêng cho email tồn tại/chưa xác thực để tránh dò tài khoản.
        db.rollback()
        logger.warning("Bỏ qua gửi lại email xác thực vì lỗi SMTP (%s).", exc.code)
        return

    audit.record(
        db,
        action="auth.verification_email_resent",
        now=now,
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
