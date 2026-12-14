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
