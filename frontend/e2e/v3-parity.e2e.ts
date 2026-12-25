import { existsSync, readFileSync } from "node:fs";
import { mkdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";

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
  spark: Array.from({ length: 24 }, (_, idx) => Number(last) * (0.98 + ((idx % 5) * 0.008))),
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

async function installDanhMucFixtures(page: Page, options: { mode?: "ready" | "loading" | "empty" | "error" } = {}): Promise<void> {
  const mode = options.mode ?? "ready";
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 1 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: parityInstruments } });
    else if (pathname === "/api/v1/portfolios") {
      if (mode === "loading") {
        await new Promise(() => {});
        return;
      }
      if (mode === "error") {
        await route.fulfill({ status: 500, json: { error: { code: "internal_error", message: "Lỗi máy chủ", request_id: "req-dm-err" } } });
        return;
      }
      await route.fulfill({
        json: {
          items: [
            { id: "pf-vn", name: "Danh mục VN mẫu 2026", description: null, base_currency: "VND", transaction_count: 8, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            { id: "pf-usd", name: "Danh mục USD", description: null, base_currency: "USD", transaction_count: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vn/holdings") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-vn",
          currency: "VND",
          base_currency: "VND",
          as_of: "2026-12-12",
          cash: mode === "empty" ? "0" : "433200000",
          cash_total_base: mode === "empty" ? "0" : "433200000",
          realized_pnl: "0",
          positions: mode === "empty" ? [] : [
            { symbol: "MSA", exchange: "HOSE", currency: "VND", quantity: "12000", average_cost: "41200", cost_basis: "494400000", realized_pnl: "0", market_value_base: "550200000", unrealized_price_gain_base: "55800000", unrealized_fx_gain_base: "0" },
            { symbol: "HPG", exchange: "HOSE", currency: "VND", quantity: "15000", average_cost: "26800", cost_basis: "402000000", realized_pnl: "0", market_value_base: "419250000", unrealized_price_gain_base: "17250000", unrealized_fx_gain_base: "0" },
            { symbol: "FPT", exchange: "HOSE", currency: "VND", quantity: "3000", average_cost: "118500", cost_basis: "355500000", realized_pnl: "0", market_value_base: "393600000", unrealized_price_gain_base: "38100000", unrealized_fx_gain_base: "0" },
            { symbol: "VCB", exchange: "HOSE", currency: "VND", quantity: "4000", average_cost: "88600", cost_basis: "354400000", realized_pnl: "0", market_value_base: "344400000", unrealized_price_gain_base: "-10000000", unrealized_fx_gain_base: "0" },
            { symbol: "MWG", exchange: "HOSE", currency: "VND", quantity: "4500", average_cost: "61000", cost_basis: "274500000", realized_pnl: "0", market_value_base: "262800000", unrealized_price_gain_base: "-11700000", unrealized_fx_gain_base: "0" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vn/valuation") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-vn",
          base_currency: "VND",
          as_of: "2026-12-12",
          data_status: "ok",
          nav: mode === "empty" ? "0" : "2403450000",
          cash: mode === "empty" ? "0" : "433200000",
          positions: mode === "empty" ? [] : [
            { symbol: "MSA", exchange: "HOSE", currency: "VND", quantity: "12000", price: "45850", price_date: "2026-12-12", market_value: "550200000", cost_basis: "494400000", unrealized_pnl: "55800000" },
            { symbol: "HPG", exchange: "HOSE", currency: "VND", quantity: "15000", price: "27950", price_date: "2026-12-12", market_value: "419250000", cost_basis: "402000000", unrealized_pnl: "17250000" },
            { symbol: "FPT", exchange: "HOSE", currency: "VND", quantity: "3000", price: "131200", price_date: "2026-12-12", market_value: "393600000", cost_basis: "355500000", unrealized_pnl: "38100000" },
            { symbol: "VCB", exchange: "HOSE", currency: "VND", quantity: "4000", price: "86100", price_date: "2026-12-12", market_value: "344400000", cost_basis: "354400000", unrealized_pnl: "-10000000" },
            { symbol: "MWG", exchange: "HOSE", currency: "VND", quantity: "4500", price: "58400", price_date: "2026-12-12", market_value: "262800000", cost_basis: "274500000", unrealized_pnl: "-11700000" },
          ],
        },
      });
    } else if (pathname === "/api/v1/profile/risk") {
      await route.fulfill({ json: { goal: "balanced_growth", horizon_years: 5, volatility_tolerance: "medium", loss_tolerance_pct: "15.00", liquidity_need: "low", investment_style: "mixed", risk_category: "balanced", updated_at: "2026-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/assets") {
      await route.fulfill({
        json: {
          items: [
            { id: "a-msa", symbol: "MSA", name: "Masan Agri", asset_type: "stock", sector: "Nông nghiệp", currency: "VND", exchange: "HOSE", lot_size: 100 },
            { id: "a-fpt", symbol: "FPT", name: "FPT Corp", asset_type: "stock", sector: "Công nghệ", currency: "VND", exchange: "HOSE", lot_size: 100 },
          ],
        },
      });
    } else if (pathname === "/api/v1/fee-schedules") {
      await route.fulfill({
        json: { items: [{ id: "fs-1", exchange_mic: "HOSE", broker_code: "DEMO", buy_fee_rate: "0.0015", sell_fee_rate: "0.0015", min_fee: "0", sell_tax_rate: "0.001", effective_from: "2025-01-01" }] },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vn/what-if") {
      await route.fulfill({
        json: {
          as_of: "2026-12-12",
          trade_date: "2026-12-12",
          currency: "VND",
          symbol: "MSA",
          price_currency: "VND",
          price_used: "45850",
          estimated_fee: "68775",
          estimated_tax: "0",
          before: { nav: "2403450000", cash: "433200000", asset_weight: "22.9", sector_weight: "22.9", volatility: "21.4" },
          after: { nav: "2403450000", cash: "387281225", asset_weight: "24.6", sector_weight: "24.6", volatility: "22.1" },
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vn/transactions") {
      await route.fulfill({
        json: {
          total: 2,
          limit: 500,
          offset: 0,
          items: [
            { id: "tx-1", sequence: 1, trade_date: "2026-12-12", type: "buy", symbol: "FPT", quantity: "500", price: "131000", amount: null, fee: "98250", tax: "0", note: null, created_at: "2026-12-12T08:00:00Z", currency: "VND" },
            { id: "tx-2", sequence: 2, trade_date: "2026-12-10", type: "deposit", symbol: null, quantity: null, price: null, amount: "200000000", fee: "0", tax: "0", note: null, created_at: "2026-12-10T08:00:00Z", currency: "VND" },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
}

async function setupDanhMuc(page: Page): Promise<void> {
  await installDanhMucFixtures(page, { mode: "ready" });
  await page.goto("/#/danh-muc");
  await expect(page.getByRole("heading", { name: "Danh mục", exact: true })).toBeVisible();
  await expect(page.getByText("Masan Agri")).toBeVisible();
}

async function setupDanhMucLoading(page: Page): Promise<void> {
  await installDanhMucFixtures(page, { mode: "loading" });
  await page.goto("/#/danh-muc");
  await expect(page.getByLabel("Đang tải danh mục")).toBeVisible();
}

async function setupDanhMucEmpty(page: Page): Promise<void> {
  await installDanhMucFixtures(page, { mode: "empty" });
  await page.goto("/#/danh-muc");
  await expect(page.getByRole("heading", { name: "Danh mục chưa có vị thế", exact: true })).toBeVisible();
}

async function setupDanhMucError(page: Page): Promise<void> {
  await installDanhMucFixtures(page, { mode: "error" });
  await page.goto("/#/danh-muc");
  await expect(page.getByRole("heading", { name: "Không tải được danh mục", exact: true })).toBeVisible();
}

async function setupGiaoDich(page: Page): Promise<void> {
  await installDanhMucFixtures(page, { mode: "ready" });
  await page.goto("/#/giao-dich");
  await expect(page.getByRole("heading", { name: "Giao dịch", exact: true })).toBeVisible();
  await expect(page.getByText("12/12/2026")).toBeVisible();
}

async function setupDrawerAddTx(page: Page): Promise<void> {
  await setupGiaoDich(page);
  await page.getByRole("button", { name: "Thêm giao dịch", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Thêm giao dịch" })).toBeVisible();
}

async function setupDrawerWhatIf(page: Page): Promise<void> {
  await setupDanhMuc(page);
  await page.getByRole("button", { name: "Thử trước khi mua", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Thử trước khi mua" })).toBeVisible();
  await expect(page.getByText("Tỷ trọng mã")).toBeVisible();
}

async function installTask38Fixtures(page: Page): Promise<void> {
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-38", email: "lananh.demo@example.com", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-38", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 1 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({
        json: {
          items: [
            { id: 101, symbol: "XAUUSD", name: "Vàng", kind: "commodity", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 1, asset_id: "a-xau", is_live: false, last: "3732.57", day_change_pct: "0.45", flagged: true },
            { id: 102, symbol: "BTCUSDT", name: "Bitcoin", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 2, asset_id: "a-btc", is_live: true, last: "47359.03", day_change_pct: "-1.77", flagged: true },
            { id: 103, symbol: "NVDA", name: "NVIDIA", kind: "stock", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 3, asset_id: "a-nvda", is_live: false, last: "128.26", day_change_pct: "-2.56", flagged: false },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [
            { id: "pf-vn", name: "Danh mục VN mẫu 2026", description: null, base_currency: "VND", transaction_count: 8, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vn/risk") {
      const period = { type: "ALL", start: "2026-03-01", end: "2026-05-31" };
      const symbols = ["MSA", "FPT", "VCB", "HPG", "MWG"];
      const cor = [
        [1, 0.32, 0.21, 0.45, 0.38],
        [0.32, 1, 0.28, 0.36, 0.41],
        [0.21, 0.28, 1, 0.52, 0.3],
        [0.45, 0.36, 0.52, 1, 0.47],
        [0.38, 0.41, 0.3, 0.47, 1],
      ];
      const drawdownSeries = Array.from({ length: 30 }, (_, idx) => ({
        date: `2026-05-${String(idx + 1).padStart(2, "0")}`,
        value: (Math.abs(Math.sin(idx / 4)) * 12.8).toFixed(2),
      }));
      await route.fulfill({
        json: {
          portfolio_id: "pf-vn",
          as_of: "2026-12-12",
          period,
          data_status: "ok",
          parameters: { annualization_days: 252, risk_free_rate: "4.5" },
          benchmark_code: "VN-Index",
          drawdown_series: drawdownSeries,
          metrics: {
            volatility: { value: "21.40", unit: "percent", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
            max_drawdown: { value: "12.80", unit: "percent", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
            sharpe: { value: "1.36", unit: "ratio", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
            var_95_1d: { value: "0.018", unit: "ratio", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
            beta_benchmark: { value: "0.92", unit: "ratio", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 252 },
          },
          concentration: {
            largest_position: { value: "22.90", unit: "percent", as_of: "2026-12-12", period, status: "ok", reason: null, observations: 1 },
            largest_position_symbol: "MSA",
          },
          correlation: {
            symbols,
            symbols_total: 5,
            status: "ok",
            reason: null,
            matrix: cor.map((row, ri) =>
              row.map((val, ci) => ({
                value: val.toFixed(2),
                unit: "ratio",
                status: "ok",
                reason: null,
                observations: 252,
                pair: [symbols[ri], symbols[ci]],
              })),
            ),
          },
        },
      });
    } else if (pathname === "/api/v1/profile/risk") {
      await route.fulfill({ json: { goal: "balanced_growth", horizon_years: 5, volatility_tolerance: "medium", loss_tolerance_pct: "15.00", liquidity_need: "low", investment_style: "mixed", risk_category: "balanced", updated_at: "2026-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/price-alerts") {
      await route.fulfill({
        json: {
          items: [
            { id: 1, instrument_id: 101, symbol: "XAUUSD", source: "simulated", target_price: "3750.00", direction: "cross_up", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T08:00:00Z", updated_at: "2026-12-12T08:00:00Z" },
            { id: 2, instrument_id: 102, symbol: "BTCUSDT", source: "binance_spot", target_price: "46500.00", direction: "cross_down", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T08:00:00Z", updated_at: "2026-12-12T08:00:00Z" },
            { id: 3, instrument_id: 103, symbol: "NVDA", source: "simulated", target_price: "125.00", direction: "cross_down", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T08:00:00Z", updated_at: "2026-12-12T08:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({
        json: {
          items: [
            { id: 11, instrument_id: 104, symbol: "ETHUSDT", source: "binance_spot", target_price: "1450.00", direction: "cross_up", status: "triggered", triggered_at: "2026-12-12T02:58:00Z", triggered_price: "1450.00", email_status: "sent", created_at: "2026-12-12T01:00:00Z", updated_at: "2026-12-12T02:58:00Z" },
            { id: 12, instrument_id: 105, symbol: "EURUSD", source: "simulated", target_price: "1.0850", direction: "cross_up", status: "triggered", triggered_at: "2026-12-11T15:14:00Z", triggered_price: "1.0850", email_status: "sent", created_at: "2026-12-11T10:00:00Z", updated_at: "2026-12-11T15:14:00Z" },
            { id: 13, instrument_id: 106, symbol: "TSLA", source: "simulated", target_price: "350.00", direction: "cross_up", status: "triggered", triggered_at: "2026-12-11T14:31:00Z", triggered_price: "350.00", email_status: "failed", created_at: "2026-12-11T10:00:00Z", updated_at: "2026-12-11T14:31:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/alert-rules") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/portfolios/pf-vn/reports") {
      await route.fulfill({
        json: {
          items: [
            { id: "rep-1", portfolio_id: "pf-vn", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "done", file_sha256: "abc", created_at: "2026-12-01T00:00:00Z" },
            { id: "rep-2", portfolio_id: "pf-vn", period_kind: "quarter", period_start: "2026-10-01", period_end: "2026-12-11", format: "xlsx", status: "running", file_sha256: null, created_at: "2026-12-11T00:00:00Z" },
            { id: "rep-3", portfolio_id: "pf-vn", period_kind: "month", period_start: "2026-09-01", period_end: "2026-09-30", format: "pdf", status: "failed", file_sha256: null, created_at: "2026-10-01T00:00:00Z" },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
}

async function setupRuiRo(page: Page): Promise<void> {
  await installTask38Fixtures(page);
  await page.goto("/#/rui-ro");
  await expect(page.getByRole("heading", { name: "Rủi ro", exact: true })).toBeVisible();
  await expect(page.getByText("Ma trận tương quan")).toBeAttached();
}

async function setupCanhBao(page: Page): Promise<void> {
  await installTask38Fixtures(page);
  await page.goto("/#/canh-bao");
  await expect(page.getByRole("heading", { name: "Cảnh báo giá đang chạy", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "XAUUSD", exact: true })).toBeVisible();
}

async function setupBaoCao(page: Page): Promise<void> {
  await installTask38Fixtures(page);
  await page.goto("/#/bao-cao");
  await expect(page.getByRole("heading", { name: "Báo cáo", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tải về", exact: true })).toBeVisible();
}

async function setupDrawerNewAlert(page: Page): Promise<void> {
  await setupCanhBao(page);
  await page.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Tạo cảnh báo giá" })).toBeVisible();
}

async function setupDrawerReport(page: Page): Promise<void> {
  await setupBaoCao(page);
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Tạo báo cáo" })).toBeVisible();
}

function buildParityBars(count = 120, base = 3032.5) {
  const nowSec = Math.floor(Date.UTC(2026, 11, 12, 12, 0, 0) / 1000);
  return Array.from({ length: count }, (_, idx) => {
    const open = base + Math.sin(idx * 0.25) * 14 + (idx - count / 2) * 0.15;
    const close = open + ((idx % 3 === 0 ? 1 : -1) * 4.2);
    const high = Math.max(open, close) + 3.5;
    const low = Math.min(open, close) - 3.5;
    return {
      open_time: nowSec - (count - idx) * 300,
      open: open.toFixed(2),
      high: high.toFixed(2),
      low: low.toFixed(2),
      close: close.toFixed(2),
      volume: String(120 + idx * 3),
      source: "simulated",
    };
  });
}

async function installBieuDoFixtures(
  page: Page,
  mode: "ready" | "loading" | "empty" | "error",
): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-parity", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-parity", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 1 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: parityInstruments } });
    } else if (pathname.endsWith("/candles")) {
      if (mode === "loading") {
        await new Promise(() => {});
        return;
      }
      if (mode === "error") {
        await route.fulfill({ status: 503, json: { error: { code: "feed_down", message: "Mất kết nối nguồn giá" } } });
        return;
      }
      if (mode === "empty") {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: [] } });
        return;
      }
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: buildParityBars() } });
    } else if (pathname === "/api/v1/price-alerts") {
      await route.fulfill({
        json: {
          items: [
            { id: 1, instrument_id: 5, symbol: "XAUUSD", target_price: "3750.00", direction: "cross_up", source: "simulated", status: "active", created_at: "2026-12-12T08:00:00Z", triggered_at: null, triggered_price: null, email_status: null },
            { id: 2, instrument_id: 1, symbol: "BTCUSDT", target_price: "46500.00", direction: "cross_down", source: "binance_spot", status: "active", created_at: "2026-12-12T08:10:00Z", triggered_at: null, triggered_price: null, email_status: null },
          ],
        },
      });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({
        json: {
          items: [
            { id: 3, instrument_id: 5, symbol: "XAUUSD", source: "simulated", direction: "cross_up", status: "triggered", target_price: "3000.00", created_at: "2026-12-12T08:30:00Z", triggered_price: "3005.20", triggered_at: "2026-12-12T09:15:00Z", email_status: "sent" },
          ],
        },
      });
    } else if (pathname === "/api/v1/economic-events") {
      await route.fulfill({
        json: {
          items: [
            { id: "ev-1", country: "US", currency: "USD", title: "CPI Core (MoM)", importance: 3, impact: "high", release_at: "2026-12-12T13:30:00Z", forecast: "0.3%", previous: "0.3%", actual: null },
            { id: "ev-2", country: "EU", currency: "EUR", title: "ECB Rate Decision", importance: 2, impact: "medium", release_at: "2026-12-12T14:15:00Z", forecast: "3.25%", previous: "3.50%", actual: null },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-vn", name: "Danh mục tăng trưởng", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }] } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
}

async function setupBieuDo(page: Page): Promise<void> {
  await installBieuDoFixtures(page, "ready");
  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
  await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
}

async function setupBieuDoLoading(page: Page): Promise<void> {
  await installBieuDoFixtures(page, "loading");
  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
  await expect(page.locator(".chart-wrap[aria-busy='true']")).toBeVisible();
}

async function setupBieuDoEmpty(page: Page): Promise<void> {
  await installBieuDoFixtures(page, "empty");
  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Chưa có nến cho XAUUSD", exact: true })).toBeVisible();
}

async function setupBieuDoError(page: Page): Promise<void> {
  await installBieuDoFixtures(page, "error");
  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Mất kết nối nguồn giá", exact: true })).toBeVisible();
}

async function setupMenuChuotPhai(page: Page): Promise<void> {
  await setupBieuDo(page);
  const canvas = page.locator("#cv");
  const box = await canvas.boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.55, box.y + box.height * 0.45, { button: "right" });
  await expect(page.locator("#ctx.open")).toBeVisible();
}

async function setupMenuChiBao(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.locator("[data-act='inds']").click();
  await expect(page.locator("#flyout.open")).toBeVisible();
}

async function setupScriptSoan(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.getByRole("button", { name: "Script", exact: true }).click();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  await page.locator("[data-script-run]").click();
  await expect(page.locator("#edMsg .cmsg.ok")).toBeVisible();
}

async function setupScriptLoi(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.getByRole("button", { name: "Script", exact: true }).click();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  await page.locator("#codeIn").fill('//@version=5\nindicator("x")\na = ta.wma(close, 5)\nplot(a)');
  await page.locator("[data-script-run]").click();
  await expect(page.locator("#edMsg .cmsg.bad")).toBeVisible();
}

async function setupScriptKiemThu(page: Page): Promise<void> {
  await setupScriptSoan(page);
  await page.getByRole("tab", { name: "Kiểm thử chiến lược", exact: true }).click();
  await expect(page.locator(".tester")).toBeVisible();
}

async function setupReplayChon(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.locator("[data-act='replay']").click();
  await expect(page.locator("#rpHint")).toBeVisible();
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.move(box.x + box.width * 0.65, box.y + box.height * 0.45);
}

async function setupReplayChay(page: Page): Promise<void> {
  await setupReplayChon(page);
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.45);
  await expect(page.locator("#rpBar")).toBeVisible();
}

async function setupCongCuVeLines(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.locator(".ws-tools [data-group='lines']").click();
  await expect(page.locator("#flyout.open")).toBeVisible();
}

async function setupCongCuVeFib(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.locator(".ws-tools [data-group='fib']").click();
  await expect(page.locator("#flyout.open")).toBeVisible();
}

async function setupCongCuVeShape(page: Page): Promise<void> {
  await setupBieuDo(page);
  await page.locator(".ws-tools [data-group='shape']").click();
  await expect(page.locator("#flyout.open")).toBeVisible();
}

async function setupPhanTichBase(page: Page): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const { pathname } = url;
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-par-ana", email: "ana@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-par", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục VN", base_currency: "USD", is_default: true }] } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({
        json: {
          items: [
            {
              id: 5,
              symbol: "XAUUSD",
              name: "Vàng / Đô la Mỹ",
              kind: "commodity",
              source: "simulated",
              quote_currency: "USD",
              price_decimals: 2,
              sort_order: 1,
              asset_id: 1,
              is_live: false,
              last: "3734.23",
              day_change_pct: "-0.72",
              flagged: true,
              spark: [3750, 3740, 3734.23],
            },
          ],
        },
      });
    } else if (pathname.endsWith("/stats")) {
      await route.fulfill({
        json: {
          instrument_id: 5,
          symbol: "XAUUSD",
          source: "simulated",
          day_low: "3726.85",
          day_high: "3740.42",
          low_52w: "2850.00",
          high_52w: "3910.00",
          volume: "785500",
          performance: { "1w": "1.20", "1m": "3.40", "3m": "7.10", "6m": "11.50", ytd: "18.20", "1y": "24.60" },
          is_simulated: true,
        },
      });
    } else if (pathname.endsWith("/technicals")) {
      await route.fulfill({
        json: {
          instrument_id: 5,
          asset_id: "1",
          source: "simulated",
          interval: url.searchParams.get("interval") ?? "day",
          as_of: "2026-12-12",
          indicators: [
            { key: "rsi14", label: "RSI (14)", group: "oscillator", value: "58.40", vote: "neutral" },
            { key: "sma20", label: "SMA 20", group: "moving_average", value: "3701.20", vote: "up" },
            { key: "sma50", label: "SMA 50", group: "moving_average", value: "3665.10", vote: "up" },
            { key: "sma200", label: "SMA 200", group: "moving_average", value: "3510.00", vote: "up" },
          ],
          oscillators: { up: 1, neutral: 2, down: 1, label: "Trung tính" },
          moving_averages: { up: 8, neutral: 1, down: 1, label: "Tăng mạnh" },
          overall: { up: 9, neutral: 3, down: 2, label: "Nghiêng tăng" },
          up_volume_share: "56.0",
          is_simulated: true,
        },
      });
    } else if (pathname.endsWith("/seasonality")) {
      await route.fulfill({
        json: {
          instrument_id: 5,
          asset_id: "1",
          source: "simulated",
          years: [
            { year: 2024, points: [], monthly: ["1.20", "-0.40", "2.10", "0.50", "-1.00", "1.30", "2.00", "0.80", "-0.30", "1.50", "2.20", "0.90"] },
            { year: 2025, points: [], monthly: ["0.90", "1.10", "-0.60", "1.80", "0.40", "-0.80", "1.60", "1.20", "0.50", "-0.20", "1.90", "1.40"] },
            { year: 2026, points: [], monthly: ["1.50", "0.70", "1.90", "-0.50", "1.20", "0.80", "2.10", "0.60", "1.10", "0.90", "1.70", "1.00"] },
          ],
          positive: Array.from({ length: 12 }, (_, m) => ({ month: m + 1, positive: 2, total: 3 })),
          is_simulated: true,
        },
      });
    } else if (pathname.endsWith("/news")) {
      await route.fulfill({
        json: {
          items: [
            {
              id: "1",
              title: "Dòng tiền vào hàng hóa tăng tuần thứ ba liên tiếp",
              source: "VnExpress (mô phỏng)",
              published_at: "2026-12-14T07:00:00Z",
              excerpt: "Khối lượng giao dịch trung bình 5 phiên cao hơn 18% so với tháng trước.",
              is_simulated: true,
            },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    }
  });
  await page.goto("/#/phan-tich?s=XAUUSD");
  await expect(page.getByRole("heading", { name: "XAUUSD" })).toBeVisible();
}

async function setupPhanTich(page: Page): Promise<void> {
  await setupPhanTichBase(page);
  await expect(page.getByRole("heading", { name: "Hiệu suất" })).toBeVisible();
}

async function setupPhanTichKt(page: Page): Promise<void> {
  await setupPhanTichBase(page);
  await page.getByRole("tab", { name: "Kỹ thuật", exact: true }).click();
  await expect(page.getByRole("cell", { name: "RSI (14)" })).toBeVisible();
}

async function setupPhanTichMv(page: Page): Promise<void> {
  await setupPhanTichBase(page);
  await page.getByRole("tab", { name: "Mùa vụ", exact: true }).click();
  await expect(page.getByRole("columnheader", { name: "Năm" })).toBeVisible();
}

async function setupPhanTichTt(page: Page): Promise<void> {
  await setupPhanTichBase(page);
  await page.getByRole("tab", { name: "Tin tức", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Dòng tiền vào hàng hóa tăng tuần thứ ba liên tiếp" })).toBeVisible();
}

export const VIEW_SETUP: Record<string, (page: Page) => Promise<void>> = {
  "bang-lenh": setupBangLenh,
  "dang-nhap": setupDangNhap,
  "ho-so": setupHoSo,
  "tong-quan": setupTongQuan,
  "trang-thai-loading-tong-quan": setupTongQuanLoading,
  "trang-thai-empty-tong-quan": setupTongQuanEmpty,
  "trang-thai-error-tong-quan": setupTongQuanError,
  "danh-muc": setupDanhMuc,
  "giao-dich": setupGiaoDich,
  "ngan-keo-addtx": setupDrawerAddTx,
  "ngan-keo-whatif": setupDrawerWhatIf,
  "trang-thai-loading-danh-muc": setupDanhMucLoading,
  "trang-thai-empty-danh-muc": setupDanhMucEmpty,
  "trang-thai-error-danh-muc": setupDanhMucError,
  "rui-ro": setupRuiRo,
  "canh-bao": setupCanhBao,
  "bao-cao": setupBaoCao,
  "ngan-keo-newalert": setupDrawerNewAlert,
  "ngan-keo-report": setupDrawerReport,
  "bieu-do": setupBieuDo,
  "trang-thai-loading-bieu-do": setupBieuDoLoading,
  "trang-thai-empty-bieu-do": setupBieuDoEmpty,
  "trang-thai-error-bieu-do": setupBieuDoError,
  "menu-chuot-phai": setupMenuChuotPhai,
  "menu-chi-bao": setupMenuChiBao,
  "script-soan": setupScriptSoan,
  "script-loi": setupScriptLoi,
  "script-kiem-thu": setupScriptKiemThu,
  "replay-chon": setupReplayChon,
  "replay-chay": setupReplayChay,
  "cong-cu-ve-lines": setupCongCuVeLines,
  "cong-cu-ve-fib": setupCongCuVeFib,
  "cong-cu-ve-shape": setupCongCuVeShape,
  "phan-tich": setupPhanTich,
  "phan-tich-kt": setupPhanTichKt,
  "phan-tich-mv": setupPhanTichMv,
  "phan-tich-tt": setupPhanTichTt,
};

const EXCLUDED_CHATBOT_KEYS = new Set(["tro-ly-chua-bat", "tro-ly-loi", "tro-ly-trong", "tro-ly-tra-loi"]);
const scopedInventoryKeys = Object.keys(inventory).filter((key) => !EXCLUDED_CHATBOT_KEYS.has(key)).sort();

test("parity inventory exposes exactly the scoped setups and their labels", () => {
  expect([...EXCLUDED_CHATBOT_KEYS].sort()).toEqual(Object.keys(inventory).filter((key) => key.startsWith("tro-ly-")).sort());
  expect(Object.keys(VIEW_SETUP).sort()).toEqual(scopedInventoryKeys);
  expect(scopedInventoryKeys).toHaveLength(37);
  for (const key of scopedInventoryKeys) {
    const view = inventory[key];
    expect(view.headings).toBeDefined();
    expect(view.buttons).toBeDefined();
    expect(view.fields).toBeDefined();
    expect(view.columns).toBeDefined();
    expect(view.classes).toBeDefined();
    expect(view.errors).toBeDefined();
  }
});

test("V3 production shell mounts the V3 login", async ({ page }) => {
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/v1/auth/me") {
      await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } } });
    } else {
      await route.fulfill({ json: { google: false } });
    }
  });
  await page.goto("/#/dang-nhap");
  await expect(page.locator(".auth-wrap .auth-card")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
  await expect(page.locator("#em")).toBeVisible();
  await expect(page.locator(".v2-login")).toHaveCount(0);
  const entry = await page.locator('script[type="module"][src]').getAttribute("src");
  expect(entry).toBeTruthy();
  const response = await page.request.get(new URL(entry!, page.url()).href);
  expect(response.ok()).toBe(true);
  const js = await response.text();
  expect(js).toContain("mountV3");
  expect(js).not.toContain("mountV2");
});

// The live pass uses the isolated API and its seeded database. The nine
// loading/empty/error views below keep their deterministic transport fixtures.
const liveRoutes: Record<string, string> = {
  "bang-lenh": "/#/tong-quan", "dang-nhap": "/#/dang-nhap",
  "ho-so": "/#/ho-so", "tong-quan": "/#/tong-quan",
  "danh-muc": "/#/danh-muc", "giao-dich": "/#/giao-dich",
  "ngan-keo-addtx": "/#/giao-dich", "ngan-keo-whatif": "/#/danh-muc",
  "rui-ro": "/#/rui-ro", "canh-bao": "/#/canh-bao", "bao-cao": "/#/bao-cao",
  "ngan-keo-newalert": "/#/canh-bao", "ngan-keo-report": "/#/bao-cao",
  "bieu-do": "/#/bieu-do?s=XAUUSD&i=5m",
  "menu-chuot-phai": "/#/bieu-do?s=XAUUSD&i=5m",
  "menu-chi-bao": "/#/bieu-do?s=XAUUSD&i=5m",
  "script-soan": "/#/bieu-do?s=XAUUSD&i=5m",
  "script-loi": "/#/bieu-do?s=XAUUSD&i=5m",
  "script-kiem-thu": "/#/bieu-do?s=XAUUSD&i=5m",
  "replay-chon": "/#/bieu-do?s=XAUUSD&i=5m",
  "replay-chay": "/#/bieu-do?s=XAUUSD&i=5m",
  "cong-cu-ve-lines": "/#/bieu-do?s=XAUUSD&i=5m",
  "cong-cu-ve-fib": "/#/bieu-do?s=XAUUSD&i=5m",
  "cong-cu-ve-shape": "/#/bieu-do?s=XAUUSD&i=5m",
  "phan-tich": "/#/phan-tich?s=XAUUSD", "phan-tich-kt": "/#/phan-tich?s=XAUUSD",
  "phan-tich-mv": "/#/phan-tich?s=XAUUSD", "phan-tich-tt": "/#/phan-tich?s=XAUUSD",
};

async function openLiveParityView(page: Page, view: string): Promise<void> {
  await page.setViewportSize({ width: 1440, height: 900 });
  const isChart = liveRoutes[view].startsWith("/#/bieu-do");
  const candles = isChart ? page.waitForResponse((response) =>
    /\/api\/v1\/instruments\/[^/]+\/candles(?:\?|$)/.test(response.url()) && response.ok()) : null;
  await page.goto(liveRoutes[view]);
  if (candles) {
    const data = await (await candles).json();
    expect(data.source).toBe("simulated");
    expect(data.bars.length).toBeGreaterThan(0);
    await expect(page.locator(".legend .num")).toHaveCount(5);
  }
  const heading = (name: string) => expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  const button = (name: string) => page.getByRole("button", { name, exact: true }).click();
  const dialog = (name: string) => expect(page.getByRole("dialog", { name, exact: true })).toBeVisible();
  if (view === "dang-nhap") { await heading("Đăng nhập"); return; }
  if (view === "bang-lenh") {
    await heading("Tổng quan");
    await heading("Giá trị tài sản");
    await button("Tìm mã, màn hình, lệnh Ctrl K");
    await dialog("Bảng lệnh");
    return;
  }
  const headings: Record<string, string> = {
    "ho-so": "Hồ sơ và cài đặt", "tong-quan": "Tổng quan", "danh-muc": "Danh mục",
    "giao-dich": "Giao dịch", "ngan-keo-addtx": "Giao dịch", "ngan-keo-whatif": "Danh mục",
    "rui-ro": "Rủi ro", "canh-bao": "Cảnh báo giá đang chạy", "bao-cao": "Báo cáo",
    "ngan-keo-newalert": "Cảnh báo giá đang chạy", "ngan-keo-report": "Báo cáo",
  };
  if (headings[view]) {
    await heading(headings[view]);
    if (view === "ho-so") await expect(page.getByText(process.env.IPRM_F09_LIVE_EMAIL!, { exact: true })).toBeVisible();
    if (view === "tong-quan") await heading("Giá trị tài sản");
    if (view === "danh-muc" || view === "ngan-keo-whatif" || view === "giao-dich" || view === "ngan-keo-addtx") {
      await expect(page.locator(".tbl tbody tr").first()).toBeVisible();
    }
    if (view === "rui-ro") await heading("Mức sụt giảm từ đỉnh");
    if (view === "bao-cao" || view === "ngan-keo-report") {
      await expect(page.getByRole("button", { name: "Tải về", exact: true }).first()).toBeVisible();
    }
    if (view === "ngan-keo-addtx") { await button("Thêm giao dịch"); await dialog("Thêm giao dịch"); }
    if (view === "ngan-keo-whatif") { await button("Thử trước khi mua"); await dialog("Thử trước khi mua"); }
    if (view === "ngan-keo-newalert") {
      await page.getByRole("tablist", { name: "Lọc cảnh báo" }).locator("..")
        .getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
      await dialog("Tạo cảnh báo giá");
    }
    if (view === "ngan-keo-report") { await button("Tạo báo cáo"); await dialog("Tạo báo cáo"); }
    if (view === "danh-muc") await expect(page.getByRole("button", { name: "Thử trước khi mua" })).toBeVisible();
    if (view === "giao-dich") await expect(page.getByRole("button", { name: "Thêm giao dịch" })).toBeVisible();
    return;
  }
  if (view.startsWith("phan-tich")) {
    await heading("XAUUSD");
    const tabs: Record<string, string> = { "phan-tich-kt": "Kỹ thuật", "phan-tich-mv": "Mùa vụ", "phan-tich-tt": "Tin tức" };
    if (tabs[view]) {
      const tab = page.getByRole("tab", { name: tabs[view], exact: true });
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true");
      if (view === "phan-tich-kt") await expect(page.getByRole("cell", { name: "RSI (14)" })).toBeVisible();
      if (view === "phan-tich-mv") await expect(page.getByRole("columnheader", { name: "Năm" })).toBeVisible();
      if (view === "phan-tich-tt") await expect(page.locator("#panel-tt article h3").first()).toBeVisible();
    } else await heading("Hiệu suất");
    return;
  }
  await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
  if (view === "menu-chuot-phai" || view === "replay-chon" || view === "replay-chay") {
    const box = await page.locator("#cv").boundingBox();
    if (!box) throw new Error("Canvas boundingBox is null");
    if (view === "menu-chuot-phai") {
      await page.mouse.click(box.x + box.width * 0.55, box.y + box.height * 0.45, { button: "right" });
      await expect(page.locator("#ctx.open")).toBeVisible();
    } else {
      await page.locator("[data-act='replay']").click();
      await expect(page.locator("#rpHint")).toBeVisible();
      await page.mouse.move(box.x + box.width * 0.65, box.y + box.height * 0.45);
      if (view === "replay-chay") {
        await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.45);
        await expect(page.locator("#rpBar")).toBeVisible();
      }
    }
  } else if (view === "menu-chi-bao") {
    await page.locator("[data-act='inds']").click();
    await expect(page.locator("#flyout.open")).toBeVisible();
  } else if (view.startsWith("cong-cu-ve-")) {
    await page.locator(`.ws-tools [data-group='${view.slice("cong-cu-ve-".length)}']`).click();
    await expect(page.locator("#flyout.open")).toBeVisible();
  } else if (view.startsWith("script-")) {
    await button("Script");
    await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
    if (view === "script-loi") {
      await page.locator("#codeIn").fill('//@version=5\nindicator("x")\na = ta.wma(close, 5)\nplot(a)');
    }
    await page.locator("[data-script-run]").click();
    await expect(page.locator(view === "script-loi" ? "#edMsg .cmsg.bad" : "#edMsg .cmsg.ok")).toBeVisible();
    if (view === "script-kiem-thu") {
      await page.getByRole("tab", { name: "Kiểm thử chiến lược", exact: true }).click();
      await expect(page.locator(".tester")).toBeVisible();
    }
  } else if (view !== "bieu-do") throw new Error(`Thiếu thao tác V3 cho ${view}`);
}

if (process.env.IPRM_V3_LIVE_PARITY === "on") {
  test.describe("Parity với API V3 cô lập", () => {
    let cookies: Awaited<ReturnType<BrowserContext["cookies"]>> = [];
    test.beforeAll(async ({ request, baseURL }) => {
      const email = process.env.IPRM_F09_LIVE_EMAIL;
      const password = process.env.IPRM_F09_LIVE_PASSWORD;
      if (!email || !password || !baseURL?.startsWith("https://127.0.0.1:")) throw new Error("Thiếu cấu hình môi trường thử cô lập.");
      const response = await request.post("/api/v1/auth/login", {
        data: { email, password }, headers: { Origin: baseURL },
      });
      expect(response.status()).toBe(200);
      cookies = (await request.storageState()).cookies;
      expect(cookies.length).toBeGreaterThan(0);
    });
    test("live routes cover exactly the 28 non-state inventory keys", () => {
      expect(Object.keys(liveRoutes).sort()).toEqual(scopedInventoryKeys.filter((key) => !key.startsWith("trang-thai-")));
      expect(Object.keys(liveRoutes)).toHaveLength(28);
    });
    for (const view of Object.keys(liveRoutes)) {
      test(`${view} live V3 parity`, async ({ page, context }) => {
        if (view !== "dang-nhap") await context.addCookies(cookies);
        const successfulApi = new Set<string>();
        page.on("response", (response) => {
          if (response.ok()) successfulApi.add(new URL(response.url()).pathname);
        });
        await openLiveParityView(page, view);
        if (view !== "dang-nhap") await expect.poll(() => successfulApi.has("/api/v1/auth/me")).toBe(true);
      });
    }
  });
}

// Evidence is written only to an explicitly supplied directory outside the checkout.
const parityEvidence = process.env.IPRM_V3_PARITY_EVIDENCE;
test.afterEach(async ({ page, context }, testInfo) => {
  const match = /^(\S+) (?:matches inventoried shell labels and classes|live V3 parity)$/.exec(testInfo.title);
  if (!parityEvidence || !match || testInfo.status !== testInfo.expectedStatus) return;
  const view = match[1];
  const directory = join(parityEvidence, view);
  await mkdir(directory, { recursive: true });
  const referenceDirectory = dirname(inventoryPath);
  for (const theme of ["dark", "light"] as const) {
    await page.evaluate((value) => { document.documentElement.dataset.theme = value; }, theme);
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
    await page.evaluate(async () => {
      await document.fonts.ready;
      const finite = document.getAnimations().filter((animation) => Number.isFinite(animation.effect?.getComputedTiming().endTime));
      await Promise.all(finite.map((animation) => animation.finished.catch(() => undefined)));
    });
    const candidates = await page.evaluate((expected) => {
      const normalize = (value: string) => value.replace(/\s+/g, " ").trim().toLocaleLowerCase("vi");
      const visible = (element: Element) => element.getClientRects().length > 0 && getComputedStyle(element).visibility !== "hidden";
      const attributes = Array.from(document.querySelectorAll("[aria-label], [placeholder], [title]"))
        .filter(visible).flatMap((element) => [element.getAttribute("aria-label"), element.getAttribute("placeholder"), element.getAttribute("title")]);
      const text = normalize([document.body.innerText, ...attributes].filter(Boolean).join(" "));
      const missingText = Object.fromEntries((["headings", "buttons", "fields", "columns", "errors"] as const)
        .map((kind) => [kind, expected[kind].filter((label) => !text.includes(normalize(label)))]));
      const missingClasses = expected.classes.filter((name) => !Array.from(document.querySelectorAll(`.${CSS.escape(name)}`)).some(visible));
      return { missingText, missingClasses };
    }, inventory[view]);
    const actual = await page.screenshot({ fullPage: true, animations: "disabled" });
    await writeFile(join(directory, `actual-${theme}.png`), actual);
    const lightReference = join(referenceDirectory, `${view}.sang.png`);
    const referenceName = theme === "light" && existsSync(lightReference) ? `${view}.sang.png` : `${view}.png`;
    const reference = readFileSync(join(referenceDirectory, referenceName));
    const comparison = await context.newPage();
    try {
      await comparison.setContent(`<!doctype html><html><body style="margin:0;background:#ddd;font:16px sans-serif;display:flex;align-items:flex-start;gap:8px"><section><p>Chuẩn ${referenceName}</p><img id="reference" width="720" src="data:image/png;base64,${reference.toString("base64")}"></section><section><p>V3 ${view} · ${theme}</p><img id="actual" width="720" src="data:image/png;base64,${actual.toString("base64")}"></section></body></html>`);
      const difference = await comparison.evaluate(async () => {
        const reference = document.querySelector<HTMLImageElement>("#reference")!;
        const actual = document.querySelector<HTMLImageElement>("#actual")!;
        await Promise.all([reference.decode(), actual.decode()]);
        const width = 640, height = 400;
        const canvas = document.createElement("canvas");
        canvas.width = width; canvas.height = height;
        const ctx = canvas.getContext("2d")!;
        ctx.drawImage(reference, 0, 0, width, height);
        const a = ctx.getImageData(0, 0, width, height).data;
        ctx.clearRect(0, 0, width, height);
        ctx.drawImage(actual, 0, 0, width, height);
        const b = ctx.getImageData(0, 0, width, height).data;
        let changed = 0;
        for (let i = 0; i < a.length; i += 4) {
          if ((Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2])) / 3 > 24) changed++;
        }
        return { reference: [reference.naturalWidth, reference.naturalHeight], actual: [actual.naturalWidth, actual.naturalHeight], normalizedSize: [width, height], changedPixels: changed, totalPixels: width * height };
      });
      await comparison.screenshot({ path: join(directory, `compare-${theme}.png`), fullPage: true });
      await writeFile(join(directory, `difference-${theme}.json`), JSON.stringify({
        view, theme, referenceName, sharedReference: theme === "light" && referenceName === `${view}.png`,
        difference, candidates, review: "CHỜ CHỦ DỰ ÁN DUYỆT BẰNG MẮT",
      }, null, 2));
    } finally {
      await comparison.close();
    }
  }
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
        } else if (label === "Trợ lý AI Ctrl J") {
          await expect(page.getByRole("button", { name: /^Trợ lý AI Ctrl J\b/ })).toBeVisible();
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
        for (const label of ["Bàn biểu đồ", "Danh mục", /^Trợ lý AI Ctrl J\b/, "Màn hình"] as const) {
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
      return;
    }

    if (viewName === "danh-muc") {
      await expect(page.getByRole("heading", { name: "Danh mục", exact: true })).toBeVisible();
      for (const button of ["Danh mục VN mẫu 2026", "Danh mục USD", "Thử trước khi mua", "Thêm giao dịch"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      await expect(page.getByRole("link", { name: "Xem phân tích rủi ro", exact: true })).toBeVisible();
      for (const className of ["app", "rail", "topbar", "seg", "pill", "banner", "warn", "kpis", "kpi", "tbl", "sym", "badge-ic", "bar"]) {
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
        await page.screenshot({ path: testInfo.outputPath(`danh-muc-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "giao-dich") {
      await expect(page.getByRole("heading", { name: "Giao dịch", exact: true })).toBeVisible();
      for (const button of ["Tất cả", "Mua", "Bán", "Tiền", "Cổ tức", "Nhập sao kê", "Thêm giao dịch"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      await expect(page.getByPlaceholder("Lọc theo mã")).toBeVisible();
      for (const col of ["Ngày", "Loại", "Mã", "Số lượng", "Giá / Số tiền", "Phí và thuế"]) {
        expect(expected.columns).toContain(col);
        await expect(page.getByRole("columnheader", { name: col, exact: true })).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
        if (await page.locator("html").getAttribute("data-theme") !== theme) {
          await page.getByRole("button", { name: toggleLabel, exact: true }).click();
        }
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`giao-dich-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "ngan-keo-addtx") {
      await expect(page.getByRole("heading", { name: "Thêm giao dịch", exact: true })).toBeVisible();
      for (const button of ["Đóng", "Hủy", "Lưu giao dịch"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      for (const label of ["Loại", "Mã", "Số lượng", "Giá (VND)", "Ngày giao dịch"]) {
        expect(expected.fields).toContain(label);
        await expect(page.getByLabel(label, { exact: true })).toBeVisible();
      }
      for (const className of ["scrim", "drawer", "open", "drawer-h", "drawer-b", "drawer-f", "field", "hint"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`ngan-keo-addtx-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "ngan-keo-whatif") {
      await expect(page.getByRole("heading", { name: "Thử trước khi mua", exact: true })).toBeVisible();
      for (const button of ["Đóng", "Hủy", "Xem thử lại"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      await expect(page.getByLabel("Lệnh", { exact: true })).toBeVisible();
      await expect(page.getByLabel("Số lượng MSA", { exact: true })).toBeVisible();
      for (const col of ["Chỉ số", "Hiện tại", "Sau lệnh"]) {
        expect(expected.columns).toContain(col);
        await expect(page.getByRole("columnheader", { name: col, exact: true })).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`ngan-keo-whatif-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "trang-thai-loading-danh-muc") {
      await expect(page.getByRole("heading", { name: "Danh mục", exact: true })).toBeVisible();
      for (const className of ["app", "rail", "topbar", "kpis", "kpi", "sk"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      return;
    }

    if (viewName === "trang-thai-empty-danh-muc") {
      expect(expected.headings).toContain("Danh mục chưa có vị thế");
      expect(expected.buttons).toContain("Thêm giao dịch");
      await expect(page.getByRole("heading", { name: "Danh mục chưa có vị thế", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Thêm giao dịch", exact: true }).first()).toBeVisible();
      return;
    }

    if (viewName === "trang-thai-error-danh-muc") {
      expect(expected.headings).toContain("Không tải được danh mục");
      expect(expected.buttons).toContain("Thử lại");
      await expect(page.getByRole("heading", { name: "Không tải được danh mục", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Thử lại", exact: true })).toBeVisible();
      return;
    }

    if (viewName === "rui-ro") {
      for (const heading of ["Rủi ro", "Mức sụt giảm từ đỉnh", "Hồ sơ rủi ro", "Tương quan giữa các mã"]) {
        expect(expected.headings).toContain(heading);
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      }
      for (const col of expected.columns) {
        await expect(page.getByRole("columnheader", { name: col, exact: true })).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
        if (await page.locator("html").getAttribute("data-theme") !== theme) {
          await page.getByRole("button", { name: toggleLabel, exact: true }).click();
        }
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`rui-ro-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "canh-bao") {
      for (const heading of ["Cảnh báo giá đang chạy", "Nhật ký thông báo"]) {
        expect(expected.headings).toContain(heading);
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      }
      for (const button of ["Theo chỉ báo", "Tạo cảnh báo", "Kiểm tra cài đặt email"]) {
        expect(expected.buttons).toContain(button);
      }
      await expect(page.getByRole("tab", { name: "Theo chỉ báo", exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: "Tạo cảnh báo", exact: true })).toBeVisible();
      await expect(page.getByRole("link", { name: "Kiểm tra cài đặt email", exact: true })).toBeVisible();
      for (const col of ["Mã", "Điều kiện", "Giá hiện tại", "Còn cách", "Gửi tới"]) {
        expect(expected.columns).toContain(col);
        await expect(page.getByRole("columnheader", { name: col, exact: true })).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
        if (await page.locator("html").getAttribute("data-theme") !== theme) {
          await page.getByRole("button", { name: toggleLabel, exact: true }).click();
        }
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`canh-bao-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "bao-cao") {
      for (const button of ["Tạo báo cáo", "Tải về", "Dựng lại"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      for (const col of ["Báo cáo", "Kỳ", "Định dạng", "Trạng thái"]) {
        expect(expected.columns).toContain(col);
        await expect(page.getByRole("columnheader", { name: col, exact: true })).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        const toggleLabel = theme === "dark" ? "Đổi sang nền tối" : "Đổi sang nền sáng";
        if (await page.locator("html").getAttribute("data-theme") !== theme) {
          await page.getByRole("button", { name: toggleLabel, exact: true }).click();
        }
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`bao-cao-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "ngan-keo-newalert") {
      await expect(page.getByRole("heading", { name: "Tạo cảnh báo giá", exact: true })).toBeVisible();
      await expect(page.getByLabel("Mức giá", { exact: true })).toBeVisible();
      await expect(page.getByRole("link", { name: "Cài đặt thông báo", exact: true })).toBeVisible();
      for (const theme of ["dark", "light"] as const) {
        await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`ngan-keo-newalert-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "ngan-keo-report") {
      await expect(page.getByRole("heading", { name: "Tạo báo cáo", exact: true })).toBeVisible();
      for (const label of ["Loại báo cáo", "Từ ngày", "Đến ngày"]) {
        expect(expected.fields).toContain(label);
        await expect(page.getByLabel(label, { exact: true })).toBeVisible();
      }
      for (const button of ["PDF", "XLSX", "Đóng"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
      }
      for (const theme of ["dark", "light"] as const) {
        await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`ngan-keo-report-${theme}.png`), fullPage: true });
      }
      return;
    }

    if (viewName === "bieu-do" || viewName === "menu-chuot-phai" || viewName === "menu-chi-bao" || viewName === "script-soan" || viewName === "script-loi" || viewName === "script-kiem-thu" || viewName === "replay-chon" || viewName === "replay-chay" || viewName === "cong-cu-ve-lines" || viewName === "cong-cu-ve-fib" || viewName === "cong-cu-ve-shape" || viewName === "trang-thai-loading-bieu-do" || viewName === "trang-thai-empty-bieu-do" || viewName === "trang-thai-error-bieu-do") {
      for (const heading of ["Bàn biểu đồ", "Watchlist", "Cảnh báo", "Lịch kinh tế"]) {
        expect(expected.headings).toContain(heading);
        await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
      }
      for (const button of ["Con trỏ", "Đường", "Fibonacci và Gann", "Hình học", "1m", "5m", "15m", "1h", "4h", "1D", "Kiểu biểu đồ: nến", "Replay"]) {
        expect(expected.buttons).toContain(button);
        await expect(page.getByRole("button", { name: button, exact: true }).first()).toBeVisible();
      }
      for (const className of ["ws", "ws-tools", "ws-center", "ws-bar", "ws-side", "chart-wrap", ...(viewName === "bieu-do" || viewName === "menu-chuot-phai" || viewName === "menu-chi-bao" || viewName === "script-soan" || viewName === "script-loi" || viewName === "script-kiem-thu" || viewName === "replay-chon" || viewName === "replay-chay" || viewName === "cong-cu-ve-lines" || viewName === "cong-cu-ve-fib" || viewName === "cong-cu-ve-shape" ? ["dock"] : []), "ranges", "wl-row", "al-row", "ev"]) {
        expect(expected.classes).toContain(className);
        await expect(page.locator(`.${className}`).first()).toBeVisible();
      }
      if (viewName === "cong-cu-ve-shape") {
        await expect(page.locator("#flyout.open")).toBeVisible();
        await expect(page.getByLabel("Tìm công cụ", { exact: true })).toBeVisible();
        expect(expected.buttons).toContain("Hình chữ nhật");
        for (const toolLabel of ["Hình chữ nhật", "Hình elip", "Tam giác", "Ghi chú chữ", "Cờ đánh dấu"]) {
          await expect(page.locator("#flyout.open").getByRole("menuitem", { name: toolLabel, exact: true })).toBeVisible();
        }
        await expect(page.locator("#flyout.open")).not.toContainText("Giai đoạn 7");
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "cong-cu-ve-fib") {
        await expect(page.locator("#flyout.open")).toBeVisible();
        await expect(page.getByLabel("Tìm công cụ", { exact: true })).toBeVisible();
        expect(expected.buttons).toContain("Fibonacci thoái lui");
        for (const toolLabel of ["Fibonacci thoái lui", "Fibonacci mở rộng", "Quạt Fibonacci", "Quạt Gann", "Hộp Gann"]) {
          await expect(page.locator("#flyout.open").getByRole("menuitem", { name: toolLabel, exact: true })).toBeVisible();
        }
        await expect(page.locator("#flyout.open")).not.toContainText("Giai đoạn 7");
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "cong-cu-ve-lines") {
        await expect(page.locator("#flyout.open")).toBeVisible();
        await expect(page.getByLabel("Tìm công cụ", { exact: true })).toBeVisible();
        for (const invLabel of ["Đường xu hướng Alt T", "Đường ngang Alt H", "Tia", "Đường dọc Alt V"]) {
          expect(expected.buttons).toContain(invLabel);
        }
        for (const toolLabel of ["Đường xu hướng Alt T", "Đường ngang Alt H", "Tia", "Đường kéo dài", "Đường dọc Alt V", "Kênh song song", "Kênh hồi quy tuyến tính", "Pitchfork", "Schiff Pitchfork"]) {
          await expect(page.locator("#flyout.open").getByRole("menuitem", { name: toolLabel, exact: true })).toBeVisible();
        }
        await expect(page.locator("#flyout.open")).not.toContainText("Giai đoạn 7");
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "replay-chon") {
        await expect(page.locator("#cw")).toHaveClass(/picking/);
        await expect(page.locator("#rpHint")).toBeVisible();
        await expect(page.locator("[data-act='replay']")).toHaveAttribute("aria-pressed", "true");
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "replay-chay") {
        for (const button of ["Về điểm bắt đầu", "Phát", "Bước tới một nến", "1×", "3×", "10×", "Thoát replay"]) {
          expect(expected.buttons).toContain(button);
          await expect(page.locator("#rpBar").getByRole("button", { name: button, exact: true })).toBeVisible();
        }
        await expect(page.locator("#rpBar")).toBeVisible();
        await expect(page.locator(".rp-play")).toBeVisible();
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "script-kiem-thu") {
        for (const button of ["Trình soạn script", "Kiểm thử chiến lược", "Thu gọn hoặc mở bảng dưới"]) {
          expect(expected.buttons).toContain(button);
          await expect(page.getByRole("button", { name: button, exact: true }).or(page.getByRole("tab", { name: button, exact: true }))).toBeVisible();
        }
        for (const col of ["#", "Vào", "Ra", "Lãi/lỗ"]) {
          expect(expected.columns).toContain(col);
          await expect(page.locator(".tester thead th", { hasText: col }).first()).toBeVisible();
        }
        await expect(page.locator(".tester .tm")).toHaveCount(5);
        await expect(page.locator(".tester").getByRole("img", { name: "Đường vốn của chiến lược", exact: true })).toBeVisible();
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "script-soan" || viewName === "script-loi") {
        for (const button of ["Trình soạn script", "Kiểm thử chiến lược", "Thu gọn hoặc mở bảng dưới", "Lưu script", "Thêm vào biểu đồ"]) {
          expect(expected.buttons).toContain(button);
          await expect(page.getByRole("button", { name: button, exact: true }).or(page.getByRole("tab", { name: button, exact: true }))).toBeVisible();
        }
        for (const field of ["Mẫu script", "Mã script"]) {
          expect(expected.fields).toContain(field);
          await expect(page.getByLabel(field, { exact: true })).toBeVisible();
        }
        if (viewName === "script-loi") {
          await expect(page.locator("#codeGut span.bad")).toHaveText("3");
        }
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "menu-chuot-phai") {
        expect(expected.buttons).toContain("Đưa biểu đồ về mặc định");
        await expect(page.locator("#ctx.open")).toBeVisible();
        await expect(page.getByRole("menuitem", { name: "Đưa biểu đồ về mặc định", exact: true })).toBeVisible();
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`menu-chuot-phai-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "menu-chi-bao") {
        for (const label of ["Xu hướng", "Dao động", "Biến động", "Khối lượng", "Viết script"]) {
          expect(expected.buttons).toContain(label);
        }
        await expect(page.locator("#flyout.open")).toBeVisible();
        await expect(page.getByPlaceholder("Tìm chỉ báo…")).toBeVisible();
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`menu-chi-bao-${theme}.png`), fullPage: true });
        }
      } else if (viewName === "trang-thai-error-bieu-do") {
        expect(expected.buttons).toContain("Thử lại ngay");
        await expect(page.getByRole("button", { name: "Thử lại ngay", exact: true })).toBeVisible();
      }
      if (viewName === "bieu-do") {
        for (const theme of ["dark", "light"] as const) {
          await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
          await page.screenshot({ path: testInfo.outputPath(`bieu-do-${theme}.png`), fullPage: true });
        }
      } else if (viewName !== "menu-chuot-phai" && viewName !== "menu-chi-bao" && viewName !== "script-soan" && viewName !== "script-loi" && viewName !== "script-kiem-thu" && viewName !== "replay-chon" && viewName !== "replay-chay" && viewName !== "cong-cu-ve-lines" && viewName !== "cong-cu-ve-fib" && viewName !== "cong-cu-ve-shape") {
        await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
        await settleThemeTransition(page, "rgb(9, 12, 17)");
        await page.screenshot({ path: testInfo.outputPath(`${viewName}-dark.png`), fullPage: true });
      }
    }
    if (viewName === "phan-tich" || viewName === "phan-tich-kt" || viewName === "phan-tich-mv" || viewName === "phan-tich-tt") {
      for (const label of ["Tổng quan", "Kỹ thuật", "Mùa vụ", "Tin tức", "Mở trên Bàn biểu đồ", "Hỏi trợ lý"]) {
        expect(expected.buttons).toContain(label);
      }
      for (const theme of ["dark", "light"] as const) {
        await page.evaluate((nextTheme) => { document.documentElement.dataset.theme = nextTheme; }, theme);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await settleThemeTransition(page, theme === "dark" ? "rgb(9, 12, 17)" : "rgb(244, 246, 249)");
        await page.screenshot({ path: testInfo.outputPath(`${viewName}-${theme}.png`), fullPage: true });
      }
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

  // Mặc định chỉ hiện mức 3; bật "Xem mức 2" để kiểm sự kiện 00:30 hôm nay VN (importance=2)
  await expect(page.getByText("Sự kiện 00:30 hôm nay VN")).toHaveCount(0);
  await expect(page.getByText("Sự kiện 13:00 hôm nay VN")).toBeVisible();
  await page.getByRole("button", { name: "Xem mức 2" }).click();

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

test("giao-dich 409 insufficient_cash keeps drawer, successful save updates portfolio, and stale switch is ignored", async ({ page }) => {
  let txListA = [
    { id: "tx-a1", sequence: 1, trade_date: "2026-12-10", type: "buy", symbol: "FPT", quantity: "500", price: "131000", amount: null, fee: "98250", tax: "0", note: null, created_at: "2026-12-10T08:00:00Z", currency: "VND" },
    { id: "tx-a2", sequence: 2, trade_date: "2026-12-09", type: "sell", symbol: "HPG", quantity: "200", price: "28000", amount: null, fee: "8400", tax: "5600", note: null, created_at: "2026-12-09T08:00:00Z", currency: "VND" },
  ];
  let activePf = "pf-a";
  let releaseDelayedA!: () => void;
  const delayedA = new Promise<void>((resolve) => { releaseDelayedA = resolve; });
  let aTxRequested!: () => void;
  const aTxRequestedPromise = new Promise<void>((resolve) => { aTxRequested = resolve; });
  const createdRequests: Array<{ pid: string; csrf: string | undefined; idem: string | undefined; qty: string | undefined }> = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-37", email: "t37@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-37", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [
            { id: "pf-a", name: "Danh mục A", description: null, base_currency: "VND", transaction_count: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            { id: "pf-b", name: "Danh mục B", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/assets") {
      await route.fulfill({ json: { items: [{ id: "a-fpt", symbol: "FPT", name: "FPT Corp", asset_type: "stock", sector: "Công nghệ", currency: "VND", exchange: "HOSE", lot_size: 100 }] } });
    } else if (pathname === "/api/v1/fee-schedules") {
      await route.fulfill({ json: { items: [{ id: "fs-1", exchange_mic: "HOSE", broker_code: "DEMO", buy_fee_rate: "0.0015", sell_fee_rate: "0.0015", min_fee: "0", sell_tax_rate: "0.001", effective_from: "2025-01-01" }] } });
    } else if (pathname.endsWith("/holdings")) {
      await route.fulfill({ json: { portfolio_id: "pf", currency: "VND", base_currency: "VND", as_of: "2026-12-12", cash: "50000000", cash_total_base: "50000000", realized_pnl: "0", positions: [] } });
    } else if (pathname === "/api/v1/portfolios/pf-a/transactions") {
      if (req.method() === "POST") {
        const body = req.postDataJSON() as { quantity?: string };
        createdRequests.push({
          pid: "pf-a",
          csrf: req.headers()["x-csrf-token"],
          idem: req.headers()["idempotency-key"],
          qty: body.quantity,
        });
        if (Number(body.quantity) >= 1000) {
          await route.fulfill({ status: 409, json: { error: { code: "insufficient_cash", message: "Không đủ tiền mặt cho lệnh này." } } });
        } else {
          const added = { id: "tx-a-new", sequence: 3, trade_date: "2026-12-12", type: "buy", symbol: "FPT", quantity: String(body.quantity), price: "100000", amount: null, fee: "15000", tax: "0", note: null, created_at: "2026-12-12T09:00:00Z", currency: "VND" };
          txListA = [added, ...txListA];
          await route.fulfill({ status: 201, json: added });
        }
      } else {
        if (activePf !== "pf-a") {
          aTxRequested();
          await delayedA;
        }
        await route.fulfill({ json: { total: txListA.length, limit: 500, offset: 0, items: txListA } });
      }
    } else if (pathname === "/api/v1/portfolios/pf-b/transactions") {
      await route.fulfill({
        json: {
          total: 1,
          limit: 500,
          offset: 0,
          items: [{ id: "tx-b1", sequence: 1, trade_date: "2026-12-11", type: "buy", symbol: "BONLY", quantity: "100", price: "50000", amount: null, fee: "0", tax: "0", note: null, created_at: "2026-12-11T08:00:00Z", currency: "VND" }],
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/giao-dich");
  await expect(page.getByText("FPT")).toBeVisible();
  await expect(page.getByText("HPG")).toBeVisible();

  // Lọc theo loại và mã
  await page.getByRole("button", { name: "Bán", exact: true }).click();
  await expect(page.getByText("HPG")).toBeVisible();
  await expect(page.getByText("FPT")).toHaveCount(0);
  await page.getByRole("button", { name: "Tất cả", exact: true }).click();
  await page.getByPlaceholder("Lọc theo mã").fill("FPT");
  await expect(page.getByText("FPT")).toBeVisible();
  await expect(page.getByText("HPG")).toHaveCount(0);
  await page.getByPlaceholder("Lọc theo mã").fill("");

  // Mua vượt tiền -> 409 insufficient_cash giữ ngăn kéo và dữ liệu
  await page.getByRole("button", { name: "Thêm giao dịch", exact: true }).click();
  const drawer = page.getByRole("dialog", { name: "Thêm giao dịch" });
  await drawer.locator("#f3").fill("1000");
  await drawer.locator("#f4").fill("100.000");
  await drawer.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(drawer.getByRole("alert")).toContainText("Không đủ tiền mặt cho lệnh này.");
  await expect(drawer).toBeVisible();
  await expect(drawer.locator("#f3")).toHaveValue("1000");

  // Sửa số lượng hợp lệ rồi lưu -> cập nhật sổ đúng danh mục
  await drawer.locator("#f3").fill("100");
  await drawer.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(drawer).toBeHidden();
  await expect(page.getByText("12/12/2026")).toBeVisible();
  expect(createdRequests[1]?.csrf).toBe("csrf-37");
  expect(createdRequests[1]?.idem).toBeTruthy();

  // Đổi danh mục trong khi request pf-a còn chờ -> phản hồi cũ bị bỏ qua
  activePf = "pf-b";
  await page.getByLabel("Chọn danh mục").selectOption("pf-b");
  await expect(page.getByText("BONLY")).toBeVisible();
  await page.getByLabel("Chọn danh mục").selectOption("pf-a");
  await aTxRequestedPromise;
  await page.getByLabel("Chọn danh mục").selectOption("pf-b");
  await expect(page.getByText("BONLY")).toBeVisible();
  releaseDelayedA();
  await page.waitForTimeout(100);
  await expect(page.getByText("BONLY")).toBeVisible();
  await expect(page.getByText("FPT")).toHaveCount(0);
});

test("what-if previews USD asset in VND portfolio without calling createTransaction", async ({ page }) => {
  let txPostCount = 0;
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-wi", email: "wi@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-wi", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-vnd", name: "Danh mục VND", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-vnd/holdings") {
      await route.fulfill({ json: { portfolio_id: "pf-vnd", currency: "VND", base_currency: "VND", as_of: "2026-12-12", cash: "433200000", cash_total_base: "433200000", realized_pnl: "0", positions: [{ symbol: "AAPL", exchange: "XNAS", currency: "USD", quantity: "10", average_cost: "150", cost_basis: "38100000", realized_pnl: "0", market_value_base: "40000000", unrealized_price_gain_base: "1900000", unrealized_fx_gain_base: "0" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-vnd/valuation") {
      await route.fulfill({ json: { portfolio_id: "pf-vnd", base_currency: "VND", as_of: "2026-12-12", data_status: "ok", nav: "473200000", cash: "433200000" } });
    } else if (pathname === "/api/v1/assets") {
      await route.fulfill({ json: { items: [{ id: "a-aapl", symbol: "AAPL", name: "Apple Inc", asset_type: "stock", sector: "Công nghệ", currency: "USD", exchange: "XNAS", lot_size: 1 }] } });
    } else if (pathname === "/api/v1/portfolios/pf-vnd/what-if") {
      await route.fulfill({
        json: {
          as_of: "2026-12-12",
          trade_date: "2026-12-12",
          currency: "VND",
          symbol: "AAPL",
          price_currency: "USD",
          price_used: "150",
          estimated_fee: "15",
          estimated_tax: "0",
          before: { nav: "473200000", cash: "433200000", asset_weight: "8.45", sector_weight: "8.45", volatility: "14.2" },
          after: { nav: "473200000", cash: "395100000", asset_weight: "16.50", sector_weight: "16.50", volatility: "15.1" },
        },
      });
    } else if (pathname.endsWith("/transactions") && req.method() === "POST") {
      txPostCount += 1;
      await route.fulfill({ status: 500 });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/danh-muc");
  await page.getByRole("button", { name: "Thử trước khi mua", exact: true }).click();
  const drawer = page.getByRole("dialog", { name: "Thử trước khi mua" });
  await expect(drawer).toContainText("15 USD");
  await expect(drawer).toContainText("433.200.000 VND");
  await expect(drawer).toContainText("395.100.000 VND");
  await expect(drawer).toContainText("16,5%");
  expect(txPostCount).toBe(0);
});

test("fractional quantities 0.125 and 0,125 are sent as 0.125 without multiplying by 1000", async ({ page }) => {
  const txPayloads: Array<{ quantity?: string }> = [];
  const whatIfPayloads: Array<{ quantity?: string }> = [];
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-frac", email: "frac@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-frac", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-usd", name: "Danh mục USD", description: null, base_currency: "USD", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-usd/holdings") {
      await route.fulfill({ json: { portfolio_id: "pf-usd", currency: "USD", as_of: "2026-12-12", cash: "10000", realized_pnl: "0", positions: [{ symbol: "BTC", quantity: "1", average_cost: "60000", cost_basis: "60000", realized_pnl: "0" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-usd/valuation") {
      await route.fulfill({ json: { portfolio_id: "pf-usd", currency: "USD", as_of: "2026-12-12", data_status: "ok", nav: "75000", cash: "10000", positions: [{ symbol: "BTC", quantity: "1", price: "65000", price_date: "2026-12-12", market_value: "65000", cost_basis: "60000", unrealized_pnl: "5000" }] } });
    } else if (pathname === "/api/v1/assets") {
      await route.fulfill({ json: { items: [{ id: "a-btc", symbol: "BTC", name: "Bitcoin", asset_type: "stock", sector: "Crypto", currency: "USD", exchange: "XNAS", lot_size: 1 }] } });
    } else if (pathname === "/api/v1/fee-schedules") {
      await route.fulfill({ json: { items: [{ id: "fs-usd", exchange: "XNAS", buy_fee_rate: "0.001", sell_fee_rate: "0.001", min_fee: "0", effective_from: "2026-01-01" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-usd/transactions" && req.method() === "POST") {
      const body = req.postDataJSON() as { quantity?: string };
      txPayloads.push(body);
      await route.fulfill({ status: 201, json: { transaction: { id: "tx-frac", portfolio_id: "pf-usd", type: "buy", symbol: "BTC", quantity: body.quantity ?? "0", price: "65000", amount: "8125", fee: "8.13", trade_date: "2026-12-13", currency: "USD" } } });
    } else if (pathname === "/api/v1/portfolios/pf-usd/what-if" && req.method() === "POST") {
      const body = req.postDataJSON() as { quantity?: string };
      whatIfPayloads.push(body);
      await route.fulfill({
        json: {
          as_of: "2026-12-12",
          trade_date: "2026-12-12",
          currency: "USD",
          symbol: "BTC",
          price_currency: "USD",
          price_used: "65000",
          estimated_fee: "8.13",
          estimated_tax: "0",
          before: { nav: "75000", cash: "10000", asset_weight: "86.67", sector_weight: "86.67", volatility: "40.0" },
          after: { nav: "75000", cash: "1866.87", asset_weight: "97.51", sector_weight: "97.51", volatility: "42.0" },
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/danh-muc");
  await page.getByRole("button", { name: "Thêm giao dịch", exact: true }).click();
  const addDrawer = page.getByRole("dialog", { name: "Thêm giao dịch" });
  await addDrawer.getByLabel("Mã", { exact: true }).fill("BTC");
  await addDrawer.getByLabel("Số lượng", { exact: true }).fill("0.125");
  await addDrawer.getByLabel("Giá (USD)", { exact: true }).fill("65.000");
  await addDrawer.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect.poll(() => txPayloads.length).toBe(1);
  expect(txPayloads[0]?.quantity).toBe("0.125");

  await page.getByRole("button", { name: "Thử trước khi mua", exact: true }).click();
  const whatIfDrawer = page.getByRole("dialog", { name: "Thử trước khi mua" });
  await whatIfDrawer.getByLabel("Số lượng BTC", { exact: true }).fill("0,125");
  await whatIfDrawer.getByRole("button", { name: "Xem thử lại", exact: true }).click();
  await expect.poll(() => whatIfPayloads.length).toBeGreaterThanOrEqual(2);
  expect(whatIfPayloads.at(-1)?.quantity).toBe("0.125");
});

test("danh-muc displays valuation price, position listing currency, base currency value, and missing state", async ({ page }) => {
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-val", email: "val@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-val", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [
            { id: "pf-legacy", name: "USD Legacy", description: null, base_currency: "USD", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            { id: "pf-vnd-fx", name: "VND Multi", description: null, base_currency: "VND", transaction_count: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-legacy/holdings") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-legacy",
          currency: "USD",
          as_of: "2026-10-15",
          cash: "737.00",
          realized_pnl: "38.20",
          positions: [{ symbol: "DEMO", quantity: "3", average_cost: "100.40", cost_basis: "301.20", realized_pnl: "38.20" }],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-legacy/valuation") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-legacy",
          currency: "USD",
          as_of: "2026-10-15",
          data_status: "ok",
          nav: "1097.00",
          cash: "737.00",
          positions_value: "360.00",
          unrealized_pnl: "58.80",
          positions: [{ symbol: "DEMO", quantity: "3", price: "120.00", price_date: "2026-10-15", market_value: "360.00", cost_basis: "301.20", unrealized_pnl: "58.80" }],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vnd-fx/holdings") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-vnd-fx",
          currency: "VND",
          base_currency: "VND",
          as_of: "2026-12-12",
          cash: "400000000",
          cash_total_base: "400000000",
          realized_pnl: "0",
          positions: [
            { symbol: "AAPL", exchange: "XNAS", currency: "USD", quantity: "10", average_cost: "150.00", cost_basis: "1500.00", realized_pnl: "0", fx_rate: "25000", market_value_base: "46250000", unrealized_price_gain_base: "8750000", unrealized_fx_gain_base: "0" },
            { symbol: "MSFT", exchange: "XNAS", currency: "USD", quantity: "5", average_cost: "400.00", cost_basis: "2000.00", realized_pnl: "0", fx_rate: null, market_value_base: null, unrealized_price_gain_base: null, unrealized_fx_gain_base: null },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-vnd-fx/valuation") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-vnd-fx",
          currency: "VND",
          base_currency: "VND",
          as_of: "2026-12-12",
          data_status: "missing_fx",
          nav: null,
          cash: "400000000",
          cash_total_base: "400000000",
          positions_value: null,
          unrealized_pnl: null,
          positions: [
            { symbol: "AAPL", exchange: "XNAS", currency: "USD", quantity: "10", price: "185.00", price_date: "2026-12-12", market_value: "46250000", cost_basis: "37500000", unrealized_pnl: "8750000" },
            { symbol: "MSFT", exchange: "XNAS", currency: "USD", quantity: "5", price: null, price_date: null, market_value: null, cost_basis: "50000000", unrealized_pnl: null },
          ],
        },
      });
    } else if (pathname === "/api/v1/assets") {
      await route.fulfill({
        json: {
          items: [
            { id: "a-demo", symbol: "DEMO", name: "Demo Corp", asset_type: "stock", sector: "Tech", currency: "USD", exchange: "XNYS", lot_size: 1 },
            { id: "a-aapl", symbol: "AAPL", name: "Apple Inc", asset_type: "stock", sector: "Công nghệ", currency: "USD", exchange: "XNAS", lot_size: 1 },
            { id: "a-msft", symbol: "MSFT", name: "Microsoft", asset_type: "stock", sector: "Công nghệ", currency: "USD", exchange: "XNAS", lot_size: 1 },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/danh-muc");
  const demoRow = page.locator("tbody tr", { hasText: "DEMO" });
  await expect(demoRow).toContainText("$100,40");
  await expect(demoRow).toContainText("$120,00");
  await expect(demoRow).toContainText("$360,00");
  await expect(demoRow).toContainText("+$58,80");
  await expect(demoRow).toContainText("19,52%");

  await page.getByRole("button", { name: "VND Multi", exact: true }).click();
  const aaplRow = page.locator("tbody tr", { hasText: "AAPL" });
  await expect(aaplRow).toContainText("$150,00");
  await expect(aaplRow).toContainText("$185,00");
  await expect(aaplRow).toContainText("46,3 tr");
  await expect(aaplRow).toContainText("+8,8 tr");
  await expect(aaplRow).toContainText("23,33%");

  const msftRow = page.locator("tbody tr", { hasText: "MSFT" });
  await expect(msftRow).toContainText("$400,00");
  await expect(msftRow.locator("td").nth(3)).toHaveText("—");
  await expect(msftRow.locator("td").nth(4)).toHaveText("—");
  await expect(msftRow.locator("td").nth(5)).toHaveText("—");
  await expect(msftRow.locator("td").nth(6)).toContainText("—");
});

test("rui-ro ignores stale response when switching portfolio while old risk request is pending", async ({ page }) => {
  let releaseOldRisk!: () => void;
  const oldRiskPending = new Promise<void>((resolve) => { releaseOldRisk = resolve; });
  const period = { type: "ALL", start: "2026-01-01", end: "2026-12-12" };

  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-r", email: "r@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-r", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [
            { id: "pf-old", name: "Old PF", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            { id: "pf-new", name: "New PF", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-old/risk") {
      await oldRiskPending;
      await route.fulfill({
        json: {
          portfolio_id: "pf-old", as_of: "2026-12-12", period, data_status: "ok",
          drawdown_series: [{ date: "2026-12-10", value: "5.00" }],
          metrics: {
            volatility: { value: "10.00", unit: "percent", status: "ok", reason: null, observations: 20 },
            max_drawdown: { value: "5.00", unit: "percent", status: "ok", reason: null, observations: 20 },
            sharpe: { value: "1.00", unit: "ratio", status: "ok", reason: null, observations: 20 },
            beta_benchmark: { value: "0.80", unit: "ratio", status: "ok", reason: null, observations: 20 },
          },
          correlation: { symbols: ["OLD1"], symbols_total: 1, status: "ok", reason: null, matrix: [[{ value: "1.00", unit: "ratio", status: "ok", reason: null, observations: 20, pair: ["OLD1", "OLD1"] }]] },
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-new/risk") {
      await route.fulfill({
        json: {
          portfolio_id: "pf-new", as_of: "2026-12-12", period, data_status: "ok",
          drawdown_series: [{ date: "2026-12-10", value: "2.00" }, { date: "2026-12-11", value: "3.00" }],
          metrics: {
            volatility: { value: "18.50", unit: "percent", status: "ok", reason: null, observations: 60 },
            max_drawdown: { value: "3.00", unit: "percent", status: "ok", reason: null, observations: 60 },
            sharpe: { value: "2.10", unit: "ratio", status: "ok", reason: null, observations: 60 },
            beta_benchmark: { value: "1.05", unit: "ratio", status: "ok", reason: null, observations: 60 },
          },
          correlation: { symbols: ["NEW1"], symbols_total: 1, status: "ok", reason: null, matrix: [[{ value: "1.00", unit: "ratio", status: "ok", reason: null, observations: 60, pair: ["NEW1", "NEW1"] }]] },
        },
      });
    } else if (pathname === "/api/v1/profile/risk") {
      await route.fulfill({ json: { goal: "balanced_growth", horizon_years: 5, volatility_tolerance: "medium", loss_tolerance_pct: "15.00", liquidity_need: "low", investment_style: "mixed", risk_category: "balanced", updated_at: "2026-01-01T00:00:00Z" } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/rui-ro?p=pf-old");
  await page.evaluate(() => { window.location.hash = "#/rui-ro?p=pf-new"; });
  await expect(page.getByRole("columnheader", { name: "NEW1", exact: true })).toBeVisible();
  await expect(page.getByText("2 phiên")).toBeVisible();
  releaseOldRisk();
  await page.waitForTimeout(100);
  await expect(page.getByRole("columnheader", { name: "NEW1", exact: true })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "OLD1", exact: true })).toHaveCount(0);
});

test("canh-bao creates alert with CSRF, cancels alert, shows failed email banner, and creates indicator rule", async ({ page }) => {
  const createdAlerts: Array<{ csrf: string | undefined; body: unknown }> = [];
  const cancelledIds: string[] = [];
  const createdRules: unknown[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-cb", email: "cb@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-cb", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: [{ id: 101, symbol: "XAUUSD", name: "Vàng", kind: "commodity", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 1, asset_id: "a-xau", is_live: false, last: "3732.57", day_change_pct: "0.45", flagged: true }] } });
    } else if (pathname === "/api/v1/price-alerts" && req.method() === "GET") {
      await route.fulfill({ json: { items: [{ id: 1, instrument_id: 101, symbol: "XAUUSD", source: "simulated", target_price: "3750.00", direction: "cross_up", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T08:00:00Z", updated_at: "2026-12-12T08:00:00Z" }] } });
    } else if (pathname === "/api/v1/price-alerts" && req.method() === "POST") {
      const body = req.postDataJSON();
      createdAlerts.push({ csrf: req.headers()["x-csrf-token"], body });
      await route.fulfill({ status: 201, json: { id: 2, instrument_id: 101, symbol: "XAUUSD", source: "simulated", target_price: "3800", direction: "cross_up", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T09:00:00Z", updated_at: "2026-12-12T09:00:00Z" } });
    } else if (/^\/api\/v1\/price-alerts\/\d+$/.test(pathname) && req.method() === "DELETE") {
      cancelledIds.push(pathname.split("/").pop() ?? "");
      await route.fulfill({ status: 204, body: "" });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({ json: { items: [{ id: 13, instrument_id: 101, symbol: "XAUUSD", source: "simulated", target_price: "3700.00", direction: "cross_up", status: "triggered", triggered_at: "2026-12-11T14:31:00Z", triggered_price: "3700.00", email_status: "failed", created_at: "2026-12-11T10:00:00Z", updated_at: "2026-12-11T14:31:00Z" }] } });
    } else if (pathname === "/api/v1/alert-rules" && req.method() === "GET") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/alert-rules" && req.method() === "POST") {
      const body = req.postDataJSON();
      createdRules.push(body);
      await route.fulfill({ status: 201, json: { id: "rule-1", ...(body as Record<string, unknown>) } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/canh-bao");
  await expect(page.getByRole("link", { name: "Kiểm tra cài đặt email", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  const drawer = page.getByRole("dialog", { name: "Tạo cảnh báo giá" });
  await drawer.getByLabel("Mức giá", { exact: true }).fill("3800");
  await drawer.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect.poll(() => createdAlerts.length).toBe(1);
  expect(createdAlerts[0]).toEqual({ csrf: "csrf-cb", body: { instrument_id: 101, target_price: "3800" } });

  await page.getByRole("button", { name: "Hủy", exact: true }).first().click();
  await expect.poll(() => cancelledIds.length).toBe(1);

  await page.getByRole("tab", { name: "Theo chỉ báo", exact: true }).click();
  await page.getByLabel("Cửa sổ SMA", { exact: true }).selectOption("200");
  await page.getByRole("button", { name: "Lưu quy tắc chỉ báo", exact: true }).click();
  await expect.poll(() => createdRules.length).toBe(1);
  expect(createdRules[0]).toMatchObject({ kind: "price_above_sma", window_days: 200, asset_id: "a-xau" });
});

test("bao-cao creates report, downloads done job, and rebuilds failed job with original period and format", async ({ page }) => {
  const createdReports: Array<{ csrf: string | undefined; body: unknown }> = [];
  const downloadedUrls: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-bc", email: "bc@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-bc", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-bc", name: "Danh mục BC", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" }] } });
    } else if (pathname === "/api/v1/portfolios/pf-bc/reports" && req.method() === "GET") {
      await route.fulfill({
        json: {
          items: [
            { id: "rep-done", portfolio_id: "pf-bc", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "done", file_sha256: "abc", created_at: "2026-12-01T00:00:00Z" },
            { id: "rep-fail", portfolio_id: "pf-bc", period_kind: "quarter", period_start: "2026-07-01", period_end: "2026-09-30", format: "xlsx", status: "failed", file_sha256: null, created_at: "2026-10-01T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-bc/reports/rep-done/file") {
      downloadedUrls.push(pathname);
      await route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.4" });
    } else if (pathname === "/api/v1/portfolios/pf-bc/reports" && req.method() === "POST") {
      const body = req.postDataJSON();
      createdReports.push({ csrf: req.headers()["x-csrf-token"], body });
      await route.fulfill({ status: 201, json: { id: "rep-new", portfolio_id: "pf-bc", ...(body as Record<string, unknown>), status: "queued", file_sha256: null, created_at: "2026-12-13T00:00:00Z" } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bao-cao");
  await page.getByRole("button", { name: "Tải về", exact: true }).click();
  await expect.poll(() => downloadedUrls.length).toBe(1);
  expect(downloadedUrls[0]).toBe("/api/v1/portfolios/pf-bc/reports/rep-done/file");

  await page.getByRole("button", { name: "Dựng lại", exact: true }).click();
  const drawer = page.getByRole("dialog", { name: "Tạo báo cáo" });
  await drawer.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  await expect.poll(() => createdReports.length).toBe(1);
  expect(createdReports[0]).toEqual({
    csrf: "csrf-bc",
    body: { period_kind: "quarter", period_start: "2026-07-01", period_end: "2026-09-30", format: "xlsx", include_ai_summary: false },
  });
});

test("bao-cao polls queued/running job to done, enables download, and ignores stale poll on portfolio switch", async ({ page }) => {
  let pollCount = 0;
  let pf1Jobs: Array<Record<string, unknown>> = [];
  let releaseOldPoll!: () => void;
  const oldPollHeld = new Promise<void>((resolve) => { releaseOldPoll = resolve; });
  const downloaded: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-poll", email: "poll@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-poll", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [
            { id: "pf-1", name: "PF One", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            { id: "pf-2", name: "PF Two", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-1/reports" && req.method() === "GET") {
      await route.fulfill({ json: { items: pf1Jobs } });
    } else if (pathname === "/api/v1/portfolios/pf-1/reports" && req.method() === "POST") {
      const created = { id: "job-new", portfolio_id: "pf-1", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "queued", file_sha256: null, created_at: "2026-12-13T00:00:00Z" };
      pf1Jobs = [created];
      await route.fulfill({ status: 201, json: created });
    } else if (pathname === "/api/v1/portfolios/pf-1/reports/job-new" && req.method() === "GET") {
      pollCount += 1;
      if (pollCount === 1) {
        const running = { id: "job-new", portfolio_id: "pf-1", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "running", file_sha256: null, created_at: "2026-12-13T00:00:00Z" };
        pf1Jobs = [running];
        await route.fulfill({ json: running });
      } else {
        const done = { id: "job-new", portfolio_id: "pf-1", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "done", file_sha256: "sha-new", created_at: "2026-12-13T00:00:00Z" };
        pf1Jobs = [done];
        await route.fulfill({ json: done });
      }
    } else if (pathname === "/api/v1/portfolios/pf-1/reports/job-new/file") {
      downloaded.push(pathname);
      await route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.4" });
    } else if (pathname === "/api/v1/portfolios/pf-2/reports" && req.method() === "GET") {
      await route.fulfill({
        json: { items: [{ id: "job-2", portfolio_id: "pf-2", period_kind: "year", period_start: "2026-01-01", period_end: "2026-12-31", format: "xlsx", status: "queued", file_sha256: null, created_at: "2026-12-13T00:00:00Z" }] },
      });
    } else if (pathname === "/api/v1/portfolios/pf-2/reports/job-2" && req.method() === "GET") {
      await oldPollHeld;
      await route.fulfill({
        json: { id: "job-2", portfolio_id: "pf-2", period_kind: "year", period_start: "2026-01-01", period_end: "2026-12-31", format: "xlsx", status: "done", file_sha256: "sha-2", created_at: "2026-12-13T00:00:00Z" },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bao-cao?p=pf-1");
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).first().click();
  await page.getByRole("dialog", { name: "Tạo báo cáo" }).getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  await expect(page.getByRole("button", { name: "Tải về", exact: true })).toBeVisible({ timeout: 5000 });
  await page.getByRole("button", { name: "Tải về", exact: true }).click();
  await expect.poll(() => downloaded.length).toBe(1);
  expect(downloaded[0]).toBe("/api/v1/portfolios/pf-1/reports/job-new/file");

  // Switch to pf-2, hold its poll, switch back to pf-1, release pf-2 poll -> pf-2 job must not leak into pf-1
  await page.evaluate(() => { window.location.hash = "#/bao-cao?p=pf-2"; });
  await expect(page.getByRole("cell", { name: "Báo cáo năm", exact: true })).toBeVisible();
  await page.evaluate(() => { window.location.hash = "#/bao-cao?p=pf-1"; });
  await expect(page.getByRole("cell", { name: "Báo cáo tháng", exact: true })).toBeVisible();
  releaseOldPoll();
  await page.waitForTimeout(150);
  await expect(page.getByRole("cell", { name: "Báo cáo năm", exact: true })).toHaveCount(0);
});

test("canh-bao keeps user price on SSE tick, ignores mismatched quote source, and links channel settings to Ho so", async ({ page }) => {
  await page.addInitScript(() => {
    class ControlledEventSource extends EventTarget {
      static CONNECTING = 0;
      static OPEN = 1;
      static CLOSED = 2;
      CONNECTING = 0;
      OPEN = 1;
      CLOSED = 2;
      readyState = 1;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor(_url: string | URL) {
        super();
        (window as unknown as { __iprmSse?: ControlledEventSource }).__iprmSse = this;
        setTimeout(() => {
          this.onopen?.(new Event("open"));
          this.dispatchEvent(new MessageEvent("status", { data: JSON.stringify({ mode: "live", state: "live", updated_at: Date.now() }) }));
        }, 0);
      }
      emitQuote(payload: Record<string, unknown>) {
        this.dispatchEvent(new MessageEvent("quote", { data: JSON.stringify(payload) }));
      }
      close() { this.readyState = 2; }
    }
    (window as unknown as { EventSource: typeof EventSource }).EventSource = ControlledEventSource as unknown as typeof EventSource;
  });

  const createdPayloads: Array<{ csrf: string | undefined; body: unknown }> = [];
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-sse", email: "sse@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-sse", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/profile") {
      await route.fulfill({ json: { notify_email: true, notify_in_app: false, assistant_enabled: false } });
    } else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") {
      await route.fulfill({
        json: {
          items: [
            { id: 102, symbol: "BTCUSDT", name: "Bitcoin", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 1, asset_id: "a-btc", is_live: true, last: "47000.00", day_change_pct: "0", flagged: true },
            { id: 103, symbol: "NVDA", name: "NVIDIA", kind: "stock", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 2, asset_id: "a-nvda", is_live: false, last: "128.00", day_change_pct: "0", flagged: false },
          ],
        },
      });
    } else if (pathname === "/api/v1/price-alerts" && req.method() === "GET") {
      await route.fulfill({
        json: {
          items: [
            { id: 2, instrument_id: 102, symbol: "BTCUSDT", source: "binance_spot", target_price: "50000.00", direction: "cross_up", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-12T08:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/price-alerts" && req.method() === "POST") {
      const body = req.postDataJSON();
      createdPayloads.push({ csrf: req.headers()["x-csrf-token"], body });
      await route.fulfill({ status: 201, json: { id: 9, instrument_id: 102, symbol: "BTCUSDT", source: "binance_spot", target_price: (body as { target_price: string }).target_price, direction: "cross_up", status: "active", triggered_at: null, triggered_price: null, email_status: null, created_at: "2026-12-13T00:00:00Z" } });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/alert-rules") {
      await route.fulfill({ json: { items: [] } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/canh-bao");
  const btcRow = page.locator("tbody tr", { hasText: "BTCUSDT" });
  // Before matching SSE tick, simulated/catalog source must not be used -> show —
  await expect(btcRow.locator("td").nth(2)).toHaveText("—");
  await expect(btcRow.locator("td").nth(3)).toHaveText("—");

  // Emit mismatched source (simulated) for instrument 102 -> still —
  await page.evaluate(() => {
    (window as unknown as { __iprmSse?: { emitQuote: (p: Record<string, unknown>) => void } }).__iprmSse?.emitQuote({
      id: 102, symbol: "BTCUSDT", price: "48000.00", ts: Date.now(), state: "simulated", source: "simulated", day_change_pct: "1.0",
    });
  });
  await page.waitForTimeout(50);
  await expect(btcRow.locator("td").nth(2)).toHaveText("—");

  // Emit tick for different instrument (103) -> still —
  await page.evaluate(() => {
    (window as unknown as { __iprmSse?: { emitQuote: (p: Record<string, unknown>) => void } }).__iprmSse?.emitQuote({
      id: 103, symbol: "NVDA", price: "130.00", ts: Date.now(), state: "live", source: "binance_spot", day_change_pct: "1.5",
    });
  });
  await page.waitForTimeout(50);
  await expect(btcRow.locator("td").nth(2)).toHaveText("—");

  // Emit matching binance_spot tick for instrument 102 -> updates price and distance
  await page.evaluate(() => {
    (window as unknown as { __iprmSse?: { emitQuote: (p: Record<string, unknown>) => void } }).__iprmSse?.emitQuote({
      id: 102, symbol: "BTCUSDT", price: "40000.00", ts: Date.now(), state: "live", source: "binance_spot", day_change_pct: "-2.0",
    });
  });
  await expect(btcRow.locator("td").nth(2)).toContainText("40.000,00");
  await expect(btcRow.locator("td").nth(3)).toContainText("+25,00%");

  // Open AlertDrawer, enter custom target price, emit another SSE tick -> target price preserved, hint updates
  await page.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  const drawer = page.getByRole("dialog", { name: "Tạo cảnh báo giá" });
  await expect(drawer.locator('input[type="checkbox"]')).toHaveCount(0);
  await expect(drawer.getByRole("link", { name: "Cài đặt thông báo", exact: true })).toBeVisible();

  const priceInput = drawer.getByLabel("Mức giá", { exact: true });
  await priceInput.fill("51234.5");
  await page.evaluate(() => {
    (window as unknown as { __iprmSse?: { emitQuote: (p: Record<string, unknown>) => void } }).__iprmSse?.emitQuote({
      id: 102, symbol: "BTCUSDT", price: "42000.00", ts: Date.now(), state: "live", source: "binance_spot", day_change_pct: "0.5",
    });
  });
  await expect(drawer).toContainText("42.000,00");
  await expect(priceInput).toHaveValue("51234.5");

  await drawer.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect.poll(() => createdPayloads.length).toBe(1);
  expect(createdPayloads[0]).toEqual({ csrf: "csrf-sse", body: { instrument_id: 102, target_price: "51234.5" } });

  // Open drawer again and click Cài đặt thông báo -> navigates to Hồ sơ
  await page.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await page.getByRole("dialog", { name: "Tạo cảnh báo giá" }).getByRole("link", { name: "Cài đặt thông báo", exact: true }).click();
  await expect(page).toHaveURL(/#\/ho-so$/);
});

test("bao-cao ignores late POST /reports response from pf-a after switching to pf-b", async ({ page }) => {
  let markAPostStarted!: () => void;
  const aPostStarted = new Promise<void>((resolve) => { markAPostStarted = resolve; });
  let releaseAPost!: () => void;
  const aPostHeld = new Promise<void>((resolve) => { releaseAPost = resolve; });
  const wrongPollRequests: string[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-late", email: "late@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-late", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") await route.fulfill({ json: { google: false } });
    else if (pathname === "/api/v1/notifications") await route.fulfill({ json: { items: [], unread_count: 0 } });
    else if (pathname === "/api/v1/instruments") await route.fulfill({ json: { items: [] } });
    else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({
        json: {
          items: [
            { id: "pf-a", name: "Danh mục A", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
            { id: "pf-b", name: "Danh mục B", description: null, base_currency: "VND", transaction_count: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-a/reports" && req.method() === "GET") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/portfolios/pf-a/reports" && req.method() === "POST") {
      markAPostStarted();
      await aPostHeld;
      await route.fulfill({
        status: 201,
        json: { id: "job-from-a", portfolio_id: "pf-a", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "queued", file_sha256: null, created_at: "2026-12-13T00:00:00Z" },
      });
    } else if (pathname === "/api/v1/portfolios/pf-b/reports" && req.method() === "GET") {
      await route.fulfill({
        json: {
          items: [
            { id: "job-b-1", portfolio_id: "pf-b", period_kind: "quarter", period_start: "2026-10-01", period_end: "2026-12-31", format: "xlsx", status: "done", file_sha256: "sha-b", created_at: "2026-12-12T00:00:00Z" },
          ],
        },
      });
    } else if (pathname === "/api/v1/portfolios/pf-b/reports/job-from-a") {
      wrongPollRequests.push(pathname);
      await route.fulfill({ status: 404, json: { error: { code: "not_found", message: "Not found" } } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bao-cao?p=pf-a");
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).first().click();
  await page.getByRole("dialog", { name: "Tạo báo cáo" }).getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  await aPostStarted;
  await page.getByRole("dialog", { name: "Tạo báo cáo" }).getByRole("button", { name: "Đóng", exact: true }).click();

  await page.evaluate(() => { window.location.hash = "#/bao-cao?p=pf-b"; });
  await expect(page.getByRole("cell", { name: "Báo cáo quý", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "01/10/2026 – 31/12/2026", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).first().click();
  const drawerB = page.getByRole("dialog", { name: "Tạo báo cáo" });
  await expect(drawerB).toBeVisible();

  const aPostFinished = page.waitForResponse((res) =>
    res.url().includes("/api/v1/portfolios/pf-a/reports") && res.request().method() === "POST",
  );
  releaseAPost();
  await aPostFinished;
  await page.waitForTimeout(900);

  await expect(drawerB).toBeVisible();
  await expect(page.getByRole("cell", { name: "Báo cáo quý", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Báo cáo tháng", exact: true })).toHaveCount(0);
  await expect(page.locator(".toasts .toast")).toHaveCount(0);
  expect(wrongPollRequests).toEqual([]);
});
