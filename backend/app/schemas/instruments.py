"""Mô hình đọc của danh mục mã và nến (v3 Task 15). Giá là chuỗi thập phân, thời điểm là epoch giây UTC.

Chưa có route nào trả các mô hình này ở Task 15; Task 16 dùng chúng cho GET /instruments và nến theo khung giờ.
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
    flagged: bool = False


class CandleOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    open_time: int
    open: str
    high: str
    low: str
    close: str
    volume: str
    source: str
