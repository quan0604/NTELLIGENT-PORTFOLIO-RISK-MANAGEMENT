import { describe, expect, it, vi } from "vitest";
import { renderDrawings } from "./renderers";
import type { Drawing, Point, ToolId } from "./types";

function makeCtx() {
  return {
    strokeStyle: "",
    fillStyle: "",
    lineWidth: 1,
    globalAlpha: 1,
    font: "",
    textBaseline: "alphabetic",
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    arc: vi.fn(),
    arcTo: vi.fn(),
    ellipse: vi.fn(),
    closePath: vi.fn(),
    stroke: vi.fn(),
    fill: vi.fn(),
    fillRect: vi.fn(),
    strokeRect: vi.fn(),
    fillText: vi.fn(),
    setLineDash: vi.fn(),
    measureText: vi.fn(() => ({ width: 32 })),
  } as unknown as CanvasRenderingContext2D;
}

describe("drawing renderers", () => {
  const toCanvas = (pt: Point) => ({
    x: 100 + (pt.t - 1_765_500_000_000) / 3000,
    y: 300 - (pt.p - 3000) * 5,
  });

  it("renders all 9 lines/channels/pitchfork tools and skips hidden drawings", () => {
    const t0 = 1_765_500_000_000;
    const tools: [ToolId, Point[]][] = [
      ["trend", [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3020 }]],
      ["horizontal", [{ t: t0, p: 3010 }]],
      ["ray", [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3015 }]],
      ["extended", [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3015 }]],
      ["vertical", [{ t: t0 + 150_000, p: 3010 }]],
      ["parallel-channel", [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3020 }, { t: t0 + 150_000, p: 2990 }]],
      ["regression-channel", [{ t: t0, p: 3000 }, { t: t0 + 600_000, p: 3030 }]],
      ["pitchfork", [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3020 }, { t: t0 + 600_000, p: 3005 }]],
      ["schiff-pitchfork", [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3020 }, { t: t0 + 600_000, p: 3005 }]],
    ];

    const drawings: Drawing[] = tools.map(([tool, points], idx) => ({
      id: `d-${idx}`,
      tool,
      points,
      style: { color: "#2BC4A4", width: 1.6, dash: false },
      locked: false,
      hidden: false,
    }));

    const ctx = makeCtx();
    renderDrawings(ctx, {
      drawings,
      pending: null,
      previewPoint: null,
      selectedId: "d-0",
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });

    expect((ctx.stroke as ReturnType<typeof vi.fn>).mock.calls.length).toBeGreaterThanOrEqual(9);

    const hiddenCtx = makeCtx();
    renderDrawings(hiddenCtx, {
      drawings: [{ ...drawings[0], hidden: true }],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    expect(hiddenCtx.stroke).not.toHaveBeenCalled();
  });

  it("renders fib-retracement 7 levels matching fibLevels, fib-extension only with 3 points (incl. 1.272/1.618), and fib-fan", () => {
    const t0 = 1_765_500_000_000;
    const retCtx = makeCtx();
    renderDrawings(retCtx, {
      drawings: [
        {
          id: "fib-1",
          tool: "fib-retracement",
          points: [{ t: t0, p: 100 }, { t: t0 + 300_000, p: 200 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    const labels = (retCtx.fillText as ReturnType<typeof vi.fn>).mock.calls.map((c) => String(c[0]));
    expect(labels).toHaveLength(7);
    expect(labels[0]).toContain("0 (200,00)");
    expect(labels[1]).toContain("0.236 (176,40)");
    expect(labels[3]).toContain("0.5 (150,00)");
    expect(labels[6]).toContain("1 (100,00)");
    expect((retCtx.fillRect as ReturnType<typeof vi.fn>).mock.calls.length).toBe(6);

    // fib-extension with only 2 points must NOT render extension levels yet
    const ext2Ctx = makeCtx();
    renderDrawings(ext2Ctx, {
      drawings: [],
      pending: {
        tool: "fib-extension",
        points: [{ t: t0, p: 100 }, { t: t0 + 300_000, p: 150 }],
      },
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    expect(ext2Ctx.fillText).not.toHaveBeenCalled();

    // fib-extension with 3 points renders all 9 levels including 1.272 and 1.618
    const ext3Ctx = makeCtx();
    renderDrawings(ext3Ctx, {
      drawings: [
        {
          id: "ext-1",
          tool: "fib-extension",
          points: [{ t: t0, p: 100 }, { t: t0 + 300_000, p: 150 }, { t: t0 + 600_000, p: 120 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    const extLabels = (ext3Ctx.fillText as ReturnType<typeof vi.fn>).mock.calls.map((c) => String(c[0]));
    expect(extLabels).toHaveLength(9);
    expect(extLabels.some((l) => l.includes("1.272 (183,60)"))).toBe(true);
    expect(extLabels.some((l) => l.includes("1.618 (200,90)"))).toBe(true);

    // fib-fan draws 3 rays for [0.382, 0.5, 0.618] + dashed AB
    const fanCtx = makeCtx();
    renderDrawings(fanCtx, {
      drawings: [
        {
          id: "fan-1",
          tool: "fib-fan",
          points: [{ t: t0, p: 100 }, { t: t0 + 300_000, p: 200 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    expect((fanCtx.stroke as ReturnType<typeof vi.fn>).mock.calls.length).toBeGreaterThanOrEqual(4);
  });

  it("computes regression-channel width from bar closes between anchors, handles reversed anchors and collinear bars", () => {
    const t0 = 1_765_500_000_000;
    const step = 300_000;
    const nonCollinearBars = [
      { t: t0, c: 3000 },
      { t: t0 + step, c: 3020 },
      { t: t0 + 2 * step, c: 2995 },
      { t: t0 + 3 * step, c: 3035 },
      { t: t0 + 4 * step, c: 3010 },
    ];
    const regCtx = makeCtx();
    renderDrawings(regCtx, {
      drawings: [
        {
          id: "reg-1",
          tool: "regression-channel",
          // Reversed anchor order: b.t < a.t
          points: [{ t: t0 + 4 * step, p: 3010 }, { t: t0, p: 3000 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      bars: nonCollinearBars,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });

    const moveYs = (regCtx.moveTo as ReturnType<typeof vi.fn>).mock.calls.map((c) => Number(c[1]));
    // First 3 strokes are upper, lower, mid; upper.y and lower.y must be distinct (width > 0)
    expect(moveYs.length).toBeGreaterThanOrEqual(3);
    expect(Math.abs(moveYs[0] - moveYs[1])).toBeGreaterThan(10);

    // Collinear bars -> upper and lower coincide with mid
    const collinearBars = [
      { t: t0, c: 3000 },
      { t: t0 + step, c: 3010 },
      { t: t0 + 2 * step, c: 3020 },
    ];
    const colCtx = makeCtx();
    renderDrawings(colCtx, {
      drawings: [
        {
          id: "reg-col",
          tool: "regression-channel",
          points: [{ t: t0, p: 3000 }, { t: t0 + 2 * step, p: 3020 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      bars: collinearBars,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    const colMoveYs = (colCtx.moveTo as ReturnType<typeof vi.fn>).mock.calls.map((c) => Number(c[1]));
    expect(colMoveYs[0]).toBeCloseTo(colMoveYs[1], 6);
  });

  it("renders gann-fan, gann-box, normalized rectangle, ellipse, triangle (2pt vs 3pt), text, and flag", () => {
    const t0 = 1_765_500_000_000;
    const gannCtx = makeCtx();
    renderDrawings(gannCtx, {
      drawings: [
        {
          id: "gf-1",
          tool: "gann-fan",
          points: [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3020 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
        {
          id: "gb-1",
          tool: "gann-box",
          points: [{ t: t0 + 300_000, p: 3020 }, { t: t0, p: 3000 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: null,
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    const gannLabels = (gannCtx.fillText as ReturnType<typeof vi.fn>).mock.calls.map((c) => String(c[0]));
    expect(gannLabels).toContain("1x1");
    expect(gannLabels).toContain("4x1");
    expect((gannCtx.stroke as ReturnType<typeof vi.fn>).mock.calls.length).toBeGreaterThanOrEqual(21);

    const shapeCtx = makeCtx();
    renderDrawings(shapeCtx, {
      drawings: [
        {
          id: "rect-1",
          tool: "rectangle",
          // Dragged bottom-right to top-left
          points: [{ t: t0 + 300_000, p: 3000 }, { t: t0, p: 3020 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
        {
          id: "el-1",
          tool: "ellipse",
          points: [{ t: t0, p: 3000 }, { t: t0 + 300_000, p: 3020 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
        {
          id: "tri-1",
          tool: "triangle",
          points: [{ t: t0, p: 3000 }, { t: t0 + 150_000, p: 3020 }, { t: t0 + 300_000, p: 3005 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
        {
          id: "txt-1",
          tool: "text",
          points: [{ t: t0, p: 3010 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
          text: "Kháng cự mạnh",
        },
        {
          id: "flg-1",
          tool: "flag",
          points: [{ t: t0 + 150_000, p: 3015 }],
          style: { color: "#2BC4A4", width: 1.6, dash: false },
          locked: false,
          hidden: false,
        },
      ],
      pending: { tool: "triangle", points: [{ t: t0, p: 3000 }, { t: t0 + 150_000, p: 3010 }] },
      previewPoint: null,
      selectedId: null,
      toCanvas,
      pw: 800,
      ph: 400,
      priceDigits: 2,
      colors: { acc: "#2BC4A4", accInk: "#041612", warn: "#F5B84B", mono: "monospace" },
    });
    expect(shapeCtx.strokeRect).toHaveBeenCalledWith(100, 200, 100, 100);
    expect(shapeCtx.ellipse).toHaveBeenCalled();
    expect((shapeCtx.fillText as ReturnType<typeof vi.fn>).mock.calls.some((c) => String(c[0]) === "Kháng cự mạnh")).toBe(true);
  });
});
