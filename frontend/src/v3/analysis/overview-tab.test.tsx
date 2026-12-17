import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import type { WhatIfResult } from "../../api/market";
import { createWhatIfGuard } from "./analysis-model";
import { AnalysisPage } from "./AnalysisPage";
import { formatWhatIfValue } from "./OverviewTab";

describe("What-If missing vs zero formatting (48-C)", () => {
  it("renders '—' for null values and '0,00' for real zero values", () => {
    expect(formatWhatIfValue(null, 2)).toBe("—");
    expect(formatWhatIfValue(undefined, 2)).toBe("—");
    expect(formatWhatIfValue("0", 2)).toBe("0,00");
    expect(formatWhatIfValue("0.00", 2, "%")).toBe("0,00%");
    expect(formatWhatIfValue("1234.5", 2)).toBe("1.234,50");
  });
});

describe("What-If isolation guard (48-A)", () => {
  it("rejects late 200 and late errors even when transport ignores AbortSignal", async () => {
    const guard = createWhatIfGuard();

    let resolveA!: (val: WhatIfResult) => void;
    const promiseA = new Promise<WhatIfResult>((res) => {
      resolveA = res;
    });
    const tokenA = guard.begin();
    expect(tokenA.isCurrent()).toBe(true);

    // Transport ignores AbortSignal and still resolves later after switching instrument/portfolio
    guard.invalidate();
    expect(tokenA.signal.aborted).toBe(true);
    expect(tokenA.isCurrent()).toBe(false);

    let appliedA = false;
    resolveA({
      as_of: "2026-12-14T10:00:00Z",
      trade_date: "2026-12-14",
      currency: "USD",
      symbol: "AAA",
      price_currency: "USD",
      price_used: "100",
      estimated_fee: "0",
      estimated_tax: "0",
      before: { nav: "1000", cash: "500", asset_weight: "10", sector_weight: "10", volatility: "0.1" },
      after: { nav: "1000", cash: "400", asset_weight: "20", sector_weight: "20", volatility: "0.12" },
    });
    await promiseA.then(() => {
      if (tokenA.isCurrent()) appliedA = true;
    });
    expect(appliedA).toBe(false);

    // Late error after dispose (unmount) is also ignored
    let rejectB!: (err: Error) => void;
    const promiseB = new Promise<WhatIfResult>((_res, rej) => {
      rejectB = rej;
    });
    const tokenB = guard.begin();
    guard.dispose();
    let errorAppliedB = false;
    rejectB(new Error("late failure"));
    await promiseB.catch(() => {
      if (tokenB.isCurrent()) errorAppliedB = true;
    });
    expect(errorAppliedB).toBe(false);
  });
});

describe("AnalysisPage SSE live price rendering (48-B)", () => {
  it("renders SSE live quote price and badge regardless of metadata is_live=false", () => {
    const html = renderToStaticMarkup(
      <AnalysisPage
        userId="u1"
        instrument={{
          id: 1,
          symbol: "BTCUSDT",
          name: "Bitcoin",
          kind: "crypto",
          source: "binance_spot",
          quote_currency: "USDT",
          price_decimals: 2,
          sort_order: 1,
          asset_id: null,
          is_live: false,
          last: "85000.00",
          day_change_pct: "1.00",
          flagged: false,
        }}
        instrumentsLoading={false}
        instrumentsError={false}
        portfolioId={null}
        csrfToken="csrf"
        onNavigate={() => {}}
        onAskAssistant={() => {}}
        liveQuote={{
          id: 1,
          symbol: "BTCUSDT",
          price: "86543.21",
          day_change_pct: "2.34",
          ts: 1700000000,
          source: "binance_spot",
          state: "live",
        }}
        quoteAt={1000}
        now={2000}
        streamStatus={{ mode: "live", state: "live", updated_at: 1700000000 }}
        connection="open"
      />,
    );
    expect(html).toContain("86.543,21");
    expect(html).toContain("Trực tiếp · binance_spot");
    expect(html).toContain("<dt>Nguồn giá</dt><dd>binance_spot</dd>");
  });

  it("shows 'Chưa xác định' in Nguồn giá when source is unknown and metadata is_live=false (48-B1)", () => {
    const html = renderToStaticMarkup(
      <AnalysisPage
        userId="u1"
        instrument={{
          id: 1,
          symbol: "BTCUSDT",
          name: "Bitcoin",
          kind: "crypto",
          source: "binance_spot",
          quote_currency: "USDT",
          price_decimals: 2,
          sort_order: 1,
          asset_id: null,
          is_live: false,
          last: null,
          day_change_pct: null,
          flagged: false,
        }}
        instrumentsLoading={false}
        instrumentsError={false}
        portfolioId={null}
        csrfToken="csrf"
        onNavigate={() => {}}
        onAskAssistant={() => {}}
        liveQuote={null}
        streamStatus={null}
        connection="open"
      />,
    );
    expect(html).toContain("<dt>Nguồn giá</dt><dd>Chưa xác định</dd>");
    expect(html).not.toContain("<dt>Nguồn giá</dt><dd>Mô phỏng</dd>");
  });

  it("uses analysis-hero class and keeps Mở trên Bàn biểu đồ outside tablist", () => {
    const html = renderToStaticMarkup(
      <AnalysisPage
        userId="u1"
        instrument={{
          id: 1,
          symbol: "BTCUSDT",
          name: "Bitcoin",
          kind: "crypto",
          source: "binance_spot",
          quote_currency: "USDT",
          price_decimals: 2,
          sort_order: 1,
          asset_id: null,
          is_live: true,
          last: "45000",
          day_change_pct: "1.2",
          flagged: false,
        }}
        instrumentsLoading={false}
        instrumentsError={false}
        portfolioId={null}
        csrfToken="csrf"
        onNavigate={() => {}}
        onAskAssistant={() => {}}
        liveQuote={null}
        streamStatus={null}
        connection="open"
      />,
    );
    expect(html).toContain("analysis-hero");
    expect(html).toContain("analysis-tabs-bar");
    const tablistEnd = html.indexOf('role="tablist"');
    const chartBtnIdx = html.indexOf("Mở trên Bàn biểu đồ");
    const tablistClose = html.indexOf("</div>", tablistEnd);
    expect(chartBtnIdx).toBeGreaterThan(tablistClose);
  });
});
