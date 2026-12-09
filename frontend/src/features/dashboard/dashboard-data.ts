import { ApiError, apiRequest } from "../../api/client";
import type { CashBalance, Currency } from "../../api/types";

export const periods = ["1D", "1M", "3M", "6M", "YTD", "1Y", "ALL"] as const;
export type PeriodChoice = typeof periods[number];
type ApiPeriod = Exclude<PeriodChoice, "1D">;
export const dimensions = ["symbol", "asset_type", "sector", "exchange", "currency"] as const;
export type Dimension = typeof dimensions[number];

export type DataReason = "no_transactions" | "no_nav_baseline" | "missing_prices" | "missing_fx";
type DataStatus = "ok" | "no_data" | "missing_prices" | "missing_fx";

export type CalendarOptions = { asOf?: string } & (
  | { calendar: "union" }
  | { calendar: "primary"; primaryExchange: string }
);

export interface CarriedPrice {
  symbol: string;
  exchange: string;
  date: string;
  price_date: string;
  close: string;
}
export interface MissingPrice {
  symbol: string;
  date: string;
  exchange?: string;
  reason?: string;
}

export interface MissingFx {
  base: string;
  quote: string;
  date: string;
}

interface AnalyticsResponse {
  portfolio_id: string;
  currency: Currency;
  base_currency?: Currency;
  as_of: string;
  price_source: string | null;
  is_simulated: boolean;
  data_status: DataStatus;
  data_reason: DataReason | null;
  missing_prices: MissingPrice[];
  missing_prices_total: number;
  missing_fx?: MissingFx[];
}

export interface Valuation extends AnalyticsResponse {
  nav: string | null;
  cash: string;
  cash_total_base?: string | null;
  cash_by_currency?: CashBalance[];
  calendar?: CalendarOptions["calendar"];
  primary_exchange?: string | null;
  carry_forward?: CarriedPrice[];
  realized_pnl: string;
  unrealized_pnl: string | null;
  unrealized_price_gain_base?: string | null;
  unrealized_fx_gain_base?: string | null;
  cash_fx_gain_base?: string | null;
  positions_value: string | null;
  positions: {
    symbol: string;
    exchange?: string;
    currency?: Currency;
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
  calendar?: CalendarOptions["calendar"];
  primary_exchange?: string | null;
  carry_forward?: CarriedPrice[];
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

// Quy ước lỗi UI TV1: ánh xạ theo details[].code (hoặc field) sang chuỗi của giao diện, không hiển thị câu thô của máy chủ.
// Backend vẫn kiểm ngày chốt theo giờ New York; ở đây chỉ chọn thông báo đúng cho từng loại lỗi.
const allocationFutureDateMessage = "Ngày chốt không được sau hôm nay theo giờ New York.";
const allocationDateMessage = "Ngày chốt không hợp lệ.";
const allocationGroupingMessage = "Cách nhóm phân bổ không hợp lệ.";

export function allocationErrorMessage(details: ApiError["details"]): string {
  if (details.some((item) => item.code === "in_future")) return allocationFutureDateMessage;
  if (details.some((item) => item.field === "as_of")) return allocationDateMessage;
  return allocationGroupingMessage;
}

export class AllocationValidationError extends ApiError {
  constructor(error: ApiError) {
    super(error.status, {
      code: error.code,
      message: allocationErrorMessage(error.details),
      details: error.details,
      request_id: error.requestId,
    });
  }
}

export async function getDashboard(
  portfolioId: string,
  period: PeriodChoice,
  dimension: Dimension,
  signal: AbortSignal,
  options?: CalendarOptions,
): Promise<DashboardData> {
  const path = `/portfolios/${encodeURIComponent(portfolioId)}`;
  const query = new URLSearchParams();
  if (options?.asOf) query.set("as_of", options.asOf);
  if (options?.calendar === "primary") {
    query.set("calendar", "primary");
    query.set("primary_exchange", options.primaryExchange);
  }
  const valuationQuery = query.size ? "?" + query.toString() : "";
  const valuation = await apiRequest<Valuation>(`${path}/valuation${valuationQuery}`, { signal });
  const asOf = valuation.as_of;
  const performanceQuery = new URLSearchParams(query);
  performanceQuery.set("period", apiPeriod(period));
  performanceQuery.set("as_of", asOf);
  const allocationQuery = new URLSearchParams({ dimension, as_of: asOf });

  const [performance, allocation, priceStatus] = await Promise.all([
    apiRequest<Performance>(`${path}/performance?${performanceQuery}`, { signal }),
    apiRequest<Allocation>(`${path}/allocation?${allocationQuery}`, { signal }).catch((error: unknown) => {
      if (error instanceof ApiError && error.status === 422 && error.code === "validation_error") {
        throw new AllocationValidationError(error);
      }
      throw error;
    }),
    apiRequest<PriceStatus>("/prices/status", { signal }),
  ]);

  if (
    [valuation, performance, allocation].some(item => item.portfolio_id !== portfolioId)
    || performance.as_of !== asOf
    || (options?.calendar !== "primary" && allocation.as_of !== asOf)
    || (options?.calendar === "primary" && [valuation, performance].some(item =>
      item.calendar !== "primary" || item.primary_exchange !== options.primaryExchange))
    || performance.period.type !== apiPeriod(period)
    || allocation.dimension !== dimension
  ) {
    throw new Error("Các nhóm dữ liệu không khớp danh mục, kỳ hoặc ngày chốt đã chọn.");
  }
  return { valuation, performance, allocation, priceStatus };
}
