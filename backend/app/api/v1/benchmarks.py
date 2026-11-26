"""Chỉ số tham chiếu (V2B2 · E4, FX-5): listBenchmarks và getBenchmarkAnalytics.

Thứ tự: phiên (401), quyền sở hữu danh mục (404), rồi tham số (422). Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.api.v1.analytics import AsOfQuery
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR, OwnedPortfolio
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.benchmark import BenchmarkAnalyticsOut, BenchmarkListOut, BenchmarkOut
from app.services import benchmark as benchmark_service

router = APIRouter(tags=["benchmarks"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


@router.get(
    "/benchmarks",
    response_model=BenchmarkListOut,
    operation_id="listBenchmarks",
    responses={401: UNAUTHENTICATED},
)
def list_benchmarks(auth: CurrentAuth, db: DbSession) -> BenchmarkListOut:
    return BenchmarkListOut(items=[BenchmarkOut(**item) for item in benchmark_service.list_benchmarks(db)])


@router.get(
    "/portfolios/{portfolio_id}/benchmark",
    response_model=BenchmarkAnalyticsOut,
    operation_id="getBenchmarkAnalytics",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_benchmark_analytics(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    code: Annotated[str | None, Query(max_length=20, description="VNINDEX, VN30 hoặc SPX. Bỏ qua: VNINDEX cho VND, SPX cho USD.")] = None,
    period: Annotated[str | None, Query(description="1M, 3M, 6M, YTD, 1Y hoặc ALL (mặc định).")] = None,
    as_of: AsOfQuery = None,
) -> BenchmarkAnalyticsOut:
    result = benchmark_service.benchmark_analytics(
        db, portfolio=portfolio, code=code, period=period, as_of=as_of, now=now
    )
    return BenchmarkAnalyticsOut(**result)

