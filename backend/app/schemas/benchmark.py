"""Schema đầu ra của chỉ số tham chiếu (V2B2 · E4). Khớp BenchmarkList và BenchmarkAnalytics trong openapi.yaml."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Status = Literal["ok", "insufficient_data", "undefined", "missing_prices"]
Reason = Literal["insufficient_observations", "zero_variance"]


class BenchmarkOut(BaseModel):
    id: str
    code: str
    name: str
    currency: Literal["USD", "VND"]
    asset_id: str
    is_simulated: bool


class BenchmarkListOut(BaseModel):
    items: list[BenchmarkOut]


class PeriodOut(BaseModel):
    type: str
    start: str
    end: str


class SeriesPointOut(BaseModel):
    date: str
    portfolio_index: str
    benchmark_index: str


class BenchmarkAnalyticsOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    portfolio_id: str
    benchmark: str
    as_of: str
    period: PeriodOut
    base_currency: Literal["USD", "VND"]
    status: Status
    reason: Reason | None
    observations: int
    beta: str | None
    alpha: str | None
    tracking_error: str | None
    information_ratio: str | None
    excess_return: str | None
    beta_reason: Reason | None
    alpha_reason: Reason | None
    tracking_error_reason: Reason | None
    information_ratio_reason: Reason | None
    excess_return_reason: Reason | None
    twr_portfolio: str | None
    twr_benchmark: str | None
    series: list[SeriesPointOut]
    converted_currency: Literal["USD", "VND"] | None
    is_simulated: bool
    beta_status: Status
    alpha_status: Status
    tracking_error_status: Status
    information_ratio_status: Status
    excess_return_status: Status
