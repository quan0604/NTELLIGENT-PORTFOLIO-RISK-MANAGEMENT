import type { Gauge, SeasonPoint, Surprise, Vote } from "../v2/market/analysis-model";
import type { CandleBar } from "../v2/market/market-model";
import type { WhatIfSnapshot } from "../v2/market/what-if-model";
import { apiRequest } from "./client";

export type CandleRange = "1M" | "3M" | "6M" | "1Y" | "ALL";
export type CandleInterval = "day" | "week" | "month";

export interface CandleSeries {
  asset_id: string;
  symbol: string;
  currency: "USD" | "VND";
  interval: CandleInterval;
  range: CandleRange;
  price_source: string | null;
  is_simulated: boolean;
  bars: CandleBar[];
}

export interface AssetSummary {
  asset_id: string;
  symbol: string;
  name: string;
  exchange: string;
  currency: "USD" | "VND";
  last_date: string | null;
  last_close: string | null;
  change_percent: string | null;
  volume: number | null;
  avg_volume_30: number | null;
  performance: Record<"1W" | "1M" | "3M" | "6M" | "YTD" | "1Y", string | null>;
  is_simulated: boolean;
}

export function getCandles(assetId: string, range: CandleRange, interval: CandleInterval, signal?: AbortSignal) {
  const query = new URLSearchParams({ range, interval });
  return apiRequest<CandleSeries>(`/assets/${encodeURIComponent(assetId)}/candles?${query}`, { signal });
}

export function getAssetSummary(assetId: string, signal?: AbortSignal) {
  return apiRequest<AssetSummary>(`/assets/${encodeURIComponent(assetId)}/summary`, { signal });
}

export interface Technicals {
  asset_id: string;
  interval: CandleInterval;
  as_of: string | null;
  indicators: { key: string; label: string; group: "oscillator" | "moving_average"; value: string | null; vote: Vote | null }[];
  oscillators: Gauge;
  moving_averages: Gauge;
  overall: Gauge;
  up_volume_share: string | null;
  is_simulated: boolean;
}

export function getTechnicals(assetId: string, interval: CandleInterval, signal?: AbortSignal) {
  return apiRequest<Technicals>(`/assets/${encodeURIComponent(assetId)}/technicals?interval=${interval}`, { signal });
}

export interface Seasonality {
  asset_id: string;
  years: { year: number; points: SeasonPoint[]; monthly: (string | null)[] }[];
  positive: { month: number; positive: number; total: number }[];
  is_simulated: boolean;
}

export function getSeasonality(assetId: string, years: number, signal?: AbortSignal) {
  const query = new URLSearchParams({ years: String(years) });
  return apiRequest<Seasonality>(`/assets/${encodeURIComponent(assetId)}/seasonality?${query}`, { signal });
}

export interface NewsItem {
  id: string;
  title: string;
  source: string;
  published_at: string;
  excerpt: string;
  is_simulated: boolean;
}

export interface AssetNews {
  items: NewsItem[];
}

export function getAssetNews(assetId: string, signal?: AbortSignal) {
  return apiRequest<AssetNews>(`/assets/${encodeURIComponent(assetId)}/news?limit=20`, { signal });
}

export type EconomicEventStatus = "scheduled" | "awaiting_release" | "released" | "cancelled";

export interface EconomicEvent {
  id: string;
  release_at: string;
  country: string;
  title: string;
  importance: number;
  unit: string;
  previous: string | null;
  forecast: string | null;
  actual: string | null;
  released: boolean;
  surprise: Surprise;
  is_simulated: boolean;
  status?: EconomicEventStatus | null;
  period?: string | null;
  revised_actual?: string | null;
  release_time_estimated?: boolean | null;
  source_url?: string | null;
  source_updated_at?: string | null;
  summary_vi?: string | null;
}

export interface EconomicCalendar {
  items: EconomicEvent[];
  freshness?: "disabled" | "unavailable" | "fresh" | "stale";
  last_synced_at?: string | null;
}

export function getEconomicEvents(minImportance: 1 | 2 | 3, signal?: AbortSignal) {
  const query = new URLSearchParams({ min_importance: String(minImportance) });
  return apiRequest<EconomicCalendar>(`/economic-events?${query}`, { signal });
}

export interface WhatIfResult {
  as_of: string;
  trade_date: string;
  currency: "USD" | "VND";
  symbol: string;
  price_currency: "USD" | "VND";
  price_used: string;
  estimated_fee: string;
  estimated_tax: string;
  before: WhatIfSnapshot;
  after: WhatIfSnapshot;
}

/** Xem thử một lệnh giả định. Không ghi gì vào sổ; chỉ gọi endpoint What-if. */
export function previewWhatIf(
  portfolioId: string,
  body: { asset_id: string; side: "buy" | "sell"; quantity: string; price: string | null },
  csrfToken: string,
  signal?: AbortSignal,
) {
  return apiRequest<WhatIfResult>(`/portfolios/${encodeURIComponent(portfolioId)}/what-if`, {
    method: "POST",
    body,
    csrfToken,
    signal,
  });
}
