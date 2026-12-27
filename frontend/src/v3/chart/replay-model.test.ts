import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChartEngine } from "./engine/ChartEngine";
import type { Bar } from "./engine/scales";
import { ReplayBar } from "./ReplayBar";
import { compileScript } from "./script/compile";
import {
  clampReplayStartIndex,
  formatReplayPickTag,
  formatReplayUtc,
  intervalMs,
  REPLAY_SPEEDS,
  replaySlice,
  stepReplayAction,
} from "./replay-model";

function makeBars(count: number, startSec = 1_765_500_000): Bar[] {
  return Array.from({ length: count }, (_, i) => {
    const base = 3000 + i * 2;
    return {
      t: (startSec + i * 300) * 1000,
      o: base,
      h: base + 3,
      l: base - 2,
      c: base + 1,
      v: 1000 + i,
    };
  });
}

function mockCanvas() {
  const ctx = {
    setTransform: vi.fn(),
    clearRect: vi.fn(),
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
    measureText: vi.fn(() => ({ width: 20 })),
  };
  const parent = {
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 400 }),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    setPointerCapture: vi.fn(),
    style: { cursor: "" },
  };
  return {
    getContext: () => ctx,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 400 }),
    parentElement: parent,
    width: 0,
    height: 0,
    style: { width: "", height: "" },
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  } as unknown as HTMLCanvasElement;
}

describe("replay-model", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("clamps start index to [60, n-2] and rejects insufficient candle counts", () => {
    expect(clampReplayStartIndex(0, 80)).toBe(60);
    expect(clampReplayStartIndex(59, 80)).toBe(60);
    expect(clampReplayStartIndex(70, 80)).toBe(70);
    expect(clampReplayStartIndex(79, 80)).toBe(78);
    expect(clampReplayStartIndex(999, 80)).toBe(78);
    expect(clampReplayStartIndex(60, 62)).toBe(60);

    // Insufficient candles (< 62) -> null
    expect(clampReplayStartIndex(0, 0)).toBeNull();
    expect(clampReplayStartIndex(30, 61)).toBeNull();
    expect(clampReplayStartIndex(Number.NaN, 80)).toBeNull();
  });

  it("computes intervalMs = 700 / speed for 1x, 3x, 10x and slices without future leak", () => {
    expect(REPLAY_SPEEDS).toEqual([1, 3, 10]);
    expect(intervalMs(1)).toBe(700);
    expect(intervalMs(3)).toBeCloseTo(700 / 3, 6);
    expect(intervalMs(10)).toBe(70);

    const bars = makeBars(70);
    const sliced = replaySlice(bars, 61);
    expect(sliced).toHaveLength(61);
    expect(sliced[sliced.length - 1]).toEqual(bars[60]);
    expect(formatReplayUtc(Date.UTC(2026, 11, 13, 10, 15))).toBe("2026-12-13 10:15 UTC");
    expect(formatReplayPickTag(Date.UTC(2026, 11, 13, 10, 15))).toBe("Bắt đầu: 12-13 10:15");
    expect(formatReplayUtc(Date.UTC(2026, 11, 13, 10, 15), "Asia/Ho_Chi_Minh")).toBe("2026-12-13 17:15 UTC+7");
    expect(formatReplayPickTag(Date.UTC(2026, 11, 13, 10, 15), "Asia/Ho_Chi_Minh")).toBe("Bắt đầu: 12-13 17:15");
  });

  it("supports ChartEngine startPick, startReplay, step (never past n), back, exitReplay, and blocks live applyBar during replay", () => {
    vi.stubGlobal("window", {
      devicePixelRatio: 1,
      matchMedia: () => ({ matches: true }),
    });

    const bars = makeBars(65);
    const engine = new ChartEngine(mockCanvas(), {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
    });
    engine.setBars(bars);

    const compiled = compileScript('//@version=5\nstrategy("MA", overlay=true)\na = ta.sma(close, 2)\nplot(a)');
    expect(compiled.ok).toBe(true);
    if (compiled.ok) engine.setScript(compiled.program);

    engine.startPick();
    expect(engine.isPickingReplay()).toBe(true);

    // Clamps to [60, 63]
    expect(engine.startReplay(10)).toBe(true);
    expect(engine.isPickingReplay()).toBe(false);
    expect(engine.isReplaying()).toBe(true);
    expect(engine.getBars()).toHaveLength(61);
    // Script result must only see 61 bars, never 65
    expect(engine.getScriptResult()?.equity).toHaveLength(61);

    // Live bar arriving during replay must not mutate replay bars
    engine.applyBar({
      t: bars[64].t + 300_000,
      o: 9999,
      h: 9999,
      l: 9999,
      c: 9999,
      v: 500,
    });
    expect(engine.getBars()).toHaveLength(61);
    expect(engine.getBars().some((b) => b.c === 9999)).toBe(false);

    // Step through remaining 4 bars (61 -> 62 -> 63 -> 64 -> 65), then step does not exceed n
    expect(engine.step()).toBe("stepped");
    expect(engine.getBars()).toHaveLength(62);
    expect(engine.getScriptResult()?.equity).toHaveLength(62);

    expect(engine.step()).toBe("stepped");
    expect(engine.step()).toBe("stepped");
    expect(engine.step()).toBe("stepped");
    expect(engine.getBars()).toHaveLength(65);

    expect(engine.step()).toBe("ended");
    expect(engine.getBars()).toHaveLength(65);

    // Back returns to startIndex + 1 = 61 bars
    expect(engine.back()).toBe(true);
    expect(engine.getBars()).toHaveLength(61);
    expect(engine.getScriptResult()?.equity).toHaveLength(61);

    // Exit restores full bars (or fresh live bars if passed)
    const freshLive = [...bars, { t: bars[64].t + 300_000, o: 3130, h: 3135, l: 3128, c: 3132, v: 900 }];
    expect(engine.exitReplay(freshLive)).toBe(true);
    expect(engine.isReplaying()).toBe(false);
    expect(engine.getBars()).toHaveLength(66);
    expect(engine.getBars()[65].c).toBe(3132);
    expect(engine.getScriptResult()?.equity).toHaveLength(66);

    // Insufficient candles (< 62) -> startReplay returns false without corrupting data
    engine.setBars(makeBars(50));
    expect(engine.startReplay(10)).toBe(false);
    expect(engine.isReplaying()).toBe(false);
    expect(engine.getBars()).toHaveLength(50);

    // step() when replay is inactive returns "inactive" and does not alter bars
    expect(engine.step()).toBe("inactive");
    expect(engine.getBars()).toHaveLength(50);

    // stepReplayAction only advances visibleCount on "stepped", stopping timer otherwise
    expect(stepReplayAction("stepped")).toEqual({ advance: true, stopTimer: false, notifyEnded: false });
    expect(stepReplayAction("ended")).toEqual({ advance: false, stopTimer: true, notifyEnded: true });
    expect(stepReplayAction("inactive")).toEqual({ advance: false, stopTimer: true, notifyEnded: false });
    expect(stepReplayAction(undefined)).toEqual({ advance: false, stopTimer: true, notifyEnded: false });

    engine.destroy();
  });

  it("renders ReplayBar with prototype labels, aria-labels, speed aria-pressed, and hidden attribute", () => {
    const pausedHtml = renderToStaticMarkup(
      createElement(ReplayBar, {
        open: true,
        playing: false,
        speed: 3,
        currentDateUtc: "2026-12-13 10:15 UTC",
        onBack: () => {},
        onTogglePlay: () => {},
        onStep: () => {},
        onSpeedChange: () => {},
        onExit: () => {},
      }),
    );
    expect(pausedHtml).toContain('aria-label="Điều khiển replay"');
    expect(pausedHtml).toContain('aria-label="Về điểm bắt đầu"');
    expect(pausedHtml).toContain('aria-label="Phát"');
    expect(pausedHtml).toContain('aria-label="Bước tới một nến"');
    expect(pausedHtml).toContain('data-rp-speed="3" aria-pressed="true"');
    expect(pausedHtml).toContain("2026-12-13 10:15 UTC");
    expect(pausedHtml).toContain("Thoát replay");

    const playingHtml = renderToStaticMarkup(
      createElement(ReplayBar, {
        open: false,
        playing: true,
        speed: 10,
        currentDateUtc: "",
        onBack: () => {},
        onTogglePlay: () => {},
        onStep: () => {},
        onSpeedChange: () => {},
        onExit: () => {},
      }),
    );
    expect(playingHtml).toContain("hidden");
    expect(playingHtml).toContain('aria-label="Tạm dừng"');
    expect(playingHtml).toContain('data-rp-speed="10" aria-pressed="true"');
  });
});
