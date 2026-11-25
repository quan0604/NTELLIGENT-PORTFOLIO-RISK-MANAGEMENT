"""Thị trường và tỷ giá (T26, E1/E2): /exchanges, /exchanges/{mic}/sessions, /fee-schedules, /fx-rates, /admin/fx-sync.

Thứ tự kiểm tra: phiên (401), CSRF và quyền admin (403, chỉ với POST), tham số (422), sàn không có (404),
đang đồng bộ (409). Các endpoint đọc chỉ cần đăng nhập; mọi người dùng đăng nhập đều thấy cùng một danh mục.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.api.v1.admin import require_admin_csrf
from app.core.clock import get_now
from app.core.errors import ApiError, field_detail
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.markets import (
    ExchangeListOut,
    ExchangeOut,
    FeeScheduleListOut,
    FeeScheduleOut,
    FxRateListOut,
    FxRateOut,
    FxSyncResultOut,
    SessionListOut,
    SessionOut,
    fmt_min_fee,
    fmt_rate,
)
from app.services import markets as markets_service

router = APIRouter(tags=["markets"])

DbSession = Annotated[Session, Depends(get_db)]
VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
NOT_FOUND_MESSAGE = "Không tìm thấy sàn."
MAX_RANGE_DAYS = 366
DEFAULT_SESSION_WINDOW_DAYS = 30
CurrencyCode = Literal["USD", "VND"]

UNAUTHENTICATED = error_response("Chưa đăng nhập (`unauthenticated`) hoặc phiên hết hạn (`session_expired`).")


def _validation(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", VALIDATION_MESSAGE, details=[field_detail(field, code, message)])


def _check_range(start: date, end: date) -> None:
    if start > end:
        raise _validation("from", "invalid_range", "`from` không được sau `to`.")
    if (end - start).days > MAX_RANGE_DAYS:
        raise _validation("to", "range_too_large", f"Khoảng ngày tối đa {MAX_RANGE_DAYS} ngày.")


@router.get(
    "/exchanges",
    response_model=ExchangeListOut,
    operation_id="listExchanges",
    responses={401: UNAUTHENTICATED},
)
def list_exchanges(auth: CurrentAuth, db: DbSession) -> ExchangeListOut:
    rows = markets_service.list_exchanges(db)
    return ExchangeListOut(
        items=[
            ExchangeOut(
                mic=row.mic,
                name=row.name,
                country=row.country,
                timezone=row.timezone,
                currency=row.currency,  # type: ignore[arg-type]
                calendar_id=row.calendar_id,
                close_time=row.close_time.strftime("%H:%M"),
                default_lot_size=row.default_lot_size,
                is_simulated=row.is_simulated,
            )
            for row in rows
        ]
    )


@router.get(
    "/exchanges/{mic}/sessions",
    response_model=SessionListOut,
    operation_id="listExchangeSessions",
    responses={
        401: UNAUTHENTICATED,
        404: error_response("Sàn không tồn tại (`not_found`)."),
        422: error_response("Khoảng ngày sai hoặc quá 366 ngày (`validation_error`)."),
    },
)
def list_exchange_sessions(
    mic: str,
    auth: CurrentAuth,
    db: DbSession,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> SessionListOut:
    exchange = markets_service.get_exchange(db, mic.upper())
    if exchange is None:
        raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
    end = to or get_now().date()
    start = from_ or end - timedelta(days=DEFAULT_SESSION_WINDOW_DAYS)
    _check_range(start, end)
    rows = markets_service.list_sessions(db, calendar_id=exchange.calendar_id, start=start, end=end)
    return SessionListOut(
        calendar_id=exchange.calendar_id,
        items=[SessionOut(session_date=row.session_date.isoformat(), is_half_day=row.is_half_day) for row in rows],
    )


@router.get(
    "/fee-schedules",
    response_model=FeeScheduleListOut,
    operation_id="listFeeSchedules",
    responses={401: UNAUTHENTICATED},
)
def list_fee_schedules(
    auth: CurrentAuth,
    db: DbSession,
    exchange: Annotated[str | None, Query(max_length=16)] = None,
) -> FeeScheduleListOut:
    rows = markets_service.list_fee_schedules(db, exchange=exchange.upper() if exchange else None)
    return FeeScheduleListOut(
        items=[
            FeeScheduleOut(
                id=str(row.id),
                exchange_mic=row.exchange_mic,
                broker_code=row.broker_code,
                buy_fee_rate=fmt_rate(row.buy_fee_rate),
                sell_fee_rate=fmt_rate(row.sell_fee_rate),
                min_fee=fmt_min_fee(row.min_fee),
                sell_tax_rate=fmt_rate(row.sell_tax_rate),
                effective_from=row.effective_from.isoformat(),
                is_simulated=row.is_simulated,
            )
            for row in rows
        ]
    )


@router.get(
    "/fx-rates",
    response_model=FxRateListOut,
    operation_id="listFxRates",
    responses={
        401: UNAUTHENTICATED,
        422: error_response("Đơn vị tiền không hỗ trợ hoặc khoảng ngày sai (`validation_error`)."),
    },
)
def list_fx_rates(
    auth: CurrentAuth,
    db: DbSession,
    base: Annotated[CurrencyCode | None, Query()] = None,
    quote: Annotated[CurrencyCode | None, Query()] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> FxRateListOut:
    if from_ is not None and to is not None:
        _check_range(from_, to)
    rows = markets_service.list_fx_rates(db, base=base, quote=quote, start=from_, end=to)
    return FxRateListOut(
        items=[
            FxRateOut(
                base=row.base,
                quote=row.quote,
                rate_date=row.rate_date.isoformat(),
                rate=fmt_rate(row.rate),
                source=row.source,
                is_simulated=row.is_simulated,
            )
            for row in rows
        ]
    )


@router.post(
    "/admin/fx-sync",
    response_model=FxSyncResultOut,
    status_code=202,
    operation_id="adminSyncFx",
    responses={
        401: UNAUTHENTICATED,
        403: error_response("Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`), hoặc không phải quản trị viên (`forbidden`)."),
        409: error_response("Đang có một lượt đồng bộ tỷ giá khác (`sync_already_running`)."),
        422: error_response("Dữ liệu fixture tỷ giá không hợp lệ (`validation_error`)."),
    },
)
def admin_sync_fx(auth: Annotated[object, Depends(require_admin_csrf)], db: DbSession) -> FxSyncResultOut:
    provider = markets_service.FixtureFxProvider()
    try:
        result = markets_service.run_fx_sync(db, provider, as_of=get_now().date())
        db.commit()
    except markets_service.FxSyncBusy:
        db.rollback()
        raise ApiError(409, "sync_already_running", "Đang có một lượt đồng bộ tỷ giá khác.") from None
    return FxSyncResultOut(
        run_id=result.run_id,
        status=result.status,  # type: ignore[arg-type]
        as_of=result.as_of.isoformat(),
        inserted=result.inserted,
        updated=result.updated,
        unchanged=result.unchanged,
        rejected=result.rejected,
    )
