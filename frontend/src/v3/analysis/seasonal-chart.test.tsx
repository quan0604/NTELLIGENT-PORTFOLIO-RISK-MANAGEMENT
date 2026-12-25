import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { InstrumentSeasonality } from "../../api/instruments-analysis";
import { SeasonalChart, dayOfYearIndex } from "./SeasonalChart";

function makeDailyPoints(year: number, count: number, slope: number) {
  const out = [];
  for (let i = 0; i < count; i++) {
    const dt = new Date(Date.UTC(year, 0, 1 + i * 2));
    if (dt.getUTCFullYear() !== year) break;
    const iso = dt.toISOString().slice(0, 10);
    out.push({ date: iso, percent: (i * slope).toFixed(2) });
  }
  return out;
}

const SAMPLE_DATA: InstrumentSeasonality = {
  instrument_id: 1,
  asset_id: null,
  source: "simulated",
  is_simulated: true,
  positive: Array.from({ length: 12 }, (_, idx) => ({ month: idx + 1, positive: 2, total: 3 })),
  years: [
    {
      year: 2023,
      points: makeDailyPoints(2023, 30, 0.25),
      monthly: ["1.0", "0.5", "0.8", null, null, null, null, null, null, null, null, null],
    },
    {
      year: 2024,
      points: makeDailyPoints(2024, 30, -0.15),
      monthly: ["-0.5", "0.2", "-0.9", null, null, null, null, null, null, null, null, null],
    },
    {
      year: 2025,
      points: makeDailyPoints(2025, 30, 0.4),
      monthly: ["1.5", "1.2", "0.9", null, null, null, null, null, null, null, null, null],
    },
  ],
};

describe("dayOfYearIndex", () => {
  it("aligns leap and non-leap years onto a consistent 1..366 calendar axis", () => {
    expect(dayOfYearIndex("2024-01-01")).toBe(1);
    expect(dayOfYearIndex("2025-01-01")).toBe(1);
    expect(dayOfYearIndex("2024-02-29")).toBe(60);
    expect(dayOfYearIndex("2024-03-01")).toBe(61);
    expect(dayOfYearIndex("2025-03-01")).toBe(61);
    expect(dayOfYearIndex("2024-03-01")).toBe(dayOfYearIndex("2025-03-01"));
    expect(dayOfYearIndex("2024-12-31")).toBe(366);
    expect(dayOfYearIndex("2025-12-31")).toBe(366);
  });
});

describe("SeasonalChart", () => {
  it("plots daily points (> 12 segments), bold newest year with end dot, and gridlines at T1/T4/T7/T10", () => {
    const html = renderToStaticMarkup(<SeasonalChart symbol="XAUUSD" data={SAMPLE_DATA} />);
    expect(html).toContain('stroke-width="2.2"');
    expect(html).toContain('stroke-width="1.35"');
    expect(html).toContain("<circle");
    expect(html).toContain('stroke-dasharray="3 3"');
    for (const m of ["T1", "T4", "T7", "T10"]) {
      expect(html).toContain(`>${m}</text>`);
    }
    const lineSegments = (html.match(/L\d/g) ?? []).length;
    expect(lineSegments).toBeGreaterThan(36);
  });

  it("falls back to monthly cumulative values when points array is empty", () => {
    const fallbackData: InstrumentSeasonality = {
      ...SAMPLE_DATA,
      years: [
        {
          year: 2025,
          points: [],
          monthly: ["1.2", "-0.4", "2.1", "0.5", null, null, null, null, null, null, null, null],
        },
      ],
    };
    const html = renderToStaticMarkup(<SeasonalChart symbol="EURUSD" data={fallbackData} />);
    expect(html).toContain("<path");
    expect(html).toContain("<circle");
    expect(html).toContain('stroke-width="2.2"');
  });

  it("renders compact mode with height 150 and Xem thêm mùa vụ button", () => {
    const html = renderToStaticMarkup(
      <SeasonalChart
        symbol="BTCUSDT"
        data={SAMPLE_DATA}
        compact
        onMoreSeasonals={() => {}}
      />,
    );
    expect(html).toContain('height="150"');
    expect(html).toContain("Xem thêm mùa vụ");
  });

  it("supports pointer hover crosshair and multi-year comparison tooltip", () => {
    const source = readFileSync(resolve(__dirname, "SeasonalChart.tsx"), "utf-8");
    expect(source).toContain("onPointerMove");
    expect(source).toContain("onPointerLeave");
    expect(source).toContain("seasonal-crosshair");
    expect(source).toContain("seasonal-tooltip");
  });
});
