import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { InstrumentBar, InstrumentRow } from "../../api/workspace";
import { SymbolInfoPanel } from "./SymbolInfoPanel";

const SAMPLE_INSTRUMENT: InstrumentRow = {
  id: 42,
  symbol: "EURUSD",
  name: "Euro / US Dollar",
  kind: "forex",
  source: "simulated",
  quote_currency: "USD",
  price_decimals: 4,
  sort_order: 1,
  asset_id: null,
  is_live: false,
  last: "1.0850",
  day_change_pct: "0.32",
  flagged: false,
  spark: [1.08, 1.082, 1.085],
};

const SAMPLE_BARS: InstrumentBar[] = Array.from({ length: 40 }, (_, i) => {
  const base = 1.08 + i * 0.0002;
  return {
    open_time: 1735689600 + i * 3600,
    open: base.toFixed(4),
    high: (base + 0.0005).toFixed(4),
    low: (base - 0.0003).toFixed(4),
    close: (base + 0.0001).toFixed(4),
    volume: "100",
    source: "simulated",
  };
});

describe("SymbolInfoPanel", () => {
  it("renders header, PerformanceGrid, SeasonalChart, Gauge, 6 timeframe buttons, disclaimer, and deep-link buttons", () => {
    const html = renderToStaticMarkup(
      <SymbolInfoPanel
        instrument={SAMPLE_INSTRUMENT}
        bars={SAMPLE_BARS}
        chartInterval="1h"
        liveQuote={{ id: 42, symbol: "EURUSD", price: "1.0890", day_change_pct: "0.45", state: "simulated", source: "simulated", ts: 1735689600 }}
        seriesSource="simulated"
        streamStatus={null}
        connection="open"
        onNavigate={() => {}}
      />,
    );

    // Header
    expect(html).toContain("EURUSD");
    expect(html).toContain("Euro / US Dollar");
    expect(html).toContain("Forex");
    expect(html).toContain("Mô phỏng");
    expect(html).toContain("1.0890");
    expect(html).toContain("+0.45%");

    // PerformanceGrid
    for (const label of ["1T", "1Th", "3Th", "6Th", "YTD", "1N"]) {
      expect(html).toContain(label);
    }

    // SeasonalChart compact button
    expect(html).toContain("Xem thêm mùa vụ");

    // Technicals timeframes
    for (const tf of ["1m", "5m", "15m", "1H", "4H", "1D"]) {
      expect(html).toContain(`>${tf}</button>`);
    }

    // Gauge + 3-column counts + disclaimer + deep-link button
    expect(html).toContain("Tổng hợp");
    expect(html).toContain("Giảm");
    expect(html).toContain("Trung tính");
    expect(html).toContain("Tăng");
    expect(html).toContain("Mô tả trạng thái chỉ báo, không phải khuyến nghị mua bán");
    expect(html).toContain("Chi tiết kỹ thuật");
  });

  it("uses AbortController, 300ms throttle, resolveAnalysisPriceState, and live-technicals without polling", () => {
    const src = readFileSync(resolve(__dirname, "SymbolInfoPanel.tsx"), "utf-8");
    expect(src).toContain("AbortController");
    expect(src).toContain("controller.abort()");
    expect(src).toContain("resolveAnalysisPriceState");
    expect(src).toContain("mergeLiveQuoteIntoBars");
    expect(src).toContain("computeTechnicalSummary");
    expect(src).toContain("300");
    expect(src).toContain('tab: "mv"');
    expect(src).toContain('tab: "kt"');
    expect(src).toContain("sym-flash-up");
    expect(src).toContain("sym-flash-dn");
  });
});
