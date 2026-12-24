/** Ca Playwright màn hình rủi ro T13 trên stack HTTPS thử nghiệm (T16-IMP-2). */
import { expect, type BrowserContext, type Page } from "@playwright/test";
import type { Asset, Holdings, Portfolio } from "../src/api/types";
import type { Performance } from "../src/features/dashboard/dashboard-data";
import type { RiskAnalytics } from "../src/features/risk/risk-data";
import {
  apiResponse, attachSafeScreenshot, captureCase, createPortfolio, newInvestor, saveTrade, seed, test as base, trackBrowserErrors,
} from "./fixtures";
import { provisionRiskFixtures, type ProvisionSummary } from "./provision";
import { applyRiskFilter, expectRiskScreenMatchesApi, fetchRisk, formatValue, postTransaction, reasonLabels } from "./risk";

const baseURL = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const SYMBOLS_21 = Array.from({ length: 21 }, (_, index) => `M${String(index + 1).padStart(2, "0")}`);
const LONG_HISTORY_OPEN = "2026-09-15";
const HISTORY_SYMBOL = "MSFT";
const LAST_SEED_SESSION = seed.latestSeedDate;

let provision: ProvisionSummary | null = null;
let provisionError: string | null = null;

// Cổng đăng nhập của bản demo giới hạn 5 yêu cầu/phút theo IP, nên cả tệp dùng chung
// một tài khoản: đăng nhập một lần rồi tái sử dụng storageState cho các ca sau.
let sharedState: Awaited<ReturnType<BrowserContext["storageState"]>> | undefined;

const test = base.extend<{ investor: Page }>({
  investor: async ({ browser, baseURL }, use) => {
    if (!sharedState) {
      const context = await browser.newContext({ baseURL, ignoreHTTPSErrors: true });
      const page = await context.newPage();
      await newInvestor(page);
      sharedState = await context.storageState();
      await use(page);
      await context.close();
      return;
    }
    const context = await browser.newContext({ baseURL, ignoreHTTPSErrors: true, storageState: sharedState });
    const page = await context.newPage();
    // Giữ nhịp dưới ngưỡng api_by_ip (120r/m burst=60) trên cùng IP loopback mà không restart edge.
    await page.waitForTimeout(8_000);
    await page.goto("/portfolios");
    await expect(page.getByRole("heading", { name: "Danh mục của bạn" })).toBeVisible();
    await use(page);
    await context.close();
  },
});

test.afterEach(async ({ investor }, testInfo) => captureCase(investor, testInfo));

test.beforeAll(() => {
  try {
    provision = provisionRiskFixtures();
  } catch (error) {
    provisionError = error instanceof Error ? error.message.split("\n")[0] : String(error);
  }
});

// Không skip: thiếu dữ liệu bổ sung là lỗi của lượt chạy, ca phải đỏ thay vì bị bỏ qua.
function needsProvisionedData() {
  expect(
    provision,
    provisionError ?? "Chưa nạp dữ liệu bổ sung: cần IPRM_E2E_COMPOSE_PROJECT (và IPRM_E2E_PROVISION_VIA=host hoặc IPRM_E2E_WSL_ROOT).",
  ).not.toBeNull();
}

async function openRiskFromDetail(page: import("@playwright/test").Page, portfolioPath: string) {
  await page.goto(portfolioPath);
  const riskButton = page.getByRole("button", { name: "Xem rủi ro" });
  await expect(riskButton).toBeVisible();
  const reply = apiResponse(page, `${portfolioPath}/risk`);
  await riskButton.click();
  const request = await reply;
  expect(new URL(request.url()).searchParams.get("period") ?? "").toBeTruthy();
  await expect(page).toHaveURL(`${portfolioPath}/risk`);
  await expect(page.getByRole("heading", { name: "Rủi ro danh mục" })).toBeVisible();
}

test("T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk", async ({ investor: page }, testInfo) => {
  const errors = trackBrowserErrors(page);
  const path = await createPortfolio(page, "T16 rủi ro đủ mẫu");
  await saveTrade(page, { type: "deposit", date: seed.depositDate, amount: "1000.00" });
  await saveTrade(page, { type: "buy", date: seed.buyDate, quantity: "5", price: "100.00", fee: "2.00" });

  await openRiskFromDetail(page, path);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, path, "ALL", LAST_SEED_SESSION);
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.locator(".risk-summary")).toContainText("Dữ liệu mô phỏng");
  await attachSafeScreenshot(page, testInfo, "rui-ro-du-mau");

  // Quay lại danh mục và mở Dashboard từ chính màn rủi ro.
  await page.getByRole("button", { name: "← Chi tiết danh mục" }).click();
  await expect(page).toHaveURL(path);
  await page.getByRole("button", { name: "Xem Dashboard" }).click();
  await expect(page).toHaveURL(`${path}/dashboard`);
  expect(errors).toEqual([]);
});

test("T13 · mở Rủi ro từ Dashboard và đối chiếu cùng kỳ, as_of", async ({ investor: page }, testInfo) => {
  const path = await createPortfolio(page, "T16 rủi ro mở từ Dashboard");
  await saveTrade(page, { type: "deposit", date: seed.depositDate, amount: "1000.00" });
  await saveTrade(page, { type: "buy", date: seed.buyDate, quantity: "5", price: "100.00", fee: "2.00" });

  await page.goto(`${path}/dashboard`);
  await expect(page.getByRole("heading", { name: "Hiệu suất danh mục" })).toBeVisible();
  const riskReply = apiResponse(page, `${path}/risk`);
  await page.getByRole("button", { name: "Xem rủi ro" }).click();
  await riskReply;
  await expect(page).toHaveURL(`${path}/risk`);
  await applyRiskFilter(page, "1M", LAST_SEED_SESSION);
  const api = await fetchRisk(page, path, "1M", LAST_SEED_SESSION);
  expect(api.period.type).toBe("1M");
  await expectRiskScreenMatchesApi(page, api);
  await attachSafeScreenshot(page, testInfo, "rui-ro-tu-dashboard");
});

test("T13 · chỉ số đủ 20 lợi suất khớp getRisk", async ({ investor: page }, testInfo) => {
  needsProvisionedData();
  const path = await createPortfolio(page, "T16 rủi ro lịch sử dài");
  await saveTrade(page, { type: "deposit", date: LONG_HISTORY_OPEN, amount: "1000.00" });
  await saveTrade(page, { type: "buy", date: LONG_HISTORY_OPEN, quantity: "5", price: "100.00", fee: "0.00", symbol: HISTORY_SYMBOL });

  await openRiskFromDetail(page, path);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, path, "ALL", LAST_SEED_SESSION);
  expect(api.metrics.volatility.observations ?? 0).toBeGreaterThanOrEqual(20);
  expect(api.metrics.volatility.status).toBe("ok");
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.getByRole("heading", { name: "Tương quan Pearson" })).toBeVisible();
  await attachSafeScreenshot(page, testInfo, "rui-ro-du-20-quan-sat");
});

test("T13 · lịch sử ngắn hiện — kèm lý do và khớp getRisk", async ({ investor: page }, testInfo) => {
  const path = await createPortfolio(page, "T16 rủi ro lịch sử ngắn");
  await saveTrade(page, { type: "deposit", date: seed.depositDate, amount: "1000.00" });

  await openRiskFromDetail(page, path);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, path, "ALL", LAST_SEED_SESSION);
  expect(api.metrics.volatility.status).toBe("insufficient_data");
  expect(api.metrics.sharpe.status).toBe("insufficient_data");
  await expectRiskScreenMatchesApi(page, api);
  const card = page.locator("article.risk-metric").filter({ has: page.getByRole("heading", { name: "Volatility" }) });
  await expect(card.locator("strong")).toHaveText("—");
  await expect(card).toContainText(reasonLabels.insufficient_observations);
  await attachSafeScreenshot(page, testInfo, "rui-ro-lich-su-ngan");
});

test("T13 · thiếu giá hiện — kèm cặp mã/phiên và khớp getRisk", async ({ investor: page }, testInfo) => {
  const path = await createPortfolio(page, "T16 rủi ro thiếu giá");
  await saveTrade(page, { type: "deposit", date: seed.unpricedSession, amount: "1000.00" });
  await saveTrade(page, { type: "buy", date: seed.unpricedSession, quantity: "5", price: "100.00", fee: "0.00" });

  await openRiskFromDetail(page, path);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, path, "ALL", LAST_SEED_SESSION);
  const query = new URLSearchParams({ period: "ALL", as_of: LAST_SEED_SESSION });
  const [performanceReply, portfolioReply, holdingsReply, assetsReply] = await Promise.all([
    page.request.get(`/api/v1${path}/performance?${query}`),
    page.request.get(`/api/v1${path}`),
    page.request.get(`/api/v1${path}/holdings?as_of=${LAST_SEED_SESSION}`),
    page.request.get(`/api/v1/assets?q=${seed.symbol}`),
  ]);
  const performance = performanceReply.ok() ? await performanceReply.json() as Performance : null;
  const portfolio = portfolioReply.ok() ? await portfolioReply.json() as Portfolio & { kind: "real" | "paper" } : null;
  const holdings = holdingsReply.ok() ? await holdingsReply.json() as Holdings : null;
  const assets = assetsReply.ok() ? await assetsReply.json() as { items: Asset[] } : null;
  const listings = assets?.items.filter(({ symbol }) => symbol === seed.symbol)
    .map(({ symbol, exchange }) => ({ symbol, exchange }));
  const mdd = page.locator("article.risk-metric").filter({ has: page.getByRole("heading", { name: "Mức sụt giảm tối đa (MDD)" }) });
  // Chỉ nộp các trường phân tích tổng hợp cần để đối chiếu ca CI công khai.
  await testInfo.attach("t13-missing-prices-comparison", {
    contentType: "application/json",
    body: JSON.stringify({
      requested: { period: "ALL", as_of: LAST_SEED_SESSION },
      portfolio: { base_currency: portfolio?.base_currency, kind: portfolio?.kind },
      positions: holdings?.positions.map(({ symbol, exchange }) => ({ symbol, exchange })),
      listings,
      duplicate_symbol: listings === undefined ? null : new Set(listings.map(({ exchange }) => exchange)).size > 1,
      getRisk: {
        as_of: api.as_of, period: api.period, data_status: api.data_status, data_reason: api.data_reason,
        max_drawdown: api.metrics.max_drawdown,
        missing_prices: api.missing_prices.map(({ symbol, date }) => ({ symbol, date })),
      },
      getPerformance: {
        http_status: performanceReply.status(), as_of: performance?.as_of, period: performance?.period,
        data_status: performance?.data_status, data_reason: performance?.data_reason, twr: performance?.twr,
        missing_prices: performance?.missing_prices.map(({ symbol, date }) => ({ symbol, date })),
        series: performance?.series.map(({ date, nav, daily_return }) => ({ date, nav, daily_return })),
      },
      ui_mdd: await mdd.allTextContents(),
    }, null, 2),
  });
  expect(api.data_status).toBe("missing_prices");
  expect(api.missing_prices).toContainEqual({ symbol: seed.symbol, date: seed.unpricedSession });
  await expectRiskScreenMatchesApi(page, api);
  await expect(mdd.locator("strong")).toHaveText("—");
  await expect(mdd).toContainText(reasonLabels.missing_prices);
  await page.locator(".risk-missing summary").click();
  await expect(page.locator(".risk-missing")).toContainText(`${seed.symbol} · ${seed.unpricedSession}`);
  await attachSafeScreenshot(page, testInfo, "rui-ro-thieu-gia");
});

test("T13 · NAV bằng 0 hiện bảng rỗng và lý do", async ({ investor: page }, testInfo) => {
  const path = await createPortfolio(page, "T16 rủi ro NAV 0");
  await saveTrade(page, { type: "deposit", date: seed.depositDate, amount: "1000.00" });
  await saveTrade(page, { type: "withdrawal", date: seed.depositDate, amount: "1000.00" });

  await openRiskFromDetail(page, path);
  await applyRiskFilter(page, "ALL", seed.depositDate);
  const api = await fetchRisk(page, path, "ALL", seed.depositDate);
  expect(api.concentration.cash_weight.value).toBeNull();
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.locator(".risk-panel").filter({ hasText: "Tập trung vốn" })).toContainText("NAV bằng 0 tại ngày chốt.");
  await expect(page.locator(".risk-weight-table tbody tr td").first()).toContainText("NAV bằng 0 tại ngày chốt.");
  await attachSafeScreenshot(page, testInfo, "rui-ro-nav-0");
});

test("T13 · 21 mã, heatmap 20 mã và ngành Chưa phân loại", async ({ investor: page }, testInfo) => {
  needsProvisionedData();
  const path = await createPortfolio(page, "T16 rủi ro 21 mã");
  await postTransaction(page, path, { type: "deposit", trade_date: seed.depositDate, amount: "2100.00" }, baseURL);
  for (const symbol of SYMBOLS_21) {
    await postTransaction(page, path, {
      type: "buy", trade_date: seed.depositDate, symbol, quantity: "1", price: "100.00", fee: "0.00",
    }, baseURL);
  }

  await openRiskFromDetail(page, path);
  await applyRiskFilter(page, "ALL", seed.depositDate);
  const api = await fetchRisk(page, path, "ALL", seed.depositDate);
  expect(api.correlation.symbols_total).toBe(21);
  expect(api.correlation.symbols).toHaveLength(20);
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.getByText("Hiển thị 20 / 21 mã đang nắm giữ.")).toBeVisible();
  const sectorTable = page.locator(".risk-weight-tables .risk-weight-table").nth(1);
  await expect(sectorTable).toContainText("Chưa phân loại");
  await expect(sectorTable).not.toContainText("unclassified");
  const label = sectorTable.locator("tbody tr").filter({ has: page.getByRole("rowheader", { name: "Chưa phân loại" }) });
  await expect(label).toContainText(formatValue({ value: "4.76", unit: "percent" }));
  await attachSafeScreenshot(page, testInfo, "rui-ro-21-ma");
});

test("T13 · lỗi 404 khi mở danh mục không tồn tại", async ({ investor: page }) => {
  void (await page.goto(`/portfolios/00000000-0000-4000-8000-000000000000/risk`));
  await expect(page.getByRole("alert")).toContainText("Không tải được dữ liệu rủi ro");
  await expect(page.getByRole("button", { name: "Thử lại" })).toHaveCount(0);
});
