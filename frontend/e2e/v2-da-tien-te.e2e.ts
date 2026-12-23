import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, type APIRequestContext, type Page } from "@playwright/test";
import { paceApiBucket, test } from "./fixtures";

test.afterEach(async () => {
  await paceApiBucket(10_000);
});

/**
 * B1/T27 trên v2: tạo danh mục có tiền cơ sở, form chọn sàn + biểu phí, đổi ngoại tệ, và hiển thị
 * tiền mặt/nắm giữ theo đồng tiền. Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on.
 * Fixture FX-1/FX-2/FX-3 nạp bằng frontend/e2e/provision-b1.py (IPRM_E2E_COMPOSE_PROJECT + PROVISION_VIA=host).
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>>;

function provisionB1(): void {
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  if (!project || process.env.IPRM_E2E_PROVISION_VIA !== "host") {
    throw new Error(
      "Đặt IPRM_E2E_COMPOSE_PROJECT và IPRM_E2E_PROVISION_VIA=host để nạp fixture FX-1/FX-2/FX-3.",
    );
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

test("B1 · tạo danh mục VND, ghi nạp và đổi ngoại tệ qua form v2", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    await page.goto("/#/danh-muc");
    await expect(page.locator("#v2-portfolio")).toBeEnabled({ timeout: 20_000 });
    await page.locator("details.v2-disclosure > summary").click();
    const name = `B1 VND ${Date.now().toString(36)}`;
    await page.locator("#v2-create-name").fill(name);
    await page.locator("#v2-create-base-currency").selectOption("VND");
    await page.getByRole("button", { name: "Tạo danh mục", exact: true }).click();
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible({ timeout: 20_000 });
    await expect(page.locator("main")).toContainText("Danh mục · VND");
    const portfolioId = page.url().match(/[?&]p=([^&]+)/)?.[1];
    expect(portfolioId, "mở đúng danh mục vừa tạo").toBeTruthy();

    await page.goto(`/#/giao-dich?p=${portfolioId}`);
    await expect(page.getByRole("heading", { name: "Giao dịch", exact: true })).toBeVisible({ timeout: 20_000 });
    await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();

    // Nạp VND bằng form: số tiền không có chữ số lẻ.
    await page.locator("#transaction-type").selectOption("deposit");
    await page.locator("#transaction-date").fill("2026-10-13");
    await page.locator("#transaction-amount").fill("30000000");
    await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: "Giao dịch đã được ghi" })).toBeVisible({ timeout: 20_000 });

    // Đổi 25.400.000 VND sang USD theo tỷ giá 25.400.
    await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();
    await page.locator("#transaction-type").selectOption("fx_exchange");
    await page.locator("#transaction-date").fill("2026-10-13");
    await page.locator("#transaction-amount").fill("25400000");
    await page.locator("#transaction-fee").fill("0");
    await expect(page.locator("#transaction-fx-rate")).not.toHaveValue("", { timeout: 10_000 });
    const rate = await page.locator("#transaction-fx-rate").inputValue();
    if (rate === "") await page.locator("#transaction-fx-rate").fill("25400");
    await expect(page.locator("form.v2-tx-form")).toContainText("1.000,00 USD");
    await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: "Giao dịch đã được ghi" })).toBeVisible({ timeout: 20_000 });

    const history = page.getByRole("table", { name: "Lịch sử giao dịch" });
    const fxRow = history.getByRole("row").filter({ hasText: "Đổi ngoại tệ" });
    await expect(fxRow).toContainText("25.400.000 VND");
    await expect(fxRow).toContainText("1.000,00 USD");

    const holdings = page.getByRole("region", { name: "Nắm giữ", exact: true });
    await expect(holdings).toContainText("Tiền mặt quy đổi");
    await expect(holdings).toContainText("1.000,00 USD");
    await expect(holdings).toContainText("VND");
  } finally {
    await context.close();
  }
});

test("B1 · form chọn sàn trước, lọc mã và hiện phí dự kiến theo biểu phí", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    await page.goto("/#/danh-muc");
    const select = page.locator("#v2-portfolio");
    await expect(select).toBeEnabled({ timeout: 20_000 });
    const options = await select.locator("option").evaluateAll((nodes) =>
      nodes.map((node) => ({ value: (node as HTMLOptionElement).value, text: (node as HTMLOptionElement).textContent ?? "" })),
    );
    const multi = options.find((option) => option.text.includes("Danh mục đa tiền mẫu 2026"));
    expect(multi, "stack seed phải có danh mục đa tiền mẫu").toBeTruthy();
    await select.selectOption(multi!.value);
    await expect(page.getByRole("heading", { name: "Danh mục đa tiền mẫu 2026", exact: true })).toBeVisible({ timeout: 20_000 });

    await page.getByRole("link", { name: "Giao dịch", exact: true }).filter({ visible: true }).click();
    await expect(page.getByRole("heading", { name: "Giao dịch", exact: true })).toBeVisible({ timeout: 20_000 });
    await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();
    await page.locator("#transaction-type").selectOption("buy");
    await expect(page.locator("#transaction-exchange")).toBeVisible();
    await page.locator("#transaction-exchange").selectOption("XSTC");
    const assetSelect = page.locator("#transaction-asset");
    await expect(assetSelect.locator("option").filter({ hasText: /MSA|ABC/ }).first()).toBeAttached({ timeout: 15_000 });
    const assetValues = await assetSelect.locator("option").evaluateAll((nodes) =>
      nodes.map((node) => (node as HTMLOptionElement).value).filter(Boolean),
    );
    expect(assetValues.length, "sàn XSTC phải có mã để chọn").toBeGreaterThan(0);
    await assetSelect.selectOption(assetValues[0]);
    await page.locator("#transaction-quantity").fill("1000");
    await page.locator("#transaction-price").fill("25000");
    await expect(page.locator("form.v2-tx-form")).toContainText("Phí dự kiến", { timeout: 15_000 });
    await expect(page.locator("form.v2-tx-form")).toContainText("VND");
  } finally {
    await context.close();
  }
});

test("B1 · danh mục đa tiền seed hiện tiền theo đồng tiền, lãi giá/lãi tỷ giá và phân bổ Sàn/Tiền tệ", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
  const page = await context.newPage();
  try {
    await page.goto("/#/danh-muc");
    const select = page.locator("#v2-portfolio");
    await expect(select).toBeEnabled({ timeout: 20_000 });
    const options = await select.locator("option").evaluateAll((nodes) =>
      nodes.map((node) => ({ value: (node as HTMLOptionElement).value, text: (node as HTMLOptionElement).textContent ?? "" })),
    );
    const multi = options.find((option) => option.text.includes("Danh mục đa tiền mẫu 2026"));
    expect(multi, "stack seed phải có danh mục đa tiền mẫu").toBeTruthy();
    await select.selectOption(multi!.value);
    await expect(page.getByRole("heading", { name: "Danh mục đa tiền mẫu 2026", exact: true })).toBeVisible({ timeout: 20_000 });

    const holdings = page.getByRole("region", { name: "Nắm giữ", exact: true });
    await expect(holdings).toContainText("Tiền mặt quy đổi", { timeout: 20_000 });
    await expect(holdings).toContainText("USD");
    await expect(holdings).toContainText("Lãi do giá");
    await expect(holdings).toContainText("Lãi do tỷ giá");

    await page.getByRole("button", { name: "Sàn", exact: true }).click();
    await expect(page.locator("main")).toContainText("Theo sàn");
    await page.getByRole("button", { name: "Tiền tệ", exact: true }).click();
    await expect(page.locator("main")).toContainText("Theo tiền tệ");

    await page.getByRole("link", { name: "Giao dịch", exact: true }).filter({ visible: true }).click();
    await expect(page.getByRole("heading", { name: "Giao dịch", exact: true })).toBeVisible({ timeout: 20_000 });
    const history = page.getByRole("table", { name: "Lịch sử giao dịch" });
    await expect(history.getByRole("row").filter({ hasText: "Đổi ngoại tệ" })).toContainText("USD");
  } finally {
    await context.close();
  }
});
