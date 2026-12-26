"""API đăng ký và khôi phục mật khẩu bằng số điện thoại Việt Nam."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import client_ip, clear_session_cookie, enforce_allowed_origin, login_slot, set_session_cookie, user_agent
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.core.request_id import request_id_of
from app.core.security import csrf_token_for, hash_password
from app.db.models import PhoneChallenge, User, UserSession
from app.db.session import get_db
from app.schemas.auth import AuthSessionOut, RegisterResponse, UserOut
from app.schemas.phone_auth import (
    PhoneChallengeAcceptedOut,
    PhoneLoginRequestIn,
    PhonePasswordResetConfirmIn,
    PhonePasswordResetConfirmOut,
    PhonePasswordResetRequestIn,
    PhoneRegistrationConfirmIn,
    PhoneRegistrationRequestIn,
)
from app.services import audit, auth as auth_service, password_reset, phone_challenges, sms as sms_service
from app.services.auth import (
    default_display_name,
    has_usable_password,
    password_policy_details,
    public_user_fields,
)
from app.services.price_alert_mail import config_problem

router = APIRouter(prefix="/auth/phone", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Now = Annotated[datetime, Depends(get_now)]
Origin = Annotated[None, Depends(enforce_allowed_origin)]

REGISTRATION_REQUEST_MESSAGE = (
    "Yêu cầu xác minh đã được tiếp nhận. Vui lòng kiểm tra mã SMS và mã email."
)
PASSWORD_RESET_REQUEST_MESSAGE = (
    "Nếu số điện thoại đã đăng ký và đủ điều kiện, mã khôi phục sẽ được gửi qua SMS."
)
PHONE_UNAVAILABLE_MESSAGE = "Chức năng xác thực bằng số điện thoại hiện chưa khả dụng."

_EMAIL_UNIQUE_INDEX = "uq_users_email_lower"
_PHONE_UNIQUE_INDEX = "uq_users_phone_e164"


def _is_smtp_ready(settings: Settings) -> bool:
    return bool(settings.smtp_url.strip()) and config_problem(settings) is None


def is_phone_login_enabled(settings: Settings) -> bool:
    return bool(settings.phone_auth_enabled)


def is_phone_registration_enabled(settings: Settings) -> bool:
    return sms_service.is_sms_configured(settings) and _is_smtp_ready(settings)


def is_phone_password_reset_enabled(settings: Settings) -> bool:
    return sms_service.is_sms_configured(settings)


@router.post("/login", response_model=AuthSessionOut)
def login_by_phone(
    body: PhoneLoginRequestIn,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> AuthSessionOut:
    if not is_phone_login_enabled(settings):
        raise ApiError(503, "phone_login_unavailable", PHONE_UNAVAILABLE_MESSAGE)

    # Đăng nhập bằng số đã xác minh hoạt động độc lập với cổng gửi SMS/SMTP.
    with login_slot(settings):
        outcome = auth_service.login_by_phone(
            db,
            settings=settings,
            phone_e164=body.phone,
            password=body.password,
            now=now,
            user_agent=user_agent(request),
            ip_address=client_ip(request),
            request_id=request_id_of(request),
        )
    set_session_cookie(response, token=outcome.session.token, settings=settings)
    return AuthSessionOut(
        user=UserOut(**public_user_fields(outcome.user)),
        csrf_token=csrf_token_for(settings.require_secret_key(), str(outcome.session.row.id)),
        session_expires_at=outcome.session.row.expires_at,
    )


def _constraint_name(exc: IntegrityError) -> str | None:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None)


def _is_eligible_reset_user(user: User | None) -> bool:
    return (
        user is not None
        and user.is_active
        and user.role != "admin"
        and user.phone_verified_at is not None
        and has_usable_password(user)
    )


@router.post("/registration/request", status_code=202, response_model=PhoneChallengeAcceptedOut)
def request_phone_registration(
    body: PhoneRegistrationRequestIn,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> PhoneChallengeAcceptedOut:
    if not is_phone_registration_enabled(settings):
        raise ApiError(503, "phone_registration_unavailable", PHONE_UNAVAILABLE_MESSAGE)

    ip = client_ip(request)
    # Apply IP send rate limit BEFORE checking uniqueness to prevent unthrottled phone/email enumeration.
    phone_challenges.consume_ip_send_limit(db, ip_address=ip, now=now, settings=settings)

    # Check uniqueness early so we do not send OTPs for already-registered accounts or bind phone to existing users.
    if db.scalar(select(User.id).where(func.lower(User.email) == body.email)) is not None:
        db.commit()
        raise ApiError(409, "email_already_registered", "Email này đã được đăng ký.")
    if db.scalar(select(User.id).where(User.phone_e164 == body.phone)) is not None:
        db.commit()
        raise ApiError(409, "phone_already_registered", "Số điện thoại này đã được đăng ký.")

    issued = phone_challenges.issue_challenge(
        db,
        purpose="registration",
        phone_e164=body.phone,
        email=body.email,
        user_id=None,
        ip_address=ip,
        now=now,
        settings=settings,
        skip_ip_limit=True,
    )
    db.commit()

    session_factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    background_tasks.add_task(
        phone_challenges.deliver_challenge_codes,
        session_factory=session_factory,
        issued=issued,
        settings=settings,
        now=now,
    )
    return PhoneChallengeAcceptedOut(
        challenge_id=str(issued.challenge_id),
        message=REGISTRATION_REQUEST_MESSAGE,
    )


@router.post("/registration/confirm", status_code=201, response_model=RegisterResponse)
def confirm_phone_registration(
    body: PhoneRegistrationConfirmIn,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> RegisterResponse:
    if not is_phone_registration_enabled(settings):
        raise ApiError(503, "phone_registration_unavailable", PHONE_UNAVAILABLE_MESSAGE)

    details = password_policy_details(body.password, body.email)
    if details:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=details)

    ip = client_ip(request)
    req_id = request_id_of(request)

    with login_slot(settings):
        # Verify codes before burning Argon2 CPU, then release connection while hashing.
        phone_challenges.verify_challenge(
            db,
            challenge_id=body.challenge_id,
            purpose="registration",
            phone_e164=body.phone,
            email=body.email,
            user_id=None,
            sms_code=body.sms_code,
            email_code=body.email_code,
            ip_address=ip,
            now=now,
            settings=settings,
        )
        db.rollback()

        password_hash = hash_password(body.password)

        # Re-lock challenge row inside the creating transaction to guarantee single winner on race.
        challenge = db.scalar(
            select(PhoneChallenge)
            .where(PhoneChallenge.id == body.challenge_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            challenge is None
            or challenge.purpose != "registration"
            or challenge.phone_e164 != body.phone
            or challenge.email != body.email
            or challenge.consumed_at is not None
            or challenge.invalidated_at is not None
            or challenge.expires_at <= now
        ):
            db.rollback()
            raise ApiError(400, "invalid_or_expired_code", phone_challenges.INVALID_CODE_MESSAGE)

        user = User(
            id=uuid.uuid4(),
            email=body.email,
            phone_e164=body.phone,
            phone_verified_at=now,
            email_verified_at=now,
            password_hash=password_hash,
            display_name=(body.display_name or default_display_name(body.email)).strip()[:100],
            role="user",
            is_active=True,
            failed_login_count=0,
            locked_until=None,
            last_login_at=None,
            created_at=now,
            updated_at=now,
        )
        db.add(user)
        challenge.consumed_at = now
        challenge.updated_at = now
        try:
            db.flush()
            audit.record(
                db,
                action="auth.registered",
                now=now,
                actor_user_id=user.id,
                entity_type="user",
                entity_id=str(user.id),
                ip_address=ip,
                request_id=req_id,
                details={"channel": "phone"},
            )
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            cname = _constraint_name(exc)
            if cname == _EMAIL_UNIQUE_INDEX:
                raise ApiError(409, "email_already_registered", "Email này đã được đăng ký.") from None
            if cname == _PHONE_UNIQUE_INDEX:
                raise ApiError(409, "phone_already_registered", "Số điện thoại này đã được đăng ký.") from None
            raise

    return RegisterResponse(user=UserOut(**public_user_fields(user)), verification_required=False)


@router.post("/password-reset/request", status_code=202, response_model=PhoneChallengeAcceptedOut)
def request_phone_password_reset(
    body: PhonePasswordResetRequestIn,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> PhoneChallengeAcceptedOut:
    if not is_phone_password_reset_enabled(settings):
        raise ApiError(503, "phone_password_reset_unavailable", PHONE_UNAVAILABLE_MESSAGE)

    ip = client_ip(request)
    # Look up user first only to choose branch after send limits have been uniformly applied.
    user = db.scalar(select(User).where(User.phone_e164 == body.phone))
    if not _is_eligible_reset_user(user):
        phone_challenges.consume_send_limits(
            db,
            purpose="password_reset",
            phone_e164=body.phone,
            email=None,
            ip_address=ip,
            now=now,
            settings=settings,
        )
        db.commit()
        return PhoneChallengeAcceptedOut(
            challenge_id=str(uuid.uuid4()),
            message=PASSWORD_RESET_REQUEST_MESSAGE,
        )

    assert user is not None
    issued = phone_challenges.issue_challenge(
        db,
        purpose="password_reset",
        phone_e164=body.phone,
        email=None,
        user_id=user.id,
        ip_address=ip,
        now=now,
        settings=settings,
    )
    db.commit()

    session_factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    background_tasks.add_task(
        phone_challenges.deliver_challenge_codes,
        session_factory=session_factory,
        issued=issued,
        settings=settings,
        now=now,
    )
    return PhoneChallengeAcceptedOut(
        challenge_id=str(issued.challenge_id),
        message=PASSWORD_RESET_REQUEST_MESSAGE,
    )


@router.post("/password-reset/confirm", response_model=PhonePasswordResetConfirmOut)
def confirm_phone_password_reset(
    body: PhonePasswordResetConfirmIn,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> PhonePasswordResetConfirmOut:
    if not is_phone_password_reset_enabled(settings):
        raise ApiError(503, "phone_password_reset_unavailable", PHONE_UNAVAILABLE_MESSAGE)

    ip = client_ip(request)
    req_id = request_id_of(request)

    with login_slot(settings):
        # Always lock User BEFORE PhoneChallenge to match password change/email reset lock order.
        user = db.scalar(
            select(User)
            .where(User.phone_e164 == body.phone)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if not _is_eligible_reset_user(user):
            phone_challenges.consume_verify_limits(
                db, phone_e164=body.phone, ip_address=ip, now=now, settings=settings
            )
            db.commit()
            raise ApiError(400, "invalid_or_expired_code", phone_challenges.INVALID_CODE_MESSAGE)
        assert user is not None

        user_id = user.id
        user_email = user.email

        phone_challenges.verify_challenge(
            db,
            challenge_id=body.challenge_id,
            purpose="password_reset",
            phone_e164=body.phone,
            email=None,
            user_id=user_id,
            sms_code=body.sms_code,
            email_code=None,
            ip_address=ip,
            now=now,
            settings=settings,
        )

        details = password_policy_details(body.new_password, user_email)
        if details:
            remapped = [{**detail, "field": "new_password"} for detail in details]
            db.rollback()
            raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=remapped)

        # Release DB connection during Argon2 hashing.
        db.rollback()
        new_hash = hash_password(body.new_password)

        # Re-lock User first, then PhoneChallenge.
        user = db.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        challenge = db.scalar(
            select(PhoneChallenge)
            .where(PhoneChallenge.id == body.challenge_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            not _is_eligible_reset_user(user)
            or challenge is None
            or challenge.purpose != "password_reset"
            or challenge.user_id != user_id
            or challenge.phone_e164 != body.phone
            or challenge.consumed_at is not None
            or challenge.invalidated_at is not None
            or challenge.expires_at <= now
        ):
            db.rollback()
            raise ApiError(400, "invalid_or_expired_code", phone_challenges.INVALID_CODE_MESSAGE)
        assert user is not None

        user.password_hash = new_hash
        user.failed_login_count = 0
        user.locked_until = None
        # Proving phone possession must NOT mark email as verified.
        user.updated_at = now

        challenge.consumed_at = now
        challenge.updated_at = now
        phone_challenges.invalidate_open_sms_challenges(db, user_id=user.id, now=now)
        password_reset.invalidate_open_tokens(db, user_id=user.id, now=now)
        revoked = db.execute(
            update(UserSession)
            .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        revoked_count = int(revoked.rowcount or 0)
        if revoked_count:
            audit.record(
                db,
                action="auth.sessions_revoked",
                now=now,
                actor_user_id=user.id,
                entity_type="user",
                entity_id=str(user.id),
                ip_address=ip,
                request_id=req_id,
                details={"count": revoked_count, "reason": "phone_password_reset", "result": "revoked"},
            )
        audit.record(
            db,
            action="auth.password_reset_completed",
            now=now,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip,
            request_id=req_id,
            details={"channel": "sms", "credential": "password", "result": "rotated"},
        )
        db.commit()

    clear_session_cookie(response, settings=settings)
    return PhonePasswordResetConfirmOut(reset=True)
