/**
 * Màn Rủi ro danh mục trên giao diện v2 (G-UI1 · L5, T13). Cùng 8 ca và cùng đối chiếu với getRisk như bộ v1.
 * Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on (xem playwright.config.ts).
 *
 * Dựng dữ liệu qua API thật (đăng ký, đăng nhập, danh mục, giao dịch) thay vì form v1, nên ca này
 * không phụ thuộc form v1 và chạy được trước khi A3 hoàn tất.
 */
import { randomBytes, randomUUID } from "node:crypto";
import { expect, type APIRequestContext, type Page } from "@playwright/test";
import type { RiskAnalytics } from "../src/features/risk/risk-data";
import { attachSafeScreenshot, seed, test as base, trackBrowserErrors } from "./fixtures";
import { provisionRiskFixtures, type ProvisionSummary } from "./provision";
import { expectRiskScreenMatchesApi, formatValue, postTransaction, reasonLabels } from "./risk";

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const tag = Date.now().toString(36);
const SYMBOLS_21 = Array.from({ length: 21 }, (_, index) => `M${String(index + 1).padStart(2, "0")}`);
const LONG_HISTORY_OPEN = "2026-09-15";
const HISTORY_SYMBOL = "MSFT";
const LAST_SEED_SESSION = seed.latestSeedDate;
const MISSING_PORTFOLIO = "00000000-0000-4000-8000-000000000000";

let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>> | undefined;
let provision: ProvisionSummary | null = null;
let provisionError: string | null = null;

// Cổng đăng nhập giới hạn 5 lần/phút theo IP: cả tệp đăng nhập một lần rồi tái sử dụng phiên.
const test = base.extend<{ investor: Page }>({
  investor: async ({ browser }, use) => {
    if (!storageState) throw new Error("Chưa đăng nhập tài khoản thử nghiệm của ca v2.");
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
    const page = await context.newPage();
    // Giữ nhịp dưới ngưỡng api_by_ip (120r/m burst=60) trên cùng IP loopback mà không restart edge.
    await page.waitForTimeout(5_000);
    await use(page);
    await context.close();
  },
});

test.beforeAll(async ({ playwright }) => {
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const email = `t13-v2-${tag}-${randomUUID()}@example.com`;
    const password = `Aa7!${randomBytes(18).toString("hex")}`;
    const register = await api.post("/api/v1/auth/register", { data: { email, password }, headers: { Origin: origin } });
    expect(register.ok(), `đăng ký tài khoản thử nghiệm: HTTP ${register.status()}`).toBe(true);
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }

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

async function csrfOf(page: Page): Promise<string> {
  const reply = await page.request.get("/api/v1/auth/me");
  expect(reply.ok(), "đọc phiên").toBe(true);
  return (await reply.json() as { csrf_token: string }).csrf_token;
}

/** Tạo danh mục qua API; trả về ID. Tên gắn thẻ lượt chạy để không lẫn với dữ liệu khác. */
async function createPortfolio(page: Page, name: string): Promise<string> {
  const reply = await page.request.post("/api/v1/portfolios", {
    headers: { "X-CSRF-Token": await csrfOf(page), "Idempotency-Key": randomUUID(), Origin: origin },
    data: { name: `${name} ${tag}`, base_currency: "USD" },
  });
  expect(reply.status(), `tạo danh mục: ${await reply.text()}`).toBe(201);
  return (await reply.json() as { id: string }).id;
}

async function fetchRisk(page: Page, portfolioId: string, period: string, asOf: string): Promise<RiskAnalytics> {
  const query = new URLSearchParams({ period });
  if (asOf) query.set("as_of", asOf);
  const reply = await page.request.get(`/api/v1/portfolios/${encodeURIComponent(portfolioId)}/risk?${query}`);
  expect(reply.ok(), `getRisk trả HTTP ${reply.status()}`).toBe(true);
  return await reply.json() as RiskAnalytics;
}

/** Đặt kỳ và ngày chốt bằng ô của giao diện v2, rồi chờ kết quả mới hiện xong. */
async function applyRiskFilter(page: Page, period: string, asOf: string) {
  await page.getByLabel("Kỳ tính").selectOption(period);
  await page.getByLabel("Ngày chốt tùy chọn").fill(asOf);
  await page.getByRole("button", { name: "Áp dụng ngày chốt" }).click();
  await expect(page.getByText("Đang tải dữ liệu rủi ro")).toHaveCount(0);
  await expect(page.locator(".risk-summary time").first()).toHaveText(asOf);
}

async function openRisk(page: Page, portfolioId: string, query = "") {
  await page.goto(`/#/rui-ro?p=${encodeURIComponent(portfolioId)}${query}`);
  await expect(page.getByRole("heading", { name: "Rủi ro danh mục", level: 1 })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Đang tải dữ liệu rủi ro")).toHaveCount(0, { timeout: 20_000 });
}

function metricCard(page: Page, title: string) {
  return page.locator("article.risk-metric").filter({ has: page.getByRole("heading", { name: title, exact: true }) });
}

test("T13 · mở Rủi ro từ chi tiết danh mục và đối chiếu getRisk", async ({ investor: page }, testInfo) => {
  const errors = trackBrowserErrors(page);
  const id = await createPortfolio(page, "T13 v2 chi tiết");
  await postTransaction(page, `/portfolios/${id}`, { type: "deposit", trade_date: seed.depositDate, amount: "1000.00" }, origin);
  await postTransaction(page, `/portfolios/${id}`, {
    type: "buy", trade_date: seed.buyDate, symbol: seed.symbol, quantity: "5", price: "100.00", fee: "2.00",
  }, origin);

  await page.goto(`/#/danh-muc?p=${id}`);
  await expect(page.getByRole("link", { name: "Xem rủi ro" })).toBeVisible({ timeout: 20_000 });
  await page.getByRole("link", { name: "Xem rủi ro" }).click();
  // Kỳ mặc định của Danh mục là 1 tháng; liên kết phải giữ đúng ID và kỳ đó.
  await expect(page).toHaveURL(new RegExp(`#/rui-ro\\?p=${id}&period=1M`));
  await expect(page.getByRole("heading", { name: "Rủi ro danh mục", level: 1 })).toBeVisible();
  await expect(page.getByLabel("Kỳ tính")).toHaveValue("1M");

  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, id, "ALL", LAST_SEED_SESSION);
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.locator(".risk-summary")).toContainText("Dữ liệu mô phỏng");
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-du-mau");

  await page.getByRole("link", { name: "← Chi tiết danh mục" }).click();
  await expect(page).toHaveURL(new RegExp(`#/danh-muc\\?p=${id}`));
  expect(errors).toEqual([]);
});

test("T13 · mở Rủi ro từ Danh mục giữ kỳ đang xem và đối chiếu cùng kỳ, as_of", async ({ investor: page }, testInfo) => {
  const id = await createPortfolio(page, "T13 v2 từ Dashboard");
  await postTransaction(page, `/portfolios/${id}`, { type: "deposit", trade_date: seed.depositDate, amount: "1000.00" }, origin);
  await postTransaction(page, `/portfolios/${id}`, {
    type: "buy", trade_date: seed.buyDate, symbol: seed.symbol, quantity: "5", price: "100.00", fee: "2.00",
  }, origin);

  await page.goto(`/#/danh-muc?p=${id}`);
  await page.getByRole("button", { name: "3 tháng", exact: true }).click();
  await expect(page.getByRole("link", { name: "Xem rủi ro" })).toBeVisible();
  await page.getByRole("link", { name: "Xem rủi ro" }).click();
  await expect(page).toHaveURL(new RegExp(`#/rui-ro\\?p=${id}&period=3M`));
  await expect(page.getByLabel("Kỳ tính")).toHaveValue("3M");

  await applyRiskFilter(page, "3M", LAST_SEED_SESSION);
  const api = await fetchRisk(page, id, "3M", LAST_SEED_SESSION);
  expect(api.period.type).toBe("3M");
  await expectRiskScreenMatchesApi(page, api);
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-tu-danh-muc");
});

test("T13 · chỉ số đủ 20 lợi suất khớp getRisk", async ({ investor: page }, testInfo) => {
  needsProvisionedData();
  const id = await createPortfolio(page, "T13 v2 lịch sử dài");
  await postTransaction(page, `/portfolios/${id}`, { type: "deposit", trade_date: LONG_HISTORY_OPEN, amount: "1000.00" }, origin);
  await postTransaction(page, `/portfolios/${id}`, {
    type: "buy", trade_date: LONG_HISTORY_OPEN, symbol: HISTORY_SYMBOL, quantity: "5", price: "100.00", fee: "0.00",
  }, origin);

  await openRisk(page, id);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, id, "ALL", LAST_SEED_SESSION);
  expect(api.metrics.volatility.observations ?? 0).toBeGreaterThanOrEqual(20);
  expect(api.metrics.volatility.status).toBe("ok");
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.getByRole("heading", { name: "Tương quan Pearson" })).toBeVisible();
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-du-20-quan-sat");
});

test("T13 · lịch sử ngắn hiện — kèm lý do và khớp getRisk", async ({ investor: page }, testInfo) => {
  const id = await createPortfolio(page, "T13 v2 lịch sử ngắn");
  await postTransaction(page, `/portfolios/${id}`, { type: "deposit", trade_date: seed.depositDate, amount: "1000.00" }, origin);

  await openRisk(page, id);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, id, "ALL", LAST_SEED_SESSION);
  expect(api.metrics.volatility.status).toBe("insufficient_data");
  expect(api.metrics.sharpe.status).toBe("insufficient_data");
  await expectRiskScreenMatchesApi(page, api);
  const card = metricCard(page, "Volatility");
  await expect(card.locator("strong")).toHaveText("—");
  await expect(card).toContainText(reasonLabels.insufficient_observations);
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-lich-su-ngan");
});

test("T13 · thiếu giá hiện — kèm cặp mã/phiên và khớp getRisk", async ({ investor: page }, testInfo) => {
  const id = await createPortfolio(page, "T13 v2 thiếu giá");
  await postTransaction(page, `/portfolios/${id}`, { type: "deposit", trade_date: seed.unpricedSession, amount: "1000.00" }, origin);
  await postTransaction(page, `/portfolios/${id}`, {
    type: "buy", trade_date: seed.unpricedSession, symbol: seed.symbol, quantity: "5", price: "100.00", fee: "0.00",
  }, origin);

  await openRisk(page, id);
  await applyRiskFilter(page, "ALL", LAST_SEED_SESSION);
  const api = await fetchRisk(page, id, "ALL", LAST_SEED_SESSION);
  expect(api.data_status).toBe("missing_prices");
  expect(api.missing_prices).toContainEqual({ symbol: seed.symbol, date: seed.unpricedSession });
  await expectRiskScreenMatchesApi(page, api);

  // MDD không tính được khi thiếu giá: hiện — kèm lý do, không hiện số.
  const mdd = metricCard(page, "Mức sụt giảm tối đa (MDD)");
  await expect(mdd.locator("strong")).toHaveText("—");
  await expect(mdd).toContainText(reasonLabels.missing_prices);
  await page.locator(".risk-missing summary").click();
  await expect(page.locator(".risk-missing")).toContainText(`${seed.symbol} · ${seed.unpricedSession}`);
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-thieu-gia");
});

test("T13 · NAV bằng 0 hiện bảng rỗng và lý do", async ({ investor: page }, testInfo) => {
  const id = await createPortfolio(page, "T13 v2 NAV 0");
  await postTransaction(page, `/portfolios/${id}`, { type: "deposit", trade_date: seed.depositDate, amount: "1000.00" }, origin);
  await postTransaction(page, `/portfolios/${id}`, { type: "withdrawal", trade_date: seed.depositDate, amount: "1000.00" }, origin);

  await openRisk(page, id);
  await applyRiskFilter(page, "ALL", seed.depositDate);
  const api = await fetchRisk(page, id, "ALL", seed.depositDate);
  expect(api.concentration.cash_weight.value).toBeNull();
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.locator(".risk-panel").filter({ hasText: "Tập trung vốn" })).toContainText("NAV bằng 0 tại ngày chốt.");
  await expect(page.locator(".risk-weight-table tbody tr td").first()).toContainText("NAV bằng 0 tại ngày chốt.");
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-nav-0");
});

test("T13 · 21 mã, heatmap 20 mã và ngành Chưa phân loại", async ({ investor: page }, testInfo) => {
  needsProvisionedData();
  const id = await createPortfolio(page, "T13 v2 21 mã");
  const path = `/portfolios/${id}`;
  await postTransaction(page, path, { type: "deposit", trade_date: seed.depositDate, amount: "2100.00" }, origin);
  for (const symbol of SYMBOLS_21) {
    await postTransaction(page, path, {
      type: "buy", trade_date: seed.depositDate, symbol, quantity: "1", price: "100.00", fee: "0.00",
    }, origin);
  }

  await openRisk(page, id);
  await applyRiskFilter(page, "ALL", seed.depositDate);
  const api = await fetchRisk(page, id, "ALL", seed.depositDate);
  expect(api.correlation.symbols_total).toBe(21);
  expect(api.correlation.symbols).toHaveLength(20);
  await expectRiskScreenMatchesApi(page, api);
  await expect(page.getByText("Hiển thị 20 / 21 mã đang nắm giữ.")).toBeVisible();
  const sectorTable = page.locator(".risk-weight-tables .risk-weight-table").nth(1);
  await expect(sectorTable).toContainText("Chưa phân loại");
  await expect(sectorTable).not.toContainText("unclassified");
  const label = sectorTable.locator("tbody tr").filter({ has: page.getByRole("rowheader", { name: "Chưa phân loại" }) });
  await expect(label).toContainText(formatValue({ value: "4.76", unit: "percent" }));
  await attachSafeScreenshot(page, testInfo, "v2-rui-ro-21-ma");
});

test("T13 · lỗi 404 khi mở danh mục không tồn tại", async ({ investor: page }) => {
  await page.goto(`/#/rui-ro?p=${MISSING_PORTFOLIO}`);
  await expect(page.getByRole("alert")).toContainText("Không tải được dữ liệu rủi ro");
  await expect(page.getByRole("button", { name: "Thử lại" })).toHaveCount(0);
});
