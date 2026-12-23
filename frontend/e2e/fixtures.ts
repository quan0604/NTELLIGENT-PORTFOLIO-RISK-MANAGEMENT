import { randomBytes, randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { request as httpsRequest } from "node:https";
import { expect, test as base, type Page, type Response, type TestInfo } from "@playwright/test";
import { stackConfig } from "./v2-b3-stack";

interface Credentials {
  email: string;
  password: string;
}

export const seed = {
  symbol: "AAPL",
  depositDate: "2026-10-13",
  buyDate: "2026-10-14",
  demoAsOf: "2026-10-15",
  sellDate: "2026-10-16",
  latestSeedDate: "2026-10-19",
  // Phiên giá mới nhất được seed là 23/10/2026. API kẹp ngày mặc định vào hôm nay theo giờ New York.
  latestPricedSession: "2026-10-23",
  unpricedSession: "2026-10-12",
  nonTradingDay: "2026-10-17",
  deposit: "1000.00",
  buyQuantity: "5",
  buyPrice: "100.00",
  buyFee: "2.00",
  sellQuantity: "2",
  sellPrice: "120.00",
  sellFee: "1.00",
};

/** Ngày hiện tại theo New York, cùng múi giờ giới hạn `as_of` mặc định của API. */
export function newYorkToday(now = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const value = (type: string) => parts.find((part) => part.type === type)?.value ?? "";
  return `${value("year")}-${value("month")}-${value("day")}`;
}

function edgeProbe(url: URL): Promise<boolean> {
  return new Promise((resolve) => {
    const req = httpsRequest(url, { method: "GET", rejectUnauthorized: false, timeout: 2_000 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
    req.end();
  });
}

async function waitForEdge(baseUrl: URL, timeoutMs = 30_000): Promise<void> {
  const healthUrl = new URL("/api/v1/health", baseUrl);
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    // Phải kiểm cả `/` (frontend) lẫn `/api/v1/health` (proxy backend qua DNS nội bộ Docker)
    // để tránh test đầu tệp gọi `/api/v1/auth/register` hoặc `/login` khi edge chưa kịp nối backend.
    if ((await edgeProbe(baseUrl)) && (await edgeProbe(healthUrl))) return;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`Edge/API chưa sẵn sàng sau khi khởi động lại: ${baseUrl.origin}`);
}

/**
 * CI chạy nhiều ca Playwright nối tiếp trên cùng một IP loopback. Giới hạn tần suất của Nginx là
 * theo IP nên bộ đếm dùng chung giữa các ca; khi bật cờ này (chỉ trên stack cô lập iprm-qa-*),
 * khởi động lại riêng container edge trước mỗi ca để xóa bộ đếm mà không nới giới hạn production.
 */
function resetEdgePerTest(): void {
  if (process.env.IPRM_E2E_RESET_EDGE_PER_TEST !== "1") return;
  const cfg = stackConfig();
  if (!cfg || !cfg.project.startsWith("iprm-qa-")) {
    throw new Error(
      "IPRM_E2E_RESET_EDGE_PER_TEST=1 chỉ dùng cho stack cô lập iprm-qa-* " +
      "(cần IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT=iprm-qa-...).",
    );
  }
  execFileSync(
    "docker",
    ["compose", "-p", cfg.project, "-f", cfg.composeFile, "restart", "edge"],
    { cwd: cfg.repoRoot, stdio: "pipe", encoding: "utf8", timeout: 120_000 },
  );
}

const edgeReset = async ({}, use: () => Promise<void>) => {
  if (process.env.IPRM_E2E_RESET_EDGE_PER_TEST === "1") {
    resetEdgePerTest();
    await waitForEdge(new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443"));
  }
  await use();
};

export const test = base.extend<{ investor: Page; edgeReset: void }>({
  edgeReset: [edgeReset, { auto: true }],
  investor: async ({ page, edgeReset: _edgeReset }, use) => {
    await newInvestor(page);
    await use(page);
  },
});

/** Tạo tài khoản thử nghiệm rồi đăng nhập; dùng cho fixture và cho ca dùng chung phiên. */
export async function newInvestor(page: Page): Promise<Credentials> {
  const account: Credentials = {
    email: `t16-${randomUUID()}@example.com`,
    password: `Aa7!${randomBytes(18).toString("hex")}`,
  };
  await page.goto("/");
  await page.getByRole("button", { name: "Đăng ký", exact: true }).click();
  await page.getByLabel("Email", { exact: true }).fill(account.email);
  await fillPassword(page, "#auth-password", account.password);
  await fillPassword(page, "#auth-confirmation", account.password);
  await page.getByRole("button", { name: "Tạo tài khoản", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Tạo tài khoản thành công." })).toBeVisible();
  await signIn(page, account);
  return account;
}

async function fillPassword(page: Page, selector: string, password: string) {
  // Keep the credential out of Playwright's fill action description and call log.
  await page.locator(selector).evaluate((element, value) => {
    const input = element as HTMLInputElement;
    const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (!setValue) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
    setValue.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }, password);
}

export async function signIn(page: Page, credentials: Credentials) {
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill(credentials.email);
  await fillPassword(page, "#auth-password", credentials.password);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Danh mục của bạn" })).toBeVisible();
}

export async function createPortfolio(page: Page, name: string) {
  await page.getByRole("button", { name: "＋ Tạo danh mục", exact: true }).click();
  await page.locator("#portfolio-name").fill(name);
  await page.getByRole("button", { name: "Tạo danh mục", exact: true }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  await expect(page).toHaveURL(/\/portfolios\/[^/]+$/);
  return new URL(page.url()).pathname;
}

/**
 * Tạo danh mục USD qua API (giao diện mặc định tạo VND, giữ nguyên trong ứng dụng), rồi mở đúng danh mục
 * đó và xác minh base_currency = USD trên cả phản hồi API lẫn màn hình trước khi dùng cho ca kiểm.
 */
export async function createUsdPortfolio(page: Page, name: string) {
  const origin = new URL(page.url()).origin;
  const session = await page.request.get("/api/v1/auth/me");
  expect(session.ok()).toBe(true);
  const { csrf_token: csrf } = await session.json() as { csrf_token: string };
  const reply = await page.request.post("/api/v1/portfolios", {
    headers: { "X-CSRF-Token": csrf, "Idempotency-Key": `t16-usd-${randomUUID()}`, Origin: origin },
    data: { name, base_currency: "USD" },
  });
  expect(reply.status(), `POST danh mục USD: ${await reply.text()}`).toBe(201);
  const created = await reply.json() as { id: string; base_currency: string };
  expect(created.base_currency, "API phải trả base_currency = USD").toBe("USD");
  const path = `/portfolios/${created.id}`;
  await page.goto(path);
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  await expect(page.locator(".meta-card").filter({ hasText: "Đồng tiền cơ sở" }).locator("strong"))
    .toHaveText("USD");
  return path;
}

type Trade =
  | { type: "deposit"; date: string; amount: string }
  | { type: "withdrawal"; date: string; amount: string }
  | { type: "buy" | "sell"; date: string; quantity: string; price: string; fee: string; symbol?: string };

export async function fillTrade(page: Page, trade: Trade) {
  await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();
  await page.locator("#transaction-type").selectOption(trade.type);
  await page.locator("#transaction-date").fill(trade.date);
  if (trade.type === "deposit" || trade.type === "withdrawal") {
    await page.locator("#transaction-amount").fill(trade.amount);
  } else {
    await page.locator("#transaction-asset").selectOption(trade.symbol ?? seed.symbol);
    await page.locator("#transaction-quantity").fill(trade.quantity);
    await page.locator("#transaction-price").fill(trade.price);
    await page.locator("#transaction-fee").fill(trade.fee);
  }
}

export async function saveTrade(page: Page, trade: Trade) {
  await fillTrade(page, trade);
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(page.getByRole("status").filter({
    hasText: "Giao dịch đã được ghi. Lịch sử và số dư đã được tải lại.",
  })).toBeVisible();
}

export function apiResponse(page: Page, path: string, method = "GET", query: Record<string, string> = {}) {
  return page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === `/api/v1${path}` &&
      response.request().method() === method &&
      Object.entries(query).every(([key, value]) => url.searchParams.get(key) === value);
  });
}

export async function json<T>(response: Response) {
  expect(response.ok(), `API trả HTTP ${response.status()}`).toBe(true);
  return await response.json() as T;
}

export function trackBrowserErrors(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", () => errors.push("pageerror"));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push("console.error");
  });
  return errors;
}

export async function attachSafeScreenshot(page: Page, testInfo: TestInfo, name: string) {
  if (process.env.IPRM_E2E_CAPTURE !== "1") return;
  // Call only after the desired screen has loaded, never from a failure/timeout hook.
  const body = await page.screenshot({
    mask: [
      page.locator("input, .account-email, .user-avatar, .workspace-footer"),
      page.getByRole("region", { name: /Tài khoản|Nhật ký vận hành/ }).getByRole("row"),
    ],
  });
  await testInfo.attach(name, { body, contentType: "image/png" });
}

/**
 * Ảnh nền theo ca (G-UI1-E2E-2): chụp sau mỗi ca, che email, tên hiển thị, avatar, chân trang,
 * ô nhập và bảng tài khoản/nhật ký. Ảnh gắn vào báo cáo với tên ca, không ghi ra thư mục khác.
 * Chỉ chạy khi IPRM_E2E_CAPTURE=1. Lỗi chụp không làm hỏng ca.
 */
export async function captureCase(page: Page, testInfo: TestInfo) {
  if (process.env.IPRM_E2E_CAPTURE !== "1") return;
  try {
    const body = await page.screenshot({
      mask: [
        page.locator("input, select, textarea"),
        page.getByText(/@/),
        page.getByText(/^t16-/),
        page.locator(".account-email, .user-avatar, .workspace-footer"),
        page.getByRole("region", { name: /Tài khoản|Nhật ký vận hành/ }).getByRole("row"),
      ],
    });
    await testInfo.attach(`ca-${testInfo.title}`, { body, contentType: "image/png" });
  } catch {
    // Trang có thể đã đóng khi ca kết thúc; ca vẫn giữ kết quả của nó.
  }
}
