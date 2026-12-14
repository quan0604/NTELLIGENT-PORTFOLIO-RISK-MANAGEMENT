import { describe, expect, it } from "vitest";
import {
  ANALYSIS_TABS,
  gaugeAngle,
  gaugeScoreFromCounts,
  nextTabByKey,
  rangePosition,
} from "./analysis-model";

describe("analysis-model", () => {
  it("clamps rangePosition strictly to [0, 100] and handles degenerate ranges", () => {
    expect(rangePosition(100, 200, 150)).toBe(50);
    expect(rangePosition(100, 200, 50)).toBe(0);
    expect(rangePosition(100, 200, 250)).toBe(100);
    expect(rangePosition(100, 100, 100)).toBe(50);
    expect(rangePosition(200, 100, 150)).toBe(50);
    expect(rangePosition(null, 200, 150)).toBe(0);
    expect(rangePosition(100, 200, Number.NaN)).toBe(0);
  });

  it("maps gaugeAngle(-1..1) to -90..90 degrees and clamps out-of-range scores", () => {
    expect(gaugeAngle(1)).toBe(90);
    expect(gaugeAngle(0)).toBe(0);
    expect(gaugeAngle(-1)).toBe(-90);
    expect(gaugeAngle(2.5)).toBe(90);
    expect(gaugeAngle(-3)).toBe(-90);
    expect(gaugeScoreFromCounts(8, 2, 0)).toBeCloseTo(0.8, 6);
    expect(gaugeScoreFromCounts(0, 0, 0)).toBe(0);
  });

  it("exposes 4 prototype tabs and cycles via ArrowRight / ArrowLeft", () => {
    expect(ANALYSIS_TABS.map((t) => t.id)).toEqual(["tq", "kt", "mv", "tt"]);
    expect(nextTabByKey("tq", "ArrowRight")).toBe("kt");
    expect(nextTabByKey("tt", "ArrowRight")).toBe("tq");
    expect(nextTabByKey("tq", "ArrowLeft")).toBe("tt");
    expect(nextTabByKey("mv", "ArrowLeft")).toBe("kt");
    expect(nextTabByKey("tq", "Enter")).toBeNull();
  });

  it("resolves live/simulated/stale/down badge and price without trusting metadata is_live", async () => {
    const mod = await import("./analysis-model") as Record<string, unknown>;
    const resolve = mod.resolveAnalysisPriceState as (args: {
      instrumentId: number;
      instrumentLast: string | null;
      instrumentChange: string | null;
      statsSource: string | null;
      liveQuote: { id: number; price: string; day_change_pct?: string | null; state: string; source: string } | null;
      quoteAt?: number | null;
      now?: number;
      streamStatus: string | null;
      connection: string;
    }) => { price: number | null; change: number | null; badgeText: string; badgeTone: string };

    expect(typeof resolve).toBe("function");

    // Wrong instrument quote ignored
    const wrongQuote = resolve({
      instrumentId: 5,
      instrumentLast: "3000.00",
      instrumentChange: "0.50",
      statsSource: "simulated",
      liveQuote: { id: 99, price: "99999.00", day_change_pct: "9.00", state: "live", source: "binance_spot" },
      streamStatus: null,
      connection: "open",
    });
    expect(wrongQuote.price).toBe(3000);
    expect(wrongQuote.badgeText).toBe("Mô phỏng");

    // Live quote overrides and marks live
    const live = resolve({
      instrumentId: 1,
      instrumentLast: "85000.00",
      instrumentChange: "1.00",
      statsSource: "binance_spot",
      liveQuote: { id: 1, price: "85123.45", day_change_pct: "1.25", state: "live", source: "binance_spot" },
      quoteAt: 1000,
      now: 2000,
      streamStatus: "live",
      connection: "open",
    });
    expect(live.price).toBe(85123.45);
    expect(live.badgeText).toContain("Trực tiếp");
    expect(live.badgeTone).toBe("up");

    // Stale/down states reflected cleanly
    const stale = resolve({
      instrumentId: 1,
      instrumentLast: "85000.00",
      instrumentChange: "1.00",
      statsSource: "binance_spot",
      liveQuote: { id: 1, price: "85000.00", state: "stale", source: "binance_spot" },
      streamStatus: "stale",
      connection: "open",
    });
    expect(stale.badgeTone).toBe("warn");

    const down = resolve({
      instrumentId: 1,
      instrumentLast: "85000.00",
      instrumentChange: "1.00",
      statsSource: "binance_spot",
      liveQuote: { id: 1, price: "85000.00", state: "down", source: "binance_spot" },
      streamStatus: "down",
      connection: "open",
    });
    expect(down.badgeTone).toBe("dn");
  });

  it("handles reconnecting, 20s stale timeout, and unknown source without defaulting to simulated (48-B1/B2)", async () => {
    const mod = await import("./analysis-model") as Record<string, unknown>;
    const resolve = mod.resolveAnalysisPriceState as (args: {
      instrumentId: number;
      instrumentLast: string | null;
      instrumentChange: string | null;
      statsSource: string | null;
      liveQuote: { id: number; price: string; day_change_pct?: string | null; state: string; source: string } | null;
      quoteAt?: number | null;
      now?: number;
      staleMs?: number;
      streamStatus: { mode: "live" | "simulated" | null; state: string; updated_at: number | null } | string | null;
      connection: string;
    }) => { price: number | null; change: number | null; badgeText: string; badgeTone: string; isLive: boolean; sourceLabel: string };

    // 48-B2: reconnecting overrides prior live quote
    const reconnecting = resolve({
      instrumentId: 1,
      instrumentLast: "85000.00",
      instrumentChange: "1.00",
      statsSource: "binance_spot",
      liveQuote: { id: 1, price: "85100.00", state: "live", source: "binance_spot" },
      quoteAt: 1000,
      now: 2000,
      streamStatus: { mode: "live", state: "live", updated_at: 1 },
      connection: "reconnecting",
    });
    expect(reconnecting.isLive).toBe(false);
    expect(reconnecting.badgeTone).toBe("warn");
    expect(reconnecting.badgeText).toBe("Đang nối lại…");
    expect(reconnecting.sourceLabel).toBe("binance_spot");

    // 48-B2: quote older than 20s becomes stale
    const expired = resolve({
      instrumentId: 1,
      instrumentLast: "85000.00",
      instrumentChange: "1.00",
      statsSource: "binance_spot",
      liveQuote: { id: 1, price: "85100.00", state: "live", source: "binance_spot" },
      quoteAt: 1000,
      now: 25_000,
      staleMs: 20_000,
      streamStatus: { mode: "live", state: "live", updated_at: 1 },
      connection: "open",
    });
    expect(expired.isLive).toBe(false);
    expect(expired.badgeTone).toBe("warn");

    // 48-B1: unknown source does not default to "Mô phỏng"
    const unknown = resolve({
      instrumentId: 1,
      instrumentLast: null,
      instrumentChange: null,
      statsSource: null,
      liveQuote: null,
      streamStatus: null,
      connection: "open",
    });
    expect(unknown.sourceLabel).toBe("Chưa xác định");
    expect(unknown.badgeText).not.toBe("Mô phỏng");
  });

  it("never reports live when quote timestamp is missing (48-B3)", async () => {
    const mod = await import("./analysis-model") as Record<string, unknown>;
    const resolve = mod.resolveAnalysisPriceState as (args: {
      instrumentId: number;
      instrumentLast: string | null;
      instrumentChange: string | null;
      statsSource: string | null;
      liveQuote: { id: number; price: string; day_change_pct?: string | null; state: string; source: string } | null;
      quoteAt?: number | null;
      now?: number;
      staleMs?: number;
      streamStatus: { mode: "live" | "simulated" | null; state: string; updated_at: number | null } | string | null;
      connection: string;
    }) => { isLive: boolean; badgeTone: string; badgeText: string };

    const missingTs = resolve({
      instrumentId: 1,
      instrumentLast: "85000.00",
      instrumentChange: "1.00",
      statsSource: "binance_spot",
      liveQuote: { id: 1, price: "85100.00", state: "live", source: "binance_spot" },
      quoteAt: null,
      now: 5000,
      staleMs: 20_000,
      streamStatus: { mode: "live", state: "live", updated_at: 1 },
      connection: "open",
    });
    expect(missingTs.isLive).toBe(false);
    expect(missingTs.badgeTone).not.toBe("up");
    expect(missingTs.badgeText).not.toContain("Trực tiếp");
  });
});
