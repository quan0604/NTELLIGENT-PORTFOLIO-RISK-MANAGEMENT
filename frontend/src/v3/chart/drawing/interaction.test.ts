import { describe, expect, it } from "vitest";
import type { Bar, VisibleRange } from "../engine/scales";
import { DrawingInteraction, timeMsToX, xToTimeMs } from "./interaction";
import { findTool, groupOfTool, TOOLGROUPS } from "./tools";

function makeBars(count: number, startMs = 1_765_500_000_000, stepMs = 300_000): Bar[] {
  return Array.from({ length: count }, (_, i) => ({
    t: startMs + i * stepMs,
    o: 3000 + i,
    h: 3005 + i,
    l: 2995 + i,
    c: 3002 + i,
    v: 1000,
  }));
}

describe("drawing tools catalog", () => {
  it("exports all 3 prototype tool groups without Giai đoạn 7 labels", () => {
    expect(TOOLGROUPS.map((g) => g.id)).toEqual(["lines", "fib", "shape"]);
    expect(findTool("trend")?.label).toBe("Đường xu hướng");
    expect(findTool("parallel-channel")?.points).toBe(3);
    expect(findTool("pitchfork")?.points).toBe(3);
    expect(findTool("schiff-pitchfork")?.points).toBe(3);
    expect(findTool("horizontal")?.points).toBe(1);
    expect(groupOfTool("schiff-pitchfork")).toBe("lines");
  });
});

describe("drawing interaction and coordinate extrapolation", () => {
  const stepMs = 300_000;
  const bars = makeBars(10, 1_765_500_000_000, stepMs);
  const vis: VisibleRange = { pw: 800, start: 0, end: 10 };
  const barWidth = 10;
  const toPoint = (x: number, y: number) => ({
    t: xToTimeMs(x, bars, vis, barWidth, stepMs),
    p: 3050 - y * 0.25,
  });
  const toCanvas = (pt: { t: number; p: number }) => ({
    x: timeMsToX(pt.t, bars, vis, barWidth, stepMs),
    y: (3050 - pt.p) / 0.25,
  });

  it("creates a 2-point trend drawing, cancels pending on Esc, and creates 1-point horizontal/vertical", () => {
    const inter = new DrawingInteraction();
    inter.setTool("trend");

    // First click starts pending
    inter.handlePointerDown(720, 100, toPoint, toCanvas, { pw: 800, ph: 400 });
    expect(inter.getDrawings()).toHaveLength(0);
    expect(inter.getPending()?.points).toHaveLength(1);

    // Esc cancels pending drawing
    expect(inter.handleEscape()).toBe(true);
    expect(inter.getPending()).toBeNull();
    expect(inter.getDrawings()).toHaveLength(0);

    // Two clicks create a trend line
    inter.setTool("trend");
    inter.handlePointerDown(715, 100, toPoint, toCanvas, { pw: 800, ph: 400 });
    inter.handlePointerDown(755, 80, toPoint, toCanvas, { pw: 800, ph: 400 });
    expect(inter.getDrawings()).toHaveLength(1);
    expect(inter.getDrawings()[0].tool).toBe("trend");
    expect(inter.getDrawings()[0].points).toHaveLength(2);
    expect(inter.getTool()).toBeNull();

    // One click creates horizontal
    inter.setTool("horizontal");
    inter.handlePointerDown(730, 120, toPoint, toCanvas, { pw: 800, ph: 400 });
    expect(inter.getDrawings()).toHaveLength(2);
    expect(inter.getDrawings()[1].tool).toBe("horizontal");
    expect(inter.getDrawings()[1].points).toHaveLength(1);
  });

  it("extrapolates points past the last bar in exact multiples of intervalMs and round-trips back to x", () => {
    // At vis.end = 10, pw = 800, barWidth = 10: bar 9 center is at x = 800 - 0.5*10 = 795.
    // 3 bars past bar 9 -> x = 795 + 3 * 10 = 825 (or vis with offset=-5 -> pw=800, end=15, bar 9 is at x=745, 3 bars past = 775)
    const offsetVis: VisibleRange = { pw: 800, start: 0, end: 15 };
    const xThreeBarsPast = 800 - (15 - 9 - 0.5) * barWidth + 3 * barWidth; // 745 + 30 = 775
    const tFuture = xToTimeMs(xThreeBarsPast, bars, offsetVis, barWidth, stepMs);
    expect(tFuture).toBe(bars[9].t + 3 * stepMs);
    expect(timeMsToX(tFuture, bars, offsetVis, barWidth, stepMs)).toBeCloseTo(xThreeBarsPast, 6);
  });

  it("prevents dragging locked drawings and deletes selected drawing", () => {
    const inter = new DrawingInteraction();
    inter.setTool("trend");
    inter.handlePointerDown(715, 100, toPoint, toCanvas, { pw: 800, ph: 400 });
    inter.handlePointerDown(755, 80, toPoint, toCanvas, { pw: 800, ph: 400 });
    const created = inter.getDrawings()[0];
    const origP0 = { ...created.points[0] };

    // Lock selected drawing -> dragging anchor must NOT move point
    inter.toggleLockSelected();
    expect(inter.getDrawings()[0].locked).toBe(true);
    const p0Canvas = toCanvas(origP0);
    inter.handlePointerDown(p0Canvas.x, p0Canvas.y, toPoint, toCanvas, { pw: 800, ph: 400 });
    inter.handlePointerMove(p0Canvas.x + 20, p0Canvas.y + 30, toPoint);
    inter.handlePointerUp();
    expect(inter.getDrawings()[0].points[0]).toEqual(origP0);

    // Unlock -> dragging anchor moves point
    inter.toggleLockSelected();
    inter.handlePointerDown(p0Canvas.x, p0Canvas.y, toPoint, toCanvas, { pw: 800, ph: 400 });
    inter.handlePointerMove(p0Canvas.x + 20, p0Canvas.y + 30, toPoint);
    inter.handlePointerUp();
    expect(inter.getDrawings()[0].points[0]).not.toEqual(origP0);

    // Delete selected
    expect(inter.deleteSelected()).toBe(true);
    expect(inter.getDrawings()).toHaveLength(0);
  });
});
