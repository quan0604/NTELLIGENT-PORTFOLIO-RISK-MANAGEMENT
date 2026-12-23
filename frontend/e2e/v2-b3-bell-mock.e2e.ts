import { expect } from "@playwright/test";
import { test } from "./fixtures";

/** UI isolation only: mocked HTTP responses, not evidence of FX-7 on the real API. */
test("B3 chuông · tải, rỗng, lỗi, bàn phím và đánh dấu đã đọc", async ({ page }) => {
  let phase: "error" | "empty" | "unread" | "read" = "error";
  let release: (() => void) | undefined;
  const gate = new Promise<void>((resolve) => { release = resolve; });
  let first = true;
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/auth/me")) return route.fulfill({ json: { user: { id: "bell-a", role: "user", email: "a@example.com" }, csrf_token: "test", session_expires_at: "2099-01-01T00:00:00Z" } });
    if (path.endsWith("/portfolios")) return route.fulfill({ json: { items: [] } });
    if (path.endsWith("/notifications/one/read")) { phase = "read"; return route.fulfill({ json: { id: "one", title: "Cảnh báo A", body: "Nội dung", created_at: "2026-11-02T00:00:00Z", read_at: "2026-11-02T01:00:00Z" } }); }
    if (path.endsWith("/notifications")) {
      if (first) { first = false; await gate; }
      if (phase === "error") return route.fulfill({ status: 503, json: { error: { code: "unavailable", message: "Không tải được" } } });
      const items = phase === "empty" ? [] : [{ id: "one", title: "Cảnh báo A", body: "Nội dung", created_at: "2026-11-02T00:00:00Z", read_at: phase === "read" ? "2026-11-02T01:00:00Z" : null }];
      return route.fulfill({ json: { items, unread_count: phase === "unread" ? 1 : 0 } });
    }
    return route.fulfill({ json: {} });
  });
  await page.goto("/#/khung");
  const bell = page.getByRole("button", { name: "Thông báo", exact: true });
  // Mặc định hộp thông báo đóng (L1); chỉ mở khi bấm chuông.
  await expect(page.locator("#v2-notifications")).toBeHidden();
  await bell.focus(); await page.keyboard.press("Enter");
  await expect(page.getByText("Đang tải thông báo…")).toBeVisible();
  release?.(); await expect(page.locator("#v2-notifications").getByRole("alert")).toContainText("Không tải được");
  phase = "empty"; await page.locator("#v2-notifications").getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByText("Chưa có thông báo.")).toBeVisible();
  phase = "unread"; await page.reload();
  const unread = page.getByRole("button", { name: "Thông báo, 1 chưa đọc" });
  await unread.click(); await page.getByRole("button", { name: "Đánh dấu đã đọc" }).click();
  await expect(page.getByText("Đã đọc", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Thông báo, 0 chưa đọc" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Thông báo, 0 chưa đọc" })).toBeFocused();
});
