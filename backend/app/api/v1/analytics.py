"""Định giá, hiệu suất, phân bổ (analytics) và trạng thái giá (prices), T11.

Thứ tự: phiên (401), quyền sở hữu danh mục (404), rồi tham số (422). Tham số period, as_of và dimension được kiểm
trong thân route sau khi dependency đã chạy, nên danh mục của người khác luôn trả 404 trước 422. Trạng thái giá
không gắn danh mục: chỉ 401.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import WithJsonSchema
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR, OwnedPortfolio
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.analytics import AllocationOut, PerformanceOut, PriceStatusOut, ValuationOut
from app.schemas.errors import error_response
from app.services import analytics as analytics_service
from app.services import analytics_v2

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["analytics"])
prices_router = APIRouter(prefix="/prices", tags=["prices"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
# Khai báo chung cho ba thao tác có as_of, khớp components.parameters.AsOf của hợp đồng.
# WithJsonSchema chỉ thay schema công bố (type string, format date, pattern), không thêm ràng buộc kiểm tra:
# ngày sai vẫn đi qua service, sau 401 và 404, và trả 422 field=as_of invalid_format như trước.
# Bỏ qua tham số thì giá trị là None (default ở handler).
AsOfQuery = Annotated[
    str | None,
    Query(description="Ngày chốt YYYY-MM-DD. Bỏ qua thì là phiên có giá mới nhất."),
    WithJsonSchema({"type": "string", "format": "date", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}),
]
# calendar=union (mặc định) hoặc primary (D-T24-02). Kiểm giá trị trong service để lỗi đi theo mẫu 422 chung.
CalendarQuery = Annotated[
    str | None,
    Query(description="union (mặc định): hợp các phiên của sàn đang nắm. primary: chỉ phiên của sàn chính, cần primary_exchange."),
    WithJsonSchema({"type": "string", "enum": ["union", "primary"], "default": "union"}),
]
CALENDAR_VALUES = ("union", "primary")


def _check_calendar_v1(calendar: str | None) -> None:
    """Đường v1 không dùng lịch, nhưng giá trị lạ vẫn phải 422 như đường v2 (hợp đồng chỉ cho union, primary)."""
    if calendar is not None and calendar not in CALENDAR_VALUES:
        raise analytics_service._invalid_choice("calendar", "Lịch phải là union hoặc primary.")


PrimaryExchangeQuery = Annotated[
    str | None,
    Query(description="MIC sàn chính, ví dụ XSTC. Bắt buộc khi calendar=primary (422 primary_exchange_required nếu thiếu)."),
]


@router.get(
    "/valuation",
    response_model=ValuationOut,
    operation_id="getValuation",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_valuation(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    as_of: AsOfQuery = None,
    calendar: CalendarQuery = None,
    primary_exchange: PrimaryExchangeQuery = None,
):
    if calendar == "primary" or analytics_v2.uses_v2_read(db, portfolio):
        # Đường đa tiền tệ (B1 V2): schema ValuationV2Out theo tiền cơ sở, không đi qua ValuationOut (USD).
        # calendar=primary luôn đi đường v2, kể cả danh mục USD thuần (đường v1 chưa nhận tham số lịch).
        return JSONResponse(
            analytics_v2.valuation(
                db, portfolio=portfolio, as_of=as_of, now=now, calendar=calendar, primary_exchange=primary_exchange
            ).model_dump(mode="json")
        )
    _check_calendar_v1(calendar)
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
    calendar: CalendarQuery = None,
    primary_exchange: PrimaryExchangeQuery = None,
):
    if calendar == "primary" or analytics_v2.uses_v2_read(db, portfolio):
        return JSONResponse(
            analytics_v2.performance(
                db,
                portfolio=portfolio,
                period=period,
                as_of=as_of,
                now=now,
                calendar=calendar,
                primary_exchange=primary_exchange,
            ).model_dump(mode="json")
        )
    _check_calendar_v1(calendar)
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
    dimension: Annotated[str, Query(description="symbol, asset_type, sector, exchange (MIC sàn) hoặc currency (tiền niêm yết).")],
    as_of: AsOfQuery = None,
):
    if analytics_v2.uses_v2_read(db, portfolio):
        return JSONResponse(
            analytics_v2.allocation(db, portfolio=portfolio, dimension=dimension, as_of=as_of, now=now).model_dump(mode="json")
        )
    return analytics_service.allocation(db, portfolio=portfolio, dimension=dimension, as_of=as_of, now=now)


@prices_router.get(
    "/status",
    response_model=PriceStatusOut,
    operation_id="getPriceStatus",
    responses={401: UNAUTHENTICATED},
)
def get_price_status(auth: CurrentAuth, db: DbSession, now: Now) -> PriceStatusOut:
    return analytics_service.price_status(db, now=now)
