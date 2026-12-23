import { randomBytes, randomUUID } from "node:crypto";
import { expect, type APIRequestContext } from "@playwright/test";
import { test } from "./fixtures";

/**
 * C1 · lỗi và quyền của cảnh báo/thông báo: ngưỡng sai, loại quy tắc chỉ admin, bật/tắt lặp
 * và yêu cầu chưa đăng nhập. Chạy trên stack HTTPS v2 (IPRM_E2E_V2=on).
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;

let state: Awaited<ReturnType<APIRequestContext["storageState"]>>;
let portfolioId = "";

test.beforeAll(async ({ playwright }) => {
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const account = { email: `c1-alerts-${randomUUID()}@example.com`, password: `Aa7!${randomBytes(18).toString("hex")}` };
    expect((await api.post("/api/v1/auth/register", { data: account, headers: { Origin: origin } })).status()).toBe(201);
    expect((await api.post("/api/v1/auth/login", { data: account, headers: { Origin: origin } })).status()).toBe(200);
    const csrf = ((await (await api.get("/api/v1/auth/me")).json()) as { csrf_token: string }).csrf_token;
    const created = await api.post("/api/v1/portfolios", {
      headers: { Origin: origin, "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID() },
      data: { name: `C1 cảnh báo ${Date.now().toString(36)}`, base_currency: "VND" },
    });
    expect(created.status(), `tạo danh mục: ${await created.text()}`).toBe(201);
    portfolioId = ((await created.json()) as { id: string }).id;
    state = await api.storageState();
  } finally {
    await api.dispose();
  }
});

async function rules(page: import("@playwright/test").Page): Promise<Array<{ id: string; enabled: boolean }>> {
  return ((await (await page.request.get("/api/v1/alert-rules")).json()) as { items: Array<{ id: string; enabled: boolean }> }).items;
}

test("C1 · ngưỡng cảnh báo không phải số bị 422, không tạo quy tắc", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: state });
  const page = await context.newPage();
  try {
    await page.goto(`/#/canh-bao?p=${portfolioId}`);
    await expect(page.getByRole("heading", { name: "Quy tắc cảnh báo" })).toBeVisible({ timeout: 20_000 });
    await page.getByLabel("Loại").selectOption("weight_above");
    await page.getByRole("textbox", { name: "Ngưỡng" }).fill("abc");

    const saved = page.waitForResponse((response) =>
      response.request().method() === "POST" && new URL(response.url()).pathname === "/api/v1/alert-rules",
    );
    await page.getByRole("button", { name: "Lưu", exact: true }).click();
    expect((await saved).status(), "ngưỡng sai bị 422").toBe(422);
    await expect(page.getByRole("alert")).toContainText("invalid_number");
    expect(await rules(page), "không có quy tắc nào được tạo").toHaveLength(0);
  } finally {
    await context.close();
  }
});

test("C1 · người dùng thường không đặt được quy tắc sync_failed và không gọi được admin", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: state });
  const page = await context.newPage();
  try {
    await page.goto(`/#/canh-bao?p=${portfolioId}`);
    await expect(page.getByRole("heading", { name: "Quy tắc cảnh báo" })).toBeVisible({ timeout: 20_000 });
    await page.getByLabel("Loại").selectOption("sync_failed");
    await page.getByRole("textbox", { name: "Ngưỡng" }).fill("1");

    const saved = page.waitForResponse((response) =>
      response.request().method() === "POST" && new URL(response.url()).pathname === "/api/v1/alert-rules",
    );
    await page.getByRole("button", { name: "Lưu", exact: true }).click();
    expect((await saved).status(), "sync_failed chỉ admin được đặt").toBe(403);
    await expect(page.getByRole("alert")).toContainText("forbidden");
    await expect(page.getByRole("alert")).toContainText("Không có quyền thực hiện thao tác này.");
    expect(await rules(page), "không có quy tắc sync_failed").toHaveLength(0);

    const csrf = ((await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string }).csrf_token;
    const evaluate = await page.request.post("/api/v1/admin/alerts/evaluate", {
      headers: { Origin: origin, "X-CSRF-Token": csrf },
    });
    expect(evaluate.status(), "endpoint admin phải chặn người dùng thường").toBe(403);
  } finally {
    await context.close();
  }
});

test("C1 · tắt rồi bật lại quy tắc giữ đúng một quy tắc và trạng thái cuối", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: state });
  const page = await context.newPage();
  try {
    await page.goto(`/#/canh-bao?p=${portfolioId}`);
    await expect(page.getByRole("heading", { name: "Quy tắc cảnh báo" })).toBeVisible({ timeout: 20_000 });
    await page.getByLabel("Loại").selectOption("weight_above");
    await page.getByRole("textbox", { name: "Ngưỡng" }).fill("20");
    const created = page.waitForResponse((response) =>
      response.request().method() === "POST" && new URL(response.url()).pathname === "/api/v1/alert-rules",
    );
    await page.getByRole("button", { name: "Lưu", exact: true }).click();
    expect((await created).status()).toBe(201);
    const item = page.locator("li").filter({ has: page.getByRole("button", { name: "Lịch sử" }) });
    await expect(item).toHaveCount(1);
    await expect(item).toContainText("Đang bật");

    await item.getByRole("button", { name: "Tắt", exact: true }).click();
    await expect(item).toContainText("Đã tắt", { timeout: 15_000 });
    await item.getByRole("button", { name: "Bật", exact: true }).click();
    await expect(item).toContainText("Đang bật", { timeout: 15_000 });

    const listed = await rules(page);
    expect(listed, "vẫn chỉ một quy tắc").toHaveLength(1);
    expect(listed[0].enabled).toBe(true);
  } finally {
    await context.close();
  }
});

test("C1 · chưa đăng nhập không đọc được thông báo/quy tắc và không thấy điều hướng", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const page = await context.newPage();
  try {
    const notifications = await page.request.get("/api/v1/notifications");
    expect(notifications.status(), "thông báo cần phiên").toBe(401);
    const alertRules = await page.request.get("/api/v1/alert-rules");
    expect(alertRules.status(), "quy tắc cần phiên").toBe(401);

    await page.goto("/#/khung");
    await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible({ timeout: 20_000 });
    await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /Thông báo/ })).toHaveCount(0);
  } finally {
    await context.close();
  }
});
