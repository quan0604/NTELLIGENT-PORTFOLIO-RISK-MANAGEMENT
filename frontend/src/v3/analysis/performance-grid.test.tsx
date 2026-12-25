import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import type { InstrumentStats } from "../../api/instruments-analysis";
import { PerformanceGrid, computeLivePerformance } from "./PerformanceGrid";

const BASE_STATS: InstrumentStats = {
  instrument_id: 1,
  symbol: "EURUSD",
  source: "simulated",
  day_low: "1.0800",
  day_high: "1.0950",
  low_52w: "1.0400",
  high_52w: "1.1200",
  volume: "1200",
  performance: {
    "1w": "1.25",
    "1m": "-2.50",
    "3m": "0.00",
    "6m": "4.10",
    "ytd": "-0.80",
    "1y": null,
  },
  anchor_closes: {
    "1w": "1.0000",
    "1m": "1.2500",
    "3m": "1.1000",
    "6m": "1.0000",
    "ytd": "1.1000",
    "1y": null,
  },
  is_simulated: true,
};

describe("computeLivePerformance", () => {
  it("recomputes percentages from livePrice and anchor_closes when both are valid", () => {
    const result = computeLivePerformance(BASE_STATS, 1.1);
    expect(result["1w"]).toBeCloseTo(10.0, 5);
    expect(result["1m"]).toBeCloseTo(-12.0, 5);
    expect(result["3m"]).toBeCloseTo(0.0, 5);
    expect(result["6m"]).toBeCloseTo(10.0, 5);
    expect(result["ytd"]).toBeCloseTo(0.0, 5);
    expect(result["1y"]).toBeNull();
  });

  it("falls back to stats.performance when livePrice is null or anchor_closes is missing", () => {
    const noLive = computeLivePerformance(BASE_STATS, null);
    expect(noLive["1w"]).toBeCloseTo(1.25, 5);
    expect(noLive["1m"]).toBeCloseTo(-2.5, 5);
    expect(noLive["3m"]).toBeCloseTo(0.0, 5);
    expect(noLive["1y"]).toBeNull();

    const noAnchors = computeLivePerformance({ ...BASE_STATS, anchor_closes: undefined }, 1.1);
    expect(noAnchors["1w"]).toBeCloseTo(1.25, 5);
    expect(noAnchors["1m"]).toBeCloseTo(-2.5, 5);
  });

  it("returns all nulls when stats is null", () => {
    expect(computeLivePerformance(null, 1.1)).toEqual({
      "1w": null,
      "1m": null,
      "3m": null,
      "6m": null,
      "ytd": null,
      "1y": null,
    });
  });
});

describe("PerformanceGrid", () => {
  it("renders all 6 tiles with Vietnamese labels and positive/negative tint classes", () => {
    const html = renderToStaticMarkup(<PerformanceGrid stats={BASE_STATS} livePrice={1.1} compact />);
    for (const label of ["1T", "1Th", "3Th", "6Th", "YTD", "1N"]) {
      expect(html).toContain(label);
    }
    expect(html).toContain("+10.00%");
    expect(html).toContain("-12.00%");
    expect(html).toContain("0.00%");
    expect(html).toContain("—");
    expect(html).toContain("perf-tile up");
    expect(html).toContain("perf-tile dn");
    expect(html).toContain("perf-tile flat");
    expect(html).toContain("var(--up-bg)");
    expect(html).toContain("var(--dn-bg)");
  });
});
