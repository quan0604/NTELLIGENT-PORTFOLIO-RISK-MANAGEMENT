import { expect } from "@playwright/test";
import { apiResponse, attachSafeScreenshot, captureCase, signIn, test, trackBrowserErrors } from "./fixtures";

test.afterEach(async ({ page }, testInfo) => captureCase(page, testInfo));

test("T17-13c · người dùng thường vào quản trị rồi đăng xuất", async ({ investor: page }, testInfo) => {
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("button", { name: "Quản trị" })).toHaveCount(0);
  expect((await page.goto("/admin"))?.status()).toBe(200);
  await expect(page.getByRole("alert")).toContainText("Không có quyền truy cập");
  await expect(page.getByRole("heading", { name: "Tài khoản", exact: true })).toHaveCount(0);
  await attachSafeScreenshot(page, testInfo, "admin-nguoi-dung-thuong");

  const logoutReply = apiResponse(page, "/auth/logout", "POST");
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  expect((await logoutReply).status()).toBe(204);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  const sessionReply = apiResponse(page, "/auth/me");
  await page.reload();
  expect((await sessionReply).status()).toBe(401);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);
});

test("T17-13b/d/e · quản trị viên xem đủ ba phần qua HTTPS và tải lại", async ({ page }, testInfo) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD cho tài khoản quản trị thử nghiệm.");
  }
  await page.goto("/");
  await signIn(page, { email, password });
  const errors = trackBrowserErrors(page);
  const replies = [
    apiResponse(page, "/admin/users"),
    apiResponse(page, "/admin/audit-logs"),
    apiResponse(page, "/prices/status"),
    apiResponse(page, "/admin/price-sync-runs"),
  ];
  await page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("button", { name: "Quản trị" }).click();
  await expect(page).toHaveURL("/admin");
  for (const response of await Promise.all(replies)) expect(response.status()).toBe(200);
  await expect(page.getByRole("heading", { name: "Quản trị", exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Tài khoản", exact: true }).getByRole("table")).toBeVisible();
  await expect(page.getByRole("region", { name: "Nhật ký vận hành", exact: true }).getByRole("table")).toBeVisible();
  await expect(page.getByRole("region", { name: "Trạng thái đồng bộ", exact: true })).toContainText("Phiên mới nhất");

  expect((await page.reload())?.status()).toBe(200);
  await expect(page).toHaveURL("/admin");
  await expect(page.getByRole("region", { name: "Tài khoản", exact: true }).getByRole("table")).toBeVisible();
  await expect(page.getByRole("region", { name: "Nhật ký vận hành", exact: true }).getByRole("table")).toBeVisible();
  await expect(page.getByRole("region", { name: "Trạng thái đồng bộ", exact: true })).toContainText("Phiên mới nhất");
  expect(errors).toEqual([]);
  await attachSafeScreenshot(page, testInfo, "admin-https");
});
