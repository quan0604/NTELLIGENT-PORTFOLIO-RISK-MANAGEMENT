import { randomUUID } from "node:crypto";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";
import { seed } from "./fixtures";

/**
 * T10 (bổ sung lượt 2) · Hiệu suất của màn Danh mục v2 với vị thế mua vào phiên mở cửa thiếu giá.
 * Fixture giữ như frontend/e2e/portfolio.e2e.ts:205 (v1): nạp tiền và mua AAPL tại 2026-10-12
 * (phiên XNYS mở cửa nhưng gói giá chỉ có close từ 13/10). Lấy as_of từ phản hồi định giá rồi chọn kỳ Tất cả.
 * Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;

let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>>;

const test = base.extend<{ appPage: Page }>({
  appPage: async ({ browser }, use) => {
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
    const page = await context.newPage();
    await use(page);
    await context.close();
  },
});

test.beforeAll(async ({ playwright }) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD cho tài khoản quản trị thử nghiệm.");
  }
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

async function csrf(page: Page): Promise<string> {
  const reply = await page.request.get("/api/v1/auth/me");
  expect(reply.ok()).toBe(true);
  return ((await reply.json()) as { csrf_token: string }).csrf_token;
}

function writeHeaders(token: string): Record<string, string> {
  return { "X-CSRF-Token": token, "Idempotency-Key": randomUUID(), Origin: origin };
}

async function createUsdPortfolio(page: Page, name: string): Promise<string> {
  const reply = await page.request.post("/api/v1/portfolios", {
    headers: writeHeaders(await csrf(page)),
    data: { name, base_currency: "USD" },
  });
  expect(reply.status(), `tạo danh mục ${name}: ${await reply.text()}`).toBe(201);
  const body = (await reply.json()) as { id: string; base_currency: string };
  expect(body.base_currency).toBe("USD");
  return body.id;
}

async function seedTrade(page: Page, portfolioId: string, trade: Record<string, string>): Promise<void> {
  const reply = await page.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
    headers: writeHeaders(await csrf(page)),
    data: trade,
  });
  expect(reply.status(), `ghi ${trade.type}: ${await reply.text()}`).toBe(201);
}

test("T10 · Hiệu suất Danh mục v2 hiện thiếu giá của phiên mua với TWR —", async ({ appPage: page }) => {
  const portfolioId = await createUsdPortfolio(page, `T10 v2 ${Date.now().toString(36)}`);
  // Fixture v1 T10: nạp và mua vào phiên XNYS mở cửa nhưng chưa có close trong gói giá.
  await seedTrade(page, portfolioId, { type: "deposit", trade_date: seed.unpricedSession, amount: seed.deposit });
  await seedTrade(page, portfolioId, {
    type: "buy", trade_date: seed.unpricedSession, symbol: seed.symbol,
    quantity: seed.buyQuantity, price: seed.buyPrice, fee: seed.buyFee,
  });

  // Mở màn Danh mục v2 và lấy as_of từ chính phản hồi định giá của lần tải đầu.
  const firstValuation = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/valuation` &&
    response.request().method() === "GET",
  );
  await page.goto(`/#/danh-muc?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Hiệu suất", exact: true })).toBeVisible({ timeout: 20_000 });
  const valuationBody = (await (await firstValuation).json()) as { as_of: string };
  const asOf = valuationBody.as_of;

  // Chọn kỳ Tất cả; bắt đúng cặp request định giá + hiệu suất phát sinh từ thao tác này.
  const secondValuation = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/valuation` &&
    response.request().method() === "GET",
  );
  const performanceReply = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === `/api/v1/portfolios/${portfolioId}/performance` &&
      url.searchParams.get("period") === "ALL" &&
      response.request().method() === "GET";
  });
  await page.getByRole("group", { name: "Kỳ hiệu suất" }).getByRole("button", { name: "Tất cả", exact: true }).click();
  const valuationAfter = (await (await secondValuation).json()) as { as_of: string };
  const performanceResponse = await performanceReply;
  const performanceRequestUrl = new URL(performanceResponse.request().url());
  const performance = (await performanceResponse.json()) as {
    portfolio_id: string;
    as_of: string;
    twr: { value: string | null; reason?: string };
    missing_prices: { symbol: string; date: string }[];
    period: { type: string };
  };

  console.log(`[T10] valuation.as_of=${asOf} (lần sau: ${valuationAfter.as_of})`);
  console.log(`[T10] request=${performanceRequestUrl.pathname}${performanceRequestUrl.search}`);
  console.log(`[T10] response=${JSON.stringify(performance)}`);

  // 1) Request hiệu suất đúng danh mục, period=ALL, as_of lấy từ phản hồi định giá.
  expect(performanceRequestUrl.pathname, "đúng danh mục").toBe(`/api/v1/portfolios/${portfolioId}/performance`);
  expect(performanceRequestUrl.searchParams.get("period")).toBe("ALL");
  expect(performanceRequestUrl.searchParams.get("as_of"), "as_of lấy từ định giá").toBe(valuationAfter.as_of);
  expect(performance.as_of).toBe(valuationAfter.as_of);
  expect(performance.portfolio_id).toBe(portfolioId);
  expect(performance.period.type).toBe("ALL");

  // 2) Phản hồi đúng hợp đồng thiếu giá.
  expect(performance.twr).toMatchObject({ value: null, reason: "missing_prices" });
  expect(performance.missing_prices).toContainEqual({ symbol: seed.symbol, date: seed.unpricedSession });

  // 3) UI phần Hiệu suất: chờ đúng dữ liệu kỳ ALL đã render, rồi kiểm TWR — và thông báo cặp thiếu giá.
  const performanceSection = page.getByRole("region", { name: "Hiệu suất", exact: true });
  const periodStart = (performance as unknown as { period: { start: string } }).period.start;
  const periodEnd = (performance as unknown as { period: { end: string } }).period.end;
  await expect(performanceSection).toContainText(`Kỳ ${periodStart} – ${periodEnd}`, { timeout: 15_000 });
  const twrCard = performanceSection.locator(".v2-metric-card").filter({ hasText: "Lợi suất theo thời gian (TWR)" });
  await expect(twrCard).toContainText("—");
  const pair = `${seed.symbol} · ${seed.unpricedSession}`;
  const pairMatches = page.getByText(pair, { exact: false });
  const pairCount = await pairMatches.count();
  const notices = await page.getByRole("status").allInnerTexts();
  console.log(`[T10] UI: số khớp "${pair}" = ${pairCount}; role=status = ${JSON.stringify(notices)}`);
  console.log(`[T10] UI TWR: ${await twrCard.innerText()}`);
  console.log(`[T10] UI phần Hiệu suất: ${await performanceSection.innerText()}`);
  await expect(pairMatches.first(), `UI phải nêu đúng cặp thiếu giá ${pair}`).toBeVisible();
});
