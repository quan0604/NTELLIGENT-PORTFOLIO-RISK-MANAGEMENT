"""Schema phản hồi rủi ro (T14): RiskAnalytics, chỉ số, tập trung vốn và ma trận tương quan.

Chỉ số và tỷ trọng là chuỗi đã làm tròn một lần ở biên API (mục 8.1 của bàn giao hợp đồng T14). Quy tắc trạng
thái nằm ở app.services.risk vì JSON Schema không ép được ràng buộc chéo trường. Tên trường khớp
docs/hop-dong/openapi.yaml.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.schemas.analytics import MissingPriceOut, PeriodOut


class RiskMetricOut(BaseModel):
    """Một chỉ số rủi ro đủ bảy trường, dùng cho metrics và concentration."""

    value: str | None
    unit: Literal["percent", "ratio"]
    as_of: date
    period: PeriodOut
    status: str
    reason: str | None
    observations: int | None


class RiskWeightOut(RiskMetricOut):
    symbol: str


class RiskSectorWeightOut(RiskMetricOut):
    sector: str


class RiskParametersOut(BaseModel):
    annualization_days: Literal[252] = 252
    risk_free_rate: Literal["0.00"] = "0.00"


class RiskMetricsOut(BaseModel):
    volatility: RiskMetricOut
    sharpe: RiskMetricOut
    max_drawdown: RiskMetricOut
    var_95_1d: RiskMetricOut
    beta_benchmark: RiskMetricOut


class DrawdownPointOut(BaseModel):
    date: date
    value: str


class RiskConcentrationOut(BaseModel):
    largest_position: RiskMetricOut
    cash_weight: RiskMetricOut
    largest_position_symbol: str | None
    by_symbol: list[RiskWeightOut]
    by_sector: list[RiskSectorWeightOut]


class CorrelationCellOut(BaseModel):
    value: str | None
    unit: Literal["ratio"] = "ratio"
    as_of: date
    period: PeriodOut
    status: str
    reason: str | None
    observations: int
    pair: list[str]
    missing_prices: list[MissingPriceOut]


class RiskCorrelationOut(BaseModel):
    symbols: list[str]
    symbols_total: int
    status: str
    reason: str | None
    matrix: list[list[CorrelationCellOut]]


class RiskAnalyticsOut(BaseModel):
    portfolio_id: str
    as_of: date
    period: PeriodOut
    price_source: str | None
    is_simulated: bool
    data_status: str
    data_reason: str | None
    parameters: RiskParametersOut
    metrics: RiskMetricsOut
    concentration: RiskConcentrationOut
    correlation: RiskCorrelationOut
    benchmark_code: str | None
    drawdown_series: list[DrawdownPointOut]
    missing_prices: list[MissingPriceOut]
    missing_prices_total: int
