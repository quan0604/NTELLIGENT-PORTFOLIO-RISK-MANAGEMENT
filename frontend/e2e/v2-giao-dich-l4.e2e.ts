import { randomUUID } from "node:crypto";
import { expect, type APIRequestContext, type Page } from "@playwright/test";
import { paceApiBucket, test as base } from "./fixtures";

/**
 * Ca L4 Giao dịch sổ thật trên khung v2. Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on
 * (xem playwright.config.ts). Dùng tài khoản quản trị thử nghiệm và dựng danh mục/fixture qua API
 * (tái dùng cách tạo phiên của spec L3) vì màn đăng nhập v2 còn thuộc A3.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const tag = () => `${Date.now().toString(36)}${randomUUID().slice(0, 4)}`;

let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>>;

// Phiên API sống trong storageState; mỗi ca mở một context đã đăng nhập sẵn.
const test = base.extend<{ appPage: Page }>({
  appPage: async ({ browser }, use) => {
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
    const page = await context.newPage();
    await use(page);
    await context.close();
  },
});

test.afterEach(async () => {
  await paceApiBucket(10_000);
});

test.beforeAll(async ({ playwright }) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD cho tài khoản quản trị thử nghiệm.");
  }
  // Một lần đăng nhập cho cả tệp: giới hạn đăng nhập là 5 lần/phút mỗi IP.
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

const csrfByPage = new WeakMap<Page, Promise<string>>();

function csrf(page: Page): Promise<string> {
  let cached = csrfByPage.get(page);
  if (!cached) {
    cached = (async () => {
      const reply = await page.request.get("/api/v1/auth/me");
      expect(reply.ok()).toBe(true);
      return ((await reply.json()) as { csrf_token: string }).csrf_token;
    })();
    csrfByPage.set(page, cached);
    cached.catch(() => csrfByPage.delete(page));
  }
  return cached;
}

function writeHeaders(token: string): Record<string, string> {
  return { "X-CSRF-Token": token, "Idempotency-Key": randomUUID(), Origin: origin };
}

async function createPortfolio(page: Page, name: string): Promise<string> {
  const reply = await page.request.post("/api/v1/portfolios", {
    headers: writeHeaders(await csrf(page)),
    data: { name, base_currency: "USD" },
  });
  expect(reply.status(), `tạo danh mục ${name}: ${await reply.text()}`).toBe(201);
  const body = (await reply.json()) as { id: string; base_currency: string };
  expect(body.base_currency).toBe("USD");
  return body.id;
}

interface SeedTrade {
  type: "deposit" | "withdrawal" | "buy" | "sell";
  trade_date: string;
  amount?: string;
  symbol?: string;
  quantity?: string;
  price?: string;
  fee?: string;
}

async function seedTrade(page: Page, portfolioId: string, trade: SeedTrade): Promise<void> {
  const reply = await page.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
    headers: writeHeaders(await csrf(page)),
    data: trade,
  });
  expect(reply.status(), `ghi ${trade.type}: ${await reply.text()}`).toBe(201);
}

interface UiTrade {
  type: "deposit" | "withdrawal" | "buy" | "sell";
  date: string;
  amount?: string;
  quantity?: string;
  price?: string;
  fee?: string;
  symbol?: string;
}

/** Mở form Giao dịch và điền một giao dịch; không bấm Lưu để ca tự quyết định. */
async function fillTrade(page: Page, trade: UiTrade): Promise<void> {
  await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();
  await page.locator("#transaction-type").selectOption(trade.type);
  await page.locator("#transaction-date").fill(trade.date);
  if (trade.type === "buy" || trade.type === "sell") {
    const symbol = trade.symbol ?? "AAPL";
    await page.locator("#transaction-exchange").selectOption("XNAS");
    await expect(page.locator("#transaction-asset option").filter({ hasText: symbol }).first()).toBeAttached({ timeout: 15_000 });
    const value = await page.locator("#transaction-asset option").evaluateAll((nodes, wanted) => {
      const match = nodes.find((node) => (node.textContent ?? "").split(" · ")[0].trim() === wanted);
      return match ? (match as HTMLOptionElement).value : "";
    }, symbol);
    expect(value, `có option ${symbol}`).not.toBe("");
    await page.locator("#transaction-asset").selectOption(value);
    await page.locator("#transaction-quantity").fill(trade.quantity ?? "");
    await page.locator("#transaction-price").fill(trade.price ?? "");
    await page.locator("#transaction-fee").fill(trade.fee ?? "");
    return;
  }
  await page.locator("#transaction-amount").fill(trade.amount ?? "");
}

async function saveTrade(page: Page, trade: UiTrade): Promise<void> {
  await fillTrade(page, trade);
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Giao dịch đã được ghi. Lịch sử và số dư đã được tải lại." }),
  ).toBeVisible({ timeout: 15_000 });
}

function historyRows(page: Page) {
  return page.getByRole("table", { name: "Lịch sử giao dịch" }).locator("tbody tr");
}

async function openTransactions(page: Page, portfolioId: string): Promise<void> {
  await page.goto(`/#/giao-dich?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Giao dịch", level: 1 })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true })).toBeVisible({ timeout: 20_000 });
}

const deposit: UiTrade = { type: "deposit", date: "2026-10-13", amount: "1000.00" };
const buy: UiTrade = { type: "buy", date: "2026-10-14", quantity: "5", price: "100.00", fee: "2.00" };
const sell: UiTrade = { type: "sell", date: "2026-10-16", quantity: "2", price: "120.00", fee: "1.00" };

test("T17-13a/d/e · nạp, mua, đối chiếu Danh mục, bán và tải lại sổ", async ({ appPage: page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));

  const portfolioId = await createPortfolio(page, `L4 T17 ${tag()}`);
  await openTransactions(page, portfolioId);

  await saveTrade(page, deposit);
  await saveTrade(page, buy);

  const holdings = page.getByRole("region", { name: "Nắm giữ", exact: true });
  await expect(holdings).toContainText("498,00 USD");
  await expect(holdings.getByRole("row", { name: /AAPL/ })).toContainText("100,40 USD");
  await expect(historyRows(page)).toHaveCount(2);

  // Màn Danh mục phải phản ánh số giao dịch mới sau khi ghi (portfolios.retry).
  await page.getByRole("link", { name: "Danh mục", exact: true }).filter({ visible: true }).click();
  await expect(page).toHaveURL(new RegExp(`#/danh-muc\\?p=${portfolioId}`));
  await expect(page.locator("main")).toContainText("2 giao dịch", { timeout: 20_000 });

  // Quay lại Giao dịch: form và lịch sử vẫn trỏ đúng danh mục đang chọn.
  await page.getByRole("link", { name: "Giao dịch", exact: true }).filter({ visible: true }).click();
  await expect(page).toHaveURL(new RegExp(`#/giao-dich\\?p=${portfolioId}`));
  await expect(historyRows(page)).toHaveCount(2);

  await saveTrade(page, sell);
  await expect(page.getByRole("region", { name: "Nắm giữ", exact: true })).toContainText("737,00 USD");
  await expect(page.getByRole("region", { name: "Nắm giữ", exact: true }).getByRole("row", { name: /AAPL/ })).toContainText("3,00");
  await expect(historyRows(page)).toHaveCount(3);
  expect(errors, "không có lỗi trang").toEqual([]);
});

test("T07(a) · mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu", async ({ appPage: page }) => {
  const portfolioId = await createPortfolio(page, `L4 T07a ${tag()}`);
  await openTransactions(page, portfolioId);
  await fillTrade(page, deposit);

  const transactionUrl = `**/api/v1/portfolios/${portfolioId}/transactions`;
  let sent: { key: string | undefined; payload: string | null; id: string } | undefined;
  let repeatedSameRequest = false;

  await page.route(transactionUrl, async (route) => {
    const request = route.request();
    if (request.method() !== "POST") {
      await route.continue();
      return;
    }
    const response = await route.fetch({ maxRetries: 0, maxRedirects: 0 });
    const key = request.headers()["idempotency-key"];
    const payload = request.postData();
    if (!sent && response.status() === 201) {
      const transaction = (await response.json()) as { id: string };
      sent = { key, payload, id: transaction.id };
      await route.abort("connectionreset");
      return;
    }
    repeatedSameRequest = Boolean(sent?.key && sent.key === key && sent.payload === payload);
    await route.fulfill({ response });
  });

  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(page.locator('div.v2-notice[role="alert"]')).toContainText("Chưa xác nhận được kết quả");
  await expect(page.getByRole("button", { name: "Tải lại sổ trước khi gửi lại", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Tải lại lịch sử và số dư trước khi gửi lại", exact: true }).click();
  await expect(page.locator('div.v2-notice[role="alert"]')).toContainText("Sổ đã được tải lại");
  await expect(historyRows(page)).toHaveCount(1);
  await page.getByRole("checkbox", { name: /Tôi đã rà lịch sử vừa tải lại/ }).check();

  const replayReply = page.waitForResponse((response) =>
    response.request().method() === "POST" &&
    new URL(response.url()).pathname.endsWith(`/portfolios/${portfolioId}/transactions`),
  );
  await page.getByRole("button", { name: "Gửi lại cùng yêu cầu", exact: true }).click();
  const replay = await replayReply;
  await expect(page.getByRole("status").filter({ hasText: "không tạo dòng trùng" })).toBeVisible({ timeout: 15_000 });

  expect(repeatedSameRequest, "gửi lại đúng khóa và nội dung").toBe(true);
  expect(replay.status()).toBe(201);
  expect(replay.headers()["idempotent-replayed"]).toBe("true");
  expect(((await replay.json()) as { id: string }).id).toBe(sent?.id);

  // Lịch sử chỉ có một giao dịch; API cũng báo total = 1.
  await expect(historyRows(page)).toHaveCount(1);
  const history = await (await page.request.get(`/api/v1/portfolios/${portfolioId}/transactions`)).json() as {
    total: number;
    items: { id: string }[];
  };
  expect(history.total).toBe(1);
  expect(history.items[0]?.id).toBe(sent?.id);
});

test("T07(b) · danh mục trống, lỗi form và mua ngoài phiên", async ({ appPage: page }) => {
  const portfolioId = await createPortfolio(page, `L4 T07b ${tag()}`);
  await openTransactions(page, portfolioId);

  const area = page.getByRole("region", { name: "Giao dịch và nắm giữ" });
  await expect(area.getByText("Danh mục chưa có giao dịch", { exact: true })).toBeVisible();
  await expect(page.getByText("Chưa có vị thế", { exact: true })).toBeVisible();

  // Lỗi form: bỏ trống số tiền khi nạp.
  await fillTrade(page, { ...deposit, amount: "" });
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  const amount = page.locator("#transaction-amount");
  await expect(amount).toHaveAttribute("aria-invalid", "true");
  await expect(amount).toBeFocused();
  await page.getByRole("button", { name: "Hủy", exact: true }).click();

  await saveTrade(page, deposit);

  // Mua vào ngày nghỉ XNYS: 422 non_trading_session với câu UI riêng ở ô ngày.
  await fillTrade(page, { ...buy, date: "2026-10-17" });
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(page.locator('div.v2-notice[role="alert"]')).toContainText("Không lưu được giao dịch");
  const date = page.locator("#transaction-date");
  await expect(date).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator("#transaction-date-error")).toContainText("không phải phiên giao dịch của sàn XNYS");
  await expect(historyRows(page)).toHaveCount(1);
});

test("bổ sung L4 · rút tiền, 409 thiếu số dư, phân trang và đổi danh mục", async ({ appPage: page }) => {
  const portfolioId = await createPortfolio(page, `L4 rút ${tag()}`);
  const emptyId = await createPortfolio(page, `L4 trống ${tag()}`);
  const pagedId = await createPortfolio(page, `L4 trang ${tag()}`);

  await openTransactions(page, portfolioId);
  await saveTrade(page, deposit);
  await saveTrade(page, { type: "withdrawal", date: "2026-10-14", amount: "300.00" });
  await expect(page.getByRole("region", { name: "Nắm giữ", exact: true })).toContainText("700,00 USD");
  await expect(historyRows(page)).toHaveCount(2);

  // 409 thiếu tiền mặt: mua 100 cổ phần giá 100 vượt tiền mặt, lỗi gắn vào ô số lượng.
  await fillTrade(page, { type: "buy", date: "2026-10-14", quantity: "100", price: "100.00", fee: "0.00" });
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(page.locator('div.v2-notice[role="alert"]')).toContainText("Không đủ tiền mặt");
  const quantity = page.locator("#transaction-quantity");
  await expect(quantity).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator("#transaction-quantity-error")).toContainText("Không đủ tiền mặt");
  await expect(historyRows(page)).toHaveCount(2);
  await page.getByRole("button", { name: "Hủy", exact: true }).click();

  // Phân trang: 25 giao dịch -> 2 trang, trang đầu 20 dòng, trang sau 5 dòng.
  for (let index = 0; index < 25; index += 1) {
    await seedTrade(page, pagedId, { type: "deposit", trade_date: "2026-10-13", amount: "10.00" });
  }
  await openTransactions(page, pagedId);
  await expect(historyRows(page)).toHaveCount(20);
  await expect(page.getByRole("navigation", { name: "Phân trang lịch sử giao dịch" })).toContainText("Trang 1/2");
  await page.getByRole("button", { name: "Trang sau" }).click();
  await expect(historyRows(page)).toHaveCount(5);
  await expect(page.getByRole("navigation", { name: "Phân trang lịch sử giao dịch" })).toContainText("Trang 2/2");

  // Đổi danh mục: lịch sử và form chuyển sang danh mục trống.
  const select = page.locator("#v2-portfolio");
  await expect(select).toBeEnabled();
  await select.selectOption(emptyId);
  await expect(page).toHaveURL(new RegExp(`p=${emptyId}`));
  await expect(page.getByRole("region", { name: "Giao dịch và nắm giữ" }).getByText("Danh mục chưa có giao dịch", { exact: true }))
    .toBeVisible({ timeout: 20_000 });

  await select.selectOption(portfolioId);
  await expect(page).toHaveURL(new RegExp(`p=${portfolioId}`));
  await expect(historyRows(page)).toHaveCount(2);
});
