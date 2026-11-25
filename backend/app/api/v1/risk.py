"""Rủi ro của một danh mục (getRisk, T14).

Thứ tự: phiên (401), quyền sở hữu danh mục (404), rồi tham số (422). `period` và `as_of` được kiểm trong thân
route sau dependency, nên danh mục của người khác luôn trả 404 trước 422. `as_of` dùng chung khai báo và hàm
phân giải với ba thao tác phân tích của T11.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.analytics import AsOfQuery
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR, OwnedPortfolio
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.risk import RiskAnalyticsOut
from app.services import analytics_v2
from app.services import risk as risk_service
from app.services.analytics import PERIODS

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["analytics"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


@router.get(
    "/risk",
    response_model=RiskAnalyticsOut,
    operation_id="getRisk",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_risk(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    as_of: AsOfQuery = None,
    period: Annotated[str | None, Query(description="1M, 3M, 6M, YTD, 1Y hoặc ALL (mặc định).")] = None,
) -> RiskAnalyticsOut:
    if analytics_v2.is_multicurrency(db, portfolio):
        return analytics_v2.risk(db, portfolio=portfolio, period=period, as_of=as_of, now=now)
    return risk_service.risk(db, portfolio=portfolio, period=period, as_of=as_of, now=now)
