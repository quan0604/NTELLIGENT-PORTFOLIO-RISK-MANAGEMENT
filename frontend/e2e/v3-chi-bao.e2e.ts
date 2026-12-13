import { expect, test } from "@playwright/test";

const BARS_XAU = Array.from({ length: 60 }, (_, i) => {
  const base = 3000 + Math.sin(i * 0.25) * 20 + i * 0.5;
  return {
    open_time: 1_765_500_000 + i * 300,
    open: base.toFixed(2),
    high: (base + 5).toFixed(2),
    low: (base - 4).toFixed(2),
    close: (base + 2).toFixed(2),
    volume: "1200",
    source: "simulated",
  };
});

const BARS_BTC = Array.from({ length: 60 }, (_, i) => {
  const base = 47000 + Math.cos(i * 0.25) * 300 + i * 10;
  return {
    open_time: 1_765_500_000 + i * 300,
    open: base.toFixed(2),
    high: (base + 80).toFixed(2),
    low: (base - 60).toFixed(2),
    close: (base + 25).toFixed(2),
    volume: "450",
    source: "binance_spot",
  };
});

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
    last: "3032.50",
    day_change_pct: "0.45",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 3020 + idx * 0.5),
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
    last: "47305.72",
    day_change_pct: "-1.38",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 47000 + idx * 15),
  },
];

test("indicator menu, max 2 subpanes, legend removal, keyboard flow, reload, and per-user/symbol isolation", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  let currentUser = "u-ind-a";

  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: {
            id: currentUser,
            email: `${currentUser}@example.test`,
            display_name: currentUser === "u-ind-a" ? "User A" : "User B",
            role: "user",
          },
          csrf_token: `csrf-${currentUser}`,
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/instruments/1/candles") {
      await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: BARS_BTC } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Mặc định có SMA 20, SMA 50, RSI 14
  const legend = page.locator("#indLegend");
  await expect(legend).toContainText("SMA 20");
  await expect(legend).toContainText("SMA 50");
  await expect(legend).toContainText("RSI 14");
  const indBtn = page.locator("[data-act='inds']");
  await expect(indBtn.locator(".count-badge")).toHaveText("3");

  // Mở menu Chỉ báo và thêm MACD (khung phụ thứ 2)
  await indBtn.click();
  const flyout = page.locator("#flyout");
  await expect(flyout).toHaveClass(/open/);
  await page.getByPlaceholder("Tìm chỉ báo…").fill("MACD");
  await flyout.getByRole("menuitem", { name: /MACD/ }).click();
  await expect(legend).toContainText("MACD (12, 26, 9)");
  await expect(indBtn.locator(".count-badge")).toHaveText("4");

  // Thử thêm khung phụ thứ 3 (Stochastic) -> hiện toast cảnh báo và giữ nguyên lựa chọn
  await page.getByPlaceholder("Tìm chỉ báo…").fill("Stochastic");
  await flyout.getByRole("menuitem", { name: /Stochastic/ }).click();
  await expect(page.getByText("Đã đủ 2 khung riêng")).toBeVisible();
  await expect(legend).not.toContainText("Stochastic");
  await expect(indBtn.locator(".count-badge")).toHaveText("4");

  // Đóng menu bằng Esc -> focus quay về nút Chỉ báo
  await page.keyboard.press("Escape");
  await expect(flyout).not.toHaveClass(/open/);
  await expect(indBtn).toBeFocused();

  // Gỡ RSI 14 bằng nút trên legend (bàn phím: focus + Enter)
  const rmRsiBtn = legend.getByRole("button", { name: "Gỡ RSI 14", exact: true });
  await rmRsiBtn.focus();
  await page.keyboard.press("Enter");
  await expect(legend).not.toContainText("RSI 14");
  await expect(indBtn.locator(".count-badge")).toHaveText("3");

  // Tải lại trang -> giữ nguyên SMA 20, SMA 50, MACD (không có RSI 14)
  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();
  await expect(legend).toContainText("SMA 20");
  await expect(legend).toContainText("SMA 50");
  await expect(legend).toContainText("MACD (12, 26, 9)");
  await expect(legend).not.toContainText("RSI 14");

  // Đổi mã -> dùng đúng chuỗi BTCUSDT
  await page.locator(".wl-row").filter({ hasText: "BTCUSDT" }).first().click();
  await expect(page.locator("#legend")).toContainText("BTCUSDT");

  // Đổi tài khoản (tải lại phiên mới như đăng nhập user B) -> user B có bộ mặc định riêng (SMA 20, SMA 50, RSI 14), không dính MACD của user A
  currentUser = "u-ind-b";
  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();
  await expect(legend).toContainText("RSI 14");
  await expect(legend).not.toContainText("MACD (12, 26, 9)");
});
