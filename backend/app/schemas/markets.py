"""Schema phản hồi cho /exchanges, /exchanges/{mic}/sessions, /fee-schedules, /fx-rates, /admin/fx-sync.

Khớp components Exchange, SessionList, FeeSchedule, FxRate, FxSyncResult của openapi.yaml. Số thập phân trả
về dạng chuỗi (pattern Decimal); tỷ giá 8 chữ số thập phân, phí suất 8 chữ số, phí tối thiểu 2 chữ số.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

RATE_QUANT = Decimal("0.00000001")
MIN_FEE_QUANT = Decimal("0.01")


def fmt_rate(value: Decimal) -> str:
    return format(value.quantize(RATE_QUANT), "f")


def fmt_min_fee(value: Decimal) -> str:
    return format(value.quantize(MIN_FEE_QUANT), "f")


class ExchangeOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mic: str
    name: str
    country: str
    timezone: str
    currency: Literal["USD", "VND"]
    calendar_id: str
    close_time: str
    default_lot_size: int
    is_simulated: bool


class ExchangeListOut(BaseModel):
    items: list[ExchangeOut]


class SessionOut(BaseModel):
    session_date: str
    is_half_day: bool


class SessionListOut(BaseModel):
    calendar_id: str
    items: list[SessionOut]


class FeeScheduleOut(BaseModel):
    id: str
    exchange_mic: str
    broker_code: str
    buy_fee_rate: str
    sell_fee_rate: str
    min_fee: str
    sell_tax_rate: str
    effective_from: str
    is_simulated: bool


class FeeScheduleListOut(BaseModel):
    items: list[FeeScheduleOut]


class FxRateOut(BaseModel):
    base: str
    quote: str
    rate_date: str
    rate: str
    source: str
    is_simulated: bool


class FxRateListOut(BaseModel):
    items: list[FxRateOut]


class FxSyncResultOut(BaseModel):
    run_id: str
    status: Literal["success", "partial", "failed"]
    as_of: str
    inserted: int
    updated: int
    unchanged: int
    rejected: int
