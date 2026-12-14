import {
  pickBadge,
  QUOTE_STALE_MS,
  type ConnectionState,
  type StreamState,
  type StreamStatus,
  type ViewedQuote,
} from "../../v2/workspace/live-model";

export type AnalysisTabId = "tq" | "kt" | "mv" | "tt";

export const ANALYSIS_TABS: readonly { id: AnalysisTabId; label: string }[] = [
  { id: "tq", label: "Tổng quan" },
  { id: "kt", label: "Kỹ thuật" },
  { id: "mv", label: "Mùa vụ" },
  { id: "tt", label: "Tin tức" },
];

export const KIND_LABELS: Record<string, string> = {
  crypto: "Crypto",
  commodity: "Hàng hóa",
  forex: "Forex",
  index: "Chỉ số",
  stock: "Cổ phiếu",
  etf: "ETF",
};

export const PERF_ITEMS: readonly { key: "1w" | "1m" | "3m" | "6m" | "ytd" | "1y"; label: string }[] = [
  { key: "1w", label: "1T" },
  { key: "1m", label: "1Th" },
  { key: "3m", label: "3Th" },
  { key: "6m", label: "6Th" },
  { key: "ytd", label: "YTD" },
  { key: "1y", label: "1N" },
];

export function rangePosition(low: number | null, high: number | null, price: number | null): number {
  if (
    low === null || high === null || price === null
    || !Number.isFinite(low) || !Number.isFinite(high) || !Number.isFinite(price)
  ) {
    return 0;
  }
  const lo = Math.min(low, high);
  const hi = Math.max(low, high);
  if (hi <= lo) return 50;
  const pct = ((price - lo) / (hi - lo)) * 100;
  return Math.max(0, Math.min(100, pct));
}

export function gaugeAngle(score: number): number {
  if (!Number.isFinite(score)) return 0;
  return Math.max(-1, Math.min(1, score)) * 90;
}

export function gaugeScoreFromCounts(up: number, neutral: number, down: number): number {
  const total = up + neutral + down;
  if (total <= 0) return 0;
  return Math.max(-1, Math.min(1, (up - down) / total));
}

export function nextTabByKey(current: AnalysisTabId, key: string): AnalysisTabId | null {
  if (key !== "ArrowRight" && key !== "ArrowLeft") return null;
  const idx = ANALYSIS_TABS.findIndex((t) => t.id === current);
  if (idx === -1) return "tq";
  const delta = key === "ArrowRight" ? 1 : -1;
  return ANALYSIS_TABS[(idx + delta + ANALYSIS_TABS.length) % ANALYSIS_TABS.length].id;
}

export interface AnalysisPriceStateInput {
  instrumentId: number;
  instrumentLast: string | null;
  instrumentChange: string | null;
  statsSource: string | null;
  liveQuote: { id: number; price: string; day_change_pct?: string | null; state: string; source: string } | null;
  quoteAt?: number | null;
  now?: number;
  staleMs?: number;
  streamStatus: StreamStatus | string | null;
  connection: ConnectionState | string;
}

export interface AnalysisPriceState {
  price: number | null;
  change: number | null;
  badgeText: string;
  badgeTone: "" | "up" | "warn" | "dn";
  isLive: boolean;
  source: string | null;
  sourceLabel: string;
}

/**
 * Tính giá hiển thị và nhãn trạng thái nguồn từ quote SSE và `stats.source` thực tế,
 * tái sử dụng `pickBadge` cho reconnect/stale/down/quá hạn 20s.
 * Không dựa vào `instrument.is_live` cố định `false` hay mặc định mô phỏng khi chưa rõ nguồn.
 */
export function resolveAnalysisPriceState(args: AnalysisPriceStateInput): AnalysisPriceState {
  const matchingQuote = args.liveQuote && args.liveQuote.id === args.instrumentId ? args.liveQuote : null;

  const quotePrice = matchingQuote ? Number(matchingQuote.price) : NaN;
  const fallbackPrice = args.instrumentLast !== null ? Number(args.instrumentLast) : NaN;
  const price = Number.isFinite(quotePrice)
    ? quotePrice
    : Number.isFinite(fallbackPrice)
      ? fallbackPrice
      : null;

  const quoteChg = matchingQuote?.day_change_pct !== null && matchingQuote?.day_change_pct !== undefined
    ? Number(matchingQuote.day_change_pct)
    : NaN;
  const fallbackChg = args.instrumentChange !== null ? Number(args.instrumentChange) : NaN;
  const change = Number.isFinite(quoteChg)
    ? quoteChg
    : Number.isFinite(fallbackChg)
      ? fallbackChg
      : null;

  const effectiveSource = matchingQuote?.source ?? args.statsSource ?? null;
  const sourceLabel = effectiveSource === "simulated" ? "Mô phỏng" : (effectiveSource ?? "Chưa xác định");

  const conn: ConnectionState =
    args.connection === "idle" ||
    args.connection === "connecting" ||
    args.connection === "open" ||
    args.connection === "reconnecting"
      ? args.connection
      : args.connection === "closed"
        ? "reconnecting"
        : "open";

  const now = args.now ?? Date.now();
  const staleMs = args.staleMs ?? QUOTE_STALE_MS;

  const statusObj: StreamStatus | null =
    args.streamStatus === null
      ? null
      : typeof args.streamStatus === "string"
        ? {
            mode: args.streamStatus === "simulated" ? "simulated" : "live",
            state: args.streamStatus as StreamState,
            updated_at: null,
          }
        : args.streamStatus;

  const hasValidTimestamp = typeof args.quoteAt === "number" && Number.isFinite(args.quoteAt);
  const viewedQuote: ViewedQuote | null =
    matchingQuote && hasValidTimestamp
      ? {
          state: matchingQuote.state as StreamState,
          source: matchingQuote.source,
          at: args.quoteAt as number,
        }
      : null;

  if (conn === "reconnecting") {
    return {
      price,
      change,
      badgeText: "Đang nối lại…",
      badgeTone: "warn",
      isLive: false,
      source: effectiveSource,
      sourceLabel,
    };
  }

  if (effectiveSource === null && !matchingQuote && !statusObj) {
    return {
      price,
      change,
      badgeText: conn === "open" ? "Chưa rõ nguồn" : "Đang nối lại…",
      badgeTone: "",
      isLive: false,
      source: null,
      sourceLabel: "Chưa xác định",
    };
  }

  const badge = pickBadge({
    connection: conn,
    status: statusObj,
    quote: viewedQuote,
    seriesSource: args.statsSource,
    now,
    staleMs,
  });

  if (badge === "reconnecting") {
    return {
      price,
      change,
      badgeText: "Đang nối lại…",
      badgeTone: "warn",
      isLive: false,
      source: effectiveSource,
      sourceLabel,
    };
  }
  if (badge === "down") {
    return {
      price,
      change,
      badgeText: effectiveSource === "simulated" ? "Mô phỏng · mất kết nối" : "Mất kết nối",
      badgeTone: "dn",
      isLive: false,
      source: effectiveSource,
      sourceLabel,
    };
  }
  if (badge === "stale") {
    return {
      price,
      change,
      badgeText: effectiveSource && effectiveSource !== "simulated" ? `Tạm trễ · ${effectiveSource}` : "Tạm trễ",
      badgeTone: "warn",
      isLive: false,
      source: effectiveSource,
      sourceLabel,
    };
  }
  if (badge === "simulated") {
    return {
      price,
      change,
      badgeText: "Mô phỏng",
      badgeTone: "",
      isLive: false,
      source: effectiveSource,
      sourceLabel,
    };
  }
  return {
    price,
    change,
    badgeText: effectiveSource ? `Trực tiếp · ${effectiveSource}` : "Trực tiếp",
    badgeTone: "up",
    isLive: true,
    source: effectiveSource,
    sourceLabel,
  };
}

export interface WhatIfGuardToken {
  readonly reqId: number;
  readonly signal: AbortSignal;
  isCurrent: () => boolean;
}

/**
 * Bộ bảo vệ vòng đời request What-If: hủy AbortController cũ và tăng thế hệ
 * để response/lỗi đến muộn (kể cả khi transport bỏ qua AbortSignal) không ghi đè trạng thái mới.
 */
export function createWhatIfGuard() {
  let reqId = 0;
  let ctrl: AbortController | null = null;
  let disposed = false;

  const invalidate = () => {
    ctrl?.abort();
    ctrl = null;
    reqId += 1;
  };

  const begin = (): WhatIfGuardToken => {
    invalidate();
    const nextCtrl = new AbortController();
    ctrl = nextCtrl;
    const capturedId = ++reqId;
    return {
      reqId: capturedId,
      signal: nextCtrl.signal,
      isCurrent: () => !disposed && !nextCtrl.signal.aborted && reqId === capturedId,
    };
  };

  const finish = (token: WhatIfGuardToken) => {
    if (reqId === token.reqId) {
      ctrl = null;
    }
  };

  const dispose = () => {
    disposed = true;
    invalidate();
  };

  return { begin, finish, invalidate, dispose };
}
