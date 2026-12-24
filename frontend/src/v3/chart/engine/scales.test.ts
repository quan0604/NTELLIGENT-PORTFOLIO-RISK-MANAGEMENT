import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const scalesPath = fileURLToPath(new URL("./scales.ts", import.meta.url));

describe("v3 chart scales", () => {
  it("normalizes wheel units and keeps a fractional candle anchored", async () => {
    const { offsetForAnchor, visibleRange, xToIndex, wheelZoomFactor } = await import("./scales");
    expect(wheelZoomFactor(1, 1, 500)).toBeCloseTo(wheelZoomFactor(16, 0, 500));
    expect(wheelZoomFactor(-1000, 0, 500)).toBe(wheelZoomFactor(-100, 0, 500));
    expect(wheelZoomFactor(2, 0, 500)).toBeLessThan(1);
    expect(wheelZoomFactor(-2, 0, 500)).toBeGreaterThan(1);
    const x = 310;
    const index = xToIndex(x, visibleRange(500, 900, 9, 80), 9);
    const offset = offsetForAnchor(500, index, x, 826, 14);
    expect(xToIndex(x, visibleRange(500, 900, 14, offset), 14)).toBeCloseTo(index, 8);
  });

  it("scales around a stable price and bounds the span", async () => {
    const { scalePriceRange, translatePriceRange } = await import("./scales");
    const range = { lo: 1, hi: 2 };
    expect(scalePriceRange(range, 1.5, 2, 1)).toEqual({ lo: 0.5, hi: 2.5 });
    expect(scalePriceRange(range, 1.5, 1e8, 1).hi - scalePriceRange(range, 1.5, 1e8, 1).lo).toBeCloseTo(20);
    expect(scalePriceRange(range, 1.5, 1e-8, 1).hi - scalePriceRange(range, 1.5, 1e-8, 1).lo).toBeCloseTo(0.05);
    const shifted = translatePriceRange(range, 20, 500);
    expect(shifted.lo).toBeGreaterThan(range.lo);
    expect(shifted.hi - shifted.lo).toBeCloseTo(1);
    expect(translatePriceRange(range, 10_000, 500, 3)).toEqual({ lo: 4, hi: 5 });
  });

  it("inverts priceToY and yToPrice, clamps offset, and computes niceStep(73) === 100", async () => {
    expect(existsSync(scalesPath), "implement scales.ts").toBe(true);
    if (!existsSync(scalesPath)) return;
    const {
      clampOffset,
      niceStep,
      priceRange,
      priceToY,
      visibleRange,
      yToPrice,
    } = await vi.importActual<typeof import("./scales")>("./scales");

    expect(niceStep(73)).toBe(100);
    expect(niceStep(0)).toBe(1);

    expect(clampOffset(-100, 100)).toBe(-40);
    expect(clampOffset(200, 100)).toBe(80);
    expect(clampOffset(15, 100)).toBe(15);
    // Short/empty series safe clamp
    expect(clampOffset(50, 0)).toBe(0);
    expect(clampOffset(-50, 5)).toBe(-40);

    const rg = { lo: 100, hi: 200 };
    const paneHeight = 400;
    for (const p of [100, 125.5, 150, 187.25, 200]) {
      const y = priceToY(p, rg, paneHeight);
      expect(yToPrice(y, rg, paneHeight)).toBeCloseTo(p, 8);
    }

    expect(visibleRange(0, 800, 9, 0)).toEqual({ pw: 726, end: 0, start: 0 });
    expect(visibleRange(100, 800, 9, 0)).toEqual({ pw: 726, end: 100, start: 18 });
    expect(priceRange([], 0, 0)).toEqual({ lo: 0, hi: 2 });
  });
});
