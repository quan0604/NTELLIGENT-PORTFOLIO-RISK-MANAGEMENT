import { indexToX, xToIndex, type Bar, type VisibleRange } from "./scales";

const VI_WEEKDAYS = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"] as const;

export interface CrosshairTarget {
  idx: number;
  snapX: number;
  timeMs: number;
  bar: Bar | null;
}

function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

export function formatCrosshairTime(timestampMs: number, intervalMs: number): string {
  const dt = new Date(timestampMs);
  if (Number.isNaN(dt.getTime())) return "";
  const yr = String(dt.getUTCFullYear()).slice(-2);
  if (intervalMs >= 86_400_000) {
    const wd = VI_WEEKDAYS[dt.getUTCDay()];
    const day = dt.getUTCDate();
    const mon = dt.getUTCMonth() + 1;
    return `${wd} ${day} Th${mon} '${yr}`;
  }
  const dd = pad2(dt.getUTCDate());
  const mm = pad2(dt.getUTCMonth() + 1);
  const hh = pad2(dt.getUTCHours());
  const mi = pad2(dt.getUTCMinutes());
  return `${dd}/${mm}/${yr} ${hh}:${mi}`;
}

export function resolveCrosshairTarget(
  mouseX: number,
  bars: readonly Bar[],
  vis: VisibleRange,
  barWidth: number,
  intervalMs: number,
): CrosshairTarget | null {
  if (bars.length === 0 || !Number.isFinite(mouseX) || !(barWidth > 0)) return null;
  const idx = Math.round(xToIndex(mouseX, vis, barWidth));
  const rawX = indexToX(idx, vis, barWidth);
  const snapX = Math.max(0.5, Math.min(vis.pw - 0.5, Math.round(rawX) + 0.5));
  const safeInterval = Number.isFinite(intervalMs) && intervalMs > 0 ? intervalMs : 60_000;

  if (idx >= 0 && idx < bars.length) {
    return { idx, snapX, timeMs: bars[idx].t, bar: bars[idx] };
  }
  if (idx >= bars.length) {
    const last = bars[bars.length - 1];
    return {
      idx,
      snapX,
      timeMs: last.t + (idx - (bars.length - 1)) * safeInterval,
      bar: null,
    };
  }
  const first = bars[0];
  return {
    idx,
    snapX,
    timeMs: first.t + idx * safeInterval,
    bar: null,
  };
}

export function clampTimePillX(centerX: number, pillWidth: number, plotWidth: number): number {
  const maxX = Math.max(2, plotWidth - pillWidth - 2);
  return Math.max(2, Math.min(centerX - pillWidth / 2, maxX));
}
