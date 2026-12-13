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
  spark?: number[];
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

export type PriceAlertStatus = "active" | "triggered" | "cancelled";
export type PriceAlertDirection = "cross_up" | "cross_down";
export type PriceAlertSource = "binance_spot" | "binance_futures" | "simulated";
export type PriceAlertEmailStatus = "pending" | "sent" | "failed" | "skipped";

/** Cảnh báo giá như giao diện dùng. Nguồn, hướng và trạng thái email do máy chủ xác định. */
export interface PriceAlert {
  id: number;
  instrument_id: number;
  symbol: string;
  source: PriceAlertSource;
  direction: PriceAlertDirection;
  status: PriceAlertStatus;
  /** Chuỗi thập phân, đúng như máy chủ trả. */
  target_price: string;
  created_at: string;
  triggered_at: string | null;
  triggered_price: string | null;
  email_status: PriceAlertEmailStatus | null;
}

/** Dạng JSON thô của `PriceAlertOut`; chỉ dùng trong `mapPriceAlert`. */
export interface PriceAlertWire {
  id: number;
  instrument_id: number;
  symbol: string;
  source: string;
  direction: string;
  status: string;
  target_price: string;
  created_at: string;
  triggered_at: string | null;
  triggered_price: string | null;
  email_status: string | null;
}

/** Giữ đúng các trường trong hợp đồng; trường lạ không đi vào giao diện. */
export function mapPriceAlert(raw: PriceAlertWire): PriceAlert {
  return {
    id: raw.id,
    instrument_id: raw.instrument_id,
    symbol: raw.symbol,
    source: raw.source as PriceAlertSource,
    direction: raw.direction as PriceAlertDirection,
    status: raw.status as PriceAlertStatus,
    target_price: raw.target_price,
    created_at: raw.created_at,
    triggered_at: raw.triggered_at,
    triggered_price: raw.triggered_price,
    email_status: raw.email_status as PriceAlertEmailStatus | null,
  };
}

const DECIMAL_PATTERN = /^(\d+)(?:\.(\d+))?$/;
const MAX_FRACTION_DIGITS = 8;
const MAX_INTEGER_DIGITS = 16;

/**
 * Chuẩn hoá giá đích gửi lên API: chuỗi thập phân dương, tối đa 8 chữ số lẻ, tối đa 16 chữ số nguyên
 * (khớp `Decimal(24, 8)`). Trả null nếu không hợp lệ. Số 0 không hợp lệ.
 */
export function normalizeTargetPrice(input: string): string | null {
  const match = DECIMAL_PATTERN.exec(input.trim());
  if (!match) return null;
  const whole = match[1];
  const fraction = match[2] ?? "";
  if (fraction.length > MAX_FRACTION_DIGITS) return null;
  const wholeDigits = whole.replace(/^0+(?=\d)/, "");
  if (wholeDigits.length > MAX_INTEGER_DIGITS) return null;
  const trimmedFraction = fraction.replace(/0+$/, "");
  const value = trimmedFraction === "" ? wholeDigits : `${wholeDigits}.${trimmedFraction}`;
  if (/^0+(\.0*)?$/.test(value)) return null;
  return value;
}

function requireTargetPrice(targetPrice: string): string {
  const normalized = normalizeTargetPrice(targetPrice);
  if (normalized === null) throw new RangeError("Giá đích phải là số dương, tối đa 8 chữ số thập phân.");
  return normalized;
}

/** Danh sách cảnh báo của người dùng. `status` lọc theo trạng thái; bỏ trống thì lấy tất cả. */
export async function listPriceAlerts(status?: PriceAlertStatus, signal?: AbortSignal): Promise<PriceAlert[]> {
  const query = status === undefined ? "" : `?${new URLSearchParams({ status })}`;
  const body = await apiRequest<{ items: PriceAlertWire[] }>(`/price-alerts${query}`, { signal });
  return body.items.map(mapPriceAlert);
}

/** Đặt cảnh báo. Chỉ gửi `instrument_id` và `target_price`; nguồn và hướng do máy chủ xác định. */
export async function createPriceAlert(instrumentId: number, targetPrice: string, csrf: string): Promise<PriceAlert> {
  const raw = await apiRequest<PriceAlertWire>("/price-alerts", {
    method: "POST",
    body: { instrument_id: instrumentId, target_price: requireTargetPrice(targetPrice) },
    csrfToken: csrf,
  });
  return mapPriceAlert(raw);
}

/** Sửa giá đích. Chỉ gửi `target_price`. */
export async function updatePriceAlert(id: number, targetPrice: string, csrf: string): Promise<PriceAlert> {
  const raw = await apiRequest<PriceAlertWire>(`/price-alerts/${id}`, {
    method: "PATCH",
    body: { target_price: requireTargetPrice(targetPrice) },
    csrfToken: csrf,
  });
  return mapPriceAlert(raw);
}

/** Hủy cảnh báo đang chạy (204). */
export async function cancelPriceAlert(id: number, csrf: string): Promise<void> {
  await apiRequest<void>(`/price-alerts/${id}`, { method: "DELETE", csrfToken: csrf });
}

/** Nhật ký: các cảnh báo đã kích hoạt của người dùng, mới nhất trước. */
export async function getAlertLog(signal?: AbortSignal): Promise<PriceAlert[]> {
  const body = await apiRequest<{ items: PriceAlertWire[] }>("/price-alerts/log", { signal });
  return body.items.map(mapPriceAlert);
}
