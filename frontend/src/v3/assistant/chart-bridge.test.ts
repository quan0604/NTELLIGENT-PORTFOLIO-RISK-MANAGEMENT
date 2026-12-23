import { describe, expect, it } from "vitest";
import type { ActiveIndicator } from "../chart/indicators";
import {
  applyIndicatorAction,
  applyPriceActionCommand,
  resolvePendingChartCommand,
} from "./chart-bridge";

describe("applyIndicatorAction", () => {
  it("enables idempotently, disables active indicators, and toggles cleanly", () => {
    const start: ActiveIndicator[] = [{ t: "sma20" }];
    const enabled = applyIndicatorAction(start, "enable", ["sma20", "bb"]);
    expect(enabled.next.map((i) => i.t)).toEqual(["sma20", "bb"]);
    expect(enabled.limitBlocked).toEqual([]);

    const disabled = applyIndicatorAction(enabled.next, "disable", ["sma20", "rsi"]);
    expect(disabled.next.map((i) => i.t)).toEqual(["bb"]);

    const toggled = applyIndicatorAction(disabled.next, "toggle", ["bb", "ema20"]);
    expect(toggled.next.map((i) => i.t)).toEqual(["ema20"]);
  });

  it("ignores unknown indicator ids instead of throwing", () => {
    const start: ActiveIndicator[] = [{ t: "sma20" }];
    const res = applyIndicatorAction(start, "enable", ["bogus_ind" as unknown as "rsi", "bb"]);
    expect(res.next.map((i) => i.t)).toEqual(["sma20", "bb"]);
    expect(res.limitBlocked).toEqual([]);
  });

  it("respects MAX_SUBPANES = 2 and reports blocked sub-pane indicators", () => {
    const twoSubs: ActiveIndicator[] = [{ t: "rsi" }, { t: "macd" }];
    const res = applyIndicatorAction(twoSubs, "enable", ["stoch"]);
    expect(res.next.map((i) => i.t)).toEqual(["rsi", "macd"]);
    expect(res.limitBlocked).toEqual(["stoch"]);
  });
});

describe("applyPriceActionCommand", () => {
  it("enables, disables, and toggles fvg/orderBlock/liquidity without mutating input", () => {
    const initial = { fvg: false, orderBlock: false, liquidity: false };
    const enabled = applyPriceActionCommand(initial, "enable", ["fvg", "orderBlock"]);
    expect(enabled).toEqual({ fvg: true, orderBlock: true, liquidity: false });
    expect(initial).toEqual({ fvg: false, orderBlock: false, liquidity: false });

    const toggled = applyPriceActionCommand(enabled, "toggle", ["fvg", "liquidity"]);
    expect(toggled).toEqual({ fvg: false, orderBlock: true, liquidity: true });

    const disabled = applyPriceActionCommand(toggled, "disable", ["orderBlock"]);
    expect(disabled).toEqual({ fvg: false, orderBlock: false, liquidity: true });
  });
});

describe("resolvePendingChartCommand", () => {
  it("runs non-bar commands immediately", () => {
    const state = { activeSymbol: "BTCUSDT", chartReady: false, hasBars: false, chartError: false };
    expect(resolvePendingChartCommand({ id: 1, command: { kind: "indicator", action: "enable", indicators: ["rsi"] } }, state)).toBe("run");
    expect(resolvePendingChartCommand({ id: 2, command: { kind: "price_action", action: "enable", features: ["fvg"] } }, state)).toBe("run");
    expect(resolvePendingChartCommand({ id: 3, command: { kind: "open_dock", tab: "ed" } }, state)).toBe("run");
    expect(resolvePendingChartCommand({ id: 4, command: { kind: "refresh_alerts" } }, state)).toBe("run");
    expect(resolvePendingChartCommand({ id: 5, command: { kind: "view", chart_type: "line" } }, state)).toBe("run");
  });

  it("waits for target symbol and candle readiness on draw_horizontal and drops on error", () => {
    const cmd = { id: 10, command: { kind: "draw_horizontal" as const, price: 65000, targetSymbol: "VNM" } };
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "BTCUSDT", chartReady: true, hasBars: true, chartError: false })).toBe("wait");
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "VNM", chartReady: false, hasBars: false, chartError: false })).toBe("wait");
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "vnm", chartReady: true, hasBars: true, chartError: false })).toBe("run");
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "VNM", chartReady: false, hasBars: false, chartError: true })).toBe("drop_error");
  });

  it("waits for target symbol when view command has reset_view true", () => {
    const cmd = { id: 12, command: { kind: "view" as const, symbol: "VNM", reset_view: true } };
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "BTCUSDT", chartReady: true, hasBars: true, chartError: false })).toBe("wait");
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "VNM", chartReady: true, hasBars: true, chartError: false })).toBe("run");
  });

  it("waits for candle readiness on open_replay and drops on error", () => {
    const cmd = { id: 11, command: { kind: "open_replay" as const } };
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "VNM", chartReady: false, hasBars: false, chartError: false })).toBe("wait");
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "VNM", chartReady: true, hasBars: true, chartError: false })).toBe("run");
    expect(resolvePendingChartCommand(cmd, { activeSymbol: "VNM", chartReady: false, hasBars: false, chartError: true })).toBe("drop_error");
  });
});
