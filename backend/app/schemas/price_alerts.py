"""Schema của cảnh báo giá (v3 Task 23). Giá đi qua API là chuỗi thập phân; nguồn do server xác định."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class PriceAlertCreate(BaseModel):
    """Không có trường nguồn hay email: server lấy nguồn từ quote và chỉ gửi thư tới chủ cảnh báo."""

    instrument_id: int = Field(ge=1)
    target_price: Decimal = Field(gt=0, max_digits=24, decimal_places=8)


class PriceAlertUpdate(BaseModel):
    target_price: Decimal = Field(gt=0, max_digits=24, decimal_places=8)


class PriceAlertOut(BaseModel):
    id: int
    instrument_id: int
    symbol: str
    source: str
    direction: str
    status: str
    target_price: str
    created_at: datetime
    triggered_at: datetime | None = None
    triggered_price: str | None = None
    email_status: str | None = None


class PriceAlertList(BaseModel):
    items: list[PriceAlertOut]
