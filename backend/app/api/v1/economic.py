"""Lịch kinh tế (v3). Chỉ đọc, mọi người dùng đã đăng nhập đều xem được."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.economic import EconomicEventListOut
from app.schemas.errors import error_response
from app.services import economic_calendar

router = APIRouter(prefix="/economic-events", tags=["market"])


@router.get(
    "",
    response_model=EconomicEventListOut,
    operation_id="listEconomicEvents",
    responses={
        401: error_response("Chưa đăng nhập hoặc phiên hết hạn."),
        422: error_response("Tham số không hợp lệ."),
    },
)
def list_economic_events(
    auth: CurrentAuth,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    now: Annotated[datetime, Depends(get_now)],
    days_back: Annotated[int, Query(ge=0, le=30)] = 7,
    days_ahead: Annotated[int, Query(ge=0, le=60)] = 14,
    min_importance: Annotated[int, Query(ge=1, le=3)] = 1,
) -> EconomicEventListOut:
    response.headers["Cache-Control"] = "private, no-store"
    return economic_calendar.list_configured_events(
        db,
        settings,
        now=now,
        days_back=days_back,
        days_ahead=days_ahead,
        min_importance=min_importance,
    )
