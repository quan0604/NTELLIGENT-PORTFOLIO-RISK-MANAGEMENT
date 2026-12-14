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
    closePath: vi.fn(),
    stroke: vi.fn(),
    fill: vi.fn(),
    fillRect: vi.fn(),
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
});
