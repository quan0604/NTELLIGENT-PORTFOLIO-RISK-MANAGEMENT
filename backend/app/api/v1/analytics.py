"""Định giá, hiệu suất, phân bổ (analytics) và trạng thái giá (prices), T11.

Thứ tự: phiên (401), quyền sở hữu danh mục (404), rồi tham số (422). Tham số period, as_of và dimension được kiểm
trong thân route sau khi dependency đã chạy, nên danh mục của người khác luôn trả 404 trước 422. Trạng thái giá
không gắn danh mục: chỉ 401.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR, OwnedPortfolio
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.analytics import AllocationOut, PerformanceOut, PriceStatusOut, ValuationOut
from app.schemas.errors import error_response
from app.services import analytics as analytics_service

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["analytics"])
prices_router = APIRouter(prefix="/prices", tags=["prices"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
# Khai báo chung cho ba thao tác có as_of, khớp components.parameters.AsOf của hợp đồng.
# Kiểu là str (không anyOf với null) để /openapi.json khai báo type string, format date, pattern. json_schema_extra
# chỉ đổi schema công bố, không thêm ràng buộc kiểm tra: ngày sai vẫn đi qua service và trả 422 field=as_of.
# Bỏ qua tham số thì giá trị là None, nên default None là chủ đích (FastAPI không kiểm tra default).
AsOfQuery = Annotated[
    str,
    Query(
        description="Ngày chốt YYYY-MM-DD. Bỏ qua thì là phiên có giá mới nhất.",
        json_schema_extra={"format": "date", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
    ),
]


@router.get(
    "/valuation",
    response_model=ValuationOut,
    operation_id="getValuation",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_valuation(portfolio: OwnedPortfolio, db: DbSession, now: Now, as_of: AsOfQuery = None) -> ValuationOut:
    return analytics_service.valuation(db, portfolio=portfolio, as_of=as_of, now=now)


@router.get(
    "/performance",
    response_model=PerformanceOut,
    operation_id="getPerformance",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_performance(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    as_of: AsOfQuery = None,
    period: Annotated[str | None, Query(description="1M, 3M, 6M, YTD, 1Y hoặc ALL (mặc định).")] = None,
) -> PerformanceOut:
    return analytics_service.performance(db, portfolio=portfolio, period=period, as_of=as_of, now=now)


@router.get(
    "/allocation",
    response_model=AllocationOut,
    operation_id="getAllocation",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_allocation(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    dimension: Annotated[str, Query(description="symbol, asset_type hoặc sector.")],
    as_of: AsOfQuery = None,
) -> AllocationOut:
    return analytics_service.allocation(db, portfolio=portfolio, dimension=dimension, as_of=as_of, now=now)


@prices_router.get(
    "/status",
    response_model=PriceStatusOut,
    operation_id="getPriceStatus",
    responses={401: UNAUTHENTICATED},
)
def get_price_status(auth: CurrentAuth, db: DbSession, now: Now) -> PriceStatusOut:
    return analytics_service.price_status(db, now=now)
