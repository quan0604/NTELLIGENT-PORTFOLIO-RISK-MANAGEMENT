import { apiPeriod } from "./dashboard-data";
import type { Allocation, DashboardData, Dimension, Performance, PeriodChoice, Valuation } from "./dashboard-data";

export const sampleNames = {
  flat: "Giá đứng yên, có nạp thêm",
  first: "Phiên cấp vốn đầu tiên",
  missing: "Thiếu giá đóng cửa",
  empty: "Trước giao dịch đầu tiên",
} as const;
export type Sample = keyof typeof sampleNames;

const holding = {
  symbol: "DEMO", quantity: "5", price: "100.00", price_date: "2026-10-15",
  exchange: "XNYS", currency: "USD",
  market_value: "500.00", cost_basis: "500.00", unrealized_pnl: "0.00",
} satisfies Valuation["positions"][number];

const metadata = {
  portfolio_id: "0d6f2b0a-4a7e-4d0c-8f77-5e6a2c1b9e11",
  currency: "USD",
  as_of: "2026-10-15",
  price_source: "fixture",
  is_simulated: true,
  data_status: "ok",
  data_reason: null,
  missing_prices: [],
  missing_prices_total: 0,
} satisfies Omit<Valuation, "nav" | "cash" | "realized_pnl" | "unrealized_pnl" | "positions_value" | "positions">;
const noPricesUsed = { price_source: null, is_simulated: false };
const firstPoint = { date: "2026-10-13", nav: "1000.00", net_cash_flow: "1000.00", daily_return: null };
const flatSeries = [
  firstPoint,
  { date: "2026-10-14", nav: "1000.00", net_cash_flow: "0.00", daily_return: "0.00" },
  { date: "2026-10-15", nav: "1200.00", net_cash_flow: "200.00", daily_return: "0.00" },
];
const firstBaseline = { date: "2026-10-12", nav: "0.00" };
const baseValuation = {
  ...metadata,
  nav: "1200.00", cash: "700.00", realized_pnl: "0.00", unrealized_pnl: "0.00",
  positions_value: "500.00", positions: [holding],
} satisfies Valuation;
const basePerformance = {
  ...metadata,
  net_cash_flow_total: "1200.00",
  baseline: firstBaseline,
  series: flatSeries,
  twr: { value: "0.00", unit: "percent", status: "ok", reason: null, observations: 2 },
} satisfies Omit<Performance, "period">;
const dimensionsForDemo = {
  symbol: { key: "DEMO", label: "DEMO" },
  asset_type: { key: "stock", label: "Cổ phiếu" },
  sector: { key: "unclassified", label: "Chưa phân loại" },
  exchange: { key: holding.exchange, label: holding.exchange },
  currency: { key: holding.currency, label: holding.currency },
} satisfies Record<Dimension, { key: string; label: string }>;

type SampleData = {
  valuation: Valuation;
  performance: Omit<Performance, "period">;
  assetWeight: string | null;
  cashWeight: string | null;
};

const missingPrices = [{ symbol: "DEMO", date: "2026-10-15" }];
const missing = { data_status: "missing_prices", data_reason: "missing_prices", missing_prices: missingPrices, missing_prices_total: 1 } as const;
const emptyState = { ...noPricesUsed, as_of: "2026-10-09", data_status: "no_data", data_reason: "no_transactions" } as const;
const bySample: Record<Sample, SampleData> = {
  flat: { valuation: baseValuation, performance: basePerformance, assetWeight: "41.67", cashWeight: "58.33" },
  first: {
    valuation: {
      ...baseValuation, ...noPricesUsed, as_of: firstPoint.date, nav: "1000.00", cash: "1000.00",
      positions_value: "0.00", positions: [],
    },
    performance: {
      ...basePerformance, ...noPricesUsed, as_of: firstPoint.date, series: [firstPoint],
      data_status: "no_data", data_reason: "no_nav_baseline", net_cash_flow_total: "1000.00",
      twr: { value: null, unit: "percent", status: "no_data", reason: "no_nav_baseline", observations: 0 },
    },
    assetWeight: null, cashWeight: "100.00",
  },
  missing: {
    valuation: {
      ...baseValuation, ...noPricesUsed, ...missing, nav: null, unrealized_pnl: null, positions_value: null,
      positions: [{ ...holding, price: null, price_date: null, market_value: null, unrealized_pnl: null }],
    },
    performance: {
      ...basePerformance, ...missing,
      series: [firstPoint, flatSeries[1], { ...flatSeries[2], nav: null, daily_return: null }],
      twr: { value: null, unit: "percent", status: "missing_prices", reason: "missing_prices", observations: 1 },
    },
    assetWeight: null, cashWeight: null,
  },
  empty: {
    valuation: {
      ...baseValuation, ...emptyState, nav: "0.00", cash: "0.00", positions_value: "0.00", positions: [],
    },
    performance: {
      ...basePerformance, ...emptyState, series: [], net_cash_flow_total: "0.00",
      baseline: { date: "2026-10-08", nav: "0.00" },
      twr: { value: null, unit: "percent", status: "no_data", reason: "no_transactions", observations: 0 },
    },
    assetWeight: null, cashWeight: null,
  },
};

export function getDashboardSample(sample: Sample, period: PeriodChoice, dimension: Dimension): DashboardData {
  const { valuation, performance, assetWeight, cashWeight } = bySample[sample];
  const allocation: Allocation = {
    portfolio_id: valuation.portfolio_id, currency: valuation.currency, as_of: valuation.as_of, dimension,
    price_source: valuation.price_source, is_simulated: valuation.is_simulated, data_status: valuation.data_status,
    data_reason: valuation.data_reason, missing_prices: valuation.missing_prices, missing_prices_total: valuation.missing_prices_total,
    nav: valuation.nav,
    items: valuation.positions.map(position => ({
      ...dimensionsForDemo[dimension], value: position.market_value, weight: { value: assetWeight, unit: "percent" },
    })),
    cash: { value: valuation.cash, weight: { value: cashWeight, unit: "percent" } },
  };
  return {
    valuation,
    performance: {
      ...performance,
      period: { type: apiPeriod(period), start: performance.series[0]?.date ?? performance.as_of, end: performance.as_of },
    },
    allocation,
    priceStatus: {
      expected_session_date: valuation.as_of, latest_session_date: valuation.as_of, is_stale: false,
      price_source: "fixture", last_sync: null,
    },
  };
}
