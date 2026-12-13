import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const scalesPath = fileURLToPath(new URL("./scales.ts", import.meta.url));

describe("v3 chart scales", () => {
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
