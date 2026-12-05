"""Schema phản hồi phân tích và giá (T11): Valuation, Performance, Allocation, PriceStatus.

Mọi số tiền và tỷ lệ là chuỗi đã làm tròn ở biên API (B5). Quy tắc theo trạng thái nằm ở app.services.analytics,
vì JSON Schema không ép được các ràng buộc chéo trường. Tên trường khớp docs/hop-dong/openapi.yaml.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel


class MissingPriceOut(BaseModel):
    symbol: str
    date: date


class WeightOut(BaseModel):
    value: str | None
    unit: Literal["percent"] = "percent"


class ValuedPositionOut(BaseModel):
    symbol: str
    quantity: str
    price: str | None
    price_date: date | None
    market_value: str | None
    cost_basis: str
    unrealized_pnl: str | None


class ValuationOut(BaseModel):
    portfolio_id: str
    currency: Literal["USD"] = "USD"
    as_of: date
    data_status: str
    data_reason: str | None
    price_source: str | None
    is_simulated: bool
    nav: str | None
    cash: str
    positions_value: str | None
    realized_pnl: str
    unrealized_pnl: str | None
    positions: list[ValuedPositionOut]
    missing_prices: list[MissingPriceOut]
    missing_prices_total: int


class PeriodOut(BaseModel):
    type: str
    start: date
    end: date


class MetricOut(BaseModel):
    value: str | None
    unit: Literal["percent"] = "percent"
    status: str
    reason: str | None
    observations: int | None


class BaselineOut(BaseModel):
    date: date
    nav: str | None


class SeriesPointOut(BaseModel):
    date: date
    nav: str | None
    net_cash_flow: str
    daily_return: str | None


class PerformanceOut(BaseModel):
    portfolio_id: str
    currency: Literal["USD"] = "USD"
    as_of: date
    period: PeriodOut
    price_source: str | None
    is_simulated: bool
    data_status: str
    data_reason: str | None
    twr: MetricOut
    net_cash_flow_total: str
    baseline: BaselineOut | None
    series: list[SeriesPointOut]
    missing_prices: list[MissingPriceOut]
    missing_prices_total: int


class AllocationItemOut(BaseModel):
    key: str
    label: str
    value: str | None
    weight: WeightOut


class CashOut(BaseModel):
    value: str | None
    weight: WeightOut


class AllocationOut(BaseModel):
    portfolio_id: str
    currency: Literal["USD"] = "USD"
    as_of: date
    dimension: str
    price_source: str | None
    is_simulated: bool
    data_status: str
    data_reason: str | None
    nav: str | None
    items: list[AllocationItemOut]
    cash: CashOut
    missing_prices: list[MissingPriceOut]
    missing_prices_total: int


class LastSyncOut(BaseModel):
    status: Literal["running", "success", "partial", "failed"]
    finished_at: str | None


class PriceStatusOut(BaseModel):
    latest_session_date: date | None
    expected_session_date: date
    is_stale: bool
    price_source: str | None
    last_sync: LastSyncOut | None
