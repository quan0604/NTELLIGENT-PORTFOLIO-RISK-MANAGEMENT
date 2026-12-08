"""Hồ sơ rủi ro và tùy chọn trợ lý của chính người dùng đăng nhập."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.core.clock import get_now
from app.core.errors import ApiError
from app.core.request_id import request_id_of
from app.db.models import RiskProfile
from app.db.session import get_db
from app.schemas.assistant import AssistantSettingsOut, AssistantSettingsUpdate
from app.schemas.errors import error_response
from app.schemas.profile import RiskProfileInput, RiskProfileOut
from app.services import risk_profile as risk_service
from app.services.risk_profile import RiskProfileData

router = APIRouter(prefix="/profile", tags=["profile"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


def _risk_out(profile: RiskProfile) -> RiskProfileOut:
    return RiskProfileOut(
        goal=profile.goal,  # type: ignore[arg-type]
        horizon_years=profile.horizon_years,
        volatility_tolerance=profile.volatility_tolerance,  # type: ignore[arg-type]
        loss_tolerance_pct=f"{profile.loss_tolerance_pct:.2f}",
        liquidity_need=profile.liquidity_need,  # type: ignore[arg-type]
        investment_style=profile.investment_style,  # type: ignore[arg-type]
        risk_category=profile.risk_category,  # type: ignore[arg-type]
        updated_at=profile.updated_at,
    )


@router.get("/risk", response_model=RiskProfileOut)
def get_risk_profile(auth: CurrentAuth, db: DbSession) -> RiskProfileOut:
    profile = risk_service.get_risk_profile(db, auth.user.id)
    if profile is None:
        raise ApiError(404, "risk_profile_not_set", "Bạn chưa thiết lập hồ sơ rủi ro.")
    return _risk_out(profile)


@router.put("/risk", response_model=RiskProfileOut)
def put_risk_profile(
    body: RiskProfileInput,
    request: Request,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> RiskProfileOut:
    data = RiskProfileData(
        goal=body.goal,
        horizon_years=body.horizon_years,
        volatility_tolerance=body.volatility_tolerance,
        loss_tolerance_pct=Decimal(body.loss_tolerance_pct),
        liquidity_need=body.liquidity_need,
        investment_style=body.investment_style,
    )
    profile = risk_service.save_risk_profile(
        db,
        user_id=auth.user.id,
        data=data,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return _risk_out(profile)


@router.get(
    "",
    response_model=AssistantSettingsOut,
    operation_id="getAssistantSettings",
    responses={401: error_response("Chưa đăng nhập hoặc phiên đã hết hạn.")},
)
def get_profile(auth: CurrentAuth) -> AssistantSettingsOut:
    return AssistantSettingsOut(
        assistant_enabled=auth.user.assistant_enabled, assistant_enabled_at=auth.user.assistant_enabled_at
    )


@router.patch("", response_model=AssistantSettingsOut, operation_id="updateAssistantSettings")
def patch_profile(body: AssistantSettingsUpdate, auth: CsrfAuth, db: DbSession, now: Now) -> AssistantSettingsOut:
    """Bật hoặc tắt trợ lý AI. Bật ghi thời điểm bật; tắt xóa thời điểm (V2B4 · E9, CA-02)."""
    user = auth.user
    user.assistant_enabled = body.assistant_enabled
    user.assistant_enabled_at = now if body.assistant_enabled else None
    db.commit()
    return AssistantSettingsOut(
        assistant_enabled=user.assistant_enabled, assistant_enabled_at=user.assistant_enabled_at
    )
