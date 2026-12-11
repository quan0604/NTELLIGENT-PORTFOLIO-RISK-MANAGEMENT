from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Rfc3339

Range = Literal["1M", "3M", "6M", "1Y", "ALL"]
Interval = Literal["day", "week", "month"]


class CandleOut(BaseModel):
    date: dt.date
    open: str | None
    high: str | None
    low: str | None
    close: str
    volume: int | None


class CandleSeriesOut(BaseModel):
    asset_id: str
    symbol: str
    currency: Literal["USD", "VND"]
    interval: Interval
    range: Range
    price_source: str | None
    is_simulated: bool
    bars: list[CandleOut]


class IndicatorOut(BaseModel):
    key: str
    label: str
    group: Literal["oscillator", "moving_average"]
    value: str | None
    vote: Literal["up", "down", "neutral"] | None


class GaugeOut(BaseModel):
    up: int
    neutral: int
    down: int
    label: str | None


class TechnicalsOut(BaseModel):
    asset_id: str
    interval: Interval
    as_of: dt.date | None
    indicators: list[IndicatorOut]
    oscillators: GaugeOut
    moving_averages: GaugeOut
    overall: GaugeOut
    up_volume_share: str | None
    is_simulated: bool


class AssetSummaryOut(BaseModel):
    asset_id: str
    symbol: str
    name: str
    exchange: str
    currency: Literal["USD", "VND"]
    last_date: dt.date | None
    last_close: str | None
    change_percent: str | None
    volume: int | None
    avg_volume_30: int | None
    performance: dict[str, str | None]
    is_simulated: bool


class SeasonPointOut(BaseModel):
    date: dt.date
    percent: str


class SeasonYearOut(BaseModel):
    year: int
    points: list[SeasonPointOut]
    monthly: list[str | None]


class MonthCountOut(BaseModel):
    month: int
    positive: int
    total: int


class SeasonalityOut(BaseModel):
    asset_id: str
    years: list[SeasonYearOut]
    positive: list[MonthCountOut]
    is_simulated: bool


class NewsOut(BaseModel):
    id: str
    title: str
    source: str
    published_at: Rfc3339
    excerpt: str
    is_simulated: bool


class AssetNewsOut(BaseModel):
    items: list[NewsOut]
