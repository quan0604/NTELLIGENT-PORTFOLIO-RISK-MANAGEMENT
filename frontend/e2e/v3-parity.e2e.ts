import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

type ViewInventory = {
  headings: string[];
  buttons: string[];
  fields: string[];
  columns: string[];
  classes: string[];
  errors: string[];
};

const inventoryPath = fileURLToPath(new URL("../../docs/superpowers/thiet-ke/chuan/kiem-ke.json", import.meta.url));
const inventory = JSON.parse(readFileSync(inventoryPath, "utf8")) as Record<string, ViewInventory>;
const parityInstruments = [
  [1, "BTCUSDT", "Bitcoin / Tether", "crypto", "binance_spot", "USDT", "47305.72", "-1.38", true],
  [2, "ETHUSDT", "Ethereum / Tether", "crypto", "binance_spot", "USDT", "2472.10", "1.30", false],
  [3, "SOLUSDT", "Solana / Tether", "crypto", "binance_spot", "USDT", "108.20", "-1.02", false],
  [4, "XRPUSDT", "XRP / Tether", "crypto", "binance_spot", "USDT", "0.7759", "1.39", false],
  [5, "XAUUSD", "Vàng / Đô la Mỹ", "commodity", "simulated", "USD", "3032.50", "-0.75", true],
  [6, "EURUSD", "Euro / Đô la Mỹ", "forex", "simulated", "USD", "1.0842", "-1.29", false],
  [7, "USDJPY", "Đô la Mỹ / Yên Nhật", "forex", "simulated", "JPY", "151.37", "1.66", false],
  [8, "GBPUSD", "Bảng Anh / Đô la Mỹ", "forex", "simulated", "USD", "1.2740", "1.05", false],
  [9, "SPX", "S&P 500", "index", "simulated", "USD", "6010.20", "0.55", false],
  [10, "NDX", "Nasdaq 100", "index", "simulated", "USD", "20432.20", "1.39", false],
].map(([id, symbol, name, kind, source, quote_currency, last, change, flagged], index) => ({
  id: Number(id), symbol: String(symbol), name: String(name), kind: String(kind), source: String(source),
  quote_currency: String(quote_currency), price_decimals: 2, sort_order: index + 1, asset_id: null,
  is_live: source !== "simulated", last: String(last), day_change_pct: String(change), flagged: Boolean(flagged),
}));

async function setupBangLenh(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: parityInstruments } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else await route.fulfill({ json: { items: [] } });
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Tìm mã, màn hình, lệnh Ctrl K" }).click();
  await expect(page.getByRole("dialog", { name: "Bảng lệnh" })).toBeVisible();
}

async function setupDangNhap(page: Page, googleEnabled = true): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: googleEnabled } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
}

async function setupHoSo(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: { id: "u-parity", email: "lananh.demo@example.com", display_name: "Lan Anh", role: "user" },
          csrf_token: "csrf-parity",
          session_expires_at: "2030-01-01T00:00:00Z",
          session_created_at: "2026-12-12T08:02:00Z",
          google_linked: true,
        },
      });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/profile") await route.fulfill({ json: { notify_email: true, notify_in_app: true, assistant_enabled: true } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: parityInstruments } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else await route.fulfill({ json: { items: [] } });
  });
  await page.goto("/#/ho-so");
  await expect(page.getByRole("heading", { name: "Hồ sơ và cài đặt", exact: true })).toBeVisible();
}

export const VIEW_SETUP: Record<string, (page: Page) => Promise<void>> = {
  "bang-lenh": setupBangLenh,
  "dang-nhap": setupDangNhap,
  "ho-so": setupHoSo,
};

test("parity inventory exposes fixed labels and class lists", () => {
  expect(Object.keys(inventory).length).toBeGreaterThan(0);
  for (const view of Object.values(inventory)) {
    expect(view.headings).toBeDefined();
    expect(view.buttons).toBeDefined();
    expect(view.fields).toBeDefined();
    expect(view.columns).toBeDefined();
    expect(view.classes).toBeDefined();
    expect(view.errors).toBeDefined();
  }
  expect(Object.keys(VIEW_SETUP).every((viewName) => viewName in inventory)).toBe(true);
});

for (const [viewName, setup] of Object.entries(VIEW_SETUP)) {
  test(`${viewName} matches inventoried shell labels and classes`, async ({ page }, testInfo) => {
    await setup(page);
    const expected = inventory[viewName];

    if (viewName === "bang-lenh") {
      // Tổng quan chưa có các thẻ nội dung của Task 36; Task 34 đối chiếu shell và lớp bảng lệnh trong ảnh chuẩn.
      const shellLabels = [
        "Tổng quan", "Bàn biểu đồ", "Phân tích mã", "Danh mục", "Giao dịch", "Rủi ro", "Cảnh báo", "Báo cáo",
        "Đổi sang nền sáng", "Hồ sơ và cài đặt", "Tìm mã, màn hình, lệnh Ctrl K", "Trợ lý AI Ctrl J",
        "Thông báo, 1 chưa đọc", "Tài khoản Lan Anh", "Tất cả", "Crypto", "Hàng hóa", "Forex", "Chỉ số", "Cổ phiếu", "ETF", "Màn hình",
      ];
      for (const label of shellLabels) {
        expect(expected.headings.includes(label) || expected.buttons.includes(label) || expected.fields.includes(label), `inventory is missing shell label: ${label}`).toBe(true);
      }
      await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
      for (const label of shellLabels) {
        if (["Tổng quan"].includes(label)) continue;
        if (["Tất cả", "Crypto", "Hàng hóa", "Forex", "Chỉ số", "Cổ phiếu", "ETF", "Màn hình"].includes(label)) {
          await expect(page.getByRole("tab", { name: label, exact: true })).toBeVisible();
        } else {
          await expect(page.getByRole("button", { name: label, exact: true })).toBeVisible();
        }
      }
      await expect(page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh")).toBeVisible();

      const shellClasses = ["app", "rail", "rail-btn", "logo", "main", "topbar", "kbar", "ai-btn", "live", "icon-btn", "dot", "avatar", "view", "page", "scrim", "palette", "open", "pal-in", "pal-tabs", "pal-list", "pal-row", "pal-foot"];
      for (const className of shellClasses) {
        expect(expected.classes.includes(className), `inventory is missing shell class: ${className}`).toBe(true);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }

      for (const theme of ["dark", "light"] as const) {
        const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
        if (await page.locator("html").getAttribute("data-theme") !== theme) {
          await page.keyboard.press("Escape");
          await page.getByRole("button", { name: toggleLabel, exact: true }).click();
          await page.getByRole("button", { name: "Tìm mã, màn hình, lệnh Ctrl K" }).click();
          await expect(page.getByRole("dialog", { name: "Bảng lệnh" })).toBeVisible();
        }
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        const background = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--bg").trim().toLowerCase());
        expect(background).toBe(theme === "dark" ? "#090c11" : "#f4f6f9");
        await page.screenshot({ path: testInfo.outputPath(`bang-lenh-${theme}.png`), fullPage: true });
        for (const className of ["rail", "topbar", "palette", "pal-tabs"]) await expect(page.locator(`.${className}`).first()).toBeVisible();
        for (const label of ["Bàn biểu đồ", "Danh mục", "Trợ lý AI Ctrl J", "Màn hình"]) {
          const locator = label === "Màn hình" ? page.getByRole("tab", { name: label, exact: true }) : page.getByRole("button", { name: label, exact: true });
          await expect(locator).toBeVisible();
        }
      }
      return;
    }

    if (viewName === "dang-nhap") {
      for (const heading of ["Theo dõi giá, danh mục và rủi ro trên một màn hình", "Đăng nhập"]) {
        expect(expected.headings).toContain(heading);
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      }
      await expect(page.getByRole("button", { name: "Tiếp tục với Google", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Đăng nhập", exact: true })).toBeVisible();
      await expect(page.getByRole("link", { name: "Quên mật khẩu", exact: true })).toBeVisible();
      await expect(page.getByRole("link", { name: "Đăng ký", exact: true })).toBeVisible();
      await expect(page.getByLabel("Email", { exact: true })).toBeVisible();
      await expect(page.getByLabel("Mật khẩu", { exact: true })).toBeVisible();
      for (const className of ["auth-wrap", "auth-art", "auth-form", "auth-card", "gbtn", "or", "field", "input", "ticker", "logo"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await page.screenshot({ path: testInfo.outputPath(`dang-nhap-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "ho-so") {
      for (const heading of ["Hồ sơ và cài đặt", "Tài khoản", "Thông báo", "Giao diện", "Phiên đăng nhập"]) {
        expect(expected.headings).toContain(heading);
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      }
      for (const button of ["Lưu thay đổi", "Tối", "Sáng", "Gọn", "Thoáng", "Đăng xuất"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      await expect(page.getByLabel("Gửi email khi cảnh báo giá kích hoạt")).toBeVisible();
      await expect(page.getByLabel("Hiện thông báo trong ứng dụng")).toBeVisible();
      await expect(page.getByLabel(/Bật trợ lý AI/)).toBeVisible();
      for (const className of ["app", "rail", "topbar", "card", "card-h", "card-b", "seg", "pill", "avatar", "chip", "up"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        await page.getByRole("button", { name: theme === "dark" ? "Tối" : "Sáng", exact: true }).click();
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await page.screenshot({ path: testInfo.outputPath(`ho-so-${theme}.png`), fullPage: true });
      }
    }
  });
}

test("dang-nhap toggles Google button by provider availability", async ({ page }) => {
  await setupDangNhap(page, false);
  await expect(page.getByRole("button", { name: "Tiếp tục với Google", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Đăng nhập", exact: true })).toBeVisible();
});
