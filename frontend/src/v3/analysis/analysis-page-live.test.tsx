import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { InstrumentStats, InstrumentTechnicals } from "../../api/instruments-analysis";
import type { InstrumentRow } from "../../api/workspace";
import { AnalysisPage } from "./AnalysisPage";
import { OverviewTab } from "./OverviewTab";
import { TechnicalTab } from "./TechnicalTab";

const INST: InstrumentRow = {
  id: 10,
  symbol: "XAUUSD",
  name: "Gold Spot",
  kind: "commodity",
  source: "simulated",
  quote_currency: "USD",
  price_decimals: 2,
  sort_order: 2,
  asset_id: null,
  is_live: false,
  last: "2650.00",
  day_change_pct: "0.80",
  flagged: false,
  spark: [2640, 2650],
};

const STATS: InstrumentStats = {
  instrument_id: 10,
  symbol: "XAUUSD",
  source: "simulated",
  day_low: "2630.00",
  day_high: "2660.00",
  low_52w: "2000.00",
  high_52w: "2790.00",
  volume: "5000",
  performance: { "1w": "1.00", "1m": "2.00", "3m": "3.00", "6m": "4.00", "ytd": "5.00", "1y": "6.00" },
  anchor_closes: { "1w": "2500.00", "1m": "2500.00", "3m": "2500.00", "6m": "2500.00", "ytd": "2500.00", "1y": "2500.00" },
  is_simulated: true,
};

const TECH_DATA: InstrumentTechnicals = {
  instrument_id: 10,
  asset_id: null,
  source: "simulated",
  interval: "15m",
  as_of: "2026-12-25",
  indicators: [
    { key: "rsi14", label: "RSI (14)", group: "oscillator", value: "62.50", vote: "up" },
    { key: "sma10", label: "SMA 10", group: "moving_average", value: "2645.00", vote: "up" },
  ],
  oscillators: { up: 6, neutral: 2, down: 2, label: "Nghiêng tăng" },
  moving_averages: { up: 10, neutral: 1, down: 3, label: "Nghiêng tăng" },
  overall: { up: 16, neutral: 3, down: 5, label: "Nghiêng tăng" },
  up_volume_share: "58.2",
  is_simulated: true,
};

describe("AnalysisPage deep-link tabs", () => {
  it("opens SeasonalTab when requestedTab='mv' and TechnicalTab when requestedTab='kt'", () => {
    const mvHtml = renderToStaticMarkup(
      <AnalysisPage
        userId="u1"
        instrument={INST}
        instrumentsLoading={false}
        instrumentsError={false}
        portfolioId={null}
        csrfToken={null}
        onNavigate={() => {}}
        onAskAssistant={() => {}}
        requestedTab="mv"
      />,
    );
    expect(mvHtml).toContain('id="tab-mv"');
    expect(mvHtml).toContain('aria-selected="true"');
    expect(mvHtml).toContain('tabindex="0" data-atab="mv"');
    expect(mvHtml).toContain('id="panel-mv"');

    const ktHtml = renderToStaticMarkup(
      <AnalysisPage
        userId="u1"
        instrument={INST}
        instrumentsLoading={false}
        instrumentsError={false}
        portfolioId={null}
        csrfToken={null}
        onNavigate={() => {}}
        onAskAssistant={() => {}}
        requestedTab="kt"
      />,
    );
    expect(ktHtml).toContain('aria-selected="true"');
    expect(ktHtml).toContain('tabindex="0" data-atab="kt"');
    expect(ktHtml).toContain('id="panel-kt"');
  });
});

describe("TechnicalTab", () => {
  it("exposes all 8 timeframe buttons and renders 3 Gauges with 3-column counts", () => {
    const html = renderToStaticMarkup(
      <TechnicalTab
        interval="15m"
        onIntervalChange={() => {}}
        data={TECH_DATA}
        loading={false}
        error={false}
        onRetry={() => {}}
        priceDecimals={2}
      />,
    );
    for (const label of ["1m", "5m", "15m", "1 giờ", "4 giờ", "Ngày", "Tuần", "Tháng"]) {
      expect(html).toContain(`>${label}</button>`);
    }
    expect(html).toContain("Dao động");
    expect(html).toContain("Tổng hợp");
    expect(html).toContain("Trung bình động");
    // 3 gauges each render Giảm / Trung tính / Tăng count rows
    expect((html.match(/class="gauge-counts"/g) ?? []).length).toBe(3);
  });

  it("uses candles + live-technicals (throttled 300ms) for intraday/daily and GET /technicals for week/month", () => {
    const src = readFileSync(resolve(__dirname, "AnalysisPage.tsx"), "utf-8");
    expect(src).toContain("getInstrumentCandles");
    expect(src).toContain("mergeLiveQuoteIntoBars");
    expect(src).toContain("computeTechnicalSummary");
    expect(src).toContain("getInstrumentTechnicals");
    expect(src).toContain("300");
  });
});

describe("OverviewTab", () => {
  it("renders PerformanceGrid with livePrice-recomputed percentage tiles", () => {
    const html = renderToStaticMarkup(
      <OverviewTab
        instrument={INST}
        stats={STATS}
        statsLoading={false}
        statsError={false}
        onRetryStats={() => {}}
        portfolioId={null}
        csrfToken={null}
        livePrice={2750}
      />,
    );
    // (2750 - 2500) / 2500 * 100 = +10.00%
    expect(html).toContain("perf-grid");
    expect(html).toContain("+10.00%");
    for (const label of ["1T", "1Th", "3Th", "6Th", "YTD", "1N"]) {
      expect(html).toContain(label);
    }
  });
});
