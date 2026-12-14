import { expect, test } from "@playwright/test";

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
    asset_id: 1,
    is_live: false,
    last: "3040.00",
    day_change_pct: "0.45",
    flagged: true,
    spark: [3020, 3030, 3040],
  },
  {
    id: 1,
    symbol: "BTCUSDT",
    name: "Bitcoin / Tether",
    kind: "crypto",
    source: "simulated",
    quote_currency: "USD",
    price_decimals: 2,
    sort_order: 2,
    asset_id: null,
    is_live: false,
    last: "85000.00",
    day_change_pct: "-1.10",
    flagged: false,
    spark: [85500, 85200, 85000],
  },
];

const STATS_BY_ID: Record<number, unknown> = {
  5: {
    instrument_id: 5,
    symbol: "XAUUSD",
    day_low: "3018.00",
    day_high: "3045.00",
    low_52w: "2600.00",
    high_52w: "3060.00",
    volume: "125400",
    performance: { "1w": "1.25", "1m": "3.40", "3m": "7.80", "6m": "12.10", ytd: "15.40", "1y": "21.20" },
    is_simulated: true,
  },
  1: {
    instrument_id: 1,
    symbol: "BTCUSDT",
    day_low: "84200.00",
    day_high: "86100.00",
    low_52w: "52000.00",
    high_52w: "98000.00",
    volume: "42000",
    performance: { "1w": "-2.10", "1m": "4.50", "3m": "10.00", "6m": "18.00", ytd: "25.00", "1y": "40.00" },
    is_simulated: true,
  },
};

test("switches all 4 tabs via keyboard keeping focus, hides What-If when asset_id is null, and hides AI summary when absent", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const whatIfCalls: unknown[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const { pathname } = url;
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-ana-1", email: "ana@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-ana", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục chính", base_currency: "USD", is_default: true }] } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/stats")) {
      const id = Number(pathname.split("/")[4]);
      await route.fulfill({ json: STATS_BY_ID[id] });
    } else if (pathname.endsWith("/technicals")) {
      const interval = url.searchParams.get("interval") ?? "day";
      await route.fulfill({
        json: {
          asset_id: "5",
          interval,
          as_of: "2026-12-12",
          indicators: [
            { key: "rsi14", label: "RSI (14)", group: "oscillator", value: "58.40", vote: "neutral" },
            { key: "sma20", label: "SMA 20", group: "moving_average", value: "3012.50", vote: "up" },
          ],
          oscillators: { up: 1, neutral: 2, down: 1, label: "Trung tính" },
          moving_averages: { up: 6, neutral: 2, down: 2, label: "Nghiêng tăng" },
          overall: { up: 7, neutral: 4, down: 3, label: "Nghiêng tăng" },
          up_volume_share: "55.0",
          is_simulated: true,
        },
      });
    } else if (pathname.endsWith("/seasonality")) {
      const years = Number(url.searchParams.get("years") ?? "3");
      const yrList = Array.from({ length: years }, (_, idx) => ({
        year: 2026 - (years - 1 - idx),
        points: [{ date: "2026-01-02", percent: "1.20" }],
        monthly: ["1.20", "-0.50", "2.10", "0.80", "-1.10", "1.40", "2.30", "0.90", "-0.40", "1.80", "2.50", "1.10"],
      }));
      await route.fulfill({
        json: {
          asset_id: "5",
          years: yrList,
          positive: Array.from({ length: 12 }, (_, m) => ({ month: m + 1, positive: 2, total: years })),
          is_simulated: true,
        },
      });
    } else if (pathname.endsWith("/news")) {
      await route.fulfill({
        json: {
          items: [
            {
              id: "n1",
              title: "Dòng tiền vào hàng hóa tăng tuần thứ ba liên tiếp",
              source: "IPRM Wire (Mô phỏng)",
              published_at: "2026-12-14T09:00:00Z",
              excerpt: "Thanh khoản phiên Á cải thiện.",
              is_simulated: true,
            },
          ],
        },
      });
    } else if (pathname.endsWith("/what-if")) {
      whatIfCalls.push(req.postDataJSON());
      await route.fulfill({
        json: {
          before: { cash: "10000", nav: "25000", top_weight: "0.35" },
          after: { cash: "6960", nav: "25000", top_weight: "0.42" },
        },
      });
    } else {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    }
  });

  await page.goto("/#/phan-tich?s=XAUUSD");
  await expect(page.getByRole("heading", { name: "XAUUSD" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Hiệu suất" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Thử trước khi mua" })).toBeVisible();

  // What-If submit works when asset_id is present
  await page.getByRole("button", { name: "Xem thử", exact: true }).click();
  await expect.poll(() => whatIfCalls.length).toBe(1);

  // Switch all 4 tabs via ArrowRight & ArrowLeft, keeping focus on active tab
  const tabTq = page.getByRole("tab", { name: "Tổng quan", exact: true });
  await tabTq.focus();
  await expect(tabTq).toBeFocused();

  await page.keyboard.press("ArrowRight");
  const tabKt = page.getByRole("tab", { name: "Kỹ thuật", exact: true });
  await expect(tabKt).toHaveAttribute("aria-selected", "true");
  await expect(tabKt).toBeFocused();
  await expect(page.getByRole("img", { name: "Dao động: Trung tính" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "RSI (14)" })).toBeVisible();

  await page.keyboard.press("ArrowRight");
  const tabMv = page.getByRole("tab", { name: "Mùa vụ", exact: true });
  await expect(tabMv).toHaveAttribute("aria-selected", "true");
  await expect(tabMv).toBeFocused();
  await expect(page.getByRole("columnheader", { name: "Năm" })).toBeVisible();

  await page.keyboard.press("ArrowRight");
  const tabTt = page.getByRole("tab", { name: "Tin tức", exact: true });
  await expect(tabTt).toHaveAttribute("aria-selected", "true");
  await expect(tabTt).toBeFocused();
  await expect(page.getByRole("heading", { name: "Dòng tiền vào hàng hóa tăng tuần thứ ba liên tiếp" })).toBeVisible();
  // No AI summary_text -> .aisum must be hidden
  await expect(page.locator(".aisum")).toHaveCount(0);

  await page.keyboard.press("ArrowLeft");
  await expect(tabMv).toHaveAttribute("aria-selected", "true");
  await expect(tabMv).toBeFocused();

  // Navigate to BTCUSDT (asset_id: null) -> What-If card hidden
  await page.goto("/#/phan-tich?s=BTCUSDT");
  await expect(page.getByRole("heading", { name: "BTCUSDT" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Thử trước khi mua" })).toHaveCount(0);
});
