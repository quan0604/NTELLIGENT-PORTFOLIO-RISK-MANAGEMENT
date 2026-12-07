import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import type { Holdings, Portfolio } from "../../api/types";
import { getDashboard, type DashboardData } from "../../features/dashboard/dashboard-data";
import { getDashboardSample } from "../../features/dashboard/dashboard-samples";
import { PortfolioPage } from "../pages/PortfolioPage";
import { portfolioIdFromHash, pageIdFromHash } from "./hash";
import { formatMoney, formatPercent, formatQuantity } from "./format";
import { priceNotice } from "./priceNotice";
import { CreatePortfolioForm, ErrorView, HoldingsSection, OverviewSection, PerformanceSection, AllocationSection } from "./sections";
import type { PortfolioListState } from "./hooks";

/** renderToStaticMarkup chèn <!-- --> giữa các chuỗi; bỏ đi để so chuỗi hiển thị. */
function text(markup: string): string {
  return markup.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

describe("định dạng số L3 (vi-VN)", () => {
  it("tiền USD nhóm nghìn bằng dấu chấm và thập phân bằng dấu phẩy", () => {
    expect(formatMoney("1018.00", "USD")).toBe("1.018,00 USD");
    expect(formatMoney("498.00", "USD")).toBe("498,00 USD");
    expect(formatMoney("-1234.50", "USD")).toBe("-1.234,50 USD");
  });

  it("số 0 thực vẫn hiện là 0, không thành thiếu dữ liệu", () => {
    expect(formatMoney("0.00", "USD")).toBe("0,00 USD");
    expect(formatPercent("0.00")).toBe("0,00 %");
  });

  it("null hoặc chuỗi sai định dạng trả về null để hiện dấu —", () => {
    expect(formatMoney(null, "USD")).toBeNull();
    expect(formatMoney(undefined, "USD")).toBeNull();
    expect(formatMoney("abc", "USD")).toBeNull();
  });

  it("dấu cộng cho giá trị dương khi yêu cầu có dấu", () => {
    expect(formatPercent("1.80", true)).toBe("+1,80 %");
    expect(formatMoney("0.00", "USD", true)).toBe("0,00 USD");
    expect(formatMoney("-5.00", "USD", true)).toBe("-5,00 USD");
  });

  it("số lượng giữ nguyên phần thập phân của API", () => {
    expect(formatQuantity("12.500000")).toBe("12,500000");
    expect(formatQuantity("1500000")).toBe("1.500.000,00");
  });
});

describe("T10: thông báo kho giá so với phiên kỳ vọng", () => {
  it("kho giá cũ hiện cả ngày giá mới nhất và phiên kỳ vọng từ API", () => {
    expect(
      priceNotice({ latest_session_date: "2026-10-23", expected_session_date: "2026-11-27", is_stale: true }),
    ).toBe("Kho giá mới có đến 2026-10-23. Phiên kỳ vọng là 2026-11-27.");
  });

  it("chưa có giá nào thì nói rõ và vẫn dẫn phiên kỳ vọng", () => {
    expect(
      priceNotice({ latest_session_date: null, expected_session_date: "2026-11-27", is_stale: true }),
    ).toBe("Kho giá chưa có dữ liệu. Phiên kỳ vọng là 2026-11-27.");
  });

  it("kho giá đã đủ thì không có thông báo", () => {
    expect(
      priceNotice({ latest_session_date: "2026-11-27", expected_session_date: "2026-11-27", is_stale: false }),
    ).toBeNull();
  });
});

describe("hash của trang Danh mục", () => {
  it("đọc mã danh mục từ ?p= và bỏ qua phần truy vấn khi đọc trang", () => {
    expect(portfolioIdFromHash("#/danh-muc?p=abc-123")).toBe("abc-123");
    expect(portfolioIdFromHash("#/danh-muc")).toBeNull();
    expect(portfolioIdFromHash("#/danh-muc?p=")).toBeNull();
    expect(pageIdFromHash("#/danh-muc?p=abc-123")).toBe("danh-muc");
  });
});

/** Số liệu đã nghiệm thu của T17 tại 23/10: tiền mặt 498,00, NAV 1.018,00, TWR 1,80 %. */
const fixturePortfolio: Portfolio = {
  id: "p-usd-1",
  name: "Danh mục USD",
  description: "Kiểm thử L3",
  base_currency: "USD",
  transaction_count: 2,
  created_at: "2026-10-01T00:00:00Z",
  updated_at: "2026-10-23T00:00:00Z",
};

const fixtureDashboard: DashboardData = {
  valuation: {
    portfolio_id: "p-usd-1",
    currency: "USD",
    as_of: "2026-10-23",
    price_source: "fixture",
    is_simulated: true,
    data_status: "ok",
    data_reason: null,
    missing_prices: [{ symbol: "AAPL", date: "2026-10-12" }],
    missing_prices_total: 1,
    nav: "1018.00",
    cash: "498.00",
    realized_pnl: "38.20",
    unrealized_pnl: "0.00",
    positions_value: "520.00",
    positions: [],
  },
  performance: {
    portfolio_id: "p-usd-1",
    currency: "USD",
    as_of: "2026-10-23",
    price_source: "fixture",
    is_simulated: true,
    data_status: "ok",
    data_reason: null,
    missing_prices: [],
    missing_prices_total: 0,
    period: { type: "ALL", start: "2026-10-01", end: "2026-10-23" },
    twr: { value: "1.80", unit: "percent", status: "ok", reason: null, observations: 4 },
    net_cash_flow_total: "1000.00",
    baseline: { date: "2026-10-01", nav: "1000.00" },
    series: [{ date: "2026-10-23", nav: "1018.00", net_cash_flow: "0.00", daily_return: "0.50" }],
  },
  allocation: {
    portfolio_id: "p-usd-1",
    currency: "USD",
    as_of: "2026-10-23",
    price_source: "fixture",
    is_simulated: true,
    data_status: "ok",
    data_reason: null,
    missing_prices: [],
    missing_prices_total: 0,
    dimension: "symbol",
    nav: "1018.00",
    items: [{ key: "AAPL", label: "AAPL", value: "520.00", weight: { value: "51.08", unit: "percent" } }],
    cash: { value: "498.00", weight: { value: "48.92", unit: "percent" } },
  },
  priceStatus: {
    latest_session_date: "2026-10-23",
    expected_session_date: "2026-11-27",
    is_stale: true,
    price_source: "fixture",
    last_sync: null,
  },
};

const fixtureHoldings: Holdings = {
  portfolio_id: "p-usd-1",
  currency: "USD",
  as_of: "2026-10-23",
  cash: "498.00",
  realized_pnl: "38.20",
  positions: [
    { symbol: "AAPL", quantity: "5", average_cost: "100.00", cost_basis: "500.00", realized_pnl: "0.00" },
  ],
};

describe("khung số liệu danh mục (L3)", () => {
  it("tổng quan hiện NAV, tiền mặt và thông báo T10 từ dữ liệu API", () => {
    const html = renderToStaticMarkup(
      <OverviewSection valuation={fixtureDashboard.valuation} priceStatus={fixtureDashboard.priceStatus} />,
    );
    const shown = text(html);
    expect(shown).toContain("1.018,00 USD");
    expect(shown).toContain("498,00 USD");
    expect(shown).toContain("Kho giá mới có đến 2026-10-23. Phiên kỳ vọng là 2026-11-27.");
    expect(html).toContain('role="status"');
  });

  it("thiếu NAV hiện dấu — kèm lý do; NAV 0 hiện 0,00 USD", () => {
    const missing = renderToStaticMarkup(
      <OverviewSection
        valuation={{ ...fixtureDashboard.valuation, nav: null, data_reason: "no_transactions" }}
        priceStatus={fixtureDashboard.priceStatus}
      />,
    );
    expect(text(missing)).toContain("—");
    expect(text(missing)).toContain("Chưa có giao dịch tính đến ngày chốt.");

    const zero = renderToStaticMarkup(
      <OverviewSection valuation={{ ...fixtureDashboard.valuation, nav: "0.00" }} priceStatus={fixtureDashboard.priceStatus} />,
    );
    expect(text(zero)).toContain("0,00 USD");
  });

  it("hiệu suất hiện TWR 1,80 % và dòng tiền", () => {
    const html = renderToStaticMarkup(
      <PerformanceSection performance={fixtureDashboard.performance} period="ALL" />,
    );
    expect(text(html)).toContain("+1,80 %");
    expect(text(html)).toContain("1.000,00 USD");
  });

  it("phân bổ hiện từng nhóm và tiền mặt, mỗi dòng có tỷ trọng", () => {
    const html = renderToStaticMarkup(
      <AllocationSection allocation={fixtureDashboard.allocation} dimension="symbol" onDimensionChange={() => undefined} />,
    );
    const shown = text(html);
    expect(shown).toContain("AAPL");
    expect(shown).toContain("520,00 USD");
    expect(shown).toContain("51,08 %");
    expect(shown).toContain("Tiền mặt");
  });

  it("nắm giữ hiện vị thế với số lượng và giá vốn", () => {
    const html = renderToStaticMarkup(<HoldingsSection holdings={fixtureHoldings} />);
    const shown = text(html);
    expect(shown).toContain("AAPL");
    expect(shown).toContain("5,00");
    expect(shown).toContain("100,00 USD");
  });

  it("nắm giữ rỗng hiện trạng thái rỗng, không hiện bảng trống", () => {
    const html = renderToStaticMarkup(<HoldingsSection holdings={{ ...fixtureHoldings, positions: [] }} />);
    expect(text(html)).toContain("Chưa có vị thế");
    expect(html).not.toContain("<table");
  });
});

describe("lỗi và trạng thái tải của Danh mục", () => {
  it("lỗi 401 dùng nội dung L2 và không có nút thử lại", () => {
    const html = renderToStaticMarkup(
      <ErrorView error={new ApiError(401, { code: "unauthorized", message: "x" })} onRetry={() => undefined} />,
    );
    expect(html).toContain("HTTP 401");
    expect(text(html)).toContain("Đăng nhập lại để tiếp tục.");
    expect(html).not.toContain("<button");
  });

  it("lỗi 503 có nút thử lại", () => {
    const html = renderToStaticMarkup(
      <ErrorView error={new ApiError(503, { code: "unavailable", message: "x" })} onRetry={() => undefined} />,
    );
    expect(html).toContain("HTTP 503");
    expect(html).toContain("<button");
  });

  it("lỗi khác hiện thông điệp chung", () => {
    const html = renderToStaticMarkup(<ErrorView error={new Error("boom")} onRetry={() => undefined} />);
    expect(text(html)).toContain("Không tải được dữ liệu");
  });

  function list(state: Partial<PortfolioListState>): PortfolioListState {
    return { loading: false, items: [], error: null, retry: () => undefined, ...state };
  }

  it("đang tải danh mục hiện khung xương", () => {
    const html = renderToStaticMarkup(
      <PortfolioPage portfolios={list({ loading: true })} selectedId={null} csrfToken="t" onCreated={() => undefined} />,
    );
    expect(html).toContain('aria-busy="true"');
    expect(text(html)).toContain("Đang tải danh mục…");
  });

  it("chưa có danh mục hiện trạng thái rỗng kèm form tạo", () => {
    const html = renderToStaticMarkup(
      <PortfolioPage portfolios={list({})} selectedId={null} csrfToken="t" onCreated={() => undefined} />,
    );
    expect(text(html)).toContain("Chưa có danh mục");
    expect(html).toContain("Tạo danh mục mới");
  });

  it("lỗi tải danh sách hiện lỗi kèm nút thử lại", () => {
    const html = renderToStaticMarkup(
      <PortfolioPage
        portfolios={list({ error: new ApiError(403, { code: "forbidden", message: "x" }) })}
        selectedId={null}
        csrfToken="t"
        onCreated={() => undefined}
      />,
    );
    expect(html).toContain("HTTP 403");
  });
});

describe("hợp đồng v2 trên trang Danh mục", () => {
  it("hiển thị tiền VND, giá phiên trước và số dư theo từng đồng tiền", () => {
    const valuation = {
      ...fixtureDashboard.valuation,
      currency: "VND" as const,
      nav: "120000",
      cash: "0",
      cash_total_base: "100000",
      cash_by_currency: [{ currency: "USD" as const, amount: "4.00", amount_base: "100000" }],
      calendar: "union" as const,
      missing_prices: [],
      missing_prices_total: 0,
      positions: [{
        symbol: "AAPL", exchange: "XNYS", currency: "USD" as const, quantity: "1",
        price: "100.00", price_date: "2026-10-22", market_value: "2500000", cost_basis: "2000000",
        unrealized_pnl: "500000",
      }],
      carry_forward: [{ symbol: "AAPL", exchange: "XNYS", date: "2026-10-23", price_date: "2026-10-22", close: "100.00" }],
    };
    const html = text(renderToStaticMarkup(
      <OverviewSection valuation={valuation} priceStatus={fixtureDashboard.priceStatus} />,
    ));
    expect(html).toContain("120.000 VND");
    expect(html).toContain("100.000 VND");
    expect(html).toContain("4,00 USD");
    expect(html).toMatch(/100,00 USD\s*·\s*2026-10-22/);
    expect(html).not.toContain("Giá thiếu tại ngày chốt");
  });

  it("hiện thiếu giá tại ngày chốt khi phiên mở mà không có giá", () => {
    const valuation = {
      ...fixtureDashboard.valuation,
      as_of: "2026-10-23",
      calendar: "union" as const,
      nav: null,
      data_status: "missing_prices" as const,
      data_reason: "missing_prices" as const,
      missing_prices: [{ symbol: "AAPL", date: "2026-10-23" }],
      missing_prices_total: 1,
      carry_forward: [],
    };
    const html = text(renderToStaticMarkup(
      <OverviewSection valuation={valuation} priceStatus={fixtureDashboard.priceStatus} />,
    ));
    expect(html).toContain("Giá thiếu tại ngày chốt");
    expect(html).toContain("AAPL · 2026-10-23");
    expect(html).toContain("Giá trị tài sản ròng (NAV) — Thiếu giá đóng cửa để tính kết quả.");
  });

  it("hiện TWR và lý do từ API khi chuỗi trong kỳ bị đứt", () => {
    const performance = getDashboardSample("missing", "ALL", "symbol").performance;
    const html = text(renderToStaticMarkup(<PerformanceSection performance={performance} period="ALL" />));
    expect(html).toContain("Lợi suất theo thời gian (TWR) — Thiếu giá đóng cửa để tính kết quả.");
    expect(html).toContain("2026-10-15 — Thiếu giá");
    expect(html).toContain("Giá thiếu trong kỳ hiệu suất");
    expect(html).toContain("DEMO · 2026-10-15");
  });

  it("không hiện khối giá thiếu trong kỳ khi danh sách rỗng", () => {
    const html = text(renderToStaticMarkup(
      <PerformanceSection performance={fixtureDashboard.performance} period="ALL" />,
    ));
    expect(html).toContain("Lợi suất theo thời gian (TWR)");
    expect(html).not.toContain("Giá thiếu trong kỳ hiệu suất");
  });

  it("khối thiếu giá của Định giá và Hiệu suất có tiêu đề, ID truy cập riêng", () => {
    const valuation = {
      ...fixtureDashboard.valuation,
      missing_prices: [{ symbol: "MSFT", date: "2026-10-23" }],
      missing_prices_total: 1,
    };
    const performance = {
      ...fixtureDashboard.performance,
      missing_prices: [{ symbol: "AAPL", date: "2026-10-12" }],
      missing_prices_total: 1,
      twr: { ...fixtureDashboard.performance.twr, value: null, status: "missing_prices" as const, reason: "missing_prices" as const },
    };
    const html = renderToStaticMarkup(
      <>
        <OverviewSection valuation={valuation} priceStatus={fixtureDashboard.priceStatus} />
        <PerformanceSection performance={performance} period="ALL" />
      </>,
    );
    expect(html).toContain('id="v2-valuation-missing-prices-title"');
    expect(html).toContain('aria-labelledby="v2-valuation-missing-prices-title"');
    expect(html).toContain('id="v2-performance-missing-prices-title"');
    expect(html).toContain('aria-labelledby="v2-performance-missing-prices-title"');
    expect(html).toContain("Giá thiếu tại ngày chốt");
    expect(html).toContain("Giá thiếu trong kỳ hiệu suất");
    expect(html).toContain("MSFT · 2026-10-23");
    expect(html).toContain("AAPL · 2026-10-12");
    expect(text(html)).toContain("— Thiếu giá đóng cửa để tính kết quả.");
  });

  it("phân biệt thiếu tỷ giá với thiếu giá trong bảng phân bổ", () => {
    const allocation = {
      ...fixtureDashboard.allocation,
      data_status: "missing_fx" as const,
      data_reason: "missing_fx" as const,
      items: [{ key: "AAPL", label: "AAPL", value: null, weight: { value: null, unit: "percent" as const } }],
    };
    const html = text(renderToStaticMarkup(
      <AllocationSection allocation={allocation} dimension="symbol" onDimensionChange={() => undefined} />,
    ));
    expect(html).toContain("AAPL — Thiếu tỷ giá để quy đổi kết quả.");
    expect(html).not.toContain("Thiếu giá đóng cửa");
  });

  it("hiện nhóm theo tiền niêm yết, giá trị theo tiền cơ sở và tiền mặt riêng", () => {
    const allocation = {
      ...fixtureDashboard.allocation,
      dimension: "currency" as const,
      currency: "VND" as const,
      items: [
        { key: "USD", label: "USD", value: "350000", weight: { value: "35.00", unit: "percent" as const } },
        { key: "VND", label: "VND", value: "0", weight: { value: "0.00", unit: "percent" as const } },
      ],
      cash: { value: "650000", weight: { value: "65.00", unit: "percent" as const } },
    };
    const markup = renderToStaticMarkup(
      <AllocationSection allocation={allocation} dimension="currency" onDimensionChange={() => undefined} />,
    );
    expect(markup).toMatch(/aria-pressed="true"[^>]*>Tiền tệ<\/button>/);
    const html = text(markup);
    expect(html).toContain("USD 350.000 VND 35,00 %");
    expect(html).toContain("VND 0 VND 0,00 %");
    expect(html).toContain("Tiền mặt 650.000 VND 65,00 %");
    const weights = [...html.matchAll(/(\d+),00 %/g)];
    expect(weights.reduce((total, match) => total + Number(match[1]), 0)).toBe(100);
  });

  it("hiện Thiếu dữ liệu cho nhóm sàn có cả giá trị và tỷ trọng null", () => {
    const allocation = {
      ...fixtureDashboard.allocation,
      dimension: "exchange" as const,
      data_status: "missing_prices" as const,
      data_reason: "missing_prices" as const,
      items: [{ key: "XNAS", label: "XNAS", value: null, weight: { value: null, unit: "percent" as const } }],
    };
    const html = text(renderToStaticMarkup(
      <AllocationSection allocation={allocation} dimension="exchange" onDimensionChange={() => undefined} />,
    ));
    expect(html).toMatch(/XNAS.*Thiếu dữ liệu/);
    expect(html).toContain("Thiếu giá đóng cửa");
  });

  it("hiện câu tiếng Việt riêng cho HTTP 422 của yêu cầu phân bổ", async () => {
    const serverMessage = "Synthetic server validation message";
    const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = new URL(String(input), "http://localhost").pathname;
      if (path.endsWith("/valuation")) return Response.json(fixtureDashboard.valuation);
      if (path.endsWith("/performance")) return Response.json(fixtureDashboard.performance);
      if (path.endsWith("/prices/status")) return Response.json(fixtureDashboard.priceStatus);
      if (path.endsWith("/allocation")) return Response.json(
        { error: { code: "validation_error", message: serverMessage } }, { status: 422 },
      );
      throw new Error(`Unexpected request: ${path}`);
    });
    try {
      const html = await getDashboard(fixturePortfolio.id, "ALL", "currency", new AbortController().signal).then(
        () => { throw new Error("Expected allocation to return HTTP 422"); },
        (error: unknown) => text(renderToStaticMarkup(<ErrorView error={error} onRetry={() => undefined} />)),
      );
      expect(html).toContain("Cách nhóm phân bổ không hợp lệ.");
      expect(html).not.toContain(serverMessage);
    } finally {
      fetch.mockRestore();
    }
  });

  it("giữ null do thiếu tỷ giá thay cho số dư đồng cơ sở trong tổng tiền mặt", () => {
    const holdings = { ...fixtureHoldings, currency: "VND" as const, cash: "0", cash_total_base: null };
    const allocation = { ...fixtureDashboard.allocation, currency: "VND" as const, items: [],
      cash: { value: null, weight: { value: null, unit: "percent" as const } } };
    const html = text(renderToStaticMarkup(
      <><HoldingsSection holdings={holdings} />
        <AllocationSection allocation={allocation} dimension="symbol" onDimensionChange={() => undefined} /></>,
    ));
    expect(html).toContain("Thiếu tỷ giá");
    expect(html.match(/Tiền mặt(?: quy đổi)? — Thiếu tỷ giá để quy đổi tiền mặt/g)).toHaveLength(2);
  });
});

describe("B1 · tiền cơ sở và nắm giữ đa tiền tệ", () => {
  it("form tạo danh mục mặc định USD và cho chọn VND", () => {
    const html = renderToStaticMarkup(<CreatePortfolioForm csrfToken="csrf" onCreated={() => undefined} />);
    expect(html).toContain("Tiền cơ sở");
    expect(html).toContain('<option value="USD" selected="">USD · đô la Mỹ</option>');
    expect(html).toContain('<option value="VND">VND · đồng Việt Nam</option>');
  });

  it("FX-3: hiện số dư từng đồng tiền, quy đổi, lãi giá và lãi tỷ giá", () => {
    const holdings: Holdings = {
      portfolio_id: "p-fx3",
      currency: "VND",
      base_currency: "VND",
      as_of: "2026-11-03",
      cash: "0",
      realized_pnl: "0",
      cash_total_base: "127000000",
      cash_by_currency: [{ currency: "USD", amount: "5000.00", amount_base: "127000000" }],
      missing_fx: [],
      positions: [{
        symbol: "XYZ", exchange: "XNYS", currency: "USD", quantity: "50", average_cost: "100.00",
        cost_basis: "127000000", realized_pnl: "0", fx_rate: "25400",
        market_value_base: "142450000", unrealized_price_gain_base: "12950000", unrealized_fx_gain_base: "2500000",
      }],
    };
    const html = text(renderToStaticMarkup(<HoldingsSection holdings={holdings} />));
    expect(html).toContain("127.000.000 VND");
    expect(html).toContain("5.000,00 USD");
    expect(html).toContain("142.450.000 VND");
    expect(html).toContain("12.950.000 VND");
    expect(html).toContain("2.500.000 VND");
    expect(html).toContain("XNYS");
    expect(html).toContain("Lãi do giá");
    expect(html).toContain("Lãi do tỷ giá");
  });

  it("FX-3 ngày 11-11: thiếu tỷ giá hiện cặp tiền/ngày và quy đổi —", () => {
    const holdings: Holdings = {
      portfolio_id: "p-fx3",
      currency: "VND",
      base_currency: "VND",
      as_of: "2026-11-11",
      cash: "0",
      realized_pnl: "0",
      cash_total_base: null,
      cash_by_currency: [{ currency: "USD", amount: "5000.00", amount_base: null }],
      missing_fx: [{ base: "USD", quote: "VND", date: "2026-11-11" }],
      data_status: "missing_fx",
      positions: [{
        symbol: "XYZ", exchange: "XNYS", currency: "USD", quantity: "50", average_cost: "100.00",
        cost_basis: "127000000", realized_pnl: "0", fx_rate: null,
        market_value_base: null, unrealized_price_gain_base: null, unrealized_fx_gain_base: null,
      }],
    };
    const html = text(renderToStaticMarkup(<HoldingsSection holdings={holdings} />));
    expect(html).toContain("Thiếu tỷ giá tại ngày chốt");
    expect(html).toContain("USD/VND · 2026-11-11");
    expect(html).toContain("Thiếu tỷ giá để quy đổi tiền mặt");
    expect(html).toContain("—");
  });
});

describe("B1 · đối chiếu FX-1 trên giao diện (fixture, không cần ghi)", () => {
  it("hiện tiền mặt, giá vốn, lãi đã thực hiện và NAV theo lời giải FX-1", () => {
    const holdings: Holdings = {
      portfolio_id: "p-fx1",
      currency: "VND",
      base_currency: "VND",
      as_of: "2026-11-04",
      cash: "86932500",
      realized_pnl: "1955000",
      cash_total_base: "86932500",
      cash_by_currency: [{ currency: "VND", amount: "86932500", amount_base: "86932500" }],
      missing_fx: [],
      positions: [{
        symbol: "ABC", exchange: "XSTC", currency: "VND", quantity: "600",
        average_cost: "25037.5000", cost_basis: "15022500", realized_pnl: "0",
        fx_rate: null, market_value_base: "18000000",
        unrealized_price_gain_base: "2977500", unrealized_fx_gain_base: null,
      }],
    };
    const html = text(renderToStaticMarkup(<HoldingsSection holdings={holdings} />));
    expect(html).toContain("86.932.500 VND");
    expect(html).toContain("600,00");
    expect(html).toContain("25.037,5000 VND");
    expect(html).toContain("1.955.000 VND");
    expect(html).toContain("2.977.500 VND");
  });
});
