import type { Bar } from "./engine/scales";

export type IndicatorId =
  | "sma20"
  | "sma50"
  | "sma200"
  | "ema20"
  | "bb"
  | "vwap"
  | "rsi"
  | "macd"
  | "stoch"
  | "atr";

export type IndicatorGroup = "Xu hướng" | "Dao động" | "Biến động" | "Khối lượng";

export interface IndicatorDef {
  id: IndicatorId;
  t: IndicatorId;
  name: string;
  full: string;
  cat: IndicatorGroup;
  group: IndicatorGroup;
  pane: "over" | "sub";
  color: string;
}

export interface ActiveIndicator {
  t: IndicatorId;
  hidden?: boolean;
}

export interface ComputedSeries {
  vals: (number | null)[];
  color: string;
}

export interface ComputedBand {
  mid: (number | null)[];
  up: (number | null)[];
  lo: (number | null)[];
  color: string;
}

export interface ComputedSubPane {
  id: IndicatorId | "script";
  name: string;
  min?: number;
  max?: number;
  guides?: number[];
  hist?: (number | null)[];
  series: ComputedSeries[];
}

export interface ComputedIndicators {
  over: ComputedSeries[];
  bands: ComputedBand[];
  subs: ComputedSubPane[];
}

export const MAX_SUBPANES = 2;

export const INDCAT: readonly IndicatorDef[] = [
  { id: "sma20", t: "sma20", name: "SMA 20", full: "Trung bình động đơn giản 20 phiên", cat: "Xu hướng", group: "Xu hướng", pane: "over", color: "#F59E0B" },
  { id: "sma50", t: "sma50", name: "SMA 50", full: "Trung bình động đơn giản 50 phiên", cat: "Xu hướng", group: "Xu hướng", pane: "over", color: "#60A5FA" },
  { id: "sma200", t: "sma200", name: "SMA 200", full: "Trung bình động đơn giản 200 phiên", cat: "Xu hướng", group: "Xu hướng", pane: "over", color: "#F472B6" },
  { id: "ema20", t: "ema20", name: "EMA 20", full: "Trung bình động hàm mũ 20 phiên", cat: "Xu hướng", group: "Xu hướng", pane: "over", color: "#C084FC" },
  { id: "bb", t: "bb", name: "Bollinger Bands (20, 2)", full: "Dải biến động quanh SMA 20", cat: "Biến động", group: "Biến động", pane: "over", color: "#94A3B8" },
  { id: "vwap", t: "vwap", name: "VWAP", full: "Giá trung bình theo khối lượng", cat: "Khối lượng", group: "Khối lượng", pane: "over", color: "#22D3EE" },
  { id: "rsi", t: "rsi", name: "RSI 14", full: "Chỉ số sức mạnh tương đối", cat: "Dao động", group: "Dao động", pane: "sub", color: "#A78BFA" },
  { id: "macd", t: "macd", name: "MACD (12, 26, 9)", full: "Hội tụ phân kỳ trung bình động", cat: "Xu hướng", group: "Xu hướng", pane: "sub", color: "#60A5FA" },
  { id: "stoch", t: "stoch", name: "Stochastic (14, 3)", full: "Dao động ngẫu nhiên", cat: "Dao động", group: "Dao động", pane: "sub", color: "#F59E0B" },
  { id: "atr", t: "atr", name: "ATR 14", full: "Biên độ dao động thực trung bình", cat: "Biến động", group: "Biến động", pane: "sub", color: "#FB923C" },
];

export const INDICATORS = INDCAT;

export const DEFAULT_ACTIVE_INDICATORS: ActiveIndicator[] = [
  { t: "sma20" },
  { t: "sma50" },
  { t: "rsi" },
];

const IND_MAP = new Map<IndicatorId, IndicatorDef>(INDCAT.map((d) => [d.t, d]));
const STORAGE_PREFIX = "v3-ws-inds:";

export function getIndicatorDef(id: IndicatorId): IndicatorDef | undefined {
  return IND_MAP.get(id);
}

/** SMA bỏ qua các giá trị null ở đầu chuỗi nếu có; trả null khi chưa đủ n phần tử hợp lệ. */
export function sma(values: readonly (number | null)[], n: number): (number | null)[] {
  const out = new Array<number | null>(values.length).fill(null);
  if (n <= 0 || values.length === 0) return out;
  let sum = 0;
  let count = 0;
  const win: number[] = [];
  for (let i = 0; i < values.length; i += 1) {
    const val = values[i];
    if (val === null || !Number.isFinite(val)) {
      sum = 0;
      count = 0;
      win.length = 0;
      continue;
    }
    win.push(val);
    sum += val;
    count += 1;
    if (count > n) {
      sum -= win.shift()!;
      count -= 1;
    }
    if (count === n) {
      out[i] = sum / n;
    }
  }
  return out;
}

/**
 * EMA khớp backend (`backend/app/analytics/indicators.py:_ema_series`):
 * khởi tạo tại phần tử hợp lệ thứ n bằng SMA của n phần tử đầu tiên.
 */
export function ema(values: readonly (number | null)[], n: number): (number | null)[] {
  const out = new Array<number | null>(values.length).fill(null);
  if (n <= 0 || values.length === 0) return out;
  const k = 2 / (n + 1);
  let seedSum = 0;
  let seedCount = 0;
  let prev: number | null = null;
  for (let i = 0; i < values.length; i += 1) {
    const val = values[i];
    if (val === null || !Number.isFinite(val)) {
      seedSum = 0;
      seedCount = 0;
      prev = null;
      continue;
    }
    if (prev === null) {
      seedSum += val;
      seedCount += 1;
      if (seedCount === n) {
        prev = seedSum / n;
        out[i] = prev;
      }
    } else {
      prev = (val - prev) * k + prev;
      out[i] = prev;
    }
  }
  return out;
}

/** RSI làm mượt Wilder, khớp `backend/app/analytics/indicators.py:rsi` (cần tối thiểu n + 1 giá). */
export function rsi(values: readonly number[], n = 14): (number | null)[] {
  const out = new Array<number | null>(values.length).fill(null);
  if (n <= 0 || values.length <= n) return out;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i < values.length; i += 1) {
    const ch = values[i] - values[i - 1];
    const up = Math.max(ch, 0);
    const dn = Math.max(-ch, 0);
    if (i <= n) {
      gain += up;
      loss += dn;
      if (i === n) {
        gain /= n;
        loss /= n;
        out[i] = loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss);
      }
    } else {
      gain = (gain * (n - 1) + up) / n;
      loss = (loss * (n - 1) + dn) / n;
      out[i] = loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss);
    }
  }
  return out;
}

/** MACD (12, 26, 9) khớp `backend/app/analytics/indicators.py:macd`. */
export function macd(values: readonly number[]): {
  line: (number | null)[];
  signal: (number | null)[];
  hist: (number | null)[];
} {
  const fast = ema(values, 12);
  const slow = ema(values, 26);
  const line = values.map((_, i) =>
    fast[i] !== null && slow[i] !== null ? (fast[i] as number) - (slow[i] as number) : null,
  );
  const signal = ema(line, 9);
  const hist = values.map((_, i) =>
    line[i] !== null && signal[i] !== null ? (line[i] as number) - (signal[i] as number) : null,
  );
  return { line, signal, hist };
}

/** Bollinger Bands (n, mult) dùng độ lệch chuẩn tổng thể (population stddev). */
export function bollinger(
  values: readonly number[],
  n = 20,
  mult = 2,
): {
  mid: (number | null)[];
  upper: (number | null)[];
  lower: (number | null)[];
} {
  const mid = sma(values, n);
  const upper = new Array<number | null>(values.length).fill(null);
  const lower = new Array<number | null>(values.length).fill(null);
  for (let i = 0; i < values.length; i += 1) {
    const m = mid[i];
    if (m === null) continue;
    let sqSum = 0;
    for (let j = i - n + 1; j <= i; j += 1) {
      const diff = values[j] - m;
      sqSum += diff * diff;
    }
    const sd = Math.sqrt(sqSum / n);
    upper[i] = m + mult * sd;
    lower[i] = m - mult * sd;
  }
  return { mid, upper, lower };
}

/** VWAP trên chuỗi nến; trả null cho điểm có tổng khối lượng bằng 0. */
export function vwap(bars: readonly Bar[]): (number | null)[] {
  let pv = 0;
  let vv = 0;
  return bars.map((b) => {
    const tp = (b.h + b.l + b.c) / 3;
    pv += tp * b.v;
    vv += b.v;
    return vv > 0 ? pv / vv : null;
  });
}

/** Stochastic (14, 3); khi high === low trả 50 khớp `backend/app/analytics/indicators.py:stochastic_k`. */
export function stoch(
  bars: readonly Bar[],
  n = 14,
  smooth = 3,
): {
  k: (number | null)[];
  d: (number | null)[];
} {
  const k = bars.map((b, i) => {
    if (i < n - 1) return null;
    let hh = -Infinity;
    let ll = Infinity;
    for (let j = i - n + 1; j <= i; j += 1) {
      if (bars[j].h > hh) hh = bars[j].h;
      if (bars[j].l < ll) ll = bars[j].l;
    }
    if (hh === ll) return 50;
    return ((b.c - ll) / (hh - ll)) * 100;
  });
  const d = sma(k, smooth);
  return { k, d };
}

/** ATR (n) trên biên độ thực (True Range). */
export function atr(bars: readonly Bar[], n = 14): (number | null)[] {
  const tr = bars.map((b, i) =>
    i === 0
      ? b.h - b.l
      : Math.max(b.h - b.l, Math.abs(b.h - bars[i - 1].c), Math.abs(b.l - bars[i - 1].c)),
  );
  return ema(tr, n);
}

export function computeInds(
  bars: readonly Bar[],
  active: readonly ActiveIndicator[],
): ComputedIndicators {
  const closes = bars.map((b) => b.c);
  const out: ComputedIndicators = { over: [], bands: [], subs: [] };

  for (const item of active) {
    if (item.hidden) continue;
    const def = IND_MAP.get(item.t);
    if (!def) continue;
    if (item.t === "sma20") {
      out.over.push({ vals: sma(closes, 20), color: def.color });
    } else if (item.t === "sma50") {
      out.over.push({ vals: sma(closes, 50), color: def.color });
    } else if (item.t === "sma200") {
      out.over.push({ vals: sma(closes, 200), color: def.color });
    } else if (item.t === "ema20") {
      out.over.push({ vals: ema(closes, 20), color: def.color });
    } else if (item.t === "bb") {
      const b = bollinger(closes, 20, 2);
      out.bands.push({ mid: b.mid, up: b.upper, lo: b.lower, color: def.color });
    } else if (item.t === "vwap") {
      out.over.push({ vals: vwap(bars), color: def.color });
    } else if (item.t === "rsi") {
      out.subs.push({
        id: "rsi",
        name: "RSI 14",
        min: 0,
        max: 100,
        guides: [30, 70],
        series: [{ vals: rsi(closes, 14), color: def.color }],
      });
    } else if (item.t === "macd") {
      const m = macd(closes);
      out.subs.push({
        id: "macd",
        name: "MACD 12 26 9",
        guides: [0],
        hist: m.hist,
        series: [
          { vals: m.line, color: "#60A5FA" },
          { vals: m.signal, color: "#F59E0B" },
        ],
      });
    } else if (item.t === "stoch") {
      const s = stoch(bars, 14, 3);
      out.subs.push({
        id: "stoch",
        name: "Stoch 14 3",
        min: 0,
        max: 100,
        guides: [20, 80],
        series: [
          { vals: s.k, color: "#F59E0B" },
          { vals: s.d, color: "#60A5FA" },
        ],
      });
    } else if (item.t === "atr") {
      out.subs.push({
        id: "atr",
        name: "ATR 14",
        series: [{ vals: atr(bars, 14), color: def.color }],
      });
    }
  }

  out.subs = out.subs.slice(0, MAX_SUBPANES);
  return out;
}

export function computeIndicator(id: IndicatorId, bars: readonly Bar[]): ComputedIndicators {
  return computeInds(bars, [{ t: id }]);
}

export function countSubpanes(active: readonly ActiveIndicator[]): number {
  return active.filter((o) => IND_MAP.get(o.t)?.pane === "sub").length;
}

export function toggleIndicator(
  active: readonly ActiveIndicator[],
  id: IndicatorId,
): { next: ActiveIndicator[]; action: "added" | "removed" | "blocked"; def: IndicatorDef } {
  const def = IND_MAP.get(id);
  if (!def) {
    throw new Error(`Unknown indicator: ${id}`);
  }
  const existingIdx = active.findIndex((o) => o.t === id);
  if (existingIdx >= 0) {
    return {
      next: active.filter((o) => o.t !== id),
      action: "removed",
      def,
    };
  }
  if (def.pane === "sub" && countSubpanes(active) >= MAX_SUBPANES) {
    return {
      next: [...active],
      action: "blocked",
      def,
    };
  }
  return {
    next: [...active, { t: id }],
    action: "added",
    def,
  };
}

export function loadUserIndicators(userId: string | null): ActiveIndicator[] {
  const key = `${STORAGE_PREFIX}${userId ?? "anon"}`;
  try {
    if (typeof localStorage === "undefined") {
      return DEFAULT_ACTIVE_INDICATORS.map((item) => ({ ...item }));
    }
    const raw = localStorage.getItem(key);
    if (!raw) {
      return DEFAULT_ACTIVE_INDICATORS.map((item) => ({ ...item }));
    }
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) {
      return DEFAULT_ACTIVE_INDICATORS.map((item) => ({ ...item }));
    }
    const seen = new Set<IndicatorId>();
    const valid: ActiveIndicator[] = [];
    let subCount = 0;
    for (const item of parsed) {
      if (!item || typeof item !== "object") continue;
      const t = (item as { t?: unknown }).t;
      if (typeof t !== "string" || !IND_MAP.has(t as IndicatorId)) continue;
      const id = t as IndicatorId;
      if (seen.has(id)) continue;
      const def = IND_MAP.get(id)!;
      if (def.pane === "sub") {
        if (subCount >= MAX_SUBPANES) continue;
        subCount += 1;
      }
      seen.add(id);
      const isHidden = (item as { hidden?: unknown }).hidden === true;
      valid.push(isHidden ? { t: id, hidden: true } : { t: id });
    }
    return valid;
  } catch {
    return DEFAULT_ACTIVE_INDICATORS.map((item) => ({ ...item }));
  }
}

export function saveUserIndicators(
  userId: string | null,
  active: readonly ActiveIndicator[],
): void {
  const key = `${STORAGE_PREFIX}${userId ?? "anon"}`;
  try {
    if (typeof localStorage === "undefined") return;
    localStorage.setItem(key, JSON.stringify(active));
  } catch {
    /* bỏ qua nếu storage bị chặn */
  }
}
