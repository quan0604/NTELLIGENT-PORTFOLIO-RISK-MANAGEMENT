import { describe, expect, it } from "vitest";
import { clampTimePillX, formatCrosshairTime, resolveCrosshairTarget } from "./crosshair";
import type { Bar, VisibleRange } from "./scales";

const bars: Bar[] = [
  { t: Date.UTC(2026, 8, 28, 0, 0), o: 100, h: 105, l: 99, c: 102, v: 10 },
  { t: Date.UTC(2026, 8, 29, 0, 0), o: 102, h: 106, l: 101, c: 104, v: 12 },
];

describe("crosshair helpers", () => {
  it("formats daily timestamps with weekday, day, month, and short year in UTC", () => {
    // 2026-09-28 is Monday
    expect(formatCrosshairTime(Date.UTC(2026, 8, 28, 0, 0), 86_400_000)).toBe("T2 28 Th9 '26");
  });

  it("formats intraday timestamps with date and HH:MM in UTC", () => {
    expect(formatCrosshairTime(Date.UTC(2026, 11, 27, 0, 15), 900_000)).toBe("27/12/26 00:15");
  });

  it("formats intraday and daily timestamps in an explicit timezone", () => {
    expect(formatCrosshairTime(Date.UTC(2026, 11, 27, 14, 59), 900_000, "Asia/Ho_Chi_Minh")).toBe("27/12/26 21:59");
    expect(formatCrosshairTime(Date.UTC(2026, 11, 27, 18, 0), 86_400_000, "Asia/Ho_Chi_Minh")).toBe("T2 28 Th12 '26");
  });

  it("snaps to nearest candle and extrapolates timestamp when hovering right of last bar", () => {
    const vis: VisibleRange = { pw: 800, start: 0, end: 10 };
    const hit = resolveCrosshairTarget(720, bars, vis, 10, 86_400_000);
    expect(hit).not.toBeNull();
    expect(hit!.bar).toBeNull();
    expect(hit!.timeMs).toBe(Date.UTC(2026, 8, 29, 0, 0) + (hit!.idx - 1) * 86_400_000);
    expect(Number.isFinite(hit!.snapX)).toBe(true);
  });

  it("clamps time pill X within [2, plotWidth - pillWidth - 2]", () => {
    expect(clampTimePillX(10, 96, 800)).toBe(2);
    expect(clampTimePillX(790, 96, 800)).toBe(702);
    expect(clampTimePillX(400, 96, 800)).toBe(352);
  });
});
