"""Mô hình đọc của danh mục mã và nến (v3 Task 15, hoàn chỉnh ở Task 16). Giá là chuỗi thập phân, thời điểm là epoch giây UTC.

`source` của danh mục là nguồn dự kiến của mã. Nguồn thực tế của một chuỗi nến nằm ở `CandleSeriesOut.source`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.market import SeasonalityOut, TechnicalsOut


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
    # True chỉ khi mọi nến con đã chốt bởi nguồn xác nhận (REST/exchange `complete`/`x=true`
    # hoặc nến mô phỏng đã đóng). Nến FX tổng hợp từ tick WS, kể cả phút đã qua, là False
    # cho tới khi REST M1 hoàn tất đối soát thay thế.
    is_final: bool


class CandleSeriesOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    instrument_id: int
    symbol: str
    interval: str
    source: str | None  # None khi mã chưa có nến nào
    bars: list[CandleOut]


class InstrumentTechnicalsOut(TechnicalsOut):
    instrument_id: int
    asset_id: str | None = None  # type: ignore[assignment]
    source: str | None = None
    interval: Literal["1m", "5m", "15m", "hour", "4hour", "day", "week", "month"]  # type: ignore[assignment]


class InstrumentSeasonalityOut(SeasonalityOut):
    instrument_id: int
    asset_id: str | None = None  # type: ignore[assignment]
    source: str | None = None


class InstrumentStatsOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    instrument_id: int
    symbol: str
    source: str | None = None
    day_low: str | None
    day_high: str | None
    low_52w: str | None
    high_52w: str | None
    volume: str | None
    performance: dict[str, str | None]
    anchor_closes: dict[str, str | None] = Field(default_factory=dict)
    is_simulated: bool
