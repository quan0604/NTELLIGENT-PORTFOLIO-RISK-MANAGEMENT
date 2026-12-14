import { describe, expect, it } from "vitest";
import type { Bar, VisibleRange } from "../engine/scales";
import { DrawingInteraction, hitTestDrawings, timeMsToX, xToTimeMs } from "./interaction";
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

  it("hit-tests rendered segments of ray, extended, channels, pitchfork, and all 3 Fibonacci tools", async () => {
    const t0 = bars[2].t;
    const t1 = bars[5].t;
    const t2 = bars[7].t;

    const make = (id: string, tool: Parameters<DrawingInteraction["setTool"]>[0], points: { t: number; p: number }[]) => ({
      id,
      tool: tool!,
      points,
      style: { color: "#2BC4A4", width: 1.6, dash: false },
      locked: false,
      hidden: false,
    });

    // 1. ray: anchor 0 at x=725, anchor 1 at x=755, click further right at x=780
    const ray = make("ray-1", "ray", [{ t: t0, p: 3010 }, { t: t1, p: 3010 }]);
    expect(hitTestDrawings([ray], null, 780, toCanvas({ t: t0, p: 3010 }).y, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "ray-1",
      anchorIndex: null,
    });

    // 2. extended: click to the left of anchor 0 (x=400)
    const ext = make("ext-1", "extended", [{ t: t0, p: 3010 }, { t: t1, p: 3010 }]);
    expect(hitTestDrawings([ext], null, 400, toCanvas({ t: t0, p: 3010 }).y, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "ext-1",
      anchorIndex: null,
    });

    // 3. fib-retracement: click on 0.5 level horizontal band far right of anchors
    const fibRet = make("fib-ret", "fib-retracement", [{ t: t0, p: 3000 }, { t: t1, p: 3020 }]);
    const yHalf = toCanvas({ t: t0, p: 3010 }).y;
    const xInsideBand = toCanvas({ t: t1, p: 3010 }).x + 50;
    expect(hitTestDrawings([fibRet], null, xInsideBand, yHalf, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "fib-ret",
      anchorIndex: null,
    });

    // 4. fib-extension: click on 1.618 level line
    const fibExt = make("fib-ext", "fib-extension", [{ t: t0, p: 3000 }, { t: t1, p: 3020 }, { t: t2, p: 3010 }]);
    const y1618 = toCanvas({ t: t2, p: 3010 + 20 * 1.618 }).y;
    expect(hitTestDrawings([fibExt], null, toCanvas({ t: t2, p: 3010 }).x + 10, y1618, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "fib-ext",
      anchorIndex: null,
    });

    // 5. fib-fan: click along 0.5 fan ray past anchor 1
    const fibFan = make("fib-fan", "fib-fan", [{ t: t0, p: 3000 }, { t: t1, p: 3020 }]);
    const aPt = toCanvas({ t: t0, p: 3000 });
    const midTarget = toCanvas({ t: t1, p: 3010 });
    const clickX = midTarget.x + (midTarget.x - aPt.x);
    const clickY = aPt.y + ((midTarget.y - aPt.y) / (midTarget.x - aPt.x)) * (clickX - aPt.x);
    expect(hitTestDrawings([fibFan], null, clickX, clickY, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "fib-fan",
      anchorIndex: null,
    });

    // 6. parallel-channel: click on offset parallel line
    const pChan = make("par-1", "parallel-channel", [{ t: t0, p: 3000 }, { t: t1, p: 3000 }, { t: t0, p: 3020 }]);
    expect(hitTestDrawings([pChan], null, toCanvas({ t: t1, p: 3020 }).x - 5, toCanvas({ t: t1, p: 3020 }).y, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "par-1",
      anchorIndex: null,
    });

    // 7. pitchfork: click on extended median prong past b/c
    const fork = make("pf-1", "pitchfork", [{ t: t0, p: 3010 }, { t: t1, p: 3020 }, { t: t1, p: 3000 }]);
    expect(hitTestDrawings([fork], null, toCanvas({ t: t2, p: 3010 }).x, toCanvas({ t: t1, p: 3010 }).y, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "pf-1",
      anchorIndex: null,
    });

    // 8. regression-channel: click on upper channel line computed from bar closes
    const waveBars = bars.map((b, i) => ({ ...b, c: 3010 + (i % 2 === 0 ? 10 : -10) }));
    const reg = make("reg-1", "regression-channel", [{ t: t0, p: 3010 }, { t: t2, p: 3010 }]);
    const { computeRegressionChannel } = await import("./renderers");
    const ch = computeRegressionChannel(reg.points[0], reg.points[1], waveBars, 2);
    const upperMid = toCanvas({ t: (ch.upper[0].t + ch.upper[1].t) / 2, p: (ch.upper[0].p + ch.upper[1].p) / 2 });
    expect(hitTestDrawings([reg], null, upperMid.x, upperMid.y, toCanvas, { pw: 800, ph: 400, bars: waveBars })).toEqual({
      drawingId: "reg-1",
      anchorIndex: null,
    });
  });

  it("hit-tests Task 30 shapes and ignores empty/whitespace text notes", () => {
    const t0 = bars[2].t;
    const t1 = bars[5].t;
    const t2 = bars[7].t;

    const make = (id: string, tool: Parameters<DrawingInteraction["setTool"]>[0], points: { t: number; p: number }[], text?: string) => ({
      id,
      tool: tool!,
      points,
      style: { color: "#2BC4A4", width: 1.6, dash: false },
      locked: false,
      hidden: false,
      ...(text !== undefined ? { text } : {}),
    });

    // Rectangle edge hit
    const rect = make("rect-1", "rectangle", [{ t: t1, p: 3000 }, { t: t0, p: 3020 }]);
    const rTopLeft = toCanvas({ t: t0, p: 3020 });
    const rTopRight = toCanvas({ t: t1, p: 3020 });
    expect(hitTestDrawings([rect], null, (rTopLeft.x + rTopRight.x) / 2, rTopLeft.y, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "rect-1",
      anchorIndex: null,
    });

    // Triangle closing edge hit (C -> A)
    const tri = make("tri-1", "triangle", [{ t: t0, p: 3000 }, { t: t1, p: 3020 }, { t: t2, p: 3000 }]);
    const caMid = toCanvas({ t: (t0 + t2) / 2, p: 3000 });
    expect(hitTestDrawings([tri], null, caMid.x, caMid.y, toCanvas, { pw: 800, ph: 400 })).toEqual({
      drawingId: "tri-1",
      anchorIndex: null,
    });

    // Empty or whitespace text note must NOT be saved
    let changes = 0;
    let requestedPt: { t: number; p: number } | null = null;
    const inter = new DrawingInteraction(() => {
      changes += 1;
    });
    inter.setOnRequestTextNote((pt) => {
      requestedPt = pt;
    });
    inter.setTool("text");
    inter.handlePointerDown(725, 160, toPoint, toCanvas, { pw: 800, ph: 400 });
    expect(requestedPt).not.toBeNull();
    expect(inter.getDrawings()).toHaveLength(0);
    expect(inter.commitTextNote(requestedPt!, "   ")).toBe(false);
    expect(inter.getDrawings()).toHaveLength(0);
    expect(changes).toBe(0);

    // Non-empty text note saves
    expect(inter.commitTextNote(requestedPt!, "Mốc quan trọng")).toBe(true);
    expect(inter.getDrawings()).toHaveLength(1);
    expect(inter.getDrawings()[0].text).toBe("Mốc quan trọng");
    expect(changes).toBe(1);
  });
});
