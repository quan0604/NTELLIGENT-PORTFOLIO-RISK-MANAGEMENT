"""Đăng ký, đăng nhập, đăng xuất và phiên hiện tại (registerUser, loginUser, logoutUser, getCurrentUser)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import (
    CsrfAuth,
    CurrentAuth,
    client_ip,
    clear_session_cookie,
    enforce_allowed_origin,
    login_slot,
    set_session_cookie,
    user_agent,
)
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.request_id import request_id_of
from app.core.security import csrf_token_for
from app.db.session import get_db
from app.schemas.auth import (
    AuthMeOut,
    AuthSessionOut,
    ChangePasswordRequest,
    ChangePasswordResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResendVerificationResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    UserOut,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services import auth as auth_service
from app.services import email_verification, password_reset
from app.services.auth import public_user_fields

RESEND_VERIFICATION_MESSAGE = "Nếu email tồn tại và chưa được xác thực, chúng tôi đã gửi lại liên kết xác thực."

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Now = Annotated[datetime, Depends(get_now)]
Origin = Annotated[None, Depends(enforce_allowed_origin)]


@router.post("/register", status_code=201, response_model=RegisterResponse)
def register_user(
    body: RegisterRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> RegisterResponse:
    user = auth_service.register_user(
        db,
        email=body.email,
        password=body.password,
        display_name=body.display_name,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
        settings=settings,
    )
    return RegisterResponse(
        user=UserOut(**public_user_fields(user)),
        verification_required=settings.email_verification_required,
    )


@router.post("/verify-email", response_model=VerifyEmailResponse)
def verify_email(
    body: VerifyEmailRequest,
    request: Request,
    db: DbSession,
    now: Now,
    _origin: Origin,
) -> VerifyEmailResponse:
    email_verification.verify_token(
        db,
        raw_token=body.token,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return VerifyEmailResponse(verified=True)


@router.post("/resend-verification", response_model=ResendVerificationResponse)
def resend_verification(
    body: ResendVerificationRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> ResendVerificationResponse:
    email_verification.resend_for_email(
        db,
        email=body.email,
        settings=settings,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return ResendVerificationResponse(message=RESEND_VERIFICATION_MESSAGE)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> ForgotPasswordResponse:
    password_reset.request_reset(
        db,
        email=body.email,
        settings=settings,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return ForgotPasswordResponse(message=password_reset.FORGOT_PASSWORD_MESSAGE)


@router.post("/reset-password", response_model=ResetPasswordResponse)
def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> ResetPasswordResponse:
    with login_slot(settings):
        password_reset.reset_password(
            db,
            raw_token=body.token,
            new_password=body.new_password,
            now=now,
            ip_address=client_ip(request),
            request_id=request_id_of(request),
        )
    clear_session_cookie(response, settings=settings)
    return ResetPasswordResponse(reset=True)


@router.post("/change-password", response_model=ChangePasswordResponse)
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    auth: CsrfAuth,
) -> ChangePasswordResponse:
    with login_slot(settings):
        revoked_other_sessions = auth_service.change_password(
            db,
            user_id=auth.user.id,
            current_session_id=auth.session.id,
            current_password=body.current_password,
            new_password=body.new_password,
            now=now,
            ip_address=client_ip(request),
            request_id=request_id_of(request),
        )
    return ChangePasswordResponse(changed=True, revoked_other_sessions=revoked_other_sessions)


@router.post("/login", response_model=AuthSessionOut)
def login_user(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    _origin: Origin,
) -> AuthSessionOut:
    # Giữ chỗ băm của tiến trình trước khi phiên cơ sở dữ liệu chạm kết nối đầu tiên: yêu cầu đang
    # chờ không giữ kết nối, và số lần băm chạy cùng lúc không vượt LOGIN_HASH_CONCURRENCY.
    with login_slot(settings):
        outcome = auth_service.login(
            db,
            settings=settings,
            email=body.email,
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


@router.post("/logout", status_code=204, response_class=Response, responses={204: {"description": "Đã đăng xuất."}})
def logout_user(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    now: Now,
    auth: CsrfAuth,
) -> Response:
    auth_service.logout(db, user=auth.user, row=auth.session, now=now, request_id=request_id_of(request))
    response = Response(status_code=204)
    clear_session_cookie(response, settings=settings)
    return response


@router.get("/me", response_model=AuthMeOut)
def get_current_user(auth: CurrentAuth) -> AuthMeOut:
    return AuthMeOut(
        user=UserOut(**public_user_fields(auth.user)),
        csrf_token=auth.csrf_token,
        session_expires_at=auth.session.expires_at,
        session_created_at=auth.session.created_at,
        google_linked=auth.user.google_sub is not None,
        email_verified=auth.user.email_verified_at is not None,
        has_password=auth_service.has_usable_password(auth.user),
    )


def _google_enabled(settings: Settings) -> bool:
    from urllib.parse import urlsplit
    try:
        base = urlsplit(settings.public_base_url)
        allowed_scheme = base.scheme == 'https' or (
            not settings.cookie_secure
            and base.scheme == 'http'
            and base.hostname in ('localhost', '127.0.0.1')
        )
        return bool(settings.google_client_id.strip() and settings.google_client_secret.get_secret_value()
                    and allowed_scheme and base.hostname and base.port != 0
                    and base.username is None and base.password is None
                    and base.path in ('', '/') and not base.query and not base.fragment)
    except ValueError:
        return False


@router.get('/providers')
def providers(settings: AppSettings) -> dict[str, bool]:
    return {'google': _google_enabled(settings)}


def _google_flow_cookie_kwargs(settings: Settings) -> dict:
    return {
        'path': '/api/v1/auth/google',
        'httponly': True,
        'secure': settings.cookie_secure,
        'samesite': 'lax',
    }


def _google_error_redirect(settings: Settings, *, target_route: str, code: str):
    from fastapi.responses import RedirectResponse
    response = RedirectResponse(f'/#/{target_route}?google_error={code}', status_code=302)
    response.delete_cookie('ipr_google_flow', **_google_flow_cookie_kwargs(settings))
    response.headers['Cache-Control'] = 'no-store'
    return response


@router.get('/google/start')
def google_start(settings: AppSettings, now: Now):
    from fastapi.responses import RedirectResponse
    from app.core.errors import ApiError
    from app.services import google_oauth
    if not _google_enabled(settings):
        raise ApiError(404, 'not_found', 'Không tìm thấy.')
    flow = google_oauth.new_flow(intent='login')
    response = RedirectResponse(google_oauth.authorize_url(settings, flow), status_code=302)
    response.set_cookie(
        'ipr_google_flow',
        google_oauth.sign_flow(flow, secret=settings.require_secret_key(), now=now),
        max_age=600,
        **_google_flow_cookie_kwargs(settings),
    )
    response.headers['Cache-Control'] = 'no-store'
    return response


@router.get('/google/link/start')
def google_link_start(settings: AppSettings, now: Now, auth: CurrentAuth):
    from fastapi.responses import RedirectResponse
    from app.core.errors import ApiError
    from app.services import google_oauth
    if not _google_enabled(settings):
        raise ApiError(404, 'not_found', 'Không tìm thấy.')
    if auth.user.role == 'admin':
        return _google_error_redirect(settings, target_route='ho-so', code='failed')
    if auth.user.google_sub is not None:
        return _google_error_redirect(settings, target_route='ho-so', code='google_already_used')
    flow = google_oauth.new_flow(intent='link', link_user_id=str(auth.user.id))
    response = RedirectResponse(google_oauth.authorize_url(settings, flow), status_code=302)
    response.set_cookie(
        'ipr_google_flow',
        google_oauth.sign_flow(flow, secret=settings.require_secret_key(), now=now),
        max_age=600,
        **_google_flow_cookie_kwargs(settings),
    )
    response.headers['Cache-Control'] = 'no-store'
    return response


@router.get('/google/callback/', include_in_schema=False)
def reject_google_callback_slash():
    from app.core.errors import ApiError
    raise ApiError(404, 'not_found', 'Không tìm thấy.')


@router.get('/google/callback')
def google_callback(request: Request, db: DbSession, settings: AppSettings, now: Now):
    import hmac
    import uuid
    from fastapi.responses import RedirectResponse
    from app.api.deps import SESSION_COOKIE_NAME
    from app.core.errors import ApiError
    from app.services import google_oauth
    if not _google_enabled(settings):
        return _google_error_redirect(settings, target_route='dang-nhap', code='failed')
    try:
        flow = google_oauth.read_flow(
            request.cookies.get('ipr_google_flow'),
            secret=settings.require_secret_key(),
            now=now,
        )
    except ApiError:
        if request.query_params.get('error') == 'access_denied':
            return _google_error_redirect(settings, target_route='dang-nhap', code='cancelled')
        return _google_error_redirect(settings, target_route='dang-nhap', code='failed')

    target_route = 'ho-so' if flow.intent == 'link' else 'dang-nhap'
    if request.query_params.get('error') == 'access_denied':
        return _google_error_redirect(settings, target_route=target_route, code='cancelled')

    state, code = request.query_params.get('state'), request.query_params.get('code')
    if not state or not code or not state.isascii() or not hmac.compare_digest(state, flow.state):
        return _google_error_redirect(settings, target_route=target_route, code='failed')
    try:
        claims = google_oauth.exchange_code(settings, code, flow.verifier)
        identity = google_oauth.validate_claims(claims, settings=settings, nonce=flow.nonce, now=now)
    except ApiError:
        return _google_error_redirect(settings, target_route=target_route, code='failed')

    if flow.intent == 'link':
        session_token = request.cookies.get(SESSION_COOKIE_NAME)
        if not session_token:
            return _google_error_redirect(settings, target_route='dang-nhap', code='failed')
        try:
            resolved = auth_service.resolve_session(db, settings=settings, token=session_token, now=now, touch=True)
        except ApiError:
            return _google_error_redirect(settings, target_route='dang-nhap', code='failed')
        if str(resolved.user.id) != flow.link_user_id:
            return _google_error_redirect(settings, target_route='dang-nhap', code='failed')
        try:
            auth_service.link_google_account(
                db,
                user_id=uuid.UUID(flow.link_user_id),
                identity=identity,
                now=now,
                ip_address=client_ip(request),
                request_id=request_id_of(request),
            )
        except ApiError as exc:
            err_code = (
                'email_mismatch'
                if exc.code == 'google_email_mismatch'
                else 'google_already_used'
                if exc.code == 'google_already_used'
                else 'failed'
            )
            return _google_error_redirect(settings, target_route='ho-so', code=err_code)
        response = RedirectResponse('/#/ho-so?google_linked=1', status_code=302)
        response.delete_cookie('ipr_google_flow', **_google_flow_cookie_kwargs(settings))
        response.headers['Cache-Control'] = 'no-store'
        return response

    try:
        outcome = auth_service.login_with_google(
            db,
            identity,
            settings=settings,
            now=now,
            ip_address=client_ip(request),
            user_agent=user_agent(request),
            request_id=request_id_of(request),
        )
    except ApiError as exc:
        err_code = 'email_registered_with_password' if exc.code == 'google_email_conflict' else 'failed'
        return _google_error_redirect(settings, target_route='dang-nhap', code=err_code)
    response = RedirectResponse('/#/tong-quan', status_code=302)
    set_session_cookie(response, token=outcome.session.token, settings=settings)
    response.delete_cookie('ipr_google_flow', **_google_flow_cookie_kwargs(settings))
    response.headers['Cache-Control'] = 'no-store'
    return response
