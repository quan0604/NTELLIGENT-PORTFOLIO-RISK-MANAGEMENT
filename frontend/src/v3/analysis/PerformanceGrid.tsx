import type { InstrumentStats } from "../../api/instruments-analysis";

export type PerformanceKey = "1w" | "1m" | "3m" | "6m" | "ytd" | "1y";

export const PERFORMANCE_TILES: readonly { key: PerformanceKey; label: string }[] = [
  { key: "1w", label: "1T" },
  { key: "1m", label: "1Th" },
  { key: "3m", label: "3Th" },
  { key: "6m", label: "6Th" },
  { key: "ytd", label: "YTD" },
  { key: "1y", label: "1N" },
];

export interface PerformanceGridProps {
  stats: InstrumentStats | null;
  livePrice: number | null;
  compact?: boolean;
}

export function computeLivePerformance(
  stats: InstrumentStats | null,
  livePrice: number | null,
): Record<PerformanceKey, number | null> {
  const out: Record<PerformanceKey, number | null> = {
    "1w": null,
    "1m": null,
    "3m": null,
    "6m": null,
    "ytd": null,
    "1y": null,
  };
  if (!stats) return out;

  const validLive = typeof livePrice === "number" && Number.isFinite(livePrice) && livePrice > 0;
  for (const { key } of PERFORMANCE_TILES) {
    const rawAnchor = stats.anchor_closes?.[key];
    const anchor = rawAnchor != null && rawAnchor !== "" ? Number(rawAnchor) : Number.NaN;
    if (validLive && Number.isFinite(anchor) && anchor > 0) {
      out[key] = ((livePrice - anchor) / anchor) * 100;
      continue;
    }
    const rawFallback = stats.performance?.[key];
    const fallback = rawFallback != null && rawFallback !== "" ? Number(rawFallback) : Number.NaN;
    out[key] = Number.isFinite(fallback) ? fallback : null;
  }
  return out;
}

function formatPct(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

export function PerformanceGrid({ stats, livePrice, compact = false }: PerformanceGridProps) {
  const values = computeLivePerformance(stats, livePrice);

  return (
    <div
      className={compact ? "perf-grid perf-grid-compact" : "perf-grid"}
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
        gap: compact ? 6 : 8,
      }}
    >
      {PERFORMANCE_TILES.map(({ key, label }) => {
        const val = values[key];
        const tone = val === null || val === 0 ? "flat" : val > 0 ? "up" : "dn";
        const background = tone === "up" ? "var(--up-bg)" : tone === "dn" ? "var(--dn-bg)" : "var(--s3)";
        return (
          <div
            key={key}
            className={`perf-tile ${tone}`}
            style={{
              background,
              borderRadius: 6,
              padding: compact ? "6px 4px" : "8px 6px",
              textAlign: "center",
            }}
          >
            <div
              className={tone === "flat" ? "tx2" : tone}
              style={{ fontSize: compact ? 12 : 13, fontWeight: 600, fontVariantNumeric: "tabular-nums" }}
            >
              {formatPct(val)}
            </div>
            <div className="mut" style={{ fontSize: compact ? 10 : 11, marginTop: 2 }}>
              {label}
            </div>
          </div>
        );
      })}
    </div>
  );
}
