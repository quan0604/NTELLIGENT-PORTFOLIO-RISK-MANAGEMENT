import type { EconomicEvent } from "../../api/market";
import type { InstrumentRow, WsInterval } from "../../api/workspace";
import { marketHash } from "../market/market-model";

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

export type WatchTab = "all" | "gainers" | "losers";

export interface InstrumentGroup {
  key: string;
  label: string;
  rows: InstrumentRow[];
}

/** Thứ tự nhóm gốc theo loại mã. Nhóm Yêu thích đứng trước nhóm này khi có mã gắn cờ. */
const KIND_GROUPS: readonly { kind: string; label: string }[] = [
  { kind: "crypto", label: "Crypto" },
  { kind: "commodity", label: "Hàng hóa" },
  { kind: "forex", label: "Forex" },
  { kind: "index", label: "Chỉ số" },
  { kind: "stock", label: "Cổ phiếu" },
  { kind: "etf", label: "ETF" },
];

function bySortOrder(a: InstrumentRow, b: InstrumentRow): number {
  return a.sort_order - b.sort_order;
}

/** Biến phần trăm trong ngày thành số. Null hoặc không đọc được thì trả null. */
function changeOf(row: InstrumentRow): number | null {
  if (row.day_change_pct === null) return null;
  const value = Number(row.day_change_pct);
  return Number.isFinite(value) ? value : null;
}

/**
 * Nhóm danh mục cho cột Watchlist. Mã gắn cờ xuất hiện ở nhóm Yêu thích (đứng đầu) và vẫn ở nhóm gốc.
 * Trong mỗi nhóm giữ thứ tự sort_order. Nhóm không có mã thì bỏ.
 */
export function groupInstruments(rows: readonly InstrumentRow[]): InstrumentGroup[] {
  const sorted = [...rows].sort(bySortOrder);
  const groups: InstrumentGroup[] = [];
  const flagged = sorted.filter((row) => row.flagged);
  if (flagged.length > 0) groups.push({ key: "favorite", label: "Yêu thích", rows: flagged });
  for (const group of KIND_GROUPS) {
    const members = sorted.filter((row) => row.kind === group.kind);
    if (members.length > 0) groups.push({ key: group.kind, label: group.label, rows: members });
  }
  const known = new Set<string>(KIND_GROUPS.map((group) => group.kind));
  const others = sorted.filter((row) => !known.has(row.kind));
  if (others.length > 0) groups.push({ key: "other", label: "Khác", rows: others });
  return groups;
}

/**
 * Lọc theo tab. Tăng: phần trăm > 0, sắp giảm dần. Giảm: < 0, sắp tăng dần.
 * Mã có phần trăm null hoặc bằng 0 bị bỏ khỏi hai tab này. Tất cả giữ thứ tự sort_order.
 */
export function filterByTab(rows: readonly InstrumentRow[], tab: WatchTab): InstrumentRow[] {
  if (tab === "all") return [...rows].sort(bySortOrder);
  const moved = rows.flatMap((row) => {
    const change = changeOf(row);
    if (change === null || change === 0) return [];
    if (tab === "gainers" && change > 0) return [{ row, change }];
    if (tab === "losers" && change < 0) return [{ row, change }];
    return [];
  });
  moved.sort((a, b) => (tab === "gainers" ? b.change - a.change : a.change - b.change));
  return moved.map((item) => item.row);
}

/**
 * Tìm theo mã hoặc tên (không phân biệt hoa thường, không bỏ dấu), lọc theo loại. `kind = "all"` là mọi loại.
 * Chuỗi tìm rỗng thì trả mọi mã của loại đó. Kết quả giữ thứ tự sort_order.
 */
export function searchRows(rows: readonly InstrumentRow[], query: string, kind: string | "all"): InstrumentRow[] {
  const needle = query.trim().toLowerCase();
  return [...rows]
    .sort(bySortOrder)
    .filter((row) => kind === "all" || row.kind === kind)
    .filter((row) => needle === "" || row.symbol.toLowerCase().includes(needle) || row.name.toLowerCase().includes(needle));
}

/**
 * Khóa theo từng mã cho thao tác cờ. `claim` đồng bộ nên yêu cầu thứ hai cho cùng mã bị từ chối
 * ngay trong handler, kể cả khi hai lần bấm xảy ra trước lần render kế tiếp. Mã khác không bị khóa.
 */
export class FlagGate {
  private readonly busy = new Set<number>();

  claim(id: number): boolean {
    if (this.busy.has(id)) return false;
    this.busy.add(id);
    return true;
  }

  release(id: number): void {
    this.busy.delete(id);
  }

  isBusy(id: number): boolean {
    return this.busy.has(id);
  }

  snapshot(): ReadonlySet<number> {
    return new Set(this.busy);
  }
}

/**
 * Một lần đổi cờ: nếu mã không bận thì khóa, đổi trạng thái hiển thị ngay, rồi gọi `write`.
 * Lỗi thì hoàn về `!on` (trạng thái trước lần bấm, vì mã bị khóa suốt yêu cầu) và báo qua `onError`.
 * Luôn mở khóa và báo lại trạng thái chờ khi xong. Trả false khi mã đang bận và không gửi gì.
 */
export async function runFlagWrite(options: {
  gate: FlagGate;
  id: number;
  on: boolean;
  write: () => Promise<void>;
  setLocal: (on: boolean) => void;
  onBusyChange: (ids: ReadonlySet<number>) => void;
  onError: () => void;
}): Promise<boolean> {
  const { gate, id, on, write, setLocal, onBusyChange, onError } = options;
  if (!gate.claim(id)) return false;
  onBusyChange(gate.snapshot());
  setLocal(on);
  try {
    await write();
  } catch {
    setLocal(!on);
    onError();
  } finally {
    gate.release(id);
    onBusyChange(gate.snapshot());
  }
  return true;
}

/** Bản sao danh mục với cờ của đúng một mã đổi. Mảng gốc không bị sửa. */
export function setFlagInRows(rows: readonly InstrumentRow[], id: number, on: boolean): InstrumentRow[] {
  return rows.map((row) => (row.id === id ? { ...row, flagged: on } : row));
}

/**
 * Cột "Thực tế" của lịch. Chỉ hiện số khi sự kiện đã công bố và có actual; chưa công bố thì luôn "—",
 * kể cả khi phản hồi đã có số (không lộ trước giờ công bố).
 */
export function calendarActualText(event: Pick<EconomicEvent, "released" | "actual">): string {
  if (!event.released || event.actual === null) return "—";
  return event.actual;
}

/** Cờ quốc gia từ mã hai chữ cái (ký tự chỉ thị vùng). Mã không hợp lệ thì rỗng. */
export function countryFlag(code: string): string {
  const upper = code.trim().toUpperCase();
  if (!/^[A-Z]{2}$/.test(upper)) return "";
  return String.fromCodePoint(...[...upper].map((letter) => 0x1f1e6 + letter.charCodeAt(0) - 65));
}

/** Từ tài sản đang xem ở Thị trường: địa chỉ Bàn biểu đồ của instrument có asset_id đó, hoặc null. */
export function workspaceLinkForAsset(assetId: string, rows: readonly InstrumentRow[]): string | null {
  const match = rows.find((row) => row.asset_id !== null && String(row.asset_id) === assetId);
  return match ? workspaceHash(match.symbol, DEFAULT_INTERVAL) : null;
}

/** Từ instrument ở Bàn biểu đồ: địa chỉ Thị trường của tài sản, giữ danh mục đang chọn. Thiếu asset_id thì null. */
export function analysisLinkFor(instrument: Pick<InstrumentRow, "asset_id">, portfolioId: string | null): string | null {
  if (instrument.asset_id === null) return null;
  return marketHash(String(instrument.asset_id), portfolioId, "tong-quan");
}

function dayOfYearUtc(now: Date): number {
  const start = Date.UTC(now.getUTCFullYear(), 0, 1);
  const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  return Math.floor((today - start) / 86_400_000) + 1;
}
