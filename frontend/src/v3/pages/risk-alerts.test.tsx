import { renderToStaticMarkup } from "react-dom/server";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";
import type { PriceAlert } from "../../api/workspace";
import { AlertLogRow } from "../components/AlertLogRow";

const riskPagePath = fileURLToPath(new URL("./RiskPage.tsx", import.meta.url));
const alertsPagePath = fileURLToPath(new URL("./AlertsPage.tsx", import.meta.url));
const reportsPagePath = fileURLToPath(new URL("./ReportsPage.tsx", import.meta.url));

function makeAlert(id: number, emailStatus: PriceAlert["email_status"]): PriceAlert {
  return {
    id,
    instrument_id: 100 + id,
    symbol: "TSLA",
    source: "simulated",
    target_price: "350.00",
    direction: "cross_up",
    status: "triggered",
    triggered_at: "2026-12-12T14:31:00Z",
    triggered_price: "350.50",
    email_status: emailStatus,
    created_at: "2026-12-12T10:00:00Z",
  };
}

describe("v3 risk and alerts", () => {
  it("renders all four email status labels in AlertLogRow", () => {
    const statuses: Array<[PriceAlert["email_status"], string]> = [
      ["pending", "Đang gửi"],
      ["sent", "Đã gửi email"],
      ["failed", "Gửi email lỗi"],
      ["skipped", "Đã bỏ qua"],
    ];
    for (const [status, label] of statuses) {
      const html = renderToStaticMarkup(<AlertLogRow alert={makeAlert(1, status)} />);
      expect(html).toContain(label);
    }
  });

  it("shows email settings banner in AlertsPage only when log contains email_status failed", async () => {
    expect(existsSync(alertsPagePath), "implement AlertsPage.tsx").toBe(true);
    if (!existsSync(alertsPagePath)) return;
    const { AlertsPage } = await vi.importActual<typeof import("./AlertsPage")>("./AlertsPage");

    const withoutFailed = renderToStaticMarkup(
      <AlertsPage
        csrfToken="csrf-1"
        instruments={[]}
        selectedPortfolioId="pf-1"
        onNavigate={() => {}}
        onToast={() => {}}
        initialData={{ alerts: [], log: [makeAlert(1, "sent")], rules: [] }}
      />,
    );
    expect(withoutFailed).toContain("Cảnh báo giá đang chạy");
    expect(withoutFailed).not.toContain("Kiểm tra cài đặt email");

    const withFailed = renderToStaticMarkup(
      <AlertsPage
        csrfToken="csrf-1"
        instruments={[]}
        selectedPortfolioId="pf-1"
        onNavigate={() => {}}
        onToast={() => {}}
        initialData={{ alerts: [], log: [makeAlert(2, "failed")], rules: [] }}
      />,
    );
    expect(withFailed).toContain("Kiểm tra cài đặt email");
  });

  it("renders correlation matrix caption, preserves 0, and shows missing cell with reason title in RiskPage", async () => {
    expect(existsSync(riskPagePath), "implement RiskPage.tsx").toBe(true);
    expect(existsSync(reportsPagePath), "implement ReportsPage.tsx").toBe(true);
    if (!existsSync(riskPagePath)) return;
    const { RiskPage } = await vi.importActual<typeof import("./RiskPage")>("./RiskPage");

    const period = { type: "ALL", start: "2026-01-01", end: "2026-12-12" };
    const html = renderToStaticMarkup(
      <RiskPage
        portfolios={[{ id: "pf-1", name: "Danh mục VN", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }]}
        portfoliosLoading={false}
        portfoliosError={null}
        selectedPortfolioId="pf-1"
        onRetryPortfolios={() => {}}
        initialData={{
          risk: {
            portfolio_id: "pf-1",
            as_of: "2026-12-12",
            period,
            data_status: "ok",
            parameters: { annualization_days: 252, risk_free_rate: "0.00" },
            benchmark_code: "VN-Index",
            drawdown_series: [
              { date: "2026-12-10", value: "0.00" },
              { date: "2026-12-11", value: "2.50" },
            ],
            metrics: {
              volatility: { value: "21.40", unit: "percent", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
              max_drawdown: { value: "12.80", unit: "percent", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
              sharpe: { value: "1.36", unit: "ratio", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
              var_95_1d: { value: "0.018", status: "ok" },
              beta_benchmark: { value: "0.92", status: "ok", reason: null, observations: 252 },
            },
            concentration: {
              largest_position: { value: "22.90", unit: "percent", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 1 },
              largest_position_symbol: "MSA",
            },
            correlation: {
              symbols: ["MSA", "FPT"],
              symbols_total: 2,
              status: "ok",
              reason: null,
              matrix: [
                [
                  { value: "1.00", unit: "ratio", status: "ok", reason: null, observations: 252, pair: ["MSA", "MSA"] },
                  { value: "0.00", unit: "ratio", status: "ok", reason: null, observations: 252, pair: ["MSA", "FPT"] },
                ],
                [
                  { value: null, unit: "ratio", status: "insufficient_data", reason: "insufficient_observations", observations: 12, pair: ["FPT", "MSA"] },
                  { value: "1.00", unit: "ratio", status: "ok", reason: null, observations: 252, pair: ["FPT", "FPT"] },
                ],
              ],
            },
          },
          riskProfile: {
            goal: "balanced_growth",
            horizon_years: 5,
            volatility_tolerance: "medium",
            loss_tolerance_pct: "15.00",
            liquidity_need: "low",
            investment_style: "mixed",
            risk_category: "balanced",
            updated_at: "2026-01-01T00:00:00Z",
          },
        }}
      />,
    );
    expect(html).toContain('<caption class="sr">Ma trận tương quan</caption>');
    expect(html).toContain("0,00");
    expect(html).toContain('title="insufficient_observations"');
    expect(html).toContain(">—<");
  });

  it("ignores mismatched SSE quote source in AlertsPage and omits fake checkboxes in AlertDrawer", async () => {
    const { AlertsPage } = await vi.importActual<typeof import("./AlertsPage")>("./AlertsPage");
    const { AlertDrawer } = await vi.importActual<typeof import("./AlertDrawer")>("./AlertDrawer");

    const html = renderToStaticMarkup(
      <AlertsPage
        csrfToken="csrf-1"
        instruments={[
          {
            id: 102, symbol: "BTCUSDT", name: "Bitcoin", kind: "crypto", source: "binance_spot",
            quote_currency: "USDT", price_decimals: 2, sort_order: 1, asset_id: null,
            is_live: true, last: "47000.00", day_change_pct: "0", flagged: false,
          },
        ]}
        liveQuotes={{
          102: {
            id: 102, symbol: "BTCUSDT", price: "48000.00", ts: 1,
            state: "simulated", source: "simulated", day_change_pct: "0",
          },
        }}
        selectedPortfolioId="pf-1"
        onNavigate={() => {}}
        onToast={() => {}}
        initialData={{
          alerts: [{
            id: 1, instrument_id: 102, symbol: "BTCUSDT", source: "binance_spot",
            target_price: "50000.00", direction: "cross_up", status: "active",
            triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T10:00:00Z",
          }],
          log: [],
          rules: [],
          profileSettings: { notify_email: true, notify_in_app: false, assistant_enabled: false },
        }}
      />,
    );
    expect(html).toContain('Cắt lên <span class="num">50.000,00</span></td><td class="r num">—</td><td class="r num ">—</td>');
    expect(html).not.toContain(">47.000,00<");
    expect(html).not.toContain(">48.000,00<");

    const drawerHtml = renderToStaticMarkup(
      <AlertDrawer
        open
        symbol="BTCUSDT"
        instruments={[]}
        csrfToken="csrf-1"
        onClose={() => {}}
        onCreated={() => {}}
      />,
    );
    expect(drawerHtml).not.toContain('type="checkbox"');
    expect(drawerHtml).toContain("Cài đặt thông báo");
  });

  it("shows 'Chưa có dữ liệu phiên' instead of stale date range on max drawdown card when sessions = 0 or value is null", async () => {
    const { RiskPage } = await vi.importActual<typeof import("./RiskPage")>("./RiskPage");
    const period = { type: "ALL", start: "2026-10-23", end: "2026-10-23" };
    const html = renderToStaticMarkup(
      <RiskPage
        portfolios={[{ id: "pf-1", name: "Danh mục VN", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-10-23T00:00:00Z" }]}
        portfoliosLoading={false}
        portfoliosError={null}
        selectedPortfolioId="pf-1"
        onRetryPortfolios={() => {}}
        initialData={{
          risk: {
            portfolio_id: "pf-1",
            as_of: "2026-10-23",
            period,
            data_status: "partial",
            parameters: { annualization_days: 252, risk_free_rate: "0.00" },
            benchmark_code: "VN-Index",
            drawdown_series: [],
            metrics: {
              volatility: { value: null, unit: "percent", as_of: "2026-10-23", period, status: "insufficient_data", reason: "insufficient_observations", observations: 0 },
              max_drawdown: { value: null, unit: "percent", as_of: "2026-10-23", period, status: "insufficient_data", reason: "insufficient_observations", observations: 0 },
              sharpe: { value: null, unit: "ratio", as_of: "2026-10-23", period, status: "insufficient_data", reason: "insufficient_observations", observations: 0 },
              var_95_1d: { value: null, status: "insufficient_data" },
              beta_benchmark: { value: null, status: "insufficient_data", reason: "insufficient_observations", observations: 0 },
            },
            concentration: {
              largest_position: { value: "100.00", unit: "percent", as_of: "2026-10-23", period, status: "ok", reason: null, observations: 1 },
              largest_position_symbol: "AAPL",
            },
            correlation: {
              symbols: [],
              symbols_total: 0,
              status: "insufficient_data",
              reason: "Chưa đủ dữ liệu tương quan giữa các mã.",
              matrix: [],
            },
          },
          riskProfile: null,
        }}
      />,
    );
    expect(html).toContain("Chưa có dữ liệu phiên");
    expect(html).not.toContain("2026-10-23 → 2026-10-23");
  });
});
