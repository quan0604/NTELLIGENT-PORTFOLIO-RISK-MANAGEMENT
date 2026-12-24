import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, type APIRequestContext, type Page } from "@playwright/test";
import { paceApiBucket, test } from "./fixtures";

test.afterEach(async () => {
  await paceApiBucket(20_000);
});

/**
 * B1/T27 — bằng chứng UI trên API thật cho FX-1, FX-2, FX-3 và trùng symbol hai sàn.
 * Fixture nạp bằng frontend/e2e/provision-b1.py (IPRM_E2E_COMPOSE_PROJECT + PROVISION_VIA=host).
 * Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>>;

/**
 * Tải trang với thử lại khi gặp net::ERR_NETWORK_CHANGED (lỗi tạm khi mạng đổi trạng thái; xem
 * docs/tv1/t37/ban-giao-t37.md mục 11.3). Chỉ thử lại thao tác GET điều hướng, chạy lại an toàn.
 * Cửa sổ thử lại thật, tính từ hằng số và điều kiện `elapsed + delay <= timeout - dự trữ` (timeout ca 45 s,
 * playwright.config.ts; dự trữ 10 s; ngân sách chờ 35 s):
 * - Lũy kế các lần chờ nếu goto tức thời: 2, 6, 14, 26, 40 s.
 * - Lần chờ 14 s (sau 26 s đã chờ) vượt 35 s nên không bao giờ được dùng, dù mảng có 5 mục.
 * - Lần chờ 12 s chỉ chạy khi thời gian đã dùng (chờ + goto) không quá 23 s, tức là tổng goto các lần trước không quá 9 s.
 * Vậy tối đa 4 lần thử lại, tổng chờ tối đa 26 s (2+4+8+12), tổng 5 lần goto; thời gian goto cũng tính vào ngân sách nên cửa sổ có thể ngắn hơn.
 * Mỗi lần thử lại được ghi vào annotations của ca để báo cáo không che hạ tầng.
 */
const GOTO_RETRY_DELAYS_MS = [2_000, 4_000, 8_000, 12_000, 14_000]; // mục 14 s không bao giờ dùng ở timeout 45 s
const GOTO_RESERVE_MS = 10_000;
const testStartedAt = new Map<string, number>();

async function gotoStable(page: Page, url: string): Promise<void> {
  const info = test.info();
  if (!testStartedAt.has(info.testId)) testStartedAt.set(info.testId, Date.now());
  const started = testStartedAt.get(info.testId)!;
  for (let attempt = 0; ; attempt += 1) {
    try {
      await page.goto(url);
      return;
    } catch (error) {
      const message = String(error);
      const delay = GOTO_RETRY_DELAYS_MS[attempt];
      const elapsed = Date.now() - started;
      const fits = delay !== undefined && elapsed + delay <= info.timeout - GOTO_RESERVE_MS;
      if (!message.includes("net::ERR_NETWORK_CHANGED") || !fits) throw error;
      info.annotations.push({
        type: "goto-retry",
        description: `${url} · lần thử ${attempt + 1} · net::ERR_NETWORK_CHANGED · chờ ${delay} ms`,
      });
      await page.waitForTimeout(delay);
    }
  }
}

function provisionB1(): void {
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  if (!project || process.env.IPRM_E2E_PROVISION_VIA !== "host") {
    throw new Error("Đặt IPRM_E2E_COMPOSE_PROJECT và IPRM_E2E_PROVISION_VIA=host để nạp fixture B1.");
  }
  const compose = process.env.IPRM_E2E_COMPOSE_FILE ?? "deploy/compose.yaml";
  const repoRoot = process.env.IPRM_E2E_REPO_ROOT ?? resolve(process.cwd(), "..");
  const script = readFileSync(resolve(repoRoot, "frontend", "e2e", "provision-b1.py"));
  execFileSync("docker", ["compose", "-p", project, "-f", compose, "exec", "-T", "backend", "python", "-"], {
    cwd: repoRoot,
    input: script,
    encoding: "utf8",
    timeout: 120_000,
  });
}

test.beforeAll(async ({ playwright }) => {
  provisionB1();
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

async function createPortfolioUi(page: Page, currency: "USD" | "VND", prefix: string): Promise<string> {
  await gotoStable(page, "/#/danh-muc");
  await expect(page.locator("#v2-portfolio")).toBeEnabled({ timeout: 20_000 });
  await page.locator("details.v2-disclosure > summary").click();
  const name = `${prefix} ${Date.now().toString(36)}`;
  await page.locator("#v2-create-name").fill(name);
  await page.locator("#v2-create-base-currency").selectOption(currency);
  await page.getByRole("button", { name: "Tạo danh mục", exact: true }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("main")).toContainText(`Danh mục · ${currency}`);
  const id = page.url().match(/[?&]p=([^&]+)/)?.[1];
  expect(id, "mở đúng danh mục vừa tạo").toBeTruthy();
  return id!;
}

async function openTransactions(page: Page, portfolioId: string): Promise<void> {
  await gotoStable(page, `/#/giao-dich?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Giao dịch", exact: true })).toBeVisible({ timeout: 20_000 });
}

async function openTradeForm(page: Page): Promise<void> {
  await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();
  await expect(page.locator("form.v2-tx-form")).toBeVisible();
}

async function chooseType(page: Page, type: string): Promise<void> {
  await page.locator("#transaction-type").selectOption(type);
}

async function chooseExchange(page: Page, mic: string): Promise<void> {
  await page.locator("#transaction-exchange").selectOption(mic);
}

async function chooseAsset(page: Page, symbol: string): Promise<string> {
  const select = page.locator("#transaction-asset");
  await expect(select.locator("option").filter({ hasText: symbol }).first()).toBeAttached({ timeout: 20_000 });
  const value = await select.locator("option").evaluateAll((nodes, wanted) => {
    const match = nodes.find((node) => (node.textContent ?? "").split(" · ")[0].trim() === wanted);
    return match ? (match as HTMLOptionElement).value : "";
  }, symbol);
  expect(value, `có option ${symbol}`).not.toBe("");
  await select.selectOption(value);
  return value;
}

async function saveTrade(page: Page): Promise<void> {
  const created = page.waitForResponse((response) =>
    response.request().method() === "POST" &&
    new URL(response.url()).pathname.endsWith("/transactions") &&
    response.status() === 201,
  );
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await created;
  await expect(page.getByRole("status").filter({ hasText: "Giao dịch đã được ghi" })).toBeVisible({ timeout: 20_000 });
}

async function assetIdOf(page: Page, symbol: string, exchange: string): Promise<string> {
  const reply = await page.request.get(`/api/v1/assets?q=${encodeURIComponent(symbol)}`);
  expect(reply.ok()).toBe(true);
  const body = (await reply.json()) as { items: { id: string; symbol: string; exchange: string }[] };
  const asset = body.items.find((item) => item.symbol === symbol && item.exchange === exchange);
  expect(asset, `asset ${symbol} trên ${exchange}`).toBeTruthy();
  return asset!.id;
}

async function openPortfolioAt(page: Page, portfolioId: string, asOf: string): Promise<void> {
  await gotoStable(page, `/#/danh-muc?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Hiệu suất", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill(asOf);
  const valuation = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname.endsWith("/valuation") && url.searchParams.get("as_of") === asOf;
  });
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await valuation;
}

test("B1/FX-1 · mua bán VND qua form khớp phí, thuế, tiền mặt, giá vốn, lãi và NAV", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    const id = await createPortfolioUi(page, "VND", "B1 FX1");
    await openTransactions(page, id);

    await openTradeForm(page);
    await chooseType(page, "deposit");
    await page.locator("#transaction-date").fill("2026-11-02");
    await page.locator("#transaction-amount").fill("100000000");
    await saveTrade(page);

    await openTradeForm(page);
    await chooseType(page, "buy");
    await page.locator("#transaction-date").fill("2026-11-03");
    await chooseExchange(page, "XSTC");
    await chooseAsset(page, "ABC");
    await page.locator("#transaction-quantity").fill("1000");
    await page.locator("#transaction-price").fill("25000");
    await expect(page.locator("form.v2-tx-form")).toContainText("37.500 VND");
    await saveTrade(page);

    await openTradeForm(page);
    await chooseType(page, "sell");
    await page.locator("#transaction-date").fill("2026-11-04");
    await chooseExchange(page, "XSTC");
    await chooseAsset(page, "ABC");
    await page.locator("#transaction-quantity").fill("400");
    await page.locator("#transaction-price").fill("30000");
    await expect(page.locator("form.v2-tx-form")).toContainText("18.000 VND");
    await expect(page.locator("form.v2-tx-form")).toContainText("12.000 VND");
    await saveTrade(page);

    // Chờ api_by_ip nạp lại sau 4 lượt lưu giao dịch liên tiếp trước khi mở màn hình Danh mục.
    await page.waitForTimeout(10_000);
    await openPortfolioAt(page, id, "2026-11-04");
    await expect(page.locator("main")).toContainText("104.932.500 VND");
    await expect(page.locator("main")).toContainText("86.932.500 VND");
    await expect(page.locator("main")).toContainText("15.022.500 VND");
    await expect(page.locator("main")).toContainText("1.955.000 VND");
    await expect(page.locator("main")).toContainText("2.977.500 VND");
  } finally {
    await context.close();
  }
});

test("B1/FX-2 · ghi stock_dividend qua form, đúng asset_id/sàn và nắm giữ sau ghi", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    const id = await createPortfolioUi(page, "VND", "B1 FX2");
    await openTransactions(page, id);

    await openTradeForm(page);
    await chooseType(page, "deposit");
    await page.locator("#transaction-date").fill("2026-11-02");
    await page.locator("#transaction-amount").fill("50000000");
    await saveTrade(page);

    await openTradeForm(page);
    await chooseType(page, "buy");
    await page.locator("#transaction-date").fill("2026-11-03");
    await chooseExchange(page, "XSTC");
    await chooseAsset(page, "DIV");
    await page.locator("#transaction-quantity").fill("1000");
    await page.locator("#transaction-price").fill("20000");
    await saveTrade(page);

    const divId = await assetIdOf(page, "DIV", "XSTC");
    await openTradeForm(page);
    await chooseType(page, "stock_dividend");
    await page.locator("#transaction-date").fill("2026-11-04");
    await chooseExchange(page, "XSTC");
    await chooseAsset(page, "DIV");
    await page.locator("#transaction-quantity").fill("250");
    const dividendRequest = page.waitForRequest((request) =>
      request.method() === "POST" && new URL(request.url()).pathname.endsWith("/transactions"),
    );
    await saveTrade(page);
    const payload = (await dividendRequest).postDataJSON() as { type: string; asset_id: string };
    expect(payload.type).toBe("stock_dividend");
    expect(payload.asset_id).toBe(divId);

    await openTradeForm(page);
    await chooseType(page, "sell");
    await page.locator("#transaction-date").fill("2026-11-04");
    await chooseExchange(page, "XSTC");
    await chooseAsset(page, "DIV");
    await page.locator("#transaction-quantity").fill("250");
    await page.locator("#transaction-price").fill("22000");
    await saveTrade(page);

    const dividendRow = page.getByRole("table", { name: "Lịch sử giao dịch" })
      .getByRole("row").filter({ hasText: "Cổ tức cổ phiếu" });
    await expect(dividendRow).toContainText("XSTC");

    // Chờ api_by_ip nạp lại sau 4 lượt lưu giao dịch liên tiếp trước khi mở màn hình Danh mục.
    await page.waitForTimeout(10_000);
    await openPortfolioAt(page, id, "2026-11-04");
    await expect(page.locator("main")).toContainText("57.456.250 VND");
    await expect(page.locator("main")).toContainText("35.456.250 VND");
    await expect(page.locator("main")).toContainText("16.024.000 VND");
    await expect(page.locator("main")).toContainText("1.480.250 VND");
    await expect(page.locator("main")).toContainText("5.976.000 VND");
  } finally {
    await context.close();
  }
});

test("B1/FX-3 · đổi ngoại tệ, số dư từng đồng tiền, NAV/lãi và missing_fx", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    const id = await createPortfolioUi(page, "VND", "B1 FX3");
    await openTransactions(page, id);

    await openTradeForm(page);
    await chooseType(page, "deposit");
    await page.locator("#transaction-date").fill("2026-11-02");
    await page.locator("#transaction-amount").fill("254000000");
    await saveTrade(page);

    await openTradeForm(page);
    await chooseType(page, "fx_exchange");
    await page.locator("#transaction-date").fill("2026-11-02");
    await page.locator("#transaction-amount").fill("254000000");
    await page.locator("#transaction-fee").fill("0");
    await expect(page.locator("#transaction-fx-rate")).toHaveValue("25400", { timeout: 10_000 });
    await expect(page.locator("form.v2-tx-form")).toContainText("10.000,00 USD");
    await saveTrade(page);

    const xyzId = await assetIdOf(page, "XYZ", "XNYS");
    await openTradeForm(page);
    await chooseType(page, "buy");
    await page.locator("#transaction-date").fill("2026-11-02");
    await chooseExchange(page, "XNYS");
    await chooseAsset(page, "XYZ");
    await page.locator("#transaction-quantity").fill("50");
    await page.locator("#transaction-price").fill("100");
    const buyRequest = page.waitForRequest((request) =>
      request.method() === "POST" && new URL(request.url()).pathname.endsWith("/transactions"),
    );
    await saveTrade(page);
    expect((await buyRequest).postDataJSON().asset_id).toBe(xyzId);

    await openPortfolioAt(page, id, "2026-11-03");
    await expect(page.locator("main")).toContainText("271.950.000 VND");
    await expect(page.locator("main")).toContainText("129.500.000 VND");
    await expect(page.locator("main")).toContainText("5.000,00 USD");
    await expect(page.locator("main")).toContainText("12.950.000 VND");
    await expect(page.locator("main").getByText("2.500.000 VND").first()).toBeVisible();

    await openPortfolioAt(page, id, "2026-11-11");
    const overview = page.getByRole("region", { name: "Tổng quan", exact: true });
    await expect(overview).toContainText("Thiếu tỷ giá tại ngày chốt");
    await expect(overview).toContainText("USD/VND · 2026-11-11");
    await expect(overview).toContainText("—");
  } finally {
    await context.close();
  }
});

test("B1 · cùng symbol hai sàn gửi đúng asset_id và lịch sử phân biệt sàn", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    const id = await createPortfolioUi(page, "USD", "B1 DUP");
    await openTransactions(page, id);
    await openTradeForm(page);
    await chooseType(page, "deposit");
    await page.locator("#transaction-date").fill("2026-10-14");
    await page.locator("#transaction-amount").fill("1000.00");
    await saveTrade(page);

    const nyseId = await assetIdOf(page, "DUP", "XNYS");
    const nasdaqId = await assetIdOf(page, "DUP", "XNAS");
    expect(nyseId).not.toBe(nasdaqId);

    await openTradeForm(page);
    await chooseType(page, "buy");
    await page.locator("#transaction-date").fill("2026-10-14");
    await chooseExchange(page, "XNYS");
    await chooseAsset(page, "DUP");
    await page.locator("#transaction-quantity").fill("1");
    await page.locator("#transaction-price").fill("100");
    await page.locator("#transaction-fee").fill("0.00");
    const nyseRequest = page.waitForRequest((request) =>
      request.method() === "POST" && new URL(request.url()).pathname.endsWith("/transactions"),
    );
    await saveTrade(page);
    expect((await nyseRequest).postDataJSON().asset_id).toBe(nyseId);

    await openTradeForm(page);
    await chooseType(page, "buy");
    await chooseExchange(page, "XNAS");
    await expect(page.locator("#transaction-asset")).toHaveValue("", { timeout: 15_000 });
    await page.locator("#transaction-date").fill("2026-10-14");
    await chooseAsset(page, "DUP");
    await page.locator("#transaction-quantity").fill("1");
    await page.locator("#transaction-price").fill("100");
    await page.locator("#transaction-fee").fill("0.00");
    const nasdaqRequest = page.waitForRequest((request) =>
      request.method() === "POST" && new URL(request.url()).pathname.endsWith("/transactions"),
    );
    await saveTrade(page);
    expect((await nasdaqRequest).postDataJSON().asset_id).toBe(nasdaqId);

    const rows = page.getByRole("table", { name: "Lịch sử giao dịch" }).getByRole("row").filter({ hasText: "DUP" });
    await expect(rows.filter({ hasText: "XNYS" })).toHaveCount(1);
    await expect(rows.filter({ hasText: "XNAS" })).toHaveCount(1);
  } finally {
    await context.close();
  }
});

test("C1 · danh mục tên trống bị chặn tại form, không gửi yêu cầu tạo", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    await gotoStable(page, "/#/danh-muc");
    await expect(page.locator("#v2-portfolio")).toBeEnabled({ timeout: 20_000 });
    await page.locator("details.v2-disclosure > summary").click();
    await expect(page.locator("#v2-create-name")).toBeVisible({ timeout: 20_000 });

    const before = await (await page.request.get("/api/v1/portfolios")).json() as { items: unknown[] };
    let posted = 0;
    page.on("request", (request) => {
      if (request.method() === "POST" && new URL(request.url()).pathname === "/api/v1/portfolios") posted += 1;
    });

    await page.locator("#v2-create-name").fill("   ");
    await page.getByRole("button", { name: "Tạo danh mục", exact: true }).click();
    await expect(page.locator("#v2-create-name"), "ô tên phải báo lỗi").toHaveAttribute("aria-invalid", "true");
    await expect(page.locator("#v2-create-name-error")).toHaveText("Nhập tên danh mục.");
    expect(posted, "không được gửi POST khi tên trống").toBe(0);

    const after = await (await page.request.get("/api/v1/portfolios")).json() as { items: unknown[] };
    expect(after.items.length, "số danh mục không đổi").toBe(before.items.length);
  } finally {
    await context.close();
  }
});

test("C1 · đổi ngoại tệ với tỷ giá không phải số bị 422, sổ không thêm dòng", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    const id = await createPortfolioUi(page, "VND", "C1 FX rate");
    await openTransactions(page, id);
    await openTradeForm(page);
    await chooseType(page, "deposit");
    await page.locator("#transaction-date").fill("2026-11-02");
    await page.locator("#transaction-amount").fill("1000000");
    await saveTrade(page);

    await openTradeForm(page);
    await chooseType(page, "fx_exchange");
    await page.locator("#transaction-date").fill("2026-11-02");
    await page.locator("#transaction-amount").fill("100000");
    await page.locator("#transaction-fee").fill("0");
    await expect(page.locator("#transaction-fx-rate")).not.toHaveValue("", { timeout: 10_000 });
    await page.locator("#transaction-fx-rate").fill("abc");

    const transactionsPath = `/api/v1/portfolios/${id}/transactions`;
    await test.step("UI chặn tỷ giá sai và báo lỗi tại trường", async () => {
      let writes = 0;
      page.on("request", (request) => {
        if (request.method() === "POST" && new URL(request.url()).pathname === transactionsPath) writes++;
      });
      await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
      await expect(page.locator("#transaction-fx-rate")).toHaveAttribute("aria-invalid", "true");
      await expect(page.locator("#transaction-fx-rate-error"))
        .toHaveText("Tỷ giá VND/USD phải là chuỗi số thập phân hợp lệ.");
      expect(writes, "UI chặn trước POST").toBe(0);
    });

    await test.step("API trả 422 khi nhận trực tiếp tỷ giá sai", async () => {
      const session = await page.request.get("/api/v1/auth/me");
      expect(session.status()).toBe(200);
      const { csrf_token: csrfToken } = await session.json() as { csrf_token: string };
      const data = {
        type: "fx_exchange", trade_date: "2026-11-02",
        fx_from: "VND", fx_to: "USD", amount: "100000", fee: "0", fx_rate: "abc",
      };
      const started = performance.now();
      const response = await page.request.post(transactionsPath, {
        headers: { Origin: origin, "X-CSRF-Token": csrfToken, "Idempotency-Key": randomUUID() },
        data,
      });
      const durationMs = Math.round(performance.now() - started);
      expect(response.status(), "API từ chối tỷ giá không phải số").toBe(422);
      const { error } = await response.json() as {
        error: { code: string; message: string; details: Array<{ field: string; code: string; message: string }> };
      };
      expect(error.code).toBe("validation_error");
      expect(error.details).toContainEqual(expect.objectContaining({ field: "fx_rate" }));
      await test.info().attach("fx-rate-validation.json", {
        body: JSON.stringify({
          method: "POST", path: "/api/v1/portfolios/{id}/transactions",
          data, status: response.status(), durationMs, error: { code: error.code, message: error.message, details: error.details },
        }, null, 2),
        contentType: "application/json",
      });
    });

    await expect(page.getByRole("table", { name: "Lịch sử giao dịch" }).locator("tbody tr")).toHaveCount(1);
    const ledger = await (await page.request.get(`/api/v1/portfolios/${id}/transactions`)).json() as { total: number };
    expect(ledger.total, "chỉ còn giao dịch nạp tiền").toBe(1);
  } finally {
    await context.close();
  }
});
