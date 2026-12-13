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

async function settleThemeTransition(page: Page, expectedBg: string): Promise<void> {
  await expect
    .poll(
      () => page.evaluate(() => getComputedStyle(document.body).backgroundColor),
      { timeout: 2_000 },
    )
    .toBe(expectedBg);
}

async function setupTongQuan(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    const RealDate = Date;
    const fixed = RealDate.parse("2026-12-12T04:00:00Z");
    class MockDate extends RealDate {
      constructor(...args: [] | [string | number | Date]) {
        if (args.length === 0) super(fixed);
        else super(args[0]);
      }
      static now() { return fixed; }
    }
    window.Date = MockDate as unknown as DateConstructor;
  });
  const eqSeries = Array.from({ length: 40 }, (_, i) => ({
    date: `2026-10-${String((i % 28) + 1).padStart(2, "0")}`,
    nav: String(2_000_000_000 + i * 10_000_000 + (i % 5) * 15_000_000),
    net_cash_flow: "0",
    daily_return: i === 39 ? "2.14" : "0.40",
  }));
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const { pathname } = url;
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/instruments") {
      await route.fulfill({
        json: {
          items: [
            { id: 7, symbol: "USDJPY", name: "Đô la Mỹ / Yên Nhật", kind: "forex", source: "simulated", quote_currency: "JPY", price_decimals: 2, sort_order: 1, asset_id: null, is_live: false, last: "151.37", day_change_pct: "1.66", flagged: true },
            { id: 10, symbol: "NDX", name: "Nasdaq 100", kind: "index", source: "simulated", quote_currency: "USD", price_decimals: 1, sort_order: 2, asset_id: null, is_live: false, last: "20432.2", day_change_pct: "1.39", flagged: false },
            { id: 4, symbol: "XRPUSDT", name: "XRP / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 4, sort_order: 3, asset_id: null, is_live: true, last: "0.7759", day_change_pct: "1.37", flagged: false },
            { id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 4, asset_id: null, is_live: true, last: "47305.72", day_change_pct: "-1.33", flagged: true },
            { id: 11, symbol: "NVDA", name: "NVIDIA Corporation", kind: "stock", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 5, asset_id: null, is_live: false, last: "128.32", day_change_pct: "1.31", flagged: false },
          ],
        },
      });
    } else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [{ id: "pf-1", name: "Danh mục VN mẫu 2026", description: null, base_currency: "VND", transaction_count: 12, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/valuation") {
      await route.fulfill({
        json: { portfolio_id: "pf-1", base_currency: "VND", as_of: "2026-12-12", data_status: "ok", nav: "2400000000", unrealized_pnl: "89500000" },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/performance") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-1",
          as_of: "2026-12-12",
          period: { type: url.searchParams.get("period") ?? "YTD", start: "2026-01-02", end: "2026-12-12" },
          data_status: "ok",
          twr: { value: "18.42", status: "ok" },
          series: eqSeries,
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/holdings") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-1",
          currency: "VND",
          base_currency: "VND",
          as_of: "2026-12-12",
          cash: "432000000",
          realized_pnl: "0",
          positions: [{ symbol: "FPT", quantity: "10000", average_cost: "188000", cost_basis: "1880000000", realized_pnl: "0" }],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/allocation") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-1",
          as_of: "2026-12-12",
          data_status: "ok",
          nav: "2400000000",
          items: [
            { key: "Nông nghiệp", label: "Nông nghiệp", value: "549600000", weight: { value: "22.90" } },
            { key: "Công nghệ", label: "Công nghệ", value: "393600000", weight: { value: "16.40" } },
            { key: "Ngân hàng", label: "Ngân hàng", value: "343200000", weight: { value: "14.30" } },
            { key: "Thép", label: "Thép", value: "417600000", weight: { value: "17.40" } },
            { key: "Bán lẻ", label: "Bán lẻ", value: "261600000", weight: { value: "10.90" } },
          ],
          cash: { value: "434400000", weight: { value: "18.10" } },
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/risk") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-1",
          as_of: "2026-12-12",
          data_status: "ok",
          benchmark_code: "VNINDEX",
          metrics: { var_95_1d: { value: "0.018600", status: "ok" }, beta_benchmark: { value: "1.12", status: "ok" } },
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/benchmark") {
      await route.fulfill({ json: { benchmark: "VNINDEX", twr_benchmark: "0.1130" } });
    } else if (pathname === "/api/v1/economic-events") {
      await route.fulfill({
        json: {
          items: [
            { id: "e1", release_at: "2026-12-12T01:30:00Z", country: "US", title: "CPI Mỹ (tháng 11, so với cùng kỳ)", importance: 3, unit: "%", previous: "3,1%", forecast: "3,0%", actual: "2,9%", released: true, surprise: "below", is_simulated: true },
            { id: "e2", release_at: "2026-12-12T02:45:00Z", country: "VN", title: "PMI sản xuất Việt Nam", importance: 2, unit: "", previous: "50,4", forecast: "50,8", actual: "51,2", released: true, surprise: "above", is_simulated: true },
            { id: "e3", release_at: "2026-12-12T07:00:00Z", country: "US", title: "Quyết định lãi suất FOMC", importance: 3, unit: "%", previous: "4,50%", forecast: "4,25%", actual: null, released: false, surprise: null, is_simulated: true },
            { id: "e4", release_at: "2026-12-12T08:30:00Z", country: "EU", title: "Phát biểu của Chủ tịch ECB", importance: 2, unit: "", previous: null, forecast: null, actual: null, released: false, surprise: null, is_simulated: true },
          ],
        },
      });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({
        json: {
          items: [
            { id: 1, instrument_id: 2, symbol: "ETHUSDT", source: "binance_spot", direction: "cross_up", status: "triggered", target_price: "1450.00", created_at: "2026-12-12T02:58:00Z", triggered_at: "2026-12-12T02:58:00Z", triggered_price: "1450.00", email_status: "sent" },
            { id: 2, instrument_id: 6, symbol: "EURUSD", source: "simulated", direction: "cross_up", status: "triggered", target_price: "1.0850", created_at: "2026-12-11T15:14:00Z", triggered_at: "2026-12-11T15:14:00Z", triggered_price: "1.0850", email_status: "sent" },
            { id: 3, instrument_id: 11, symbol: "TSLA", source: "simulated", direction: "cross_up", status: "triggered", target_price: "350.00", created_at: "2026-12-11T14:31:00Z", triggered_at: "2026-12-11T14:31:00Z", triggered_price: "350.00", email_status: "failed" },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Giá trị tài sản", exact: true })).toBeVisible();
  await expect(page.locator(".kpis .kpi").first()).toContainText("▲ +2,14% hôm nay");
}

async function setupTongQuanLoading(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else if (pathname === "/api/v1/portfolios") {
      await new Promise(() => {});
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
  await page.goto("/#/tong-quan");
  await expect(page.getByLabel("Đang tải tổng quan")).toBeVisible();
}

async function setupTongQuanEmpty(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else if (pathname === "/api/v1/portfolios") await route.fulfill({ json: { items: [] } });
    else await route.fulfill({ json: { items: [] } });
  });
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Chưa có danh mục nào", exact: true })).toBeVisible();
}

async function setupTongQuanError(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        status: 500,
        json: { error: { code: "internal_error", message: "Lỗi máy chủ", request_id: "7f3a9c2e" } },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Không tải được tổng quan", exact: true })).toBeVisible();
}

export const VIEW_SETUP: Record<string, (page: Page) => Promise<void>> = {
  "bang-lenh": setupBangLenh,
  "dang-nhap": setupDangNhap,
  "ho-so": setupHoSo,
  "tong-quan": setupTongQuan,
  "trang-thai-loading-tong-quan": setupTongQuanLoading,
  "trang-thai-empty-tong-quan": setupTongQuanEmpty,
  "trang-thai-error-tong-quan": setupTongQuanError,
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
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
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
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`ho-so-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "tong-quan") {
      for (const heading of ["Tổng quan", "Giá trị tài sản", "Phân bổ", "Biến động mạnh trong watchlist", "Lịch kinh tế hôm nay", "Cảnh báo gần đây"]) {
        expect(expected.headings).toContain(heading);
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      }
      for (const button of ["1T", "3T", "6T", "YTD", "1N", "Xem tất cả"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      for (const className of ["app", "rail", "topbar", "kpis", "kpi", "lbl", "val", "sub", "grid2", "grid3", "seg", "pill", "wl-row", "ev", "imp", "vals", "al-row", "chip", "warn", "up", "dn"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
        if (await page.locator("html").getAttribute("data-theme") !== theme) {
          await page.getByRole("button", { name: toggleLabel, exact: true }).click();
        }
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`tong-quan-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "trang-thai-loading-tong-quan") {
      await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
      for (const className of ["app", "rail", "topbar", "kpis", "kpi", "grid2", "card", "sk"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      await page.screenshot({ path: testInfo.outputPath("trang-thai-loading-tong-quan.png"), fullPage: true });
      return;
    }

    if (viewName === "trang-thai-empty-tong-quan") {
      expect(expected.headings).toContain("Chưa có danh mục nào");
      expect(expected.buttons).toContain("Tạo danh mục");
      await expect(page.getByRole("heading", { name: "Chưa có danh mục nào", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Tạo danh mục", exact: true })).toBeVisible();
      for (const className of ["app", "rail", "topbar", "card", "state", "ic", "btn", "primary"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      await page.screenshot({ path: testInfo.outputPath("trang-thai-empty-tong-quan.png"), fullPage: true });
      return;
    }

    if (viewName === "trang-thai-error-tong-quan") {
      expect(expected.headings).toContain("Không tải được tổng quan");
      expect(expected.buttons).toContain("Thử lại");
      await expect(page.getByRole("heading", { name: "Không tải được tổng quan", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Thử lại", exact: true })).toBeVisible();
      for (const className of ["app", "rail", "topbar", "card", "state", "error", "ic", "btn", "rid"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      await page.screenshot({ path: testInfo.outputPath("trang-thai-error-tong-quan.png"), fullPage: true });
    }
  });
}

test("dang-nhap toggles Google button by provider availability", async ({ page }) => {
  await setupDangNhap(page, false);
  await expect(page.getByRole("button", { name: "Tiếp tục với Google", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Đăng nhập", exact: true })).toBeVisible();
});

test("tong-quan displays VaR, switches periods, isolates portfolio switches, and retries on error", async ({ page }) => {
  let failPortfolios = true;
  let activePf = "pf-a";
  let releaseDelayedAValuation!: () => void;
  const delayedAValuation = new Promise<void>((resolve) => { releaseDelayedAValuation = resolve; });
  let aValuationRequested!: () => void;
  const aValuationRequestedPromise = new Promise<void>((resolve) => { aValuationRequested = resolve; });
  const requestedPeriods: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const { pathname } = url;
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-ov", email: "ov@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-ov", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/portfolios") {
      if (failPortfolios) {
        await route.fulfill({ status: 503, json: { error: { code: "unavailable", message: "Thử lại", request_id: "req-ov-1" } } });
      } else {
        await route.fulfill({
          json: {
            items: [
              { id: "pf-a", name: "Danh mục A", description: null, base_currency: "VND", transaction_count: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
              { id: "pf-b", name: "Danh mục B", description: null, base_currency: "VND", transaction_count: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            ],
          },
        });
      }
    } else if (pathname === "/api/v1/portfolios/pf-a/valuation") {
      if (activePf === "pf-a") {
        await route.fulfill({ json: { portfolio_id: "pf-a", base_currency: "VND", as_of: "2026-12-12", data_status: "ok", nav: "2400000000", unrealized_pnl: "89500000" } });
      } else {
        aValuationRequested();
        await delayedAValuation;
        await route.fulfill({ json: { portfolio_id: "pf-a", base_currency: "VND", as_of: "2026-12-12", data_status: "ok", nav: "9990000000", unrealized_pnl: "999000000" } });
      }
    } else if (pathname === "/api/v1/portfolios/pf-b/valuation") {
      await route.fulfill({ json: { portfolio_id: "pf-b", base_currency: "VND", as_of: "2026-12-12", data_status: "ok", nav: "1200000000", unrealized_pnl: "12000000" } });
    } else if (pathname.endsWith("/performance")) {
      const p = url.searchParams.get("period") ?? "YTD";
      requestedPeriods.push(p);
      await route.fulfill({
        json: {
          portfolio_id: pathname.includes("pf-a") ? "pf-a" : "pf-b",
          as_of: "2026-12-12",
          period: { type: p, start: "2026-01-02", end: "2026-12-12" },
          data_status: "ok",
          twr: { value: pathname.includes("pf-a") ? "18.42" : "5.10", status: "ok" },
          series: pathname.includes("pf-a")
            ? [
                { date: "2026-12-10", nav: "1000000000", net_cash_flow: "0", daily_return: "1.00" },
                { date: "2026-12-11", nav: "1100000000", net_cash_flow: "0", daily_return: "-0.20" },
              ]
            : [
                { date: "2026-12-10", nav: "1000000000", net_cash_flow: "0", daily_return: "1.50" },
                { date: "2026-12-11", nav: "1100000000", net_cash_flow: "0", daily_return: null },
              ],
        },
      });
    } else if (pathname.endsWith("/holdings")) {
      await route.fulfill({ json: { portfolio_id: "pf", currency: "VND", base_currency: "VND", as_of: "2026-12-12", cash: "200000000", realized_pnl: "0", positions: [] } });
    } else if (pathname.endsWith("/allocation")) {
      await route.fulfill({ json: { portfolio_id: "pf", as_of: "2026-12-12", data_status: "ok", nav: "2400000000", items: [], cash: { value: "200000000", weight: { value: "100.00" } } } });
    } else if (pathname.endsWith("/risk")) {
      await route.fulfill({
        json: {
          portfolio_id: "pf",
          as_of: "2026-12-12",
          data_status: "ok",
          benchmark_code: "VNINDEX",
          metrics: { var_95_1d: { value: pathname.includes("pf-a") ? "0.018600" : "0.005000", status: "ok" }, beta_benchmark: { value: "1.00", status: "ok" } },
        },
      });
    } else if (pathname.endsWith("/benchmark")) {
      await route.fulfill({ json: { benchmark: "VNINDEX", twr_benchmark: "0.1130" } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Không tải được tổng quan", exact: true })).toBeVisible();

  // Thử lại sau lỗi
  failPortfolios = false;
  await page.getByRole("button", { name: "Thử lại", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Giá trị tài sản", exact: true })).toBeVisible();
  await expect(page.locator(".kpis .kpi").first()).toContainText("▼ −0,20% hôm nay");
  await expect(page.locator(".kpis")).toContainText("44,6 tr");
  await expect(page.locator(".kpis")).toContainText("Trung bình");

  // Đổi kỳ
  await page.getByRole("button", { name: "1T", exact: true }).click();
  await expect.poll(() => requestedPeriods.includes("1M")).toBe(true);

  // Đổi danh mục (pf-b có daily_return phiên cuối là null) và kiểm phản hồi đến muộn không đè danh mục B
  activePf = "pf-b";
  await page.getByLabel("Chọn danh mục").selectOption("pf-b");
  await expect(page.locator(".kpis")).toContainText("1,20 tỷ");
  await expect(page.locator(".kpis")).toContainText("Thấp");
  await expect(page.locator(".kpis .kpi").first()).toContainText("Chưa có lợi suất ngày");
  await expect(page.locator(".kpis .kpi").first()).not.toContainText("hôm nay");

  // Trigger stale pf-a fetch? Select pf-a then immediately pf-b
  activePf = "pf-b";
  await page.getByLabel("Chọn danh mục").selectOption("pf-a");
  await aValuationRequestedPromise;
  await page.getByLabel("Chọn danh mục").selectOption("pf-b");
  await expect(page.locator(".kpis")).toContainText("1,20 tỷ");
  releaseDelayedAValuation();
  await page.waitForTimeout(100);
  await expect(page.locator(".kpis")).toContainText("1,20 tỷ");
  await expect(page.locator(".kpis")).not.toContainText("9,99 tỷ");
});

test("tong-quan filters economic events by Vietnam date and renders missing sparkline state", async ({ page }) => {
  await page.addInitScript(() => {
    const RealDate = Date;
    const fixed = RealDate.parse("2026-12-12T04:00:00Z"); // 11:00 ngày 12/12/2026 giờ VN
    class MockDate extends RealDate {
      constructor(...args: [] | [string | number | Date]) {
        if (args.length === 0) super(fixed);
        else super(args[0]);
      }
      static now() { return fixed; }
    }
    window.Date = MockDate as unknown as DateConstructor;
  });

  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-36fix", email: "fix@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-36", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") {
      await route.fulfill({
        json: {
          items: [
            { id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 1, asset_id: null, is_live: true, last: "47305.72", day_change_pct: "-1.33", flagged: true },
            { id: 2, symbol: "USDJPY", name: "Đô la Mỹ / Yên Nhật", kind: "forex", source: "simulated", quote_currency: "JPY", price_decimals: 2, sort_order: 2, asset_id: null, is_live: false, last: "151.37", day_change_pct: "1.66", flagged: false },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục VN", description: null, base_currency: "VND", transaction_count: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-1/valuation") {
      await route.fulfill({ json: { portfolio_id: "pf-1", base_currency: "VND", as_of: "2026-12-12", data_status: "ok", nav: "2400000000", unrealized_pnl: "10000000" } });
    } else if (pathname === "/api/v1/portfolios/pf-1/performance") {
      await route.fulfill({ json: { portfolio_id: "pf-1", as_of: "2026-12-12", period: { type: "YTD", start: "2026-01-02", end: "2026-12-12" }, data_status: "ok", twr: { value: "10.00", status: "ok" }, series: [{ date: "2026-12-12", nav: "2400000000", net_cash_flow: "0", daily_return: "1.25" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-1/holdings") {
      await route.fulfill({ json: { portfolio_id: "pf-1", currency: "VND", base_currency: "VND", as_of: "2026-12-12", cash: "200000000", realized_pnl: "0", positions: [] } });
    } else if (pathname === "/api/v1/portfolios/pf-1/allocation") {
      await route.fulfill({ json: { portfolio_id: "pf-1", as_of: "2026-12-12", data_status: "ok", nav: "2400000000", items: [], cash: { value: "200000000", weight: { value: "100.00" } } } });
    } else if (pathname === "/api/v1/portfolios/pf-1/risk") {
      await route.fulfill({ json: { portfolio_id: "pf-1", as_of: "2026-12-12", data_status: "ok", benchmark_code: "VNINDEX", metrics: { var_95_1d: { value: "0.015000", status: "ok" } } } });
    } else if (pathname === "/api/v1/economic-events") {
      await route.fulfill({
        json: {
          items: [
            { id: "y1", release_at: "2026-12-11T16:30:00Z", country: "US", title: "Sự kiện hôm qua VN", importance: 3, unit: "%", previous: "3,0%", forecast: "3,1%", actual: "3,2%", released: true, surprise: "above", is_simulated: true },
            { id: "t1", release_at: "2026-12-11T17:30:00Z", country: "VN", title: "Sự kiện 00:30 hôm nay VN", importance: 2, unit: "", previous: "50,0", forecast: "50,5", actual: "51,0", released: true, surprise: "above", is_simulated: true },
            { id: "t2", release_at: "2026-12-12T06:00:00Z", country: "US", title: "Sự kiện 13:00 hôm nay VN", importance: 3, unit: "%", previous: "4,5%", forecast: "4,2%", actual: null, released: false, surprise: null, is_simulated: true },
            { id: "tm1", release_at: "2026-12-12T17:00:00Z", country: "JP", title: "Sự kiện ranh giới 00:00 ngày mai VN", importance: 3, unit: "%", previous: null, forecast: null, actual: null, released: false, surprise: null, is_simulated: true },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Lịch kinh tế hôm nay", exact: true })).toBeVisible();

  // Chỉ sự kiện đúng ngày VN xuất hiện
  await expect(page.getByText("Sự kiện 00:30 hôm nay VN")).toBeVisible();
  await expect(page.getByText("Sự kiện 13:00 hôm nay VN")).toBeVisible();
  await expect(page.getByText("Sự kiện hôm qua VN")).toHaveCount(0);
  await expect(page.getByText("Sự kiện ranh giới 00:00 ngày mai VN")).toHaveCount(0);

  // Watchlist giữ giá và phần trăm hợp lệ, bỏ SVG sparkline tự sinh
  const rows = page.locator(".wl-row");
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0)).toContainText("USDJPY");
  await expect(rows.nth(0)).toContainText("151,37");
  await expect(rows.nth(0)).toContainText("+1,66%");
  await expect(rows.nth(1)).toContainText("BTCUSDT");
  await expect(rows.nth(1)).toContainText("47.305,72");
  await expect(rows.nth(1)).toContainText("−1,33%");
  await expect(page.locator(".wl-row svg")).toHaveCount(0);
  await expect(page.locator(".wl-row [aria-label='Chưa có dữ liệu biểu đồ']")).toHaveCount(2);
});
