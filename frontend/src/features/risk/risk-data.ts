import { apiRequest } from "../../api/client";
import type { MissingPrice } from "../dashboard/dashboard-data";

export const riskPeriods = {
  ALL: "Tất cả",
  "1M": "1 tháng",
  "3M": "3 tháng",
  "6M": "6 tháng",
  YTD: "Từ đầu năm",
  "1Y": "1 năm",
} as const;
export type RiskPeriod = keyof typeof riskPeriods;

interface PeriodRange {
  type: RiskPeriod;
  start: string;
  end: string;
}

type CorrelationStatus = "ok" | "insufficient_data" | "undefined";
type RiskStatus = CorrelationStatus | "no_data" | "missing_prices";

export type RiskReason =
  | "insufficient_observations"
  | "zero_variance"
  | "missing_prices"
  | "no_nav_baseline"
  | "no_positions"
  | "no_transactions";

export interface RiskMetric {
  value: string | null;
  unit: "percent" | "ratio";
  as_of: string;
  period: PeriodRange;
  observations: number | null;
  status: RiskStatus;
  reason: RiskReason | null;
}

export interface CorrelationCell extends RiskMetric {
  pair: [string, string];
  unit: "ratio";
  observations: number;
  status: CorrelationStatus;
  missing_prices: MissingPrice[];
}

export interface RiskAnalytics {
  portfolio_id: string;
  as_of: string;
  period: PeriodRange;
  price_source: string | null;
  is_simulated: boolean;
  data_status: "ok" | "no_data" | "missing_prices";
  data_reason: "missing_prices" | "no_transactions" | null;
  parameters: { annualization_days: number; risk_free_rate: string };
  metrics: { volatility: RiskMetric; sharpe: RiskMetric; max_drawdown: RiskMetric };
  concentration: {
    largest_position: RiskMetric;
    largest_position_symbol: string | null;
    cash_weight: RiskMetric;
    by_symbol: (RiskMetric & { symbol: string })[];
    by_sector: (RiskMetric & { sector: string })[];
  };
  correlation: {
    symbols: string[];
    symbols_total: number;
    status: CorrelationStatus | "no_data";
    reason: RiskReason | null;
    matrix: CorrelationCell[][];
  };
  missing_prices: MissingPrice[];
  missing_prices_total: number;
}

export async function getRisk(
  portfolioId: string,
  period: RiskPeriod,
  asOf: string,
  signal?: AbortSignal,
): Promise<RiskAnalytics> {
  const query = new URLSearchParams({ period });
  if (asOf) query.set("as_of", asOf);

  const response = await apiRequest<RiskAnalytics>(
    `/portfolios/${encodeURIComponent(portfolioId)}/risk?${query}`,
    { signal },
  );
  if (response.portfolio_id !== portfolioId || response.period.type !== period) {
    throw new Error("Dữ liệu rủi ro không khớp danh mục hoặc kỳ đã chọn.");
  }
  return response;
}

export const riskReasonText: Record<RiskReason, string> = {
  insufficient_observations: "Chưa đủ 20 quan sát hợp lệ.",
  zero_variance: "Chuỗi dữ liệu có phương sai bằng 0.",
  missing_prices: "Thiếu giá đóng cửa để tính kết quả.",
  no_nav_baseline: "Chưa có NAV gốc dương để tính kết quả.",
  no_positions: "Chưa có vị thế để tính tỷ trọng hoặc tương quan.",
  no_transactions: "Chưa có giao dịch tính đến ngày chốt.",
};

export function formatRiskValue(metric: Pick<RiskMetric, "value" | "unit">): string {
  if (metric.value === null) return "—";
  return metric.value.replace(".", ",") + (metric.unit === "percent" ? "%" : "");
}
