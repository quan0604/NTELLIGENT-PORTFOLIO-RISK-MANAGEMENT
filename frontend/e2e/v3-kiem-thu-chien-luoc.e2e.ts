import { expect, test } from "@playwright/test";

// Deterministic series crafted so "Cắt MA 20/50" produces closed & open trades cleanly:
// - Bars 0..49: flat 3000.00 (SMA20 = 3000, SMA50 = 3000)
// - Bars 50..69: rise steeply (+10/bar -> 3010..3200, SMA20 > SMA50 -> crossover entry!)
// - Bars 70..109: drop (-10/bar -> 3190..2800, SMA20 < SMA50 -> crossunder close!)
// - Bars 110..139: rally (+25/bar -> 2825..3550, SMA20 > SMA50 -> opens 2nd trade that stays "Đang mở"!)
function buildStrategyBars() {
  const closes: number[] = [];
  for (let i = 0; i < 50; i += 1) closes.push(3000);
  for (let i = 1; i <= 20; i += 1) closes.push(3000 + i * 10);
  for (let i = 1; i <= 40; i += 1) closes.push(3200 - i * 10);
  for (let i = 1; i <= 30; i += 1) closes.push(2800 + i * 25);

  return closes.map((c, idx) => ({
    open_time: 1_765_500_000 + idx * 300,
    open: c.toFixed(2),
    high: (c + 3).toFixed(2),
    low: (c - 3).toFixed(2),
    close: c.toFixed(2),
    volume: "500",
    source: "simulated",
  }));
}

const BARS_XAU = buildStrategyBars();

// Flat bars for BTCUSDT -> 0 crossovers -> 0 closed trades, profitFactor "—"
const BARS_BTC_FLAT = Array.from({ length: 65 }, (_, idx) => ({
  open_time: 1_765_500_000 + idx * 300,
  open: "47000.00",
  high: "47050.00",
  low: "46950.00",
  close: "47000.00",
  volume: "200",
  source: "binance_spot",
}));

const INSTRUMENTS = [
  {
    id: 5,
    symbol: "XAUUSD",
    name: "Vàng / Đô la Mỹ",
    kind: "commodity",
    source: "simulated",
    quote_currency: "USD",
    price_decimals: 2,
    sort_order: 1,
    asset_id: null,
    is_live: false,
    last: "3050.00",
    day_change_pct: "0.80",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 3000 + idx * 2),
  },
  {
    id: 1,
    symbol: "BTCUSDT",
    name: "Bitcoin / Tether",
    kind: "crypto",
    source: "binance_spot",
    quote_currency: "USDT",
    price_decimals: 2,
    sort_order: 2,
    asset_id: null,
    is_live: true,
    last: "47000.00",
    day_change_pct: "0.00",
    flagged: true,
    spark: Array.from({ length: 24 }, () => 47000),
  },
];

test("strategy tester computes metrics from RunResult, opens Cắt MA 20/50 from empty state, and updates cleanly across zoom/pane/symbol/script switches", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-bt", email: "bt@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-bt", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/instruments/1/candles") {
      await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: BARS_BTC_FLAT } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Open Dock and switch to Kiểm thử chiến lược -> empty state with CTA "Mở mẫu Cắt MA 20/50"
  await page.getByRole("button", { name: "Script", exact: true }).click();
  await page.getByRole("tab", { name: "Kiểm thử chiến lược", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Chưa có chiến lược trên biểu đồ", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Mở mẫu Cắt MA 20/50", exact: true }).click();
  await expect(page.getByRole("tab", { name: "Trình soạn script", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#tplSel")).toHaveValue("ma");

  // Run strategy and switch back to Strategy Tester
  await page.locator("[data-script-run]").click();
  await page.getByRole("tab", { name: "Kiểm thử chiến lược", exact: true }).click();

  // 5 metric cards, SVG equity curve, disclaimer, and newest-first trade table
  const tester = page.locator(".tester");
  await expect(tester).toBeVisible();
  await expect(tester.locator(".tm")).toHaveCount(5);
  await expect(tester.getByText("Lợi nhuận ròng", { exact: true })).toBeVisible();
  await expect(tester.getByText("Số lệnh đã đóng", { exact: true })).toBeVisible();
  await expect(tester.getByText("Tỷ lệ thắng", { exact: true })).toBeVisible();
  await expect(tester.getByText("Hệ số lợi nhuận", { exact: true })).toBeVisible();
  await expect(tester.getByText("Sụt giảm lớn nhất", { exact: true })).toBeVisible();
  await expect(tester.getByRole("img", { name: "Đường vốn của chiến lược", exact: true })).toBeVisible();
  await expect(tester).toContainText("Vốn giả định 10.000 USD, vào toàn bộ vốn, không tính phí.");

  const rows = tester.locator("tbody tr");
  await expect(rows).toHaveCount(2);
  // Newest row (#2) is open ("Đang mở"), oldest row (#1) is closed
  await expect(rows.nth(0)).toContainText("2");
  await expect(rows.nth(0)).toContainText("Đang mở");
  await expect(rows.nth(1)).toContainText("1");

  // Zoom/pan and toggle MACD subpane on canvas without crashing or corrupting tester
  const cv = page.locator("#cv");
  await cv.focus();
  await page.keyboard.press("+");
  await page.keyboard.press("ArrowLeft");
  await page.locator("[data-act='inds']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /MACD/ }).click();
  await page.keyboard.press("Escape");
  await expect(tester.locator(".tm")).toHaveCount(5);

  // Switch symbol to BTCUSDT (flat series -> 0 trades, Hệ số lợi nhuận = "—")
  await page.locator(".ws-side").getByText("BTCUSDT", { exact: true }).first().click();
  await expect(page.getByRole("button", { name: "Đổi mã, đang xem BTCUSDT", exact: true })).toBeVisible();
  await expect(tester).toContainText("Chưa có lệnh nào trong vùng dữ liệu này.");
  const pfCard = tester.locator(".tm").filter({ hasText: "Hệ số lợi nhuận" });
  await expect(pfCard.locator("b")).toHaveText("—");

  // Run an indicator (EMA 9 và 21, not a strategy) -> StrategyTester returns to empty state
  await page.getByRole("tab", { name: "Trình soạn script", exact: true }).click();
  await page.locator("#tplSel").selectOption("ema");
  await page.locator("[data-script-run]").click();
  await page.getByRole("tab", { name: "Kiểm thử chiến lược", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Chưa có chiến lược trên biểu đồ", exact: true })).toBeVisible();
});
