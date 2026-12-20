"""Quy tắc cảnh báo, sự kiện và thông báo trong app (V2B3 · E5, FX-7).

Thứ tự: phiên (401), CSRF với thao tác ghi (403), quyền sở hữu hoặc quyền quản trị (403/404), rồi tham số (422).
`/admin/alerts/evaluate` chạy một lượt đánh giá trên dữ liệu thật của cơ sở dữ liệu; chỉ quản trị viên được gọi.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.request_id import request_id_of
from app.db.session import get_db
from app.schemas.errors import error_response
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
from app.services import alert_evaluation
from app.services import alerts as alert_service
from app.services import paper_trading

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


@router.post(
    "/admin/alerts/evaluate",
    status_code=202,
    operation_id="adminEvaluateAlerts",
    responses={
        401: UNAUTHENTICATED,
        403: error_response("Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`), hoặc không phải quản trị viên (`forbidden`)."),
        422: VALIDATION_ERROR,
    },
)
def admin_evaluate_alerts(auth: CsrfAuth, db: DbSession, now: Now) -> dict[str, Any]:
    if auth.user.role != "admin":
        raise ApiError(403, "forbidden", "Chỉ quản trị viên mới được đánh giá cảnh báo.")
    settings = get_settings()
    try:
        return alert_evaluation.evaluate_alerts(
            db,
            as_of=paper_trading.local_today(db, now),
            now=now,
            feed=None,
            smtp_url=settings.smtp_url,
            smtp_from=settings.smtp_from,
            smtp_username=settings.smtp_user or None,
            smtp_password=settings.smtp_password.get_secret_value() or None,
            smtp_starttls=settings.smtp_starttls,
        )
    except ValueError as exc:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.") from exc
