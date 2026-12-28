"""Danh mục mã, nến theo khung giờ và cờ yêu thích của bàn biểu đồ (v3 Task 16).

Thứ tự: phiên (401), CSRF với thao tác ghi (403), mã (404), rồi tham số (422).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.session import get_db
from app.schemas.instruments import (
    CandleSeriesOut,
    InstrumentListOut,
    InstrumentOut,
    InstrumentSeasonalityOut,
    InstrumentStatsOut,
    InstrumentTechnicalsOut,
)
from app.schemas.market import AssetNewsOut
from app.services import instrument_analysis as analysis_service
from app.services import instruments as service

router = APIRouter(tags=["instruments"])

DbSession = Annotated[Session, Depends(get_db)]
Kind = Literal["forex", "crypto", "commodity", "index", "stock", "etf"]
Interval = Literal["1m", "5m", "15m", "1h", "4h", "1d"]
TechnicalsInterval = Literal["1m", "5m", "15m", "hour", "4hour", "day", "week", "month"]


@router.get("/instruments", response_model=InstrumentListOut, operation_id="listInstruments")
def list_instruments(
    auth: CurrentAuth,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    kind: Kind | None = None,
    q: Annotated[str | None, Query(max_length=64)] = None,
) -> InstrumentListOut:
    rows = service.list_instruments(
        db,
        user_id=auth.user.id,
        kind=kind,
        q=q,
        eurusd_live=settings.eurusd_live,
        twelvedata_live_symbols=frozenset(settings.effective_twelvedata_symbols()),
    )
    return InstrumentListOut(items=[InstrumentOut(**row) for row in rows])


@router.get(
    "/instruments/{instrument_id}/candles",
    response_model=CandleSeriesOut,
    operation_id="getInstrumentCandles",
)
def get_instrument_candles(
    instrument_id: str,
    auth: CurrentAuth,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    interval: Interval,
    limit: Annotated[int, Query(ge=1, le=1500)] = 500,
) -> CandleSeriesOut:
    instrument = service.get_instrument(db, instrument_id)
    return service.candles(
        db,
        instrument,
        interval=interval,
        limit=limit,
        eurusd_live=settings.eurusd_live,
        twelvedata_live_symbols=frozenset(settings.effective_twelvedata_symbols()),
    )


@router.put("/instruments/{instrument_id}/flag", status_code=204, operation_id="setInstrumentFlag")
def set_instrument_flag(instrument_id: str, auth: CsrfAuth, db: DbSession) -> Response:
    instrument = service.get_instrument(db, instrument_id)
    service.set_flag(db, user_id=auth.user.id, instrument=instrument)
    return Response(status_code=204)


@router.delete("/instruments/{instrument_id}/flag", status_code=204, operation_id="clearInstrumentFlag")
def clear_instrument_flag(instrument_id: str, auth: CsrfAuth, db: DbSession) -> Response:
    instrument = service.get_instrument(db, instrument_id)
    service.clear_flag(db, user_id=auth.user.id, instrument=instrument)
    return Response(status_code=204)


@router.get(
    "/instruments/{instrument_id}/technicals",
    response_model=InstrumentTechnicalsOut,
    operation_id="getInstrumentTechnicals",
)
def get_instrument_technicals(
    instrument_id: str,
    auth: CurrentAuth,
    db: DbSession,
    interval: TechnicalsInterval = "day",
) -> InstrumentTechnicalsOut:
    instrument = service.get_instrument(db, instrument_id)
    return analysis_service.technicals(db, instrument, interval=interval)


@router.get(
    "/instruments/{instrument_id}/seasonality",
    response_model=InstrumentSeasonalityOut,
    operation_id="getInstrumentSeasonality",
)
def get_instrument_seasonality(
    instrument_id: str,
    auth: CurrentAuth,
    db: DbSession,
    years: Annotated[int, Query(ge=2, le=5)] = 5,
) -> InstrumentSeasonalityOut:
    instrument = service.get_instrument(db, instrument_id)
    if years not in (2, 3, 5):
        raise ApiError(422, "validation_error", "Số năm chỉ hỗ trợ 2, 3 hoặc 5.")
    return analysis_service.seasonality_view(db, instrument, years=years)


@router.get(
    "/instruments/{instrument_id}/news",
    response_model=AssetNewsOut,
    operation_id="getInstrumentNews",
)
def get_instrument_news(
    instrument_id: str,
    auth: CurrentAuth,
    db: DbSession,
    now: Annotated[datetime, Depends(get_now)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AssetNewsOut:
    instrument = service.get_instrument(db, instrument_id)
    return analysis_service.news(db, instrument, now=now, limit=limit)


@router.get(
    "/instruments/{instrument_id}/stats",
    response_model=InstrumentStatsOut,
    operation_id="getInstrumentStats",
)
def get_instrument_stats(
    instrument_id: str,
    auth: CurrentAuth,
    db: DbSession,
) -> InstrumentStatsOut:
    instrument = service.get_instrument(db, instrument_id)
    return analysis_service.stats(db, instrument)
