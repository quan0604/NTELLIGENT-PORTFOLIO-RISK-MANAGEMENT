import { afterEach, describe, expect, it, vi } from "vitest";
import {
  COLLAPSE_DOCK_THRESHOLD,
  DEFAULT_DOCK_HEIGHT,
  DEFAULT_SIDE_WIDTH,
  MAX_SIDE_WIDTH,
  MIN_CHART_HEIGHT,
  MIN_CHART_WIDTH,
  MIN_DOCK_HEIGHT,
  MIN_SIDE_WIDTH,
  clampDockHeight,
  clampSideWidth,
  loadDockHeight,
  loadSideWidth,
  resolveDockDrag,
  saveDockHeight,
  saveSideWidth,
} from "./layout-resize";

function createMemoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear() {
      store.clear();
    },
    getItem(key: string) {
      return store.has(key) ? store.get(key)! : null;
    },
    key(index: number) {
      return Array.from(store.keys())[index] ?? null;
    },
    removeItem(key: string) {
      store.delete(key);
    },
    setItem(key: string, value: string) {
      store.set(key, String(value));
    },
  };
}

describe("layout-resize", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("exports exact layout dimension constants", () => {
    expect(DEFAULT_DOCK_HEIGHT).toBe(240);
    expect(MIN_DOCK_HEIGHT).toBe(120);
    expect(COLLAPSE_DOCK_THRESHOLD).toBe(84);
    expect(MIN_CHART_HEIGHT).toBe(180);
    expect(DEFAULT_SIDE_WIDTH).toBe(340);
    expect(MIN_SIDE_WIDTH).toBe(260);
    expect(MAX_SIDE_WIDTH).toBe(560);
    expect(MIN_CHART_WIDTH).toBe(360);
  });

  it("clamps dock height so chart retains at least MIN_CHART_HEIGHT plus 40px header", () => {
    // 700 - 180 - 40 = 480 max dock height
    expect(clampDockHeight(600, 700)).toBe(480);
    expect(clampDockHeight(50, 700)).toBe(MIN_DOCK_HEIGHT);
    expect(clampDockHeight(240, 700)).toBe(240);
    // Tiny viewport falls back safely to MIN_DOCK_HEIGHT
    expect(clampDockHeight(300, 200)).toBe(MIN_DOCK_HEIGHT);
    expect(clampDockHeight(Number.NaN, 700)).toBe(DEFAULT_DOCK_HEIGHT);
  });

  it("resolves dock drag upward and collapses when dragged below threshold", () => {
    // Dragging down by +180px: 240 - 180 = 60 < 84 -> collapse, keep fallback height
    expect(resolveDockDrag(240, 180, 800)).toEqual({
      collapsed: true,
      height: DEFAULT_DOCK_HEIGHT,
    });
    // Dragging down to exactly 84px does not collapse; clamps to MIN_DOCK_HEIGHT
    expect(resolveDockDrag(240, 156, 800)).toEqual({
      collapsed: false,
      height: MIN_DOCK_HEIGHT,
    });
    // Dragging up by -100px: 240 - (-100) = 340
    expect(resolveDockDrag(240, -100, 800)).toEqual({
      collapsed: false,
      height: 340,
    });
    // Dragging up past viewport limit clamps safely
    expect(resolveDockDrag(240, -900, 700)).toEqual({
      collapsed: false,
      height: 480,
    });
  });

  it("clamps side panel width leaving rail (48px) and MIN_CHART_WIDTH", () => {
    // 1200 - 48 - 360 = 792 > MAX_SIDE_WIDTH (560) -> 560
    expect(clampSideWidth(900, 1200)).toBe(MAX_SIDE_WIDTH);
    // 800 - 48 - 360 = 392 < MAX_SIDE_WIDTH (560) -> 392
    expect(clampSideWidth(500, 800)).toBe(392);
    expect(clampSideWidth(100, 1200)).toBe(MIN_SIDE_WIDTH);
    expect(clampSideWidth(340, 1200)).toBe(340);
    // Narrow container keeps MIN_SIDE_WIDTH floor
    expect(clampSideWidth(400, 500)).toBe(MIN_SIDE_WIDTH);
    expect(clampSideWidth(Number.NaN, 1200)).toBe(DEFAULT_SIDE_WIDTH);
  });

  it("persists and recovers safely from corrupted or blocked localStorage", () => {
    const storage = createMemoryStorage();
    vi.stubGlobal("localStorage", storage);

    expect(loadDockHeight()).toBe(DEFAULT_DOCK_HEIGHT);
    expect(loadSideWidth()).toBe(DEFAULT_SIDE_WIDTH);

    saveDockHeight(320.4);
    saveSideWidth(410.8);
    expect(storage.getItem("v3-ws-dock-h")).toBe("320");
    expect(storage.getItem("v3-ws-side-w")).toBe("411");
    expect(loadDockHeight()).toBe(320);
    expect(loadSideWidth()).toBe(411);

    storage.setItem("v3-ws-dock-h", "NaN");
    storage.setItem("v3-ws-side-w", "-99");
    expect(loadDockHeight()).toBe(DEFAULT_DOCK_HEIGHT);
    expect(loadSideWidth()).toBe(DEFAULT_SIDE_WIDTH);

    storage.setItem("v3-ws-dock-h", "-500");
    storage.setItem("v3-ws-side-w", "99999");
    expect(loadDockHeight()).toBe(DEFAULT_DOCK_HEIGHT);
    expect(loadSideWidth()).toBe(MAX_SIDE_WIDTH);

    const blockedStorage = {
      getItem() {
        throw new Error("SecurityError");
      },
      setItem() {
        throw new Error("QuotaExceededError");
      },
    };
    vi.stubGlobal("localStorage", blockedStorage);

    expect(loadDockHeight()).toBe(DEFAULT_DOCK_HEIGHT);
    expect(loadSideWidth()).toBe(DEFAULT_SIDE_WIDTH);
    expect(() => saveDockHeight(300)).not.toThrow();
    expect(() => saveSideWidth(380)).not.toThrow();
  });
});
