import { describe, expect, it } from "vitest";
import type { Bar } from "../engine/scales";
import { findFairValueGaps, findLiquidityLevels, findOrderBlocks } from "./price-action";

function bar(t: number, o: number, h: number, l: number, c: number): Bar {
  return { t, o, h, l, c, v: 1000 };
}

describe("price action detection", () => {
  it("detects bullish FVG [high 10, gap, low 12], marks filled when a later candle closes in/through zone, and returns empty when no gap", () => {
    const bars: Bar[] = [
      bar(1000, 9, 10, 8, 9.5),
      bar(2000, 9.5, 13, 9.4, 12.5),
      bar(3000, 12.5, 14, 12, 13.5),
      bar(4000, 13.5, 13.8, 12.2, 12.5),
    ];
    const gapsOpen = findFairValueGaps(bars);
    expect(gapsOpen).toHaveLength(1);
    expect(gapsOpen[0]).toMatchObject({
      startIndex: 2,
      bottom: 10,
      top: 12,
      kind: "up",
      filled: false,
      endIndex: null,
    });

    const barsFilled = [...bars, bar(5000, 12.5, 12.6, 10.5, 11)];
    const gapsFilled = findFairValueGaps(barsFilled);
    expect(gapsFilled).toHaveLength(1);
    expect(gapsFilled[0]).toMatchObject({
      bottom: 10,
      top: 12,
      kind: "up",
      filled: true,
      endIndex: 4,
    });

    const noGapBars: Bar[] = [
      bar(1000, 10, 12, 9, 11),
      bar(2000, 11, 13, 10, 12),
      bar(3000, 12, 14, 11, 13),
    ];
    expect(findFairValueGaps(noGapBars)).toEqual([]);
  });

  it("returns no order blocks for flat ATR without impulse and detects order block before impulse > 1.5x ATR", () => {
    const flatBars = Array.from({ length: 20 }, (_, i) => bar(i * 1000, 100, 101, 99, 100));
    expect(findOrderBlocks(flatBars, 14, 1.5)).toEqual([]);

    const impulseBars = Array.from({ length: 18 }, (_, i) => bar(i * 1000, 100, 101, 99, 100));
    // Bearish candle at index 18 followed by strong bullish impulse at index 19 (body = 10 > 1.5 * ATR)
    impulseBars.push(bar(18_000, 100.5, 101, 99.5, 99.6));
    impulseBars.push(bar(19_000, 99.6, 110.5, 99.5, 109.8));
    const obs = findOrderBlocks(impulseBars, 14, 1.5);
    expect(obs.length).toBeGreaterThanOrEqual(1);
    expect(obs[0]).toMatchObject({ index: 18, bottom: 99.5, top: 101, kind: "up" });
  });

  it("merges swing highs within tolerance=0.0005 into touches=2 and does not merge when tolerance=0", () => {
    // Two swing highs (window 2 left, 2 right) at 100.00 (idx 2) and 100.03 (idx 7)
    const bars: Bar[] = [
      bar(0, 95, 96, 94, 95),
      bar(1, 96, 98, 95, 97),
      bar(2, 98, 100.0, 97, 99),
      bar(3, 98, 98.5, 96, 97),
      bar(4, 97, 97.5, 95, 96),
      bar(5, 96, 97, 95, 96),
      bar(6, 97, 99, 96, 98),
      bar(7, 99, 100.03, 98, 99),
      bar(8, 98, 98.5, 96, 97),
      bar(9, 97, 97.5, 95, 96),
    ];
    const merged = findLiquidityLevels(bars, 0.0005);
    expect(merged.some((lv) => lv.side === "high" && lv.touches === 2)).toBe(true);

    const strict = findLiquidityLevels(bars, 0);
    expect(strict.some((lv) => lv.side === "high" && lv.touches === 2)).toBe(false);
  });

  it("runs all 3 price action detectors on 1500 bars under 20 ms", () => {
    const bars = Array.from({ length: 1500 }, (_, i) => {
      const base = 3000 + Math.sin(i * 0.15) * 20;
      return bar(i * 60_000, base, base + 4, base - 4, base + (i % 2 === 0 ? 1 : -1));
    });
    const t0 = performance.now();
    findFairValueGaps(bars);
    findOrderBlocks(bars);
    findLiquidityLevels(bars);
    expect(performance.now() - t0).toBeLessThan(20);
  });
});
