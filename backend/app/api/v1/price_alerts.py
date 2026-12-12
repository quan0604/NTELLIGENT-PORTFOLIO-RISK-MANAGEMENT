"""Cảnh báo giá theo cắt qua mức (v3 Task 23): danh sách, tạo, sửa, hủy và nhật ký.

Thứ tự: phiên (401), CSRF với thao tác ghi (403), đầu vào (422), quyền sở hữu và mã (404), trạng thái (409),
giá và quote (422). Nguồn không đến từ client; email không bao giờ nhận từ client.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.price_alerts import PriceAlertCreate, PriceAlertList, PriceAlertOut, PriceAlertUpdate
from app.services import price_alerts as service

router = APIRouter(tags=["price-alerts"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Status = Literal["active", "triggered", "cancelled"]
AlertId = Annotated[int, Path(ge=1)]


@router.get("/price-alerts", response_model=PriceAlertList, operation_id="listPriceAlerts")
def list_price_alerts(auth: CurrentAuth, db: DbSession, status: Status | None = None) -> PriceAlertList:
    return service.list_alerts(db, user_id=auth.user.id, status=status)


@router.post("/price-alerts", status_code=201, response_model=PriceAlertOut, operation_id="createPriceAlert")
def create_price_alert(
    body: PriceAlertCreate, auth: CsrfAuth, db: DbSession, now: Now, settings: AppSettings
) -> PriceAlertOut:
    return service.create_alert_out(
        db,
        user_id=auth.user.id,
        instrument_id=body.instrument_id,
        target_price=body.target_price,
        now=now,
        stale_seconds=settings.feed_stale_seconds,
    )


@router.get("/price-alerts/log", response_model=PriceAlertList, operation_id="getAlertLog")
def get_alert_log(
    auth: CurrentAuth,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PriceAlertList:
    return service.alert_log(db, user_id=auth.user.id, limit=limit)


@router.patch("/price-alerts/{alert_id}", response_model=PriceAlertOut, operation_id="updatePriceAlert")
def update_price_alert(
    alert_id: AlertId,
    body: PriceAlertUpdate,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
    settings: AppSettings,
) -> PriceAlertOut:
    return service.update_target(
        db,
        user_id=auth.user.id,
        alert_id=alert_id,
        target_price=body.target_price,
        now=now,
        stale_seconds=settings.feed_stale_seconds,
    )


@router.delete("/price-alerts/{alert_id}", status_code=204, operation_id="cancelPriceAlert")
def cancel_price_alert(alert_id: AlertId, auth: CsrfAuth, db: DbSession) -> Response:
    service.cancel_alert(db, user_id=auth.user.id, alert_id=alert_id)
    return Response(status_code=204)
