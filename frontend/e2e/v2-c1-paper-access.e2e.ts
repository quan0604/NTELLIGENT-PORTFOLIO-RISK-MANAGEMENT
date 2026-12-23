import { randomBytes, randomUUID } from "node:crypto";
import { expect, type APIRequestContext } from "@playwright/test";
import { test } from "./fixtures";

/**
 * C1 · luồng lỗi/quyền của giao dịch giấy: số lượng không hợp lệ bị 422 và người ngoài nhóm
 * nhận 404 khi đọc/đặt lệnh trên danh mục giấy. Chạy trên stack HTTPS v2 (IPRM_E2E_V2=on).
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;

let ownerState: Awaited<ReturnType<APIRequestContext["storageState"]>>;
let outsiderState: Awaited<ReturnType<APIRequestContext["storageState"]>>;
let group: { id: string; name: string; join_code: string; portfolio_id: string };
let assetId = "";

test.beforeAll(async ({ playwright }) => {
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const owner = { email: `c1-paper-owner-${randomUUID()}@example.com`, password: `Aa7!${randomBytes(18).toString("hex")}` };
    expect((await api.post("/api/v1/auth/register", { data: owner, headers: { Origin: origin } })).status()).toBe(201);
    expect((await api.post("/api/v1/auth/login", { data: owner, headers: { Origin: origin } })).status()).toBe(200);
    const csrf = ((await (await api.get("/api/v1/auth/me")).json()) as { csrf_token: string }).csrf_token;
    const created = await api.post("/api/v1/paper-groups", {
      headers: { Origin: origin, "X-CSRF-Token": csrf },
      data: { name: `C1 giấy ${Date.now().toString(36)}`, start_cash: "100000000", currency: "VND", start_date: "2026-01-01", end_date: "2027-12-31" },
    });
    expect(created.status(), `tạo nhóm: ${await created.text()}`).toBe(201);
    group = (await created.json()) as typeof group;
    ownerState = await api.storageState();

    const assets = await (await api.get("/api/v1/assets?q=MSA")).json() as {
      items: Array<{ id?: string; symbol: string; exchange: string }>;
    };
    assetId = assets.items.find((item) => item.symbol === "MSA" && item.exchange === "XSTC" && item.id)?.id ?? "";
    expect(assetId, "có mã MSA · XSTC").toBeTruthy();

    const outsider = { email: `c1-paper-out-${randomUUID()}@example.com`, password: `Aa7!${randomBytes(18).toString("hex")}` };
    expect((await api.post("/api/v1/auth/register", { data: outsider, headers: { Origin: origin } })).status()).toBe(201);
    expect((await api.post("/api/v1/auth/login", { data: outsider, headers: { Origin: origin } })).status()).toBe(200);
    outsiderState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

test("C1 · lệnh giấy số lượng không hợp lệ bị 422, không thêm lệnh", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: ownerState });
  const page = await context.newPage();
  try {
    await page.goto("/#/nhom-giay");
    await expect(page.getByRole("heading", { name: "Nhóm giao dịch giấy" })).toBeVisible({ timeout: 20_000 });
    await page.getByLabel("Mã tham gia").fill(group.join_code);
    await page.getByRole("button", { name: "Tham gia", exact: true }).click();
    await expect(page.getByRole("heading", { name: `${group.name} · Mô phỏng` })).toBeVisible({ timeout: 20_000 });
    await page.getByRole("link", { name: "Đặt lệnh giấy" }).click();
    await expect(page.getByRole("heading", { name: "Lệnh giấy · Mô phỏng" })).toBeVisible({ timeout: 20_000 });

    const option = page.getByLabel("Tài sản").locator("option").filter({ hasText: "MSA · XSTC" }).first();
    await expect(option).toHaveCount(1);
    await page.getByLabel("Tài sản").selectOption((await option.getAttribute("value")) ?? assetId);
    await page.getByLabel("Số lượng").fill("abc");

    const submitted = page.waitForResponse((response) =>
      response.request().method() === "POST" && new URL(response.url()).pathname.endsWith("/paper-orders"),
    );
    await page.getByRole("button", { name: "Đặt lệnh giấy" }).click();
    expect((await submitted).status(), "số lượng không phải số bị 422").toBe(422);
    await expect(page.getByRole("alert")).toBeVisible();

    const orders = await (await page.request.get(`/api/v1/portfolios/${group.portfolio_id}/paper-orders`)).json() as {
      items: unknown[];
    };
    expect(orders.items, "không có lệnh nào được tạo").toHaveLength(0);
  } finally {
    await context.close();
  }
});

test("C1 · người ngoài nhóm đọc/đặt lệnh trên danh mục giấy nhận 404", async ({ browser }) => {
  const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: outsiderState });
  const page = await context.newPage();
  try {
    const csrf = ((await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string }).csrf_token;
    const order = await page.request.post(`/api/v1/portfolios/${group.portfolio_id}/paper-orders`, {
      headers: { Origin: origin, "X-CSRF-Token": csrf },
      data: { asset_id: assetId, side: "buy", quantity: "100" },
    });
    expect(order.status(), "đặt lệnh vào danh mục giấy của người khác phải 404").toBe(404);
    expect(((await order.json()) as { error: { code: string } }).error.code).toBe("not_found");

    const list = await page.request.get(`/api/v1/portfolios/${group.portfolio_id}/paper-orders`);
    expect(list.status(), "đọc lệnh của nhóm khác phải 404").toBe(404);
    const ledger = await page.request.get(`/api/v1/portfolios/${group.portfolio_id}/transactions`);
    expect(ledger.status(), "đọc sổ của nhóm khác phải 404").toBe(404);

    const ownerContext = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: ownerState });
    try {
      const ownerOrders = await (await ownerContext.request.get(`/api/v1/portfolios/${group.portfolio_id}/paper-orders`)).json() as {
        items: unknown[];
      };
      expect(ownerOrders.items, "lệnh của chủ nhóm không bị thay đổi").toHaveLength(0);
    } finally {
      await ownerContext.close();
    }
  } finally {
    await context.close();
  }
});
