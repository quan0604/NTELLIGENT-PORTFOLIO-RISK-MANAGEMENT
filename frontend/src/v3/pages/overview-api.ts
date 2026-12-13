import { apiRequest } from "../../api/client";
import type { Currency } from "../../api/types";
import type { OverviewPeriod } from "./overview-model";

export interface ValuedPositionSnapshot {
  symbol: string;
  exchange?: string;
  currency?: Currency;
  quantity: string;
  price: string | null;
  price_date: string | null;
  market_value: string | null;
  cost_basis: string;
  unrealized_pnl: string | null;
}

export interface ValuationSnapshot {
  portfolio_id: string;
  currency?: Currency;
  base_currency?: Currency;
  as_of: string;
  data_status: string;
  nav: string | null;
  cash?: string;
  cash_total_base?: string | null;
  positions_value?: string | null;
  unrealized_pnl?: string | null;
  positions?: ValuedPositionSnapshot[];
}

export interface PerformanceSeriesPoint {
  date: string;
  nav: string | null;
  net_cash_flow: string;
  daily_return: string | null;
}

export interface PerformanceSnapshot {
  portfolio_id: string;
  as_of: string;
  period: { type: string; start: string; end: string };
  data_status: string;
  twr: { value: string | null; status: string };
  series: PerformanceSeriesPoint[];
}

export interface AllocationSnapshot {
  portfolio_id: string;
  as_of: string;
  data_status: string;
  nav: string | null;
  items: Array<{
    key: string;
    label: string;
    value: string | null;
    weight: { value: string | null };
  }>;
  cash: {
    value: string | null;
    weight: { value: string | null };
  };
}

export interface RiskMetricSnapshot {
  value: string | null;
  unit: "percent" | "ratio" | string;
  as_of?: string;
  period?: { type: string; start: string; end: string };
  status: string;
  reason: string | null;
  observations: number | null;
}

export interface RiskCorrelationCell {
  value: string | null;
  unit: string;
  status: string;
  reason: string | null;
  observations: number;
  pair: string[];
}

export interface RiskSnapshot {
  portfolio_id: string;
  as_of: string;
  period?: { type: string; start: string; end: string };
  data_status: string;
  data_reason?: string | null;
  benchmark_code?: string | null;
  parameters?: {
    annualization_days: number;
    risk_free_rate: string;
  };
  drawdown_series?: Array<{ date: string; value: string }>;
  metrics: {
    volatility?: RiskMetricSnapshot;
    sharpe?: RiskMetricSnapshot;
    max_drawdown?: RiskMetricSnapshot;
    var_95_1d?: { value: string | null; status: string };
    beta_benchmark?: { value: string | null; status: string; reason?: string | null; observations?: number | null };
  };
  concentration?: {
    largest_position: RiskMetricSnapshot;
    largest_position_symbol: string | null;
  };
  correlation?: {
    symbols: string[];
    symbols_total: number;
    status: string;
    reason: string | null;
    matrix: RiskCorrelationCell[][];
  };
}

export function getValuation(portfolioId: string, signal?: AbortSignal): Promise<ValuationSnapshot> {
  return apiRequest<ValuationSnapshot>(`/portfolios/${encodeURIComponent(portfolioId)}/valuation`, { signal });
}

export function getPerformance(
  portfolioId: string,
  period: OverviewPeriod,
  signal?: AbortSignal,
): Promise<PerformanceSnapshot> {
  return apiRequest<PerformanceSnapshot>(
    `/portfolios/${encodeURIComponent(portfolioId)}/performance?period=${encodeURIComponent(period)}`,
    { signal },
  );
}

export function getAllocation(
  portfolioId: string,
  dimension: "sector" | "symbol" | "asset_type",
  signal?: AbortSignal,
): Promise<AllocationSnapshot> {
  return apiRequest<AllocationSnapshot>(
    `/portfolios/${encodeURIComponent(portfolioId)}/allocation?dimension=${encodeURIComponent(dimension)}`,
    { signal },
  );
}

export function getRisk(
  portfolioId: string,
  period: OverviewPeriod | "ALL",
  signal?: AbortSignal,
): Promise<RiskSnapshot> {
  return apiRequest<RiskSnapshot>(
    `/portfolios/${encodeURIComponent(portfolioId)}/risk?period=${encodeURIComponent(period)}`,
    { signal },
  );
}
