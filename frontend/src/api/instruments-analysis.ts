import type { Gauge, SeasonPoint, Vote } from "../v2/market/analysis-model";
import { apiRequest } from "./client";
import type { NewsItem } from "./market";

export type InstrumentTechnicalsInterval = "1m" | "5m" | "15m" | "hour" | "4hour" | "day" | "week" | "month";
export type InstrumentSeasonalityYears = 2 | 3 | 5;

export interface InstrumentTechnicals {
  instrument_id: number;
  asset_id: string | null;
  source: string | null;
  interval: InstrumentTechnicalsInterval;
  as_of: string | null;
  indicators: {
    key: string;
    label: string;
    group: "oscillator" | "moving_average";
    value: string | null;
    vote: Vote | null;
  }[];
  oscillators: Gauge;
  moving_averages: Gauge;
  overall: Gauge;
  up_volume_share: string | null;
  is_simulated: boolean;
}

export interface InstrumentSeasonality {
  instrument_id: number;
  asset_id: string | null;
  source: string | null;
  years: { year: number; points: SeasonPoint[]; monthly: (string | null)[] }[];
  positive: { month: number; positive: number; total: number }[];
  is_simulated: boolean;
}

export interface InstrumentStats {
  instrument_id: number;
  symbol: string;
  source: string | null;
  day_low: string | null;
  day_high: string | null;
  low_52w: string | null;
  high_52w: string | null;
  volume: string | null;
  performance: Record<"1w" | "1m" | "3m" | "6m" | "ytd" | "1y", string | null>;
  anchor_closes?: Record<"1w" | "1m" | "3m" | "6m" | "ytd" | "1y", string | null>;
  is_simulated: boolean;
}

export function getInstrumentTechnicals(
  instrumentId: number | string,
  interval: InstrumentTechnicalsInterval,
  signal?: AbortSignal,
): Promise<InstrumentTechnicals> {
  return apiRequest<InstrumentTechnicals>(
    `/instruments/${encodeURIComponent(String(instrumentId))}/technicals?interval=${encodeURIComponent(interval)}`,
    { signal },
  );
}

export function getInstrumentSeasonality(
  instrumentId: number | string,
  years: InstrumentSeasonalityYears,
  signal?: AbortSignal,
): Promise<InstrumentSeasonality> {
  return apiRequest<InstrumentSeasonality>(
    `/instruments/${encodeURIComponent(String(instrumentId))}/seasonality?years=${years}`,
    { signal },
  );
}

export function getInstrumentNews(
  instrumentId: number | string,
  limit = 20,
  signal?: AbortSignal,
): Promise<{ items: NewsItem[] }> {
  return apiRequest<{ items: NewsItem[] }>(
    `/instruments/${encodeURIComponent(String(instrumentId))}/news?limit=${limit}`,
    { signal },
  );
}

export function getInstrumentStats(
  instrumentId: number | string,
  signal?: AbortSignal,
): Promise<InstrumentStats> {
  return apiRequest<InstrumentStats>(
    `/instruments/${encodeURIComponent(String(instrumentId))}/stats`,
    { signal },
  );
}
