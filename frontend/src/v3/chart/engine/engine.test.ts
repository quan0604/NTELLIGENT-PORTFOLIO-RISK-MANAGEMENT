import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it, vi } from "vitest";

const enginePath = fileURLToPath(new URL("./ChartEngine.ts", import.meta.url));

function makeMockCanvas() {
  const listeners = new Map<string, Set<EventListener>>();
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
    measureText: vi.fn((text: string) => ({ width: text.length * 7 })),
    strokeStyle: "",
    fillStyle: "",
    lineWidth: 1,
    globalAlpha: 1,
    font: "",
    textBaseline: "alphabetic",
    textAlign: "left",
  };
  const parent = {
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 900, height: 500 }),
    addEventListener: (type: string, fn: EventListener) => {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type)!.add(fn);
    },
    removeEventListener: (type: string, fn: EventListener) => {
      listeners.get(type)?.delete(fn);
    },
    setPointerCapture: vi.fn(),
    style: { cursor: "" },
  };
  const canvas = {
    getContext: () => ctx,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 900, height: 500 }),
    parentElement: parent,
    width: 0,
    height: 0,
    style: { width: "", height: "" },
    addEventListener: parent.addEventListener,
    removeEventListener: parent.removeEventListener,
  };
  return { canvas, parent, listeners, ctx };
}

describe("v3 ChartEngine", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("anchors wheel zoom, pans both axes, scales and resets the price axis, and preserves history on append", async () => {
    vi.stubGlobal("window", { devicePixelRatio: 2, matchMedia: () => ({ matches: true }) });
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "#ffffff" }));
    const { ChartEngine } = await import("./ChartEngine");
    const { visibleRange, xToIndex, MIN_BW, MAX_BW } = await import("./scales");
    const { canvas, listeners } = makeMockCanvas();
    const onContextMenu = vi.fn();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "EURUSD", sourceLabel: "Test", priceDigits: 5, intervalMs: 60_000, onContextMenu,
    });
    const bars = Array.from({ length: 500 }, (_, i) => ({
      t: i * 60_000, o: 1 + i / 10000, h: 1.0003 + i / 10000,
      l: 0.9998 + i / 10000, c: 1.0001 + i / 10000, v: 10,
    }));
    engine.setBars(bars);
    const fire = (type: string, event: object) => Array.from(listeners.get(type) ?? [])[0](event as Event);
    const pointer = (x: number, y: number) => ({ target: canvas, button: 0, pointerId: 1, clientX: x, clientY: y });
    const wheel = (deltaY: number) => fire("wheel", {
      target: canvas, deltaY, deltaMode: 0, clientX: 350, clientY: 200, preventDefault: vi.fn(),
    });
    fire("pointerdown", pointer(300, 200));
    fire("pointermove", pointer(390, 220));
    fire("pointerup", pointer(390, 220));
    const indexAt = (x: number) => {
      const v = engine.getViewState();
      return xToIndex(x, visibleRange(engine.getBars().length, 900, v.barWidth, v.offset), v.barWidth);
    };
    const anchor = indexAt(350);
    wheel(-80);
    expect(indexAt(350)).toBeCloseTo(anchor, 7);
    for (let i = 0; i < 100; i++) wheel(-100);
    expect(engine.getViewState().barWidth).toBe(MAX_BW);
    expect(indexAt(350)).toBeCloseTo(anchor, 7);
    for (let i = 0; i < 150; i++) wheel(100);
    expect(engine.getViewState().barWidth).toBe(MIN_BW);
    engine.resetPriceScale();
    const before = engine.priceAt(200)!;
    fire("pointerdown", pointer(860, 200));
    fire("pointermove", pointer(860, 235));
    fire("pointercancel", pointer(860, 235));
    expect(engine.priceAt(200)).not.toBeCloseTo(before, 7);
    fire("dblclick", { ...pointer(860, 200), preventDefault: vi.fn() });
    expect(engine.priceAt(200)).toBeCloseTo(before, 8);
    fire("contextmenu", { ...pointer(860, 200), preventDefault: vi.fn() });
    expect(onContextMenu.mock.calls[0][3]).toBe(true);
    const beforeOutsideDrag = engine.getViewState().offset;
    fire("pointerdown", pointer(300, 100));
    fire("pointermove", pointer(340, 100));
    fire("pointerup", pointer(940, 100));
    expect(engine.getViewState().offset).toBeGreaterThan(beforeOutsideDrag);
    for (let i = 0; i < 20; i++) engine.handleKey("ArrowLeft");
    const oldOffset = engine.getViewState().offset;
    const oldIndex = indexAt(350);
    engine.applyBar({ ...bars[499], t: 500 * 60_000 });
    expect(engine.getViewState().offset).toBeCloseTo(oldOffset + 1);
    expect(indexAt(350)).toBeCloseTo(oldIndex, 7);
    engine.destroy();
  });

  it("keeps drawing drags separate from chart panning and ends them on cancellation", async () => {
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: () => ({ matches: true }) });
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "#ffffff" }));
    const { ChartEngine } = await import("./ChartEngine");
    const { canvas, listeners } = makeMockCanvas();
    const changed = vi.fn();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "EURUSD", sourceLabel: "Test", priceDigits: 5, intervalMs: 60_000, onDrawingsChange: changed,
    });
    engine.setBars(Array.from({ length: 100 }, (_, i) => ({
      t: i * 60_000, o: 1, h: 1.01, l: 0.99, c: 1, v: 1,
    })));
    const fire = (type: string, x: number, y: number) => Array.from(listeners.get(type) ?? [])[0]({
      target: canvas, button: 0, pointerId: 1, clientX: x, clientY: y,
    } as unknown as Event);
    engine.setDrawingTool("horizontal");
    fire("pointerdown", 350, 200);
    fire("pointerup", 350, 200);
    expect(changed).toHaveBeenCalledTimes(1);
    const offset = engine.getViewState().offset;
    fire("pointerdown", 350, 200);
    fire("pointermove", 390, 230);
    fire("pointercancel", 390, 230);
    expect(changed).toHaveBeenCalledTimes(2);
    expect(engine.getViewState().offset).toBe(offset);
    fire("pointerdown", 300, 100);
    fire("pointermove", 320, 100);
    fire("pointerup", 320, 100);
    expect(engine.getViewState().offset).toBeGreaterThan(offset);
    engine.destroy();
  });

  it("does not publish a stale tool when drawing data is synchronized", async () => {
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = vi.fn();
    });
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: () => ({ matches: true }) });
    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas } = makeMockCanvas();
    const onDrawingStateChange = vi.fn();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "XAUUSD", sourceLabel: "Mô phỏng", priceDigits: 2, intervalMs: 60_000,
      onDrawingStateChange,
    });

    // A tool selection can be queued in React while a GET/PUT updates drawings.
    engine.setDrawings([]);
    expect(onDrawingStateChange.mock.calls[0]?.[0]).not.toHaveProperty("tool");
    engine.setDrawingTool("horizontal");
    expect(onDrawingStateChange).toHaveBeenLastCalledWith(expect.objectContaining({ tool: "horizontal" }));
    engine.destroy();
  });

  it("handles applyBar (same t, newer t, older t), empty/short bars, keyboard pan/zoom, and destroy cleanup", async () => {
    expect(existsSync(enginePath), "implement ChartEngine.ts").toBe(true);
    if (!existsSync(enginePath)) return;

    const disconnect = vi.fn();
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = disconnect;
    });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 42));
    const cancelRaf = vi.fn();
    vi.stubGlobal("cancelAnimationFrame", cancelRaf);
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", {
      devicePixelRatio: 1,
      matchMedia: vi.fn(() => ({ matches: true })),
    });

    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas, listeners } = makeMockCanvas();

    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "BTCUSDT",
      sourceLabel: "Trực tiếp · Binance",
      priceDigits: 2,
      intervalMs: 60_000,
    });

    // Empty and single-bar safety
    engine.setBars([]);
    engine.setBars([{ t: 1_000, o: 100, h: 105, l: 95, c: 102, v: 10 }]);
    expect(engine.getBars()).toHaveLength(1);

    // Same timestamp replaces last bar
    engine.applyBar({ t: 1_000, o: 100, h: 108, l: 95, c: 107, v: 15 });
    expect(engine.getBars()).toHaveLength(1);
    expect(engine.getBars()[0].c).toBe(107);

    // Newer timestamp appends
    engine.applyBar({ t: 61_000, o: 107, h: 110, l: 106, c: 109, v: 20 });
    expect(engine.getBars()).toHaveLength(2);

    // Older timestamp is ignored
    engine.applyBar({ t: 500, o: 50, h: 55, l: 45, c: 50, v: 5 });
    expect(engine.getBars()).toHaveLength(2);
    expect(engine.getBars()[1].t).toBe(61_000);

    // Keyboard pan & zoom (needs >= 20 bars so max offset > 0)
    engine.setBars(
      Array.from({ length: 30 }, (_, i) => ({
        t: (i + 1) * 60_000,
        o: 100 + i,
        h: 105 + i,
        l: 95 + i,
        c: 102 + i,
        v: 10,
      })),
    );
    const beforeOffset = engine.getViewState().offset;
    engine.handleKey("ArrowLeft");
    expect(engine.getViewState().offset).toBeGreaterThan(beforeOffset);
    const beforeBw = engine.getViewState().barWidthTarget;
    engine.handleKey("+");
    expect(engine.getViewState().barWidthTarget).toBeGreaterThan(beforeBw);
    engine.resetView();
    expect(engine.getViewState()).toEqual({ offset: 0, barWidth: 9, barWidthTarget: 9 });

    // Cleanup removes listeners, disconnects ResizeObserver, cancels RAF
    engine.destroy();
    expect(disconnect).toHaveBeenCalledTimes(1);
    for (const set of listeners.values()) {
      expect(set.size).toBe(0);
    }
  });

  it("finalizes previous bar priceT animation when a newer bar arrives before animation finishes", async () => {
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = vi.fn();
    });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 99));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", {
      devicePixelRatio: 1,
      matchMedia: vi.fn(() => ({ matches: false })),
    });

    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas } = makeMockCanvas();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "BTCUSDT",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 60_000,
    });

    const barA = { t: 1_000, o: 95, h: 100, l: 94, c: 99, v: 5 };
    const barB = { t: 2_000, o: 100, h: 105, l: 98, c: 101, v: 10 };
    const barBNew = { t: 2_000, o: 100, h: 112, l: 98, c: 110, v: 20 };
    const barC = { t: 3_000, o: 110, h: 115, l: 109, c: 114, v: 12 };

    engine.setBars([barA, barB]);
    // Cập nhật B khi animation chưa kịp chạy frame nào (priceT = 110, barB.c vẫn là 101)
    engine.applyBar(barBNew);
    // Nến C mới đến ngay trong lúc animation của B chưa xong -> B phải chốt c = 110
    engine.applyBar(barC);

    const bars = engine.getBars();
    expect(bars).toHaveLength(3);
    expect(bars[1]).toEqual(barBNew);
    expect(bars[2]).toEqual(barC);
    engine.destroy();
  });

  it("updates high/low when narrowed with animation active and prevents tween frames from corrupting high/low", async () => {
    const rafQueue: FrameRequestCallback[] = [];
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = vi.fn();
    });
    vi.stubGlobal("requestAnimationFrame", vi.fn((cb: FrameRequestCallback) => {
      rafQueue.push(cb);
      return rafQueue.length;
    }));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", {
      devicePixelRatio: 1,
      matchMedia: vi.fn(() => ({ matches: false })),
    });

    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas } = makeMockCanvas();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 60_000,
    });

    // Bắt đầu từ nến có close=125, sau đó điều chỉnh thu hẹp high=110, low=90, close=105
    engine.setBars([{ t: 100_000, o: 100, h: 125, l: 80, c: 125, v: 50 }]);
    const narrowed = { t: 100_000, o: 100, h: 110, l: 90, c: 105, v: 65 };
    engine.applyBar(narrowed);

    // Chạy hết các frame animation
    let safety = 0;
    while (rafQueue.length > 0 && safety < 200) {
      const cb = rafQueue.shift()!;
      cb(performance.now());
      safety += 1;
    }

    expect(engine.getBars()).toEqual([narrowed]);

    // Kiểm tra thêm ca mở rộng bình thường (high tăng, low giảm)
    const expanded = { t: 100_000, o: 100, h: 130, l: 75, c: 128, v: 80 };
    engine.applyBar(expanded);
    safety = 0;
    while (rafQueue.length > 0 && safety < 200) {
      const cb = rafQueue.shift()!;
      cb(performance.now());
      safety += 1;
    }
    expect(engine.getBars()).toEqual([expanded]);
    engine.destroy();
  });

  it("computes real cursor price on contextmenu (never placeholder 0) after resize, zoom, and pan, and draws alert levels", async () => {
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = vi.fn();
    });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", {
      devicePixelRatio: 2,
      matchMedia: vi.fn(() => ({ matches: true })),
    });

    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas, listeners, ctx } = makeMockCanvas();
    const onContextMenu = vi.fn();

    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
      onContextMenu,
    });

    const bars = Array.from({ length: 40 }, (_, i) => ({
      t: (i + 1) * 300_000,
      o: 3000 + i * 2,
      h: 3010 + i * 2,
      l: 2990 + i * 2,
      c: 3005 + i * 2,
      v: 100,
    }));
    engine.setBars(bars);

    // Zoom & pan
    engine.handleKey("+");
    engine.handleKey("ArrowLeft");

    const contextListeners = Array.from(listeners.get("contextmenu") ?? []);
    expect(contextListeners.length).toBe(1);

    // Trigger contextmenu in upper half of canvas (CSS px, even with devicePixelRatio=2)
    contextListeners[0]({
      preventDefault: vi.fn(),
      clientX: 300,
      clientY: 120,
    } as unknown as MouseEvent);

    expect(onContextMenu).toHaveBeenCalledTimes(1);
    const [, , price, onAxis] = onContextMenu.mock.calls[0];
    expect(typeof price).toBe("number");
    expect(price).not.toBe(0);
    expect(price).toBeGreaterThan(2900);
    expect(price).toBeLessThan(3200);
    expect(onAxis).toBe(false);

    // Price on axis check
    contextListeners[0]({
      preventDefault: vi.fn(),
      clientX: 860,
      clientY: 120,
    } as unknown as MouseEvent);
    expect(onContextMenu.mock.calls[1][3]).toBe(true);

    // setAlerts triggers draw with dashed warning line and tag
    ctx.setLineDash.mockClear();
    ctx.fillText.mockClear();
    engine.setAlerts([3040]);
    expect(ctx.setLineDash).toHaveBeenCalledWith([4, 4]);
    expect(ctx.fillText).toHaveBeenCalledWith(expect.stringContaining("3.040,00"), expect.any(Number), expect.any(Number));

    // Adding 2 subpanes (RSI + MACD) shrinks main pane height (mh) and adjusts priceAt/contextmenu coordinates
    const priceNoSub = engine.priceAt(250);
    engine.setIndicators([{ t: "rsi" }, { t: "macd" }]);
    const priceWith2Subs = engine.priceAt(250);
    expect(priceNoSub).not.toBeNull();
    expect(priceWith2Subs).not.toBeNull();
    expect(priceWith2Subs).not.toBe(priceNoSub);

    // Removing subpanes restores coordinate mapping
    engine.setIndicators([]);
    expect(engine.priceAt(250)).toBe(priceNoSub);

    engine.destroy();
  });

  it("maps pointer, crosshair, replay pick, contextmenu, and drawing coordinates when CSS box shrinks before ResizeObserver", async () => {
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = vi.fn();
    });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", {
      devicePixelRatio: 1,
      matchMedia: vi.fn(() => ({ matches: true })),
    });

    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas, listeners, ctx } = makeMockCanvas();
    let displayWidth = 900;
    let displayHeight = 500;
    canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: displayWidth, height: displayHeight });

    const onContextMenu = vi.fn();
    const onPickReplay = vi.fn();
    const onDrawingsChange = vi.fn();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
      onContextMenu,
      onPickReplay,
      onDrawingsChange,
    });

    const bars = Array.from({ length: 80 }, (_, i) => ({
      t: (i + 1) * 300_000,
      o: 3000 + i * 2,
      h: 3010 + i * 2,
      l: 2990 + i * 2,
      c: 3005 + i * 2,
      v: 100,
    }));
    engine.setBars(bars);

    // Shrink displayed CSS box without calling size() (simulating pending ResizeObserver).
    displayWidth = 375;
    displayHeight = 474;

    // 1. Pointer move at display (375 * 0.55, 474 * 0.35) must draw crosshair at engine (900 * 0.55, 500 * 0.35).
    ctx.moveTo.mockClear();
    const moveListener = Array.from(listeners.get("pointermove") ?? [])[0];
    moveListener({ clientX: 375 * 0.55, clientY: 474 * 0.35 } as unknown as PointerEvent);
    const vCrosshair = ctx.moveTo.mock.calls.find((c) => c[1] === 0 && Math.abs(c[0] - (900 * 0.55 + 0.5)) < 1e-6);
    const hCrosshair = ctx.moveTo.mock.calls.find((c) => c[0] === 0 && Math.abs(c[1] - (500 * 0.35 + 0.5)) < 1e-6);
    expect(vCrosshair).toBeDefined();
    expect(hCrosshair).toBeDefined();

    // 2. Context menu on displayed price axis (375 * 0.96, 474 * 0.35) must detect onAxis=true and matching price.
    const contextListener = Array.from(listeners.get("contextmenu") ?? [])[0];
    contextListener({
      preventDefault: vi.fn(),
      clientX: 375 * 0.96,
      clientY: 474 * 0.35,
    } as unknown as MouseEvent);
    expect(onContextMenu).toHaveBeenCalledTimes(1);
    expect(onContextMenu.mock.calls[0][2]).toBeCloseTo(engine.priceAt(500 * 0.35)!, 6);
    expect(onContextMenu.mock.calls[0][3]).toBe(true);

    // 3. Replay pick at displayed X (375 * 0.8) must pick the same bar as engine X (900 * 0.8).
    engine.startPick();
    const downListener = Array.from(listeners.get("pointerdown") ?? [])[0];
    downListener({ button: 0, target: canvas, clientX: 375 * 0.8, clientY: 474 * 0.4, pointerId: 1 } as unknown as PointerEvent);
    const pickedShrunk = onPickReplay.mock.calls[0][0];

    displayWidth = 900;
    displayHeight = 500;
    downListener({ button: 0, target: canvas, clientX: 900 * 0.8, clientY: 500 * 0.4, pointerId: 1 } as unknown as PointerEvent);
    const pickedNormal = onPickReplay.mock.calls[1][0];
    expect(pickedShrunk).toBe(pickedNormal);

    // 4. Horizontal line drawing at shrunk display Y (474 * 0.4) must record price at engine Y (500 * 0.4).
    engine.cancelPick();
    displayWidth = 375;
    displayHeight = 474;
    engine.setDrawingTool("horizontal");
    downListener({ button: 0, target: canvas, clientX: 375 * 0.4, clientY: 474 * 0.4, pointerId: 2 } as unknown as PointerEvent);
    expect(onDrawingsChange).toHaveBeenCalledTimes(1);
    const hline = onDrawingsChange.mock.calls[0][0][0];
    expect(hline.tool).toBe("horizontal");
    expect(hline.points[0].p).toBeCloseTo(engine.priceAt(500 * 0.4)!, 6);

    engine.destroy();
  });

  it("keeps pan offset continuous when size() syncs mid-drag", async () => {
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      disconnect = vi.fn();
    });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", {
      devicePixelRatio: 1,
      matchMedia: vi.fn(() => ({ matches: true })),
    });

    const { ChartEngine } = await vi.importActual<typeof import("./ChartEngine")>("./ChartEngine");
    const { canvas, parent, listeners } = makeMockCanvas();
    let displayWidth = 900;
    let displayHeight = 500;
    canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: displayWidth, height: displayHeight });
    parent.getBoundingClientRect = () => ({ left: 0, top: 0, width: displayWidth, height: displayHeight });

    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
    });

    const bars = Array.from({ length: 80 }, (_, i) => ({
      t: (i + 1) * 300_000,
      o: 3000 + i * 2,
      h: 3010 + i * 2,
      l: 2990 + i * 2,
      c: 3005 + i * 2,
      v: 100,
    }));
    engine.setBars(bars);

    // Shrink CSS display box before ResizeObserver runs size().
    displayWidth = 640;
    displayHeight = 554;

    const downListener = Array.from(listeners.get("pointerdown") ?? [])[0];
    const moveListener = Array.from(listeners.get("pointermove") ?? [])[0];
    const upListener = Array.from(listeners.get("pointerup") ?? [])[0];

    downListener({ button: 0, target: canvas, clientX: 288, clientY: 220, pointerId: 1 } as unknown as PointerEvent);
    moveListener({ clientX: 348, clientY: 220 } as unknown as PointerEvent);
    const offsetBeforeSync = engine.getViewState().offset;
    const bw = engine.getViewState().barWidth;
    expect(offsetBeforeSync).toBeCloseTo((60 * (900 / 640)) / bw, 6);

    // Sync logical size while drag is still active.
    engine.size();
    moveListener({ clientX: 349, clientY: 220 } as unknown as PointerEvent);
    const offsetAfterMove = engine.getViewState().offset;
    upListener({} as unknown as PointerEvent);

    expect(offsetAfterMove).toBeCloseTo(offsetBeforeSync + 1 / bw, 6);
    engine.destroy();
  });

  it("draws the crosshair time pill on the bottom time axis when hovering a candle", async () => {
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "#ffffff" }));
    const { drawChart } = await import("./draw");
    const { ctx } = makeMockCanvas();
    const bars = [
      { t: Date.UTC(2026, 8, 28, 0, 0), o: 100, h: 105, l: 99, c: 103, v: 20 },
      { t: Date.UTC(2026, 8, 29, 0, 0), o: 103, h: 108, l: 102, c: 106, v: 25 },
    ];
    drawChart(ctx as unknown as CanvasRenderingContext2D, {
      bars,
      width: 900,
      height: 500,
      barWidth: 12,
      offset: 0,
      chartType: "candle",
      priceDigits: 2,
      intervalMs: 86_400_000,
      mouse: { x: 808, y: 200 },
    });
    const drawnTexts = ctx.fillText.mock.calls.map((call) => String(call[0]));
    expect(drawnTexts).toContain("T2 28 Th9 '26");
  });

  it("supports zoomBy(factor) clamped to [MIN_BW, MAX_BW] and scrollToLatest()", async () => {
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: () => ({ matches: true }) });
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "#ffffff" }));
    const { ChartEngine } = await import("./ChartEngine");
    const { DEFAULT_BW, MIN_BW, MAX_BW } = await import("./scales");
    const { canvas } = makeMockCanvas();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "BTCUSDT", sourceLabel: "Test", priceDigits: 2, intervalMs: 60_000,
    });
    engine.setBars(Array.from({ length: 120 }, (_, i) => ({
      t: i * 60_000, o: 100 + i, h: 105 + i, l: 95 + i, c: 102 + i, v: 10,
    })));

    engine.zoomBy(1.25);
    expect(engine.getViewState().barWidthTarget).toBeCloseTo(DEFAULT_BW * 1.25, 6);
    expect(engine.getViewState().barWidth).toBeCloseTo(DEFAULT_BW * 1.25, 6);

    engine.zoomBy(0.8);
    expect(engine.getViewState().barWidthTarget).toBeCloseTo(DEFAULT_BW, 6);

    engine.zoomBy(1000);
    expect(engine.getViewState().barWidthTarget).toBe(MAX_BW);
    engine.zoomBy(0.0001);
    expect(engine.getViewState().barWidthTarget).toBe(MIN_BW);

    // Reset, pan left then scrollToLatest resets offset to 0
    engine.resetView();
    for (let i = 0; i < 6; i++) engine.handleKey("ArrowLeft");
    expect(engine.getViewState().offset).toBeGreaterThan(0);
    engine.scrollToLatest();
    expect(engine.getViewState().offset).toBe(0);

    engine.destroy();
  });

  it("supports 2-finger pinch-to-zoom, safe single-finger lift, and double-tap resetView()", async () => {
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: () => ({ matches: true }) });
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "#ffffff" }));
    const { ChartEngine } = await import("./ChartEngine");
    const { DEFAULT_BW } = await import("./scales");
    const { canvas, listeners } = makeMockCanvas();
    const engine = new ChartEngine(canvas as unknown as HTMLCanvasElement, {
      symbol: "BTCUSDT", sourceLabel: "Test", priceDigits: 2, intervalMs: 60_000,
    });
    engine.setBars(Array.from({ length: 120 }, (_, i) => ({
      t: i * 60_000, o: 100 + i, h: 105 + i, l: 95 + i, c: 102 + i, v: 10,
    })));
    const fire = (type: string, event: object) => Array.from(listeners.get(type) ?? [])[0](event as Event);
    const touch = (pointerId: number, x: number, y: number) => ({
      target: canvas, button: 0, pointerId, pointerType: "touch", clientX: x, clientY: y,
    });

    // Pinch out: 2 touches starting 100px apart, moving to 200px apart -> barWidth doubles
    fire("pointerdown", touch(10, 300, 200));
    fire("pointerdown", touch(11, 400, 200));
    fire("pointermove", touch(10, 250, 200));
    fire("pointermove", touch(11, 450, 200));
    const pinchedBw = engine.getViewState().barWidth;
    expect(pinchedBw).toBeCloseTo(DEFAULT_BW * 2, 5);

    // Lift finger 11: remaining finger 10 resets anchor cleanly (no jump on lift or tiny move)
    const offsetBeforeLift = engine.getViewState().offset;
    fire("pointerup", touch(11, 450, 200));
    expect(engine.getViewState().offset).toBeCloseTo(offsetBeforeLift, 6);
    fire("pointermove", touch(10, 252, 200));
    expect(Math.abs(engine.getViewState().offset - offsetBeforeLift)).toBeLessThan(1);
    fire("pointerup", touch(10, 252, 200));

    // Double-tap resets view when no drawing tool is active
    const nowSpy = vi.spyOn(Date, "now");
    nowSpy.mockReturnValue(1000);
    fire("pointerdown", touch(20, 400, 200));
    fire("pointerup", touch(20, 400, 200));
    nowSpy.mockReturnValue(1180);
    fire("pointerdown", touch(21, 405, 202));
    fire("pointerup", touch(21, 405, 202));
    expect(engine.getViewState()).toEqual({ offset: 0, barWidth: DEFAULT_BW, barWidthTarget: DEFAULT_BW });

    // Double-tap must NOT reset view while a drawing tool is active
    engine.zoomBy(1.5);
    const zoomedBw = engine.getViewState().barWidth;
    engine.setDrawingTool("horizontal");
    nowSpy.mockReturnValue(2000);
    fire("pointerdown", touch(22, 300, 200));
    fire("pointerup", touch(22, 300, 200));
    nowSpy.mockReturnValue(2150);
    fire("pointerdown", touch(23, 302, 201));
    fire("pointerup", touch(23, 302, 201));
    expect(engine.getViewState().barWidth).toBeCloseTo(zoomedBw, 5);

    nowSpy.mockRestore();
    engine.destroy();
  });
});
