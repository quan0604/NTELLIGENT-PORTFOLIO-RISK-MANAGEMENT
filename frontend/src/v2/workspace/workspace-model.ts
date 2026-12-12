import type { WsInterval } from "../../api/workspace";

export const WORKSPACE_PAGE_ID = "bieu-do";
/** Khung khi hash thiếu hoặc không hợp lệ. */
export const DEFAULT_INTERVAL: WsInterval = "5m";
/** Số nến mặc định khi tải biểu đồ. */
export const DEFAULT_CANDLE_LIMIT = 500;
/** Giới hạn `limit` của API. */
export const MAX_CANDLE_LIMIT = 1500;

export const INTERVAL_OPTIONS: readonly { value: WsInterval; label: string }[] = [
  { value: "1m", label: "1 phút" },
  { value: "5m", label: "5 phút" },
  { value: "15m", label: "15 phút" },
  { value: "1h", label: "1 giờ" },
  { value: "4h", label: "4 giờ" },
  { value: "1d", label: "1 ngày" },
];

const INTERVAL_VALUES: readonly string[] = INTERVAL_OPTIONS.map((option) => option.value);

export type RangePreset = "1D" | "7D" | "1M" | "3M" | "6M" | "YTD" | "1Y" | "5Y" | "ALL";

/** Khoảng thời gian gợi ý: khung giờ và số nến cần để phủ khoảng đó (đã chặn ở giới hạn của API). */
export const RANGE_PRESETS: Record<RangePreset, { interval: WsInterval; bars: (now: Date) => number }> = {
  "1D": { interval: "5m", bars: () => 288 },
  "7D": { interval: "15m", bars: () => 672 },
  "1M": { interval: "1h", bars: () => 720 },
  "3M": { interval: "4h", bars: () => 540 },
  "6M": { interval: "1d", bars: () => 182 },
  YTD: { interval: "1d", bars: (now) => Math.min(MAX_CANDLE_LIMIT, dayOfYearUtc(now)) },
  "1Y": { interval: "1d", bars: () => 365 },
  "5Y": { interval: "1d", bars: () => MAX_CANDLE_LIMIT },
  ALL: { interval: "1d", bars: () => MAX_CANDLE_LIMIT },
};

/** Mã và khung đọc từ `#/bieu-do?s=<mã>&i=<khung>`. Mã thiếu thì null; khung sai thì rơi về 5 phút. */
export function parseWorkspaceHash(hash: string): { symbol: string | null; interval: WsInterval } {
  const query = new URLSearchParams(hash.split("?")[1] ?? "");
  const symbol = (query.get("s") ?? "").trim().toUpperCase();
  const interval = query.get("i") ?? "";
  return {
    symbol: symbol === "" ? null : symbol,
    interval: INTERVAL_VALUES.includes(interval) ? (interval as WsInterval) : DEFAULT_INTERVAL,
  };
}

export function workspaceHash(symbol: string | null, interval: WsInterval): string {
  const query = new URLSearchParams();
  if (symbol) query.set("s", symbol);
  query.set("i", interval);
  return `#/${WORKSPACE_PAGE_ID}?${query}`;
}

/** Số chữ số thập phân hiển thị của giá, theo cấu hình của mã. */
export function priceDigitsOf(instrument: { price_decimals: number }): number {
  return instrument.price_decimals;
}

function dayOfYearUtc(now: Date): number {
  const start = Date.UTC(now.getUTCFullYear(), 0, 1);
  const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  return Math.floor((today - start) / 86_400_000) + 1;
}
