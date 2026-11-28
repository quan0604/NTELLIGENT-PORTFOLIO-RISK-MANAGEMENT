"""Trợ lý AI (V2B4 · E9): tóm tắt danh mục, tin của mã đang nắm, phản hồi và hạn mức.

Thứ tự kiểm: phiên (401), CSRF khi ghi (403), quyền sở hữu danh mục (404), bật trợ lý (403), rồi tham số (422).
Trợ lý tắt mặc định; người dùng bật ở `PATCH /profile`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.api.v1.analytics import AsOfQuery
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR, OwnedPortfolio
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.models import User
from app.db.session import get_db
from app.schemas.assistant import AiFeedbackIn, AiFeedbackOut, AiNewsOut, AiSummaryOut, AiUsageOut
from app.services import assistant as assistant_service
from app.services.analytics import PERIODS

router = APIRouter(tags=["assistant"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
AppSettings = Annotated[Settings, Depends(get_settings)]
ASSISTANT_RESPONSES = {401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 422: VALIDATION_ERROR}


def _require_enabled(user: User) -> None:
    if not user.assistant_enabled:
        raise ApiError(403, "assistant_disabled", "Bạn chưa bật trợ lý AI trong hồ sơ.")


def _summary_out(row: Any, *, cached: bool) -> AiSummaryOut:
    output = dict(row.output)
    is_simulated = bool(output.pop("is_simulated", False))
    return AiSummaryOut(
        id=str(row.id),
        portfolio_id=str(row.portfolio_id),
        kind=row.kind,
        as_of=row.as_of,
        model=row.model,
        prompt_version=row.prompt_version,
        output=output,
        guard_status=row.guard_status,
        cached=cached,
        disclaimer=assistant_service.DISCLAIMER,
        is_simulated=is_simulated,
    )


def _summary_body(payload: Any) -> tuple[date | None, str | None]:
    if payload is None:
        return None, None
    if not isinstance(payload, dict) or set(payload) - {"as_of", "period"}:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[{"field": "body", "code": "invalid_format", "message": "Thân yêu cầu không hợp lệ."}])
    as_of_raw = payload.get("as_of")
    period = payload.get("period")
    as_of: date | None = None
    if as_of_raw is not None:
        try:
            as_of = date.fromisoformat(str(as_of_raw))
        except ValueError:
            raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                           details=[{"field": "as_of", "code": "invalid_format",
                                     "message": "Ngày chốt phải theo dạng YYYY-MM-DD."}]) from None
    if period is not None and period not in PERIODS:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[{"field": "period", "code": "invalid_value",
                                 "message": "Kỳ phải là 1M, 3M, 6M, YTD, 1Y hoặc ALL."}])
    return as_of, period


@router.post(
    "/portfolios/{portfolio_id}/assistant/summary",
    response_model=AiSummaryOut,
    operation_id="createAiSummary",
    responses={**ASSISTANT_RESPONSES, 429: NOT_FOUND, 503: NOT_FOUND},
)
def create_summary(
    auth: CsrfAuth,
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    settings: AppSettings,
    payload: Annotated[Any, Body()] = None,
) -> AiSummaryOut:
    _require_enabled(auth.user)
    as_of, period = _summary_body(payload)
    provider = assistant_service.get_provider(settings)
    row, cached = assistant_service.summarize(
        db,
        portfolio=portfolio,
        user_id=auth.user.id,
        as_of=as_of,
        period=period,
        provider=provider,
        daily_limit=settings.ai_daily_limit,
        now=now,
    )
    return _summary_out(row, cached=cached)


@router.get(
    "/portfolios/{portfolio_id}/assistant/news",
    response_model=AiNewsOut,
    operation_id="getAiNews",
    responses=ASSISTANT_RESPONSES,
)
def get_news(
    auth: CurrentAuth,
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    as_of: AsOfQuery = None,
    days: Annotated[int | None, Query(description="Số ngày nhìn lại, 1 đến 30 (mặc định 7).")] = None,
) -> AiNewsOut:
    _require_enabled(auth.user)
    if days is not None and not 1 <= days <= 30:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[{"field": "days", "code": "invalid_value", "message": "Số ngày phải từ 1 đến 30."}])
    try:
        target = date.fromisoformat(as_of) if as_of else now.date()
    except ValueError:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[{"field": "as_of", "code": "invalid_format",
                                 "message": "Ngày chốt phải theo dạng YYYY-MM-DD."}]) from None
    items = assistant_service.news_for(db, portfolio=portfolio, as_of=target, days=days or 7)
    return AiNewsOut(portfolio_id=str(portfolio.id), as_of=target, items=items)


@router.post(
    "/assistant/feedback",
    status_code=201,
    response_model=AiFeedbackOut,
    operation_id="sendAiFeedback",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def send_feedback(body: AiFeedbackIn, auth: CsrfAuth, db: DbSession, now: Now) -> AiFeedbackOut:
    row = assistant_service.record_feedback(
        db, user_id=auth.user.id, summary_id=body.summary_id, rating=body.rating, reason=body.reason, now=now
    )
    return AiFeedbackOut(summary_id=str(row.id), rating=body.rating, accepted=True)


@router.get(
    "/assistant/usage",
    response_model=AiUsageOut,
    operation_id="getAiUsage",
    responses={401: UNAUTHENTICATED},
)
def get_usage(auth: CurrentAuth, db: DbSession, now: Now, settings: AppSettings) -> AiUsageOut:
    return AiUsageOut(**assistant_service.usage_for(db, user_id=auth.user.id, day=now.date(), limit=settings.ai_daily_limit))
