"""Quy tắc cảnh báo, sự kiện và thông báo trong app (V2B3 · E5).

Thứ tự: phiên (401), CSRF với thao tác ghi (403), quyền sở hữu (404), rồi tham số (422). Đánh giá quy tắc
(`/admin/alerts/evaluate`) thuộc T31 và chưa được đăng ký ở bản này.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.session import get_db
from app.schemas.alerts import (
    AlertEventListOut,
    AlertEventOut,
    AlertRuleCreateIn,
    AlertRuleListOut,
    AlertRuleOut,
    AlertRuleUpdateIn,
    NotificationListOut,
    NotificationOut,
)
from app.services import alerts as alert_service

router = APIRouter(tags=["alerts"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


@router.get("/alert-rules", response_model=AlertRuleListOut, operation_id="listAlertRules", responses={401: UNAUTHENTICATED})
def list_alert_rules(auth: CurrentAuth, db: DbSession) -> AlertRuleListOut:
    return AlertRuleListOut(items=[AlertRuleOut(**row) for row in alert_service.list_rules(db, user_id=auth.user.id)])


@router.post(
    "/alert-rules",
    response_model=AlertRuleOut,
    status_code=201,
    operation_id="createAlertRule",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def create_alert_rule(body: AlertRuleCreateIn, request: Request, auth: CsrfAuth, db: DbSession, now: Now) -> AlertRuleOut:
    row = alert_service.create_rule(
        db,
        user_id=auth.user.id,
        is_admin=auth.user.role == "admin",
        body=body.model_dump(exclude_unset=True),
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return AlertRuleOut(**row)


@router.patch(
    "/alert-rules/{rule_id}",
    response_model=AlertRuleOut,
    operation_id="updateAlertRule",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def update_alert_rule(
    rule_id: str, body: AlertRuleUpdateIn, request: Request, auth: CsrfAuth, db: DbSession, now: Now
) -> AlertRuleOut:
    row = alert_service.update_rule(
        db,
        user_id=auth.user.id,
        is_admin=auth.user.role == "admin",
        rule_id=rule_id,
        body=body.model_dump(exclude_unset=True),
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return AlertRuleOut(**row)


@router.delete(
    "/alert-rules/{rule_id}",
    status_code=204,
    operation_id="deleteAlertRule",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND},
)
def delete_alert_rule(rule_id: str, request: Request, auth: CsrfAuth, db: DbSession, now: Now) -> Response:
    alert_service.delete_rule(
        db,
        user_id=auth.user.id,
        rule_id=rule_id,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return Response(status_code=204)


@router.get(
    "/alert-rules/{rule_id}/events",
    response_model=AlertEventListOut,
    operation_id="listAlertEvents",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND},
)
def list_alert_events(rule_id: str, auth: CurrentAuth, db: DbSession) -> AlertEventListOut:
    rows = alert_service.list_events(db, user_id=auth.user.id, rule_id=rule_id)
    return AlertEventListOut(items=[AlertEventOut(**row) for row in rows])


@router.get(
    "/notifications",
    response_model=NotificationListOut,
    operation_id="listNotifications",
    responses={401: UNAUTHENTICATED},
)
def list_notifications(auth: CurrentAuth, db: DbSession) -> NotificationListOut:
    return NotificationListOut(**alert_service.list_notifications(db, user_id=auth.user.id))


@router.post(
    "/notifications/{notification_id}/read",
    response_model=NotificationOut,
    operation_id="markNotificationRead",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND},
)
def mark_notification_read(notification_id: str, auth: CsrfAuth, db: DbSession, now: Now) -> NotificationOut:
    return NotificationOut(
        **alert_service.mark_notification_read(db, user_id=auth.user.id, notification_id=notification_id, now=now)
    )
