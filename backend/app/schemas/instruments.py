"""Mô hình đọc của danh mục mã và nến (v3 Task 15, hoàn chỉnh ở Task 16). Giá là chuỗi thập phân, thời điểm là epoch giây UTC.

`source` của danh mục là nguồn dự kiến của mã. Nguồn thực tế của một chuỗi nến nằm ở `CandleSeriesOut.source`.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class InstrumentOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    symbol: str
    name: str
    kind: str
    source: str
    quote_currency: str
    price_decimals: int
    sort_order: int
    asset_id: int | None
    is_live: bool
    last: str | None
    day_change_pct: str | None
    flagged: bool
    spark: list[float]


class InstrumentListOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[InstrumentOut]


class CandleOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    open_time: int
    open: str
    high: str
    low: str
    close: str
    volume: str
    source: str


class CandleSeriesOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    instrument_id: int
    symbol: str
    interval: str
    source: str | None  # None khi mã chưa có nến nào
    bars: list[CandleOut]
