"""Phát hành, xác minh và giới hạn tốc độ mã OTP cho luồng số điện thoại Việt Nam."""

from __future__ import annotations

import hashlib
import hmac
import logging
import math
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Callable, Literal

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import ConfigurationError, Settings
from app.core.errors import ApiError
from app.db.models import PhoneChallenge, PhoneRateBucket
from app.services import sms as sms_service
from app.services.mailer import MailError, send_mail
from app.services.phone_numbers import mask_phone

logger = logging.getLogger(__name__)

ChallengePurpose = Literal["registration", "password_reset"]

INVALID_CODE_MESSAGE = "Mã xác minh không hợp lệ hoặc đã hết hạn."
RATE_LIMITED_MESSAGE = "Bạn đã yêu cầu quá nhiều lần. Vui lòng thử lại sau."
COOLDOWN_MESSAGE = "Vui lòng chờ trước khi gửi lại mã xác minh."

EMAIL_OTP_SUBJECT = "Mã xác minh đăng ký tài khoản IPRM"

SmsSender = Callable[..., sms_service.SmsSendStatus]
EmailSender = Callable[..., int]


@dataclass(frozen=True)
class IssuedPhoneChallenge:
    challenge_id: uuid.UUID
    purpose: ChallengePurpose
    phone_e164: str
    email: str | None
    expires_at: datetime
    sms_code: str
    email_code: str | None


def _floor_hour(dt: datetime) -> datetime:
    utc_dt = dt.astimezone(UTC)
    return utc_dt.replace(minute=0, second=0, microsecond=0)


def _hmac_hex(secret: str, message: str) -> str:
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def _bucket_id_hash(secret: str, scope: str, raw_identifier: str) -> str:
    return _hmac_hex(secret, f"bucket:{scope}:{raw_identifier.strip().lower()}")


def _code_hmac(
    secret: str,
    *,
    challenge_id: uuid.UUID,
    purpose: str,
    channel: Literal["sms", "email"],
    phone_e164: str,
    email: str | None,
    user_id: uuid.UUID | None,
    code: str,
) -> str:
    binding = f"email:{(email or '').strip().lower()}" if purpose == "registration" else f"user:{user_id or ''}"
    payload = f"otp:{challenge_id}:{purpose}:{channel}:{phone_e164}:{binding}:{code}"
    return _hmac_hex(secret, payload)


def _generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _advisory_lock_key(secret: str, label: str) -> int:
    digest = hmac.new(secret.encode("utf-8"), f"lock:{label}".encode("utf-8"), hashlib.sha256).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _acquire_advisory_locks(db: Session, secret: str, labels: list[str]) -> None:
    keys = sorted({_advisory_lock_key(secret, label) for label in labels if label})
    for key in keys:
        db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": key})


def _retry_after(target: datetime, now: datetime) -> int:
    return max(1, math.ceil((target - now).total_seconds()))


def _upsert_and_lock_bucket(
    db: Session,
    *,
    scope: str,
    identifier_hash: str,
    window_start: datetime,
    window_end: datetime,
    now: datetime,
) -> PhoneRateBucket:
    db.execute(
        pg_insert(PhoneRateBucket)
        .values(
            scope=scope,
            identifier_hash=identifier_hash,
            window_start=window_start,
            window_end=window_end,
            count=0,
            last_event_at=now,
        )
        .on_conflict_do_nothing(constraint="uq_phone_rate_buckets_scope_id_window")
    )
    row = db.scalar(
        select(PhoneRateBucket)
        .where(
            PhoneRateBucket.scope == scope,
            PhoneRateBucket.identifier_hash == identifier_hash,
            PhoneRateBucket.window_start == window_start,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row


def consume_ip_send_limit(
    db: Session,
    *,
    ip_address: str | None,
    now: datetime,
    settings: Settings,
) -> None:
    """Áp dụng và tăng bộ đếm giới hạn gửi theo IP."""
    secret = settings.require_secret_key()
    ip_norm = (ip_address or "unknown").strip().lower()
    _acquire_advisory_locks(db, secret, [f"ip:{ip_norm}"])

    window_start = _floor_hour(now)
    window_end = window_start + timedelta(hours=1)
    ip_bucket = _upsert_and_lock_bucket(
        db,
        scope="send_ip",
        identifier_hash=_bucket_id_hash(secret, "send_ip", ip_norm),
        window_start=window_start,
        window_end=window_end,
        now=now,
    )
    if ip_bucket.count >= settings.phone_send_limit_per_ip_hour:
        retry_s = _retry_after(window_end, now)
        db.rollback()
        raise ApiError(429, "otp_rate_limited", RATE_LIMITED_MESSAGE, retry_after_seconds=retry_s)
    ip_bucket.count += 1
    ip_bucket.last_event_at = now


def consume_send_limits(
    db: Session,
    *,
    purpose: ChallengePurpose,
    phone_e164: str,
    email: str | None,
    ip_address: str | None,
    now: datetime,
    settings: Settings,
    skip_ip_limit: bool = False,
) -> None:
    """Áp dụng và ghi nhận giới hạn gửi theo IP, email, số điện thoại và cooldown.

    Dùng cùng thứ tự khóa (advisory locks đã sắp xếp, sau đó bucket theo thứ tự cố định)
    để tránh deadlock giữa các yêu cầu đồng thời.
    """
    secret = settings.require_secret_key()
    ip_norm = (ip_address or "unknown").strip().lower()
    email_norm = (email or "").strip().lower() if purpose == "registration" else ""

    lock_labels = [f"phone:{phone_e164}"]
    if not skip_ip_limit:
        lock_labels.append(f"ip:{ip_norm}")
    if email_norm:
        lock_labels.append(f"email:{email_norm}")
    _acquire_advisory_locks(db, secret, lock_labels)

    window_start = _floor_hour(now)
    window_end = window_start + timedelta(hours=1)
    cooldown = timedelta(seconds=settings.phone_otp_cooldown_seconds)
    cooldown_hash = _bucket_id_hash(secret, "send_phone_cooldown", phone_e164)

    # Check cooldown first (works across hour boundaries and for ineligible phones too).
    last_sent = db.scalar(
        select(func.max(PhoneRateBucket.last_event_at)).where(
            PhoneRateBucket.scope == "send_phone_cooldown",
            PhoneRateBucket.identifier_hash == cooldown_hash,
            PhoneRateBucket.window_end > now,
        )
    )
    if last_sent is not None and last_sent + cooldown > now:
        retry_s = _retry_after(last_sent + cooldown, now)
        db.rollback()
        raise ApiError(429, "otp_cooldown", COOLDOWN_MESSAGE, retry_after_seconds=retry_s)

    ip_bucket: PhoneRateBucket | None = None
    if not skip_ip_limit:
        ip_bucket = _upsert_and_lock_bucket(
            db,
            scope="send_ip",
            identifier_hash=_bucket_id_hash(secret, "send_ip", ip_norm),
            window_start=window_start,
            window_end=window_end,
            now=now,
        )
        if ip_bucket.count >= settings.phone_send_limit_per_ip_hour:
            retry_s = _retry_after(window_end, now)
            db.rollback()
            raise ApiError(429, "otp_rate_limited", RATE_LIMITED_MESSAGE, retry_after_seconds=retry_s)

    email_bucket: PhoneRateBucket | None = None
    if email_norm:
        email_bucket = _upsert_and_lock_bucket(
            db,
            scope="send_email",
            identifier_hash=_bucket_id_hash(secret, "send_email", email_norm),
            window_start=window_start,
            window_end=window_end,
            now=now,
        )
        if email_bucket.count >= settings.phone_send_limit_per_email_hour:
            retry_s = _retry_after(window_end, now)
            db.rollback()
            raise ApiError(429, "otp_rate_limited", RATE_LIMITED_MESSAGE, retry_after_seconds=retry_s)

    phone_bucket = _upsert_and_lock_bucket(
        db,
        scope="send_phone",
        identifier_hash=_bucket_id_hash(secret, "send_phone", phone_e164),
        window_start=window_start,
        window_end=window_end,
        now=now,
    )
    if phone_bucket.count >= settings.phone_send_limit_per_phone_hour:
        retry_s = _retry_after(window_end, now)
        db.rollback()
        raise ApiError(429, "otp_rate_limited", RATE_LIMITED_MESSAGE, retry_after_seconds=retry_s)

    cooldown_end = max(window_end, now + cooldown)
    cooldown_bucket = _upsert_and_lock_bucket(
        db,
        scope="send_phone_cooldown",
        identifier_hash=cooldown_hash,
        window_start=window_start,
        window_end=cooldown_end,
        now=now,
    )

    if ip_bucket is not None:
        ip_bucket.count += 1
        ip_bucket.last_event_at = now
    if email_bucket is not None:
        email_bucket.count += 1
        email_bucket.last_event_at = now
    phone_bucket.count += 1
    phone_bucket.last_event_at = now
    cooldown_bucket.count += 1
    cooldown_bucket.last_event_at = now
    cooldown_bucket.window_end = max(cooldown_bucket.window_end, cooldown_end)


def consume_verify_limits(
    db: Session,
    *,
    phone_e164: str,
    ip_address: str | None,
    now: datetime,
    settings: Settings,
) -> None:
    """Kiểm tra và cộng lượt xác minh theo IP rồi đến số điện thoại (giữ nguyên qua resend)."""
    secret = settings.require_secret_key()
    ip_norm = (ip_address or "unknown").strip().lower()
    _acquire_advisory_locks(db, secret, [f"verify_ip:{ip_norm}", f"verify_phone:{phone_e164}"])

    window_start = _floor_hour(now)
    window_end = window_start + timedelta(hours=1)

    ip_bucket = _upsert_and_lock_bucket(
        db,
        scope="verify_ip",
        identifier_hash=_bucket_id_hash(secret, "verify_ip", ip_norm),
        window_start=window_start,
        window_end=window_end,
        now=now,
    )
    if ip_bucket.count >= settings.phone_verify_limit_per_ip_hour:
        retry_s = _retry_after(window_end, now)
        db.rollback()
        raise ApiError(429, "otp_rate_limited", RATE_LIMITED_MESSAGE, retry_after_seconds=retry_s)

    phone_bucket = _upsert_and_lock_bucket(
        db,
        scope="verify_phone",
        identifier_hash=_bucket_id_hash(secret, "verify_phone", phone_e164),
        window_start=window_start,
        window_end=window_end,
        now=now,
    )
    if phone_bucket.count >= settings.phone_verify_limit_per_phone_hour:
        retry_s = _retry_after(window_end, now)
        db.rollback()
        raise ApiError(429, "otp_rate_limited", RATE_LIMITED_MESSAGE, retry_after_seconds=retry_s)

    ip_bucket.count += 1
    ip_bucket.last_event_at = now
    phone_bucket.count += 1
    phone_bucket.last_event_at = now


def issue_challenge(
    db: Session,
    *,
    purpose: ChallengePurpose,
    phone_e164: str,
    email: str | None,
    user_id: uuid.UUID | None,
    ip_address: str | None,
    now: datetime,
    settings: Settings,
    skip_ip_limit: bool = False,
) -> IssuedPhoneChallenge:
    """Phát hành yêu cầu OTP mới và vô hiệu mọi yêu cầu đang mở cùng `(phone_e164, purpose)`."""
    if purpose == "registration":
        if not email or user_id is not None:
            raise ValueError("registration challenge requires email and user_id=None")
        email_norm: str | None = email.strip().lower()
    elif purpose == "password_reset":
        if user_id is None or email is not None:
            raise ValueError("password_reset challenge requires user_id and email=None")
        email_norm = None
    else:
        raise ValueError(f"Unsupported challenge purpose: {purpose}")

    consume_send_limits(
        db,
        purpose=purpose,
        phone_e164=phone_e164,
        email=email_norm,
        ip_address=ip_address,
        now=now,
        settings=settings,
        skip_ip_limit=skip_ip_limit,
    )

    secret = settings.require_secret_key()
    # Vô hiệu yêu cầu cũ cùng số/mục đích trước khi thêm yêu cầu mới (giữ tối đa 1 yêu cầu active).
    db.execute(
        update(PhoneChallenge)
        .where(
            PhoneChallenge.phone_e164 == phone_e164,
            PhoneChallenge.purpose == purpose,
            PhoneChallenge.consumed_at.is_(None),
            PhoneChallenge.invalidated_at.is_(None),
        )
        .values(invalidated_at=now, updated_at=now)
    )

    challenge_id = uuid.uuid4()
    sms_code = _generate_otp()
    email_code = _generate_otp() if purpose == "registration" else None
    expires_at = now + timedelta(seconds=settings.phone_otp_ttl_seconds)

    sms_hmac = _code_hmac(
        secret,
        challenge_id=challenge_id,
        purpose=purpose,
        channel="sms",
        phone_e164=phone_e164,
        email=email_norm,
        user_id=user_id,
        code=sms_code,
    )
    email_hmac = (
        _code_hmac(
            secret,
            challenge_id=challenge_id,
            purpose=purpose,
            channel="email",
            phone_e164=phone_e164,
            email=email_norm,
            user_id=None,
            code=email_code,
        )
        if email_code is not None
        else None
    )

    row = PhoneChallenge(
        id=challenge_id,
        purpose=purpose,
        phone_e164=phone_e164,
        email=email_norm,
        user_id=user_id,
        sms_code_hmac=sms_hmac,
        email_code_hmac=email_hmac,
        attempt_count=0,
        max_attempts=settings.phone_otp_max_attempts,
        expires_at=expires_at,
        consumed_at=None,
        invalidated_at=None,
        sms_status="pending",
        email_status="pending" if purpose == "registration" else None,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.flush()

    return IssuedPhoneChallenge(
        challenge_id=challenge_id,
        purpose=purpose,
        phone_e164=phone_e164,
        email=email_norm,
        expires_at=expires_at,
        sms_code=sms_code,
        email_code=email_code,
    )


def verify_challenge(
    db: Session,
    *,
    challenge_id: uuid.UUID,
    purpose: ChallengePurpose,
    phone_e164: str,
    email: str | None,
    user_id: uuid.UUID | None,
    sms_code: str,
    email_code: str | None,
    ip_address: str | None,
    now: datetime,
    settings: Settings,
) -> PhoneChallenge:
    """Khóa và xác minh yêu cầu OTP. Ghi nhận lượt sai trước khi ném lỗi.

    Khi hợp lệ, giữ nguyên khóa hàng và chưa đặt `consumed_at` để caller tiêu thụ trong
    cùng giao dịch nghiệp vụ (tạo user hoặc đổi mật khẩu).
    """
    consume_verify_limits(db, phone_e164=phone_e164, ip_address=ip_address, now=now, settings=settings)

    secret = settings.require_secret_key()
    row = db.scalar(
        select(PhoneChallenge)
        .where(PhoneChallenge.id == challenge_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    email_norm = email.strip().lower() if email is not None else None
    if row is None or row.purpose != purpose or row.phone_e164 != phone_e164:
        db.commit()
        raise ApiError(400, "invalid_or_expired_code", INVALID_CODE_MESSAGE)

    if purpose == "registration" and row.email != email_norm:
        db.commit()
        raise ApiError(400, "invalid_or_expired_code", INVALID_CODE_MESSAGE)
    if purpose == "password_reset" and row.user_id != user_id:
        db.commit()
        raise ApiError(400, "invalid_or_expired_code", INVALID_CODE_MESSAGE)

    if row.consumed_at is not None or row.invalidated_at is not None or row.expires_at <= now:
        db.commit()
        raise ApiError(400, "invalid_or_expired_code", INVALID_CODE_MESSAGE)

    if row.attempt_count >= row.max_attempts:
        row.invalidated_at = now
        row.updated_at = now
        db.commit()
        raise ApiError(400, "invalid_or_expired_code", INVALID_CODE_MESSAGE)

    sms_clean = (sms_code or "").strip()
    expected_sms = _code_hmac(
        secret,
        challenge_id=row.id,
        purpose=row.purpose,
        channel="sms",
        phone_e164=row.phone_e164,
        email=row.email,
        user_id=row.user_id,
        code=sms_clean,
    )
    sms_ok = len(sms_clean) == 6 and sms_clean.isdigit() and hmac.compare_digest(row.sms_code_hmac, expected_sms)

    email_ok = True
    if row.purpose == "registration":
        email_clean = (email_code or "").strip()
        expected_email = _code_hmac(
            secret,
            challenge_id=row.id,
            purpose=row.purpose,
            channel="email",
            phone_e164=row.phone_e164,
            email=row.email,
            user_id=None,
            code=email_clean,
        )
        email_ok = (
            row.email_code_hmac is not None
            and len(email_clean) == 6
            and email_clean.isdigit()
            and hmac.compare_digest(row.email_code_hmac, expected_email)
        )

    if not (sms_ok and email_ok):
        row.attempt_count += 1
        row.updated_at = now
        if row.attempt_count >= row.max_attempts:
            row.invalidated_at = now
        db.commit()
        raise ApiError(400, "invalid_or_expired_code", INVALID_CODE_MESSAGE)

    return row


def invalidate_open_sms_challenges(db: Session, *, user_id: uuid.UUID, now: datetime) -> None:
    """Vô hiệu hóa mọi mã khôi phục SMS còn mở của người dùng."""
    db.execute(
        update(PhoneChallenge)
        .where(
            PhoneChallenge.user_id == user_id,
            PhoneChallenge.purpose == "password_reset",
            PhoneChallenge.consumed_at.is_(None),
            PhoneChallenge.invalidated_at.is_(None),
        )
        .values(invalidated_at=now, updated_at=now)
    )


def mark_delivery_status(
    db: Session,
    *,
    challenge_id: uuid.UUID,
    now: datetime,
    sms_status: sms_service.SmsSendStatus | None = None,
    email_status: Literal["accepted", "rejected"] | None = None,
) -> None:
    """Cập nhật trạng thái chuyển phát; chỉ vô hiệu yêu cầu khi bị từ chối dứt khoát."""
    row = db.scalar(
        select(PhoneChallenge)
        .where(PhoneChallenge.id == challenge_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None:
        return
    if sms_status is not None:
        row.sms_status = sms_status
    if email_status is not None and row.purpose == "registration":
        row.email_status = email_status
    if (sms_status == "rejected" or email_status == "rejected") and row.consumed_at is None and row.invalidated_at is None:
        row.invalidated_at = now
    row.updated_at = now


def deliver_challenge_codes(
    *,
    session_factory,
    issued: IssuedPhoneChallenge,
    settings: Settings,
    now: datetime,
    sms_sender: SmsSender | None = None,
    email_sender: EmailSender | None = None,
) -> None:
    """Chạy sau phản hồi HTTP với DB session riêng. Mã thô chỉ nằm trong bộ nhớ."""
    sms_fn = sms_sender if sms_sender is not None else sms_service.send_otp
    mail_fn = email_sender if email_sender is not None else send_mail

    try:
        sms_status: sms_service.SmsSendStatus = sms_fn(
            phone_e164=issued.phone_e164,
            purpose=issued.purpose,
            code=issued.sms_code,
            request_id=issued.challenge_id,
            settings=settings,
        )
    except Exception as exc:
        logger.warning(
            "SMS delivery failed unexpectedly (type=%s, challenge=%s, phone=%s).",
            type(exc).__name__,
            issued.challenge_id,
            mask_phone(issued.phone_e164),
        )
        sms_status = "rejected"

    email_status: Literal["accepted", "rejected"] | None = None
    # Do not send a dead registration email OTP when SMS was already definitively rejected.
    if sms_status != "rejected" and issued.purpose == "registration" and issued.email and issued.email_code is not None:
        body = (
            "Xin chào,\n\n"
            f"Mã xác minh email đăng ký tài khoản IPRM của bạn là: {issued.email_code}\n"
            "Mã có hiệu lực trong 5 phút và chỉ dùng một lần.\n"
            "Nếu bạn không thực hiện đăng ký này, vui lòng bỏ qua email.\n"
        )
        try:
            mail_fn(
                smtp_url=settings.smtp_url,
                sender=settings.smtp_from,
                recipient=issued.email,
                subject=EMAIL_OTP_SUBJECT,
                body=body,
                username=settings.smtp_user or None,
                password=settings.smtp_password.get_secret_value() or None,
                starttls=settings.smtp_starttls,
                max_attempts=1,
            )
            email_status = "accepted"
        except (MailError, ConfigurationError, Exception) as exc:
            code = exc.code if isinstance(exc, MailError) else type(exc).__name__
            logger.warning(
                "Registration email OTP rejected/failed (code=%s, challenge=%s, phone=%s).",
                code,
                issued.challenge_id,
                mask_phone(issued.phone_e164),
            )
            email_status = "rejected"

    with session_factory() as db:
        mark_delivery_status(
            db,
            challenge_id=issued.challenge_id,
            now=now,
            sms_status=sms_status,
            email_status=email_status,
        )
        db.commit()


def cleanup_expired_records(db: Session, *, now: datetime, batch_size: int = 200) -> dict[str, int]:
    """Dọn bản ghi OTP và bucket hết hạn theo lô."""
    challenge_ids = db.scalars(
        select(PhoneChallenge.id)
        .where(PhoneChallenge.expires_at <= now)
        .order_by(PhoneChallenge.expires_at)
        .limit(batch_size)
    ).all()
    deleted_challenges = 0
    if challenge_ids:
        result = db.execute(delete(PhoneChallenge).where(PhoneChallenge.id.in_(challenge_ids)))
        deleted_challenges = int(result.rowcount or 0)

    bucket_ids = db.scalars(
        select(PhoneRateBucket.id)
        .where(PhoneRateBucket.window_end <= now)
        .order_by(PhoneRateBucket.window_end)
        .limit(batch_size)
    ).all()
    deleted_buckets = 0
    if bucket_ids:
        result = db.execute(delete(PhoneRateBucket).where(PhoneRateBucket.id.in_(bucket_ids)))
        deleted_buckets = int(result.rowcount or 0)

    return {"challenges": deleted_challenges, "buckets": deleted_buckets}
