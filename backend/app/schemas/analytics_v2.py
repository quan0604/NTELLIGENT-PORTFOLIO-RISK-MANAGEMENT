"""Schema phản hồi phân tích theo tiền cơ sở (B1 V2): định giá, hiệu suất, phân bổ.

Dùng cho danh mục VND hoặc danh mục có giao dịch VND/fx_exchange. Tên trường khớp `Valuation` trong
docs/hop-dong/openapi.yaml (currency, base_currency, cash_by_currency, cash_total_base, missing_fx). Rủi ro dùng
lại RiskAnalyticsOut của T14 vì schema đó không có trường tiền tệ.

Số tiền là chuỗi làm tròn một lần ở biên: VND 0 chữ số thập phân, USD 2 chữ số.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.analytics import (
    BaselineOut,
    CashOut,
    MetricOut,
    MissingPriceOut,
    PeriodOut,
    SeriesPointOut,
    ValuedPositionOut,
    WeightOut,
)

Currency = Literal["USD", "VND"]


class MissingFxOut(BaseModel):
    base: str
    quote: str
    date: date


class CashByCurrencyOut(BaseModel):
    currency: Currency
    amount: str
    amount_base: str | None


class ValuedPositionV2Out(ValuedPositionOut):
    """Vị thế theo tiền cơ sở: price theo tiền của sàn (currency); market_value, cost_basis, unrealized_pnl theo tiền cơ sở."""

    currency: Currency
    exchange: str  # MIC của sàn niêm yết của vị thế (V2B1-IMP-4): hai vị thế cùng symbol khác nhau nhờ trường này


class CarryForwardOut(BaseModel):
    """Vị thế của sàn đã nghỉ trong ngày định giá, dùng close gần nhất trước đó (calendar=primary, D-T24-02)."""

    symbol: str
    exchange: str
    date: date
    price_date: date
    close: str


class ValuationV2Out(BaseModel):
    portfolio_id: str
    currency: Currency
    base_currency: Currency
    as_of: date
    data_status: str
    data_reason: str | None
    price_source: str | None
    is_simulated: bool
    nav: str | None
    cash: str
    cash_by_currency: list[CashByCurrencyOut]
    cash_total_base: str | None
    positions_value: str | None
    realized_pnl: str
    unrealized_pnl: str | None
    # Lãi/lỗ giá và lãi/lỗ tỷ giá trên vị thế (theo tiền cơ sở, không gồm tiền mặt). Null khi thiếu giá hoặc tỷ giá.
    unrealized_price_gain_base: str | None
    unrealized_fx_gain_base: str | None
    # Lãi/lỗ tỷ giá của tiền mặt ngoại tệ (quy đổi hiện tại trừ giá vốn quy đổi). Null khi thiếu tỷ giá.
    cash_fx_gain_base: str | None
    positions: list[ValuedPositionV2Out]
    missing_prices: list[MissingPriceOut]
    missing_prices_total: int
    missing_fx: list[MissingFxOut]
    # Lịch đã dùng: union (mặc định) hoặc primary kèm MIC sàn chính. carry_forward tách khỏi missing_prices.
    calendar: Literal["union", "primary"] = "union"
    primary_exchange: str | None = None
    carry_forward: list[CarryForwardOut] = Field(default_factory=list)


class PerformanceV2Out(BaseModel):
    portfolio_id: str
    currency: Currency
    base_currency: Currency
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
    missing_fx: list[MissingFxOut]
    calendar: Literal["union", "primary"] = "union"
    primary_exchange: str | None = None
    carry_forward: list[CarryForwardOut] = Field(default_factory=list)


class AllocationV2ItemOut(BaseModel):
    key: str
    label: str
    value: str | None
    weight: WeightOut


class AllocationV2Out(BaseModel):
    portfolio_id: str
    currency: Currency
    base_currency: Currency
    as_of: date
    dimension: str
    price_source: str | None
    is_simulated: bool
    data_status: str
    data_reason: str | None
    nav: str | None
    items: list[AllocationV2ItemOut]
    cash: CashOut
    missing_prices: list[MissingPriceOut]
    missing_prices_total: int
    missing_fx: list[MissingFxOut]


class HoldingPositionV2Out(BaseModel):
    """Vị thế của holdings đa tiền tệ (contract Position + trường base).

    cost_basis và average_cost theo tiền của sàn (currency); realized_pnl và các giá trị *_base theo tiền cơ sở.
    """

    symbol: str
    quantity: str
    average_cost: str
    cost_basis: str
    realized_pnl: str
    currency: Currency
    exchange: str
    fx_rate: str | None
    market_value_base: str | None
    unrealized_price_gain_base: str | None
    unrealized_fx_gain_base: str | None


class HoldingsV2Out(BaseModel):
    portfolio_id: str
    currency: Currency
    base_currency: Currency
    as_of: date
    cash: str
    realized_pnl: str
    positions: list[HoldingPositionV2Out]
    cash_by_currency: list[CashByCurrencyOut]
    cash_total_base: str | None
    data_status: str
    missing_prices: list[MissingPriceOut]
    missing_fx: list[MissingFxOut]
