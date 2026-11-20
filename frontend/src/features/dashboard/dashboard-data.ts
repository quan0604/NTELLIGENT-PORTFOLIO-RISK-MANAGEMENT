import { apiRequest } from "../../api/client";

export const periods = ["1D", "1M", "3M", "6M", "YTD", "1Y", "ALL"] as const;
export type PeriodChoice = typeof periods[number];
type ApiPeriod = Exclude<PeriodChoice, "1D">;
export const dimensions = ["symbol", "asset_type", "sector"] as const;
export type Dimension = typeof dimensions[number];

export type DataReason = "no_transactions" | "no_nav_baseline" | "missing_prices";
type DataStatus = "ok" | "no_data" | "missing_prices";
export interface MissingPrice {
  symbol: string;
  date: string;
}

interface AnalyticsResponse {
  portfolio_id: string;
  currency: "USD";
  as_of: string;
  price_source: string | null;
  is_simulated: boolean;
  data_status: DataStatus;
  data_reason: DataReason | null;
  missing_prices: MissingPrice[];
  missing_prices_total: number;
}

export interface Valuation extends AnalyticsResponse {
  nav: string | null;
  cash: string;
  realized_pnl: string;
  unrealized_pnl: string | null;
  positions_value: string | null;
  positions: {
    symbol: string;
    quantity: string;
    price: string | null;
    price_date: string | null;
    market_value: string | null;
    cost_basis: string;
    unrealized_pnl: string | null;
  }[];
}

export interface SeriesPoint {
  date: string;
  nav: string | null;
  net_cash_flow: string;
  daily_return: string | null;
}

export interface Performance extends AnalyticsResponse {
  period: { type: ApiPeriod; start: string; end: string };
  twr: {
    value: string | null;
    unit: "percent";
    status: DataStatus;
    reason: DataReason | null;
    observations: number;
  };
  net_cash_flow_total: string;
  baseline: { date: string; nav: string | null } | null;
  series: SeriesPoint[];
}

interface AllocationValue {
  value: string | null;
  weight: { value: string | null; unit: "percent" };
}

export interface Allocation extends AnalyticsResponse {
  dimension: Dimension;
  nav: string | null;
  items: (AllocationValue & { key: string; label: string })[];
  cash: AllocationValue;
}

interface PriceStatus {
  latest_session_date: string | null;
  expected_session_date: string;
  is_stale: boolean;
  price_source: string | null;
  last_sync: { status: "running" | "success" | "partial" | "failed"; finished_at: string | null } | null;
}

export interface DashboardData {
  valuation: Valuation;
  performance: Performance;
  allocation: Allocation;
  priceStatus: PriceStatus;
}

export const apiPeriod = (period: PeriodChoice): ApiPeriod => period === "1D" ? "1M" : period;

export async function getDashboard(
  portfolioId: string,
  period: PeriodChoice,
  dimension: Dimension,
  signal: AbortSignal,
): Promise<DashboardData> {
  const path = `/portfolios/${encodeURIComponent(portfolioId)}`;
  const valuation = await apiRequest<Valuation>(`${path}/valuation`, { signal });
  const asOf = valuation.as_of;
  const performanceQuery = new URLSearchParams({ period: apiPeriod(period), as_of: asOf });
  const allocationQuery = new URLSearchParams({ dimension, as_of: asOf });

  const [performance, allocation, priceStatus] = await Promise.all([
    apiRequest<Performance>(`${path}/performance?${performanceQuery}`, { signal }),
    apiRequest<Allocation>(`${path}/allocation?${allocationQuery}`, { signal }),
    apiRequest<PriceStatus>("/prices/status", { signal }),
  ]);

  if (
    [valuation, performance, allocation].some(item => item.portfolio_id !== portfolioId || item.as_of !== asOf)
    || performance.period.type !== apiPeriod(period)
    || allocation.dimension !== dimension
  ) {
    throw new Error("Các nhóm dữ liệu không khớp danh mục, kỳ hoặc ngày chốt đã chọn.");
  }
  return { valuation, performance, allocation, priceStatus };
}
