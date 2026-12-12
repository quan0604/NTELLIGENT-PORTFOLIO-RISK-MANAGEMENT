import { apiRequest } from "./client";

/** Khung giờ của biểu đồ. Khớp với `interval` của `GET /instruments/{id}/candles`. */
export type WsInterval = "1m" | "5m" | "15m" | "1h" | "4h" | "1d";

/** Một dòng danh mục mã. `source` là nguồn dự kiến; nguồn thực tế của nến nằm ở `CandleSeries.source`. */
export interface InstrumentRow {
  id: number;
  symbol: string;
  name: string;
  kind: string;
  source: string;
  quote_currency: string;
  price_decimals: number;
  sort_order: number;
  asset_id: number | null;
  is_live: boolean;
  last: string | null;
  day_change_pct: string | null;
  flagged: boolean;
}

export interface InstrumentBar {
  /** Đầu ô, epoch giây UTC. */
  open_time: number;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: string;
  source: string;
}

export interface CandleSeries {
  instrument_id: number;
  symbol: string;
  interval: WsInterval;
  /** Nguồn thực tế của mọi nến trong chuỗi; `null` khi mã chưa có nến. */
  source: string | null;
  bars: InstrumentBar[];
}

export async function listInstruments(params: { kind?: string; q?: string } = {}, signal?: AbortSignal): Promise<InstrumentRow[]> {
  const query = new URLSearchParams();
  if (params.kind) query.set("kind", params.kind);
  if (params.q) query.set("q", params.q);
  const text = query.toString();
  const suffix = text === "" ? "" : `?${text}`;
  const body = await apiRequest<{ items: InstrumentRow[] }>(`/instruments${suffix}`, { signal });
  return body.items;
}

export function getInstrumentCandles(id: string, interval: WsInterval, limit: number, signal?: AbortSignal) {
  const query = new URLSearchParams({ interval, limit: String(limit) });
  return apiRequest<CandleSeries>(`/instruments/${encodeURIComponent(id)}/candles?${query}`, { signal });
}

/** Đặt (`on`) hoặc bỏ cờ yêu thích. Cả hai là thao tác ghi nên cần CSRF. */
export async function setFlag(id: string, on: boolean, csrf: string): Promise<void> {
  await apiRequest<void>(`/instruments/${encodeURIComponent(id)}/flag`, {
    method: on ? "PUT" : "DELETE",
    csrfToken: csrf,
  });
}
