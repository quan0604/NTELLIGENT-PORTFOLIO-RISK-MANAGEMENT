"""Schema của danh sách theo dõi và bộ lọc mã (V2B2 · E7). Khớp openapi.yaml; mọi số tiền là chuỗi."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WatchlistCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)


class WatchlistItemCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str


class WatchlistItemOut(BaseModel):
    asset_id: str
    symbol: str
    exchange: str
    added_at: datetime | None


class WatchlistOut(BaseModel):
    id: str
    name: str
    items: list[WatchlistItemOut]


class WatchlistListOut(BaseModel):
    items: list[WatchlistOut]


class QuoteOut(BaseModel):
    symbol: str
    exchange: str
    as_of: str
    close: str
    change_percent: str | None
    price_source: str
    is_simulated: bool
    currency: Literal["USD", "VND"]


class QuoteListOut(BaseModel):
    quotes: list[QuoteOut]


class ScreenerItemOut(BaseModel):
    symbol: str
    name: str
    exchange: str
    asset_type: Literal["stock", "etf", "gold_etf"]
    sector: str | None
    close: str
    change_pct: str | None
    change_percent: str | None
    price: str
    currency: Literal["USD", "VND"]
    as_of: str
    price_source: str
    is_simulated: bool


class ScreenerResultOut(BaseModel):
    items: list[ScreenerItemOut]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
