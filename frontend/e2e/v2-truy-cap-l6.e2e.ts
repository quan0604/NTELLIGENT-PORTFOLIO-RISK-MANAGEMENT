import { randomBytes, randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { apiResponse, attachSafeScreenshot, captureCase, trackBrowserErrors } from "./fixtures";

/**
 * Hồi quy L6 trên giao diện v2: đăng nhập, phiên, đăng xuất và tuyến #/quan-tri.
 * Port T17-13b/d/e (quản trị viên qua HTTPS, tải lại) và T17-13c (người dùng thường mở thẳng tuyến quản trị)
 * của access.e2e.ts. Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on (xem playwright.config.ts).
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;

test.afterEach(async ({ page }, testInfo) => captureCase(page, testInfo));

async function fillPassword(page: Page, selector: string, password: string) {
  // Giữ thông tin đăng nhập ngoài mô tả hành động và call log của Playwright.
  await page.locator(selector).evaluate((element, value) => {
    const input = element as HTMLInputElement;
    const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (!setValue) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
    setValue.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }, password);
}

/** Đăng nhập bằng form v2 thật; dừng khi thanh điều hướng của lớp vỏ đã hiện. */
async function signInV2(page: Page, email: string, password: string) {
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await fillPassword(page, "#v2-auth-password", password);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
}

function adminReplies(page: Page) {
  return [
    apiResponse(page, "/admin/users"),
    apiResponse(page, "/admin/audit-logs"),
    apiResponse(page, "/prices/status"),
    apiResponse(page, "/admin/price-sync-runs"),
    apiResponse(page, "/fx-rates"),
  ];
}

async function expectAdminRegions(page: Page) {
  await expect(page.getByRole("heading", { name: "Quản trị", exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Tài khoản", exact: true }).getByRole("table")).toBeVisible();
  await expect(page.getByRole("region", { name: "Nhật ký vận hành", exact: true }).getByRole("table")).toBeVisible();
  await expect(page.getByRole("region", { name: "Trạng thái đồng bộ", exact: true })).toContainText("Phiên mới nhất");
}

test("T17-13b/d/e · quản trị viên xem đủ vùng quản trị qua HTTPS và tải lại (v2)", async ({ page }, testInfo) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD cho tài khoản quản trị thử nghiệm.");
  }

  await page.goto("/");
  await signInV2(page, email, password);
  // Chỉ theo dõi lỗi sau khi đã đăng nhập: 401 của /auth/me lúc mở cổng đăng nhập là phản hồi mong đợi
  // và trình duyệt tự ghi một dòng console.error cho tài nguyên 401 đó.
  const errors = trackBrowserErrors(page);

  const replies = adminReplies(page);
  await page
    .getByRole("navigation", { name: "Điều hướng chính" })
    .getByRole("link", { name: "Quản trị", exact: true })
    .filter({ visible: true })
    .click();
  await expect(page).toHaveURL(/#\/quan-tri/);
  for (const response of await Promise.all(replies)) {
    expect(response.status(), `API ${response.url()}`).toBe(200);
  }
  await expectAdminRegions(page);
  await attachSafeScreenshot(page, testInfo, "v2-admin-https");

  const reloadReplies = adminReplies(page);
  expect((await page.reload())?.status()).toBe(200);
  await expect(page).toHaveURL(/#\/quan-tri/);
  for (const response of await Promise.all(reloadReplies)) {
    expect(response.status(), `API sau tải lại ${response.url()}`).toBe(200);
  }
  await expectAdminRegions(page);
  expect(errors, "không có lỗi trang").toEqual([]);
});

test("T17-13c · người dùng thường mở thẳng quản trị, đăng xuất rồi tải lại (v2)", async ({ page }, testInfo) => {
  const email = `l6-${randomUUID()}@example.com`;
  const password = `Aa7!${randomBytes(18).toString("hex")}`;
  const registered = await page.request.post("/api/v1/auth/register", {
    headers: { Origin: origin },
    data: { email, password },
  });
  expect(registered.status(), `đăng ký thử nghiệm: ${await registered.text()}`).toBe(201);

  const adminCalls: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.startsWith("/api/v1/admin/")) adminCalls.push(path);
  });

  await page.goto("/");
  await signInV2(page, email, password);
  await expect(
    page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name: "Quản trị", exact: true }),
  ).toHaveCount(0);

  await page.goto("/#/quan-tri");
  await expect(page.getByRole("alert")).toContainText("Không có quyền truy cập");
  await expect(page.getByRole("heading", { name: "Tài khoản", exact: true })).toHaveCount(0);
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name: "Quản trị" })).toHaveCount(0);
  expect(adminCalls, "không gửi yêu cầu quản trị khi chưa xác nhận quyền").toEqual([]);
  await attachSafeScreenshot(page, testInfo, "v2-admin-nguoi-dung-thuong");

  const logoutReply = apiResponse(page, "/auth/logout", "POST");
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  expect((await logoutReply).status()).toBe(204);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);

  const sessionReply = apiResponse(page, "/auth/me");
  await page.reload();
  expect((await sessionReply).status()).toBe(401);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);
});

test("F4 · A chọn ?p=X, đăng xuất; B đăng nhập về mặc định và không chạm X", async ({ page, playwright }) => {
  page.on("response", (response) => {
    if (new URL(response.url()).pathname === "/api/v1/auth/login") console.log(`F4 đăng nhập UI: HTTP ${response.status()}`);
  });
  const tag = `${Date.now().toString(36)}${randomUUID().slice(0, 4)}`;
  const emailA = `l6-f4-a-${randomUUID()}@example.com`;
  const passwordA = `Aa7!${randomBytes(18).toString("hex")}`;
  const emailB = `l6-f4-b-${randomUUID()}@example.com`;
  const passwordB = `Aa7!${randomBytes(18).toString("hex")}`;

  for (const [email, password] of [[emailA, passwordA], [emailB, passwordB]] as const) {
    const created = await page.request.post("/api/v1/auth/register", {
      headers: { Origin: origin },
      data: { email, password },
    });
    expect(created.status(), `đăng ký ${email}: ${await created.text()}`).toBe(201);
  }

  // B có sẵn danh mục Y qua phiên API riêng, để kiểm lựa chọn sau đăng nhập thuộc tài khoản B.
  const apiB = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const yName = `F4 B ${tag}`;
  let yId = "";
  try {
    const login = await apiB.post("/api/v1/auth/login", {
      data: { email: emailB, password: passwordB },
      headers: { Origin: origin },
    });
    console.log(`F4 đăng nhập API B: HTTP ${login.status()}`);
    expect(login.status(), "đăng nhập API của B").toBe(200);
    const { csrf_token: csrf } = (await (await apiB.get("/api/v1/auth/me")).json()) as { csrf_token: string };
    const created = await apiB.post("/api/v1/portfolios", {
      headers: { "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID(), Origin: origin },
      data: { name: yName, base_currency: "USD" },
    });
    expect(created.status(), `tạo danh mục B: ${await created.text()}`).toBe(201);
    yId = ((await created.json()) as { id: string }).id;
  } finally {
    await apiB.dispose();
  }

  // A đăng nhập, tạo X, chọn X từ thanh trên rồi mở tuyến có ?p=X.
  await page.goto("/");
  await signInV2(page, emailA, passwordA);
  const { csrf_token: csrfA } = (await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string };
  const xName = `F4 A ${tag}`;
  const createdX = await page.request.post("/api/v1/portfolios", {
    headers: { "X-CSRF-Token": csrfA, "Idempotency-Key": randomUUID(), Origin: origin },
    data: { name: xName, base_currency: "USD" },
  });
  expect(createdX.status(), `tạo danh mục A: ${await createdX.text()}`).toBe(201);
  const xId = ((await createdX.json()) as { id: string }).id;

  await page.reload();
  const select = page.locator("#v2-portfolio");
  await expect(select.locator(`option[value="${xId}"]`)).toHaveCount(1, { timeout: 20_000 });
  await select.selectOption(xId);
  await expect(page).toHaveURL(new RegExp(`p=${xId}`));
  await page
    .getByRole("navigation", { name: "Điều hướng chính" })
    .getByRole("link", { name: "Hồ sơ rủi ro", exact: true })
    .filter({ visible: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`#/ho-so-rui-ro\\?p=${xId}`));
  await expect(select).toHaveValue(xId);

  const touchesX: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.includes(xId)) touchesX.push(`${request.method()} ${path}`);
  });

  const logoutReply = apiResponse(page, "/auth/logout", "POST");
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  expect((await logoutReply).status()).toBe(204);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();

  touchesX.length = 0;
  await signInV2(page, emailB, passwordB);
  await page.waitForTimeout(800);

  expect(page.url(), "B phải về tuyến mặc định, không còn danh mục của A").not.toContain(xId);
  expect(page.url(), "URL không còn tham số ?p=").not.toContain("p=");
  // Sau đăng nhập, trang mặc định là Danh mục (L4), không phải trang khung.
  await expect(page).toHaveURL(/#\/danh-muc$/);
  const selectB = page.locator("#v2-portfolio");
  await expect(selectB).toHaveValue(yId, { timeout: 20_000 });
  await expect(selectB.locator(`option[value="${yId}"]`)).toHaveText(yName);
  await expect(selectB).not.toContainText(xName);
  await expect(page.getByRole("heading", { name: yName, level: 1 })).toBeVisible({ timeout: 20_000 });
  expect(touchesX, "không có request nào chạm danh mục X sau khi B đăng nhập").toEqual([]);
});
