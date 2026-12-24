/**
 * Trang Thị trường (v3). Chạy trên stack thử dùng một lần của GitHub Actions (project iprm-qa-*), sau các tệp v2 khác:
 * tệp này nạp lịch sử giá và lịch kinh tế mô phỏng. Cần IPRM_E2E_PROVISION_VIA=host, IPRM_E2E_COMPOSE_PROJECT,
 * IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD. Không lưu mật khẩu, cookie hay CSRF ra tệp nào.
 */
import { randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { expect, type Browser, type BrowserContext, type Page } from "@playwright/test";
import { test } from "./fixtures";
import { stackConfig, type StackConfig } from "./v2-b3-stack";

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
/** Chỉ stack thử của lượt CI (iprm-qa-v1, iprm-qa-v2). Project của máy làm việc (iprm-v3, iprm-nghiemthu) bị từ chối. */
const DISPOSABLE_PROJECT = /^iprm-qa-[a-z0-9-]+$/;

let storageState: Awaited<ReturnType<BrowserContext["storageState"]>>;
let msa = "";
let portfolioId = "";

/** Kiểm project là stack thử và có dịch vụ backend đang chạy, rồi mới cho phép lệnh seed. */
function requireDisposableStack(): StackConfig {
  const cfg = stackConfig();
  if (!cfg || !DISPOSABLE_PROJECT.test(cfg.project)) {
    throw new Error("Từ chối seed: cần IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT dạng iprm-qa-*.");
  }
  const backend = execFileSync(
    "docker",
    ["compose", "-p", cfg.project, "-f", cfg.composeFile, "ps", "-q", "backend"],
    { cwd: cfg.repoRoot, encoding: "utf8", timeout: 60_000 },
  ).trim();
  if (backend === "") throw new Error(`Project ${cfg.project} không có dịch vụ backend đang chạy.`);
  return cfg;
}

function cli(cfg: StackConfig, command: string): void {
  execFileSync(
    "docker",
    ["compose", "-p", cfg.project, "-f", cfg.composeFile, "exec", "-T", "backend", "python", "-m", "app.cli", command],
    { cwd: cfg.repoRoot, encoding: "utf8", timeout: 300_000 },
  );
}

test.beforeAll(async ({ playwright }) => {
  test.setTimeout(360_000);
  const cfg = requireDisposableStack();
  cli(cfg, "seed-market-history");
  cli(cfg, "seed-economic-events");
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD.");

  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    const csrf = ((await login.json()) as { csrf_token: string }).csrf_token;
    const headers = { Origin: origin, "X-CSRF-Token": csrf };

    // Mã MSA lấy qua API, không đoán id. Danh mục VND thử và một lần nạp tiền để có tiền mặt cho Xem thử.
    const assets = (await (await api.get("/api/v1/assets?q=MSA")).json()) as { items: { id: string; symbol: string }[] };
    const asset = assets.items.find((item) => item.symbol === "MSA");
    expect(asset, "có mã MSA trong danh mục").toBeDefined();
    msa = asset!.id;

    const created = await api.post("/api/v1/portfolios", {
      data: { name: `V3 Thị trường ${Date.now().toString(36)}`, base_currency: "VND" },
      headers: { ...headers, "Idempotency-Key": randomUUID() },
    });
    expect(created.status(), await created.text()).toBe(201);
    portfolioId = ((await created.json()) as { id: string }).id;

    const deposit = await api.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
      data: { type: "deposit", trade_date: "2026-10-13", amount: "100000000", currency: "VND" },
      headers: { ...headers, "Idempotency-Key": randomUUID() },
    });
    expect(deposit.status(), await deposit.text()).toBe(201);

    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

/** Mở trang trong ngữ cảnh riêng và luôn đóng ngữ cảnh, kể cả khi khẳng định trong `body` thất bại. */
async function withPage(
  browser: Browser,
  hash: string,
  body: (page: Page, context: BrowserContext) => Promise<void>,
): Promise<void> {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  try {
    const page = await context.newPage();
    // Giữ nhịp dưới ngưỡng api_by_ip (120r/m burst=60) giữa 6 ca nối tiếp trên cùng IP loopback.
    await page.waitForTimeout(2_500);
    await page.goto(`/${hash}`);
    await body(page, context);
  } finally {
    await context.close();
  }
}

const market = (tab: string) => `#/ma?a=${msa}&tab=${tab}&p=${portfolioId}`;

/** Sổ giao dịch đọc qua API. Dùng để so trước và sau khi bấm Xem thử. */
async function ledger(context: BrowserContext): Promise<{ total: number; items: unknown[] }> {
  const response = await context.request.get(`/api/v1/portfolios/${portfolioId}/transactions`);
  expect(response.status(), "đọc sổ giao dịch").toBe(200);
  return (await response.json()) as { total: number; items: unknown[] };
}

test("V3 · trang mã có biểu đồ và nhãn dữ liệu mô phỏng", async ({ browser }) => {
  await withPage(browser, market("tong-quan"), async (page) => {
    await expect(page.locator(".mk-chart canvas").first()).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("Dữ liệu mô phỏng", { exact: true }).first()).toBeVisible();
  });
});

test("V3 · tab Kỹ thuật có ba đồng hồ và 14 chỉ báo", async ({ browser }) => {
  await withPage(browser, market("ky-thuat"), async (page) => {
    await expect(page.locator("figure.mk-gauge")).toHaveCount(3, { timeout: 20_000 });
    await expect(page.locator(".mk-tech-table tbody tr")).toHaveCount(14);
  });
});

test("V3 · tab Mùa vụ có ba năm để bật/tắt và đủ cột T1–T12", async ({ browser }) => {
  await withPage(browser, market("mua-vu"), async (page) => {
    const years = page.getByRole("group", { name: "Năm hiển thị" }).getByRole("button");
    await expect(years).toHaveCount(3, { timeout: 20_000 });

    const first = years.first();
    await expect(first).toHaveAttribute("aria-pressed", "true");
    await first.click();
    await expect(first).toHaveAttribute("aria-pressed", "false");
    await first.click();
    await expect(first).toHaveAttribute("aria-pressed", "true");

    for (const month of ["T1", "T6", "T12"]) {
      await expect(page.getByRole("columnheader", { name: month, exact: true })).toBeVisible();
    }
  });
});

test("V3 · lịch kinh tế có đúng một sự kiện 'Sắp công bố' và nhãn mô phỏng", async ({ browser }) => {
  await withPage(browser, market("lich"), async (page) => {
    // Sự kiện đầu tiên chưa công bố được gắn nhãn. Bộ mẫu có sự kiện +90 phút, nên luôn còn một dòng sắp công bố.
    const soon = page.locator(".mk-cal-soon");
    await expect(soon).toHaveCount(1, { timeout: 20_000 });
    await expect(page.locator("tr", { has: soon })).toBeVisible();
    await expect(page.getByText("Dữ liệu mô phỏng", { exact: true }).first()).toBeVisible();
  });
});

test("V3 · thử trước khi mua hiện bốn dòng và không ghi giao dịch", async ({ browser }) => {
  await withPage(browser, market("tong-quan"), async (page, context) => {
    const before = await ledger(context);
    expect(before.total, "chỉ có giao dịch nạp tiền").toBe(1);

    const card = page.getByRole("region", { name: "Thử trước khi mua" });
    const preview = card.getByRole("button", { name: "Xem thử", exact: true });
    await expect(preview).toBeEnabled({ timeout: 20_000 });
    await card.getByLabel("Số lượng").fill("100");
    await preview.click();

    await expect(card.locator(".mk-whatif-table tbody tr")).toHaveCount(4, { timeout: 20_000 });
    await expect(card.getByRole("row", { name: /Tỷ trọng mã/ })).toBeVisible();

    // Sổ không đổi: cùng tổng số và cùng nội dung từng giao dịch.
    expect(await ledger(context)).toEqual(before);
  });
});

test("V3 · tạo cảnh báo RSI vượt 70 cho MSA", async ({ browser }) => {
  await withPage(browser, `#/canh-bao?p=${portfolioId}`, async (page) => {
    await expect(page.getByRole("heading", { name: "Quy tắc cảnh báo" })).toBeVisible({ timeout: 20_000 });
    await page.getByLabel("Loại").selectOption("rsi_above");
    await page.getByLabel("Mức RSI (0–100)").fill("70");
    await page.getByLabel("Tài sản").selectOption(msa);

    const saved = page.waitForResponse((response) =>
      response.request().method() === "POST" && new URL(response.url()).pathname === "/api/v1/alert-rules",
    );
    await page.getByRole("button", { name: "Lưu", exact: true }).click();
    expect((await saved).status(), "tạo quy tắc RSI").toBe(201);
    // Ngưỡng lưu theo dạng "70.00" (decimal_text của API), nên chữ hiển thị là "70.00".
    await expect(page.getByText("RSI vượt mức · MSA · 70.00", { exact: true }).first()).toBeVisible({ timeout: 20_000 });
  });
});
