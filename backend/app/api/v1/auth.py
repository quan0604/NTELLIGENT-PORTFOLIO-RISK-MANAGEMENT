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
from app.schemas.auth import AuthSessionOut, LoginRequest, RegisterRequest, RegisterResponse, UserOut
from app.services import auth as auth_service
from app.services.auth import public_user_fields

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
    )
    return RegisterResponse(user=UserOut(**public_user_fields(user)))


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


@router.get("/me", response_model=AuthSessionOut)
def get_current_user(auth: CurrentAuth) -> AuthSessionOut:
    return AuthSessionOut(
        user=UserOut(**public_user_fields(auth.user)),
        csrf_token=auth.csrf_token,
        session_expires_at=auth.session.expires_at,
    )
