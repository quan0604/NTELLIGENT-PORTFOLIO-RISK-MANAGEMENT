"""Danh mục mã, nến theo khung giờ và cờ yêu thích của bàn biểu đồ (v3 Task 16).

Thứ tự: phiên (401), CSRF với thao tác ghi (403), mã (404), rồi tham số (422).
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.db.session import get_db
from app.schemas.instruments import CandleSeriesOut, InstrumentListOut, InstrumentOut
from app.services import instruments as service

router = APIRouter(tags=["instruments"])

DbSession = Annotated[Session, Depends(get_db)]
Kind = Literal["forex", "crypto", "commodity", "index", "stock", "etf"]
Interval = Literal["1m", "5m", "15m", "1h", "4h", "1d"]


@router.get("/instruments", response_model=InstrumentListOut, operation_id="listInstruments")
def list_instruments(
    auth: CurrentAuth,
    db: DbSession,
    kind: Kind | None = None,
    q: Annotated[str | None, Query(max_length=64)] = None,
) -> InstrumentListOut:
    rows = service.list_instruments(db, user_id=auth.user.id, kind=kind, q=q)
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
    interval: Interval,
    limit: Annotated[int, Query(ge=1, le=1500)] = 500,
) -> CandleSeriesOut:
    instrument = service.get_instrument(db, instrument_id)
    return service.candles(db, instrument, interval=interval, limit=limit)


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
