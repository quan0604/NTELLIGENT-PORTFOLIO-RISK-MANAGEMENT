"""Đăng ký, đăng nhập, khóa tạm, phiên và đăng xuất (D3 đến D9).

Hàm nhận session SQLAlchemy và đồng hồ (now) làm tham số, nên test không cần HTTP.
"""

from __future__ import annotations

import logging
import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import ConfigurationError, Settings
from app.core.errors import ApiError, field_detail
from app.core.security import (
    burn_password_check,
    hash_password,
    hash_reset_token,
    hash_session_token,
    login_attempt_key,
    new_reset_token,
    new_session_token,
    password_needs_rehash,
    verify_password,
)
from app.db.models import LoginAttempt, PasswordResetToken, User, UserSession
from app.services import audit
from app.services.mailer import MailError, send_mail

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128
SESSION_TOUCH_INTERVAL = timedelta(minutes=1)
USER_AGENT_MAX_LENGTH = 512

INVALID_CREDENTIALS_MESSAGE = "Email hoặc mật khẩu không đúng."
TOO_MANY_ATTEMPTS_MESSAGE = "Đăng nhập sai quá nhiều lần. Thử lại sau."
UNAUTHENTICATED_MESSAGE = "Bạn cần đăng nhập."
SESSION_EXPIRED_MESSAGE = "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."


@dataclass(frozen=True)
class IssuedSession:
    row: UserSession
    token: str  # mã phiên thô, chỉ đặt vào cookie, không bao giờ ghi log hay DB


def normalize_email(email: str) -> str:
    return email.strip().lower()


def has_usable_password(user: User) -> bool:
    """Trả True nếu tài khoản có mật khẩu cục bộ hợp lệ (không phải sentinel như '!google')."""
    return bool(user.password_hash and not user.password_hash.startswith("!"))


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
    settings: Settings | None = None,
) -> User:
    from app.services import email_verification

    email_normalized = normalize_email(email)
    details = password_policy_details(password, email_normalized)
    if details:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=details)

    if _find_user_by_email(db, email_normalized) is not None:
        raise ApiError(409, "email_already_registered", "Email này đã được đăng ký.")

    verification_required = bool(settings is not None and settings.email_verification_required)
    if verification_required:
        assert settings is not None
        email_verification.require_smtp_ready(settings)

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
        email_verified_at=None,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    try:
        # Ghi user trước để dòng audit tham chiếu tới user không bị ghi trước (khóa ngoại actor_user_id).
        db.flush()
        if verification_required:
            assert settings is not None
            email_verification.issue_and_send(db, user=user, settings=settings, now=now)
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
    except ApiError:
        db.rollback()
        raise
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


def _retry_seconds(locked_until: datetime, now: datetime) -> int:
    return max(1, math.ceil((locked_until - now).total_seconds()))


def _too_many_attempts(locked_until: datetime, now: datetime) -> ApiError:
    return ApiError(
        429,
        "too_many_attempts",
        TOO_MANY_ATTEMPTS_MESSAGE,
        retry_after_seconds=_retry_seconds(locked_until, now),
    )


def _tracked_login_attempt(
    db: Session,
    *,
    settings: Settings,
    email_normalized: str,
    now: datetime,
    actor_user_id: uuid.UUID | None,
    failure_reason: str,
    ip_address: str | None,
    request_id: str | None,
) -> None:
    """Ghi một lần đăng nhập sai cho email không có tài khoản hoặc tài khoản bị vô hiệu hóa.

    Bộ đếm nằm ở bảng login_attempts, khóa theo HMAC của email. INSERT ... ON CONFLICT DO NOTHING
    bảo đảm có dòng, rồi SELECT ... FOR UPDATE tuần tự hóa mọi yêu cầu cùng email, nên yêu cầu
    song song không mất lần đếm. Luôn ném 401 (lần sai trong ngưỡng) hoặc 429 (đang bị khóa).
    """
    key_hash = login_attempt_key(settings.require_secret_key(), email_normalized)
    db.execute(
        pg_insert(LoginAttempt)
        .values(key_hash=key_hash, failed_count=0, locked_until=None, updated_at=now)
        .on_conflict_do_nothing(index_elements=[LoginAttempt.key_hash])
    )
    row = db.scalar(
        select(LoginAttempt)
        .where(LoginAttempt.key_hash == key_hash)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None:  # pragma: no cover - chỉ xảy ra khi bảng bị xóa giữa hai câu lệnh
        db.rollback()
        raise ApiError(401, "invalid_credentials", INVALID_CREDENTIALS_MESSAGE)

    # Hết thời gian khóa thì bộ đếm về 0 trước khi xét tiếp.
    if row.locked_until is not None and row.locked_until <= now:
        row.failed_count = 0
        row.locked_until = None

    if row.locked_until is not None and row.locked_until > now:
        audit.record(
            db,
            action="auth.login_locked",
            now=now,
            actor_user_id=actor_user_id,
            details={"reason": "attempt_while_locked"},
            ip_address=ip_address,
            request_id=request_id,
        )
        db.commit()
        raise _too_many_attempts(row.locked_until, now)

    row.failed_count += 1
    row.updated_at = now
    audit.record(
        db,
        action="auth.login_failed",
        now=now,
        actor_user_id=actor_user_id,
        details={"reason": failure_reason},
        ip_address=ip_address,
        request_id=request_id,
    )
    if row.failed_count >= settings.login_max_attempts:
        row.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
        audit.record(
            db,
            action="auth.login_locked",
            now=now,
            actor_user_id=actor_user_id,
            details={"reason": "max_attempts_reached", "lock_minutes": settings.login_lock_minutes},
            ip_address=ip_address,
            request_id=request_id,
        )
    db.commit()
    raise ApiError(401, "invalid_credentials", INVALID_CREDENTIALS_MESSAGE)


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
    # Không giữ kết nối khi băm (V2S1A-IMP-1): truy vấn đầu tiên đã mượn kết nối của pool, và
    # giao dịch chỉ kết thúc ở commit/rollback. Nên mọi lần băm đều chạy sau rollback, để một yêu
    # cầu đang băm không chiếm kết nối duy nhất và làm yêu cầu khác hết pool_timeout.

    if user is None:
        # Email chưa đăng ký: vẫn chạy verify để thời gian gần với sai mật khẩu, rồi ghi bộ đếm
        # HMAC của email. Ba loại tài khoản cùng ngưỡng, cùng thời gian khóa và cùng phản hồi.
        db.rollback()
        burn_password_check(password)
        _tracked_login_attempt(
            db,
            settings=settings,
            email_normalized=email_normalized,
            now=now,
            actor_user_id=None,
            failure_reason="unknown_email",
            ip_address=ip_address,
            request_id=request_id,
        )
        raise AssertionError("unreachable")

    if not user.is_active:
        # Tài khoản bị vô hiệu hóa: vẫn chạy một lần verify, dùng chung bộ đếm login_attempts.
        actor_user_id = user.id
        db.rollback()
        burn_password_check(password)
        _tracked_login_attempt(
            db,
            settings=settings,
            email_normalized=email_normalized,
            now=now,
            actor_user_id=actor_user_id,
            failure_reason="inactive",
            ip_address=ip_address,
            request_id=request_id,
        )
        raise AssertionError("unreachable")

    # Băm trước, khi chưa giữ khóa hàng và chưa giữ kết nối: đọc hash, kết thúc giao dịch đọc, rồi
    # mới verify. Khóa hàng ở bước dưới vẫn lấy trước khi xét bộ đếm, nên QA-001 giữ nguyên.
    user_id = user.id
    password_hash = user.password_hash
    db.rollback()
    password_ok = verify_password(password_hash, password)

    # Khóa hàng người dùng cho đến khi commit hoặc rollback (QA-001). Các yêu cầu cùng email
    # xếp hàng ở đây, nên mỗi yêu cầu đọc bộ đếm và locked_until mới nhất, không ghi đè nhau.
    user = db.scalar(
        select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True)
    )

    # Trong lúc băm, yêu cầu khác có thể vô hiệu hóa tài khoản hoặc đổi mật khẩu (F1). Khi đó không
    # cấp phiên dựa trên lần verify cũ: vô hiệu hóa đi cùng nhánh bộ đếm như trước khi băm; đổi mật
    # khẩu thì tính là sai mật khẩu.
    if not user.is_active:
        # Nhả khóa hàng người dùng trước khi lấy khóa bộ đếm. Đường vô hiệu hóa từ đầu khóa login_attempts
        # rồi mới chạm hàng users (khóa ngoại của audit_logs), nên giữ khóa users ở đây sẽ khóa chéo.
        db.rollback()
        _tracked_login_attempt(
            db,
            settings=settings,
            email_normalized=email_normalized,
            now=now,
            actor_user_id=user_id,
            failure_reason="inactive",
            ip_address=ip_address,
            request_id=request_id,
        )
    credentials_changed = user.password_hash != password_hash
    password_ok = password_ok and not credentials_changed

    # Hết thời gian khóa thì reset bộ đếm trước khi xét tiếp.
    if user.locked_until is not None and user.locked_until <= now:
        user.locked_until = None
        user.failed_login_count = 0

    # Đang khóa thì từ chối cả khi nhập đúng mật khẩu. Không cộng thêm bộ đếm.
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
        raise _too_many_attempts(user.locked_until, now)

    if not password_ok:
        user.failed_login_count += 1
        user.updated_at = now
        audit.record(
            db,
            action="auth.login_failed",
            now=now,
            actor_user_id=user.id,
            details={
                "reason": "credentials_changed" if credentials_changed else "wrong_password",
                "failed_count": user.failed_login_count,
            },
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

    # Kiểm tra xác thực email SAU khi mật khẩu đúng để không lộ trạng thái xác thực.
    # Miễn cho admin (tránh tự khóa quản trị viên tạo qua CLI/seed).
    if settings.email_verification_required and user.role != "admin" and user.email_verified_at is None:
        db.rollback()
        raise ApiError(
            403,
            "email_not_verified",
            "Email chưa được xác thực. Vui lòng kiểm tra hộp thư hoặc yêu cầu gửi lại email xác thực.",
        )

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
        details={"credential": "session", "result": "issued"},
    )
    db.commit()
    return LoginOutcome(user=user, session=issued)


@dataclass(frozen=True)
class ResolvedSession:
    user: User
    row: UserSession


def resolve_session(
    db: Session, *, settings: Settings, token: str, now: datetime, touch: bool = True
) -> ResolvedSession:
    """Tra phiên từ mã thô trong cookie. Mọi trường hợp không dùng được đều là session_expired (D6).

    `touch=False` (chỉ đọc, dùng cho What-if) kiểm đầy đủ như bình thường nhưng không làm mới last_seen_at
    và không commit. Mặc định `touch=True` là hành vi của mọi route hiện có.
    """
    row = db.scalar(select(UserSession).where(UserSession.token_hash == hash_session_token(token)))
    if row is None:
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)

    idle_limit = row.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    if row.revoked_at is not None or row.expires_at <= now or idle_limit <= now:
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)

    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)

    if touch and now - row.last_seen_at >= SESSION_TOUCH_INTERVAL:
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
        details={"result": "revoked"},
    )
    db.commit()


def summarize_device(user_agent: str | None) -> str:
    """Rút gọn User-Agent thành nhãn trình duyệt/hệ điều hành thuần, an toàn để hiển thị."""
    if not user_agent or not user_agent.strip():
        return "Không rõ thiết bị"
    ua = user_agent[:USER_AGENT_MAX_LENGTH].lower()
    if "edg/" in ua:
        browser = "Edge"
    elif "opr/" in ua or "opera" in ua:
        browser = "Opera"
    elif "chrome/" in ua or "crios/" in ua:
        browser = "Chrome"
    elif "firefox/" in ua or "fxios/" in ua:
        browser = "Firefox"
    elif "safari/" in ua:
        browser = "Safari"
    else:
        browser = ""

    if "iphone" in ua:
        os_name = "iOS"
    elif "ipad" in ua:
        os_name = "iPadOS"
    elif "android" in ua:
        os_name = "Android"
    elif "windows" in ua:
        os_name = "Windows"
    elif "mac os x" in ua or "macintosh" in ua:
        os_name = "macOS"
    elif "linux" in ua:
        os_name = "Linux"
    else:
        os_name = ""

    if browser and os_name:
        return f"{browser} trên {os_name}"
    if browser:
        return browser
    if os_name:
        return os_name
    return "Thiết bị khác"


def list_active_sessions(
    db: Session,
    *,
    user: User,
    settings: Settings,
    now: datetime,
) -> list[UserSession]:
    """Liệt kê các phiên đang còn hiệu lực của chính người dùng."""
    idle_cutoff = now - timedelta(minutes=settings.session_idle_minutes)
    return list(
        db.scalars(
            select(UserSession)
            .where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
                UserSession.last_seen_at > idle_cutoff,
            )
            .order_by(UserSession.last_seen_at.desc(), UserSession.created_at.desc(), UserSession.id.asc())
        ).all()
    )


def revoke_session(
    db: Session,
    *,
    user: User,
    session_id: str,
    acting_session_id: uuid.UUID,
    now: datetime,
    request_id: str | None,
) -> bool:
    """Thu hồi một phiên của chính người dùng; idempotent nếu đã thu hồi. Trả True nếu thu hồi phiên hiện tại."""
    try:
        sid = uuid.UUID(session_id)
    except ValueError:
        raise ApiError(404, "not_found", "Không tìm thấy phiên đăng nhập.") from None

    row = db.scalar(
        select(UserSession)
        .where(UserSession.id == sid, UserSession.user_id == user.id)
        .with_for_update()
    )
    if row is None:
        raise ApiError(404, "not_found", "Không tìm thấy phiên đăng nhập.")

    is_current = row.id == acting_session_id
    if row.revoked_at is None:
        row.revoked_at = now
        audit.record(
            db,
            action="auth.session_revoked",
            now=now,
            actor_user_id=user.id,
            entity_type="session",
            entity_id=str(row.id),
            request_id=request_id,
            details={"revoked_current": is_current, "result": "revoked"},
        )
        db.commit()
    else:
        db.rollback()
    return is_current


def public_user_fields(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
    }


def login_with_google(db: Session, identity, *, settings: Settings, now: datetime,
                      ip_address: str | None, user_agent: str | None, request_id: str | None) -> LoginOutcome:
    """Đăng nhập theo sub; email trùng tuyệt đối không tự liên kết."""
    from app.services.google_oauth import _failure
    email = normalize_email(identity.email)
    user = db.scalar(select(User).where(User.google_sub == identity.sub).with_for_update())
    if user is None:
        db.execute(pg_insert(User).values(
            id=uuid.uuid4(), email=email, google_sub=identity.sub, password_hash='!google',
            display_name=(identity.name.strip()[:100] or default_display_name(email)), role='user',
            is_active=True, failed_login_count=0, email_verified_at=now, created_at=now, updated_at=now,
        ).on_conflict_do_nothing())
        user = db.scalar(select(User).where(User.google_sub == identity.sub).with_for_update())
    if user is None:
        v3_error = 'email_conflict' if _find_user_by_email(db, email) is not None else 'login_failed'
        db.rollback()
        err = _failure()
        err.v3_error = v3_error  # type: ignore[attr-defined]
        raise err
    if user.role == 'admin' or not user.is_active or (user.locked_until and user.locked_until > now):
        db.rollback()
        err = _failure()
        err.v3_error = 'login_failed'  # type: ignore[attr-defined]
        raise err
    user.last_login_at = now
    user.updated_at = now
    issued = create_session(db, settings=settings, user=user, now=now, user_agent=user_agent, ip_address=ip_address)
    audit.record(db, action='auth.login_succeeded', now=now, actor_user_id=user.id,
                 entity_type='session', entity_id=str(issued.row.id), ip_address=ip_address, request_id=request_id,
                 details={"credential": "session", "result": "issued"})
    db.commit()
    return LoginOutcome(user=user, session=issued)


def link_google_account(
    db: Session,
    *,
    user_id: uuid.UUID,
    identity,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> User:
    """Link a verified Google identity to the signed-in user's matching email."""
    from app.services.google_oauth import _failure

    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None or user.role == 'admin' or not user.is_active or (user.locked_until and user.locked_until > now):
        db.rollback()
        raise _failure()
    if normalize_email(identity.email) != user.email:
        db.rollback()
        raise ApiError(400, 'google_email_mismatch', 'Email Google phải trùng với email tài khoản IPRM hiện tại.')
    if user.google_sub is not None:
        if user.google_sub == identity.sub:
            db.rollback()
            return user
        db.rollback()
        raise ApiError(409, 'google_already_used', 'Tài khoản đã được liên kết với một tài khoản Google khác.')
    taken_by = db.scalar(select(User).where(User.google_sub == identity.sub))
    if taken_by is not None and taken_by.id != user.id:
        db.rollback()
        raise ApiError(409, 'google_already_used', 'Tài khoản Google này đã được liên kết với tài khoản khác.')

    user.google_sub = identity.sub
    if user.email_verified_at is None:
        user.email_verified_at = now
    user.updated_at = now
    audit.record(db, action='auth.google_linked', now=now, actor_user_id=user.id,
                 entity_type='user', entity_id=str(user.id), ip_address=ip_address, request_id=request_id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, 'google_already_used', 'Tài khoản Google này đã được liên kết với tài khoản khác.') from None
    return user


def change_password(
    db: Session,
    *,
    user_id: uuid.UUID,
    current_session_id: uuid.UUID,
    current_password: str,
    new_password: str,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> int:
    from app.services import password_reset, phone_challenges

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        db.rollback()
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)
    if not has_usable_password(user):
        db.rollback()
        raise ApiError(400, "password_not_set", "Tài khoản này chưa đặt mật khẩu cục bộ.")
    old_hash, user_email = user.password_hash, user.email
    db.rollback()
    if not verify_password(old_hash, current_password):
        raise ApiError(400, "invalid_current_password", "Mật khẩu hiện tại không đúng.")

    details = [{**detail, "field": "new_password"} for detail in password_policy_details(new_password, user_email)]
    if new_password == current_password:
        details.append(field_detail("new_password", "same_as_current", "Mật khẩu mới phải khác mật khẩu hiện tại."))
    if details:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=details)

    new_hash = hash_password(new_password)
    user = db.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))
    if user is None or not user.is_active:
        db.rollback()
        raise ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE)
    if not has_usable_password(user):
        db.rollback()
        raise ApiError(400, "password_not_set", "Tài khoản này chưa đặt mật khẩu cục bộ.")
    if user.password_hash != old_hash:
        db.rollback()
        raise ApiError(400, "invalid_current_password", "Mật khẩu hiện tại không đúng.")

    user.password_hash = new_hash
    user.updated_at = now
    password_reset.invalidate_open_tokens(db, user_id=user.id, now=now)
    phone_challenges.invalidate_open_sms_challenges(db, user_id=user.id, now=now)
    result = db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.id != current_session_id,
               UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    revoked_other_sessions = int(result.rowcount or 0)
    audit.record(db, action="auth.password_changed", now=now, actor_user_id=user.id,
                 entity_type="user", entity_id=str(user.id), ip_address=ip_address,
                 request_id=request_id, details={"revoked_other_sessions": revoked_other_sessions})
    db.commit()
    return revoked_other_sessions


PASSWORD_RESET_GENERIC_MESSAGE = "Nếu email tồn tại và đủ điều kiện, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu."
PASSWORD_RESET_SUCCESS_MESSAGE = "Đặt lại mật khẩu thành công. Hãy đăng nhập lại."
PASSWORD_RESET_INVALID_MESSAGE = "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."
_AUTH_LOGGER = logging.getLogger("app.auth")


def send_password_reset_mail(*, settings: Settings, recipient: str, subject: str, body: str) -> None:
    if not settings.smtp_url.strip():
        _AUTH_LOGGER.warning("Password reset email skipped: IPRM_SMTP_URL is not configured.")
        return
    send_mail(
        smtp_url=settings.smtp_url,
        sender=settings.smtp_from,
        recipient=recipient,
        subject=subject,
        body=body,
        username=settings.smtp_user or None,
        password=settings.smtp_password.get_secret_value() or None,
        starttls=settings.smtp_starttls,
    )


def request_password_reset(
    db: Session,
    *,
    settings: Settings,
    email: str,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> None:
    email_normalized = normalize_email(email)
    user = _find_user_by_email(db, email_normalized)
    if user is None:
        db.rollback()
        return

    user = db.scalar(select(User).where(User.id == user.id).with_for_update())
    if user is None or not user.is_active or user.password_hash == "!google":
        db.rollback()
        return

    window_start = now - timedelta(minutes=settings.password_reset_expire_minutes)
    recent_count = db.scalar(
        select(func.count(PasswordResetToken.id)).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.created_at >= window_start,
        )
    )
    if (recent_count or 0) >= settings.password_reset_max_requests:
        db.rollback()
        return

    raw_token = new_reset_token()
    row = PasswordResetToken(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
        used_at=None,
        created_at=now,
    )
    db.add(row)
    audit.record(
        db,
        action="auth.password_reset_requested",
        now=now,
        actor_user_id=user.id,
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()

    reset_url = f"{settings.public_base_url.rstrip('/')}/#/dang-nhap?reset_token={raw_token}"
    body = (
        f"Bạn đã yêu cầu đặt lại mật khẩu IPRM.\n\n"
        f"Mở liên kết sau trong {settings.password_reset_expire_minutes} phút (chỉ dùng một lần):\n"
        f"{reset_url}\n\n"
        f"Nếu bạn không yêu cầu thao tác này, hãy bỏ qua email."
    )
    try:
        send_password_reset_mail(
            settings=settings,
            recipient=user.email,
            subject="IPRM - Đặt lại mật khẩu",
            body=body,
        )
    except (MailError, ConfigurationError) as exc:
        _AUTH_LOGGER.error(
            "Password reset email failed request_id=%s exception_type=%s",
            request_id,
            type(exc).__name__,
        )


def confirm_password_reset(
    db: Session,
    *,
    token: str,
    new_password: str,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> None:
    from app.services import phone_challenges

    token_hash = hash_reset_token(token)
    peek = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    if peek is None or peek.used_at is not None or peek.expires_at <= now:
        db.rollback()
        raise ApiError(400, "invalid_or_expired_reset_token", PASSWORD_RESET_INVALID_MESSAGE)

    # Lock User BEFORE PasswordResetToken/PhoneChallenge to maintain consistent lock ordering.
    user = db.scalar(
        select(User).where(User.id == peek.user_id).with_for_update().execution_options(populate_existing=True)
    )
    row = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.id == peek.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None or row.used_at is not None or row.expires_at <= now:
        db.rollback()
        raise ApiError(400, "invalid_or_expired_reset_token", PASSWORD_RESET_INVALID_MESSAGE)
    if user is None or not user.is_active or user.password_hash == "!google":
        db.rollback()
        raise ApiError(400, "invalid_or_expired_reset_token", PASSWORD_RESET_INVALID_MESSAGE)

    details = password_policy_details(new_password, user.email)
    if details:
        db.rollback()
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=details)

    user.password_hash = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    user.updated_at = now
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    phone_challenges.invalidate_open_sms_challenges(db, user_id=user.id, now=now)
    revoked = db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    # SEC-02: thu hồi toàn bộ phiên khi đổi mật khẩu là thu hồi credential; ghi một dòng tổng hợp
    # (không ghi từng mã phiên). Chạy trước sự kiện hoàn tất để giữ thứ tự cũ của password_reset_completed.
    revoked_count = int(revoked.rowcount or 0)
    if revoked_count:
        audit.record(
            db,
            action="auth.sessions_revoked",
            now=now,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            request_id=request_id,
            details={"count": revoked_count, "reason": "password_reset", "result": "revoked"},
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
        details={"credential": "password", "result": "rotated"},
    )
    db.commit()
