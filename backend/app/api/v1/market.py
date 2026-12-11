"""Dữ liệu thị trường theo mã (v3). Chỉ đọc, mọi người dùng đã đăng nhập đều xem được."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.market import (
    AssetNewsOut,
    AssetSummaryOut,
    CandleSeriesOut,
    Interval,
    Range,
    SeasonalityOut,
    TechnicalsOut,
)
from app.services import market as market_service

router = APIRouter(prefix="/assets/{asset_id}", tags=["market"])
DbSession = Annotated[Session, Depends(get_db)]
RESPONSES = {
    401: error_response("Chưa đăng nhập hoặc phiên hết hạn."),
    404: error_response("Không tìm thấy mã."),
    422: error_response("Tham số không hợp lệ."),
}


@router.get("/candles", response_model=CandleSeriesOut, operation_id="getAssetCandles", responses=RESPONSES)
def get_candles(
    asset_id: str,
    auth: CurrentAuth,
    db: DbSession,
    range_code: Annotated[Range, Query(alias="range")] = "3M",
    interval: Interval = "day",
) -> CandleSeriesOut:
    asset = market_service.get_asset(db, asset_id)
    return market_service.candles(db, asset, range_code=range_code, interval=interval)


@router.get("/summary", response_model=AssetSummaryOut, operation_id="getAssetSummary", responses=RESPONSES)
def get_summary(asset_id: str, auth: CurrentAuth, db: DbSession) -> AssetSummaryOut:
    return market_service.summary(db, market_service.get_asset(db, asset_id))


@router.get("/technicals", response_model=TechnicalsOut, operation_id="getAssetTechnicals", responses=RESPONSES)
def get_technicals(asset_id: str, auth: CurrentAuth, db: DbSession, interval: Interval = "day") -> TechnicalsOut:
    return market_service.technicals(db, market_service.get_asset(db, asset_id), interval=interval)


@router.get("/seasonality", response_model=SeasonalityOut, operation_id="getAssetSeasonality", responses=RESPONSES)
def get_seasonality(
    asset_id: str, auth: CurrentAuth, db: DbSession, years: Annotated[int, Query(ge=1, le=5)] = 3
) -> SeasonalityOut:
    return market_service.seasonality_view(db, market_service.get_asset(db, asset_id), years=years)


@router.get("/news", response_model=AssetNewsOut, operation_id="getAssetNews", responses=RESPONSES)
def get_news(
    asset_id: str,
    auth: CurrentAuth,
    db: DbSession,
    now: Annotated[datetime, Depends(get_now)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> AssetNewsOut:
    return market_service.news(db, market_service.get_asset(db, asset_id), now=now, limit=limit)
