import { expect, test, type Page } from "@playwright/test";

const BARS_XAU = Array.from({ length: 40 }, (_, i) => {
  const base = 3000 + i * 1.5;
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
    last: "3060.50",
    day_change_pct: "0.45",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 3020 + idx * 1.5),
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

interface AlertFixtureState {
  active: Array<{
    id: number;
    instrument_id: number;
    symbol: string;
    source: string;
    direction: "cross_up" | "cross_down";
    status: "active" | "triggered" | "cancelled";
    target_price: string;
    created_at: string;
    triggered_at: string | null;
    triggered_price: string | null;
    email_status: "pending" | "sent" | "failed" | "skipped" | null;
  }>;
  log: Array<{
    id: number;
    instrument_id: number;
    symbol: string;
    source: string;
    direction: "cross_up" | "cross_down";
    status: "active" | "triggered" | "cancelled";
    target_price: string;
    created_at: string;
    triggered_at: string | null;
    triggered_price: string | null;
    email_status: "pending" | "sent" | "failed" | "skipped" | null;
  }>;
  csrfHeaders: string[];
}

async function installChartAlertFixtures(page: Page, state: AlertFixtureState): Promise<void> {
  let nextId = 100;
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname, searchParams } = new URL(req.url());
    const method = req.method();

    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: { id: "u-alert-e2e", email: "lananh@example.test", display_name: "Lan Anh", role: "user" },
          csrf_token: "csrf-chart-41",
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
      await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/price-alerts" && method === "GET") {
      const status = searchParams.get("status");
      const items = status === "active" ? state.active : [...state.active, ...state.log];
      await route.fulfill({ json: { items } });
    } else if (pathname === "/api/v1/price-alerts" && method === "POST") {
      const csrf = req.headers()["x-csrf-token"] ?? "";
      state.csrfHeaders.push(csrf);
      const body = req.postDataJSON() as { instrument_id: number; target_price: string };
      const inst = INSTRUMENTS.find((i) => i.id === body.instrument_id) ?? INSTRUMENTS[0];
      const created = {
        id: nextId++,
        instrument_id: inst.id,
        symbol: inst.symbol,
        source: inst.source,
        direction: Number(body.target_price) >= Number(inst.last) ? ("cross_up" as const) : ("cross_down" as const),
        status: "active" as const,
        target_price: body.target_price,
        created_at: "2026-12-12T10:00:00Z",
        triggered_at: null,
        triggered_price: null,
        email_status: null,
      };
      state.active = [created, ...state.active];
      await route.fulfill({ status: 201, json: created });
    } else if (pathname.startsWith("/api/v1/price-alerts/") && method === "DELETE") {
      const csrf = req.headers()["x-csrf-token"] ?? "";
      state.csrfHeaders.push(csrf);
      const id = Number(pathname.split("/").pop());
      state.active = state.active.filter((a) => a.id !== id);
      await route.fulfill({ status: 204, body: "" });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({ json: { items: state.log } });
    } else if (pathname === "/api/v1/economic-events") {
      await route.fulfill({ json: { items: [] } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [] } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
}

test("chart context menu, Alt+A keyboard flow, alert creation/cancellation with CSRF, and triggered log polling", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const state: AlertFixtureState = {
    active: [],
    log: [],
    csrfHeaders: [],
  };
  await installChartAlertFixtures(page, state);

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await page.locator('button[data-sec="al"]').click();
  const canvas = page.locator("#cv");
  await expect(canvas).toBeVisible();

  // Mở menu chuột phải trên biểu đồ -> 4 mục, giá khác 0
  const box = await canvas.boundingBox();
  expect(box).not.toBeNull();
  await page.mouse.click(box!.x + box!.width * 0.4, box!.y + box!.height * 0.3, { button: "right" });

  const menu = page.locator("#ctx");
  await expect(menu).toBeVisible();
  const menuItems = menu.getByRole("menuitem");
  await expect(menuItems).toHaveCount(4);
  const firstItemText = await menuItems.first().innerText();
  expect(firstItemText).toContain("Thêm cảnh báo tại");
  expect(firstItemText).not.toContain("tại 0,00");
  await expect(menuItems.nth(1)).toContainText("Hỏi trợ lý về XAUUSD");
  await expect(menuItems.nth(2)).toContainText("Vẽ đường ngang tại");
  await expect(menuItems.nth(3)).toContainText("Đưa biểu đồ về mặc định");

  // Điều hướng bàn phím trong menu và Esc đóng menu
  await page.keyboard.press("ArrowDown");
  await expect(menuItems.nth(1)).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).not.toHaveClass(/open/);
  await expect(canvas).toBeFocused();

  // Alt+A mở ngăn kéo tạo cảnh báo với giá gợi ý (không phải 0 và không phải 1.004 mặc định cũ)
  await page.keyboard.press("Alt+a");
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  const priceInput = drawer.locator("#a2");
  await expect(priceInput).not.toHaveValue("");
  const suggestedValue = await priceInput.inputValue();
  expect(Number(suggestedValue)).toBeGreaterThan(2900);

  await priceInput.fill("3075.50");
  await drawer.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect(drawer).toBeHidden();

  expect(state.csrfHeaders).toContain("csrf-chart-41");
  await expect(page.getByText("Đã thêm cảnh báo XAUUSD tại 3.075,50")).toBeVisible();
  await expect(page.locator(".al-row").filter({ hasText: "3.075,50" })).toBeVisible();

  // Giả lập server kích hoạt cảnh báo trong lần poll 10 giây tiếp theo -> chỉ hiện 1 toast chạm giá và cập nhật nhật ký
  state.active = [];
  state.log = [
    {
      id: 100,
      instrument_id: 5,
      symbol: "XAUUSD",
      source: "simulated",
      direction: "cross_up",
      status: "triggered",
      target_price: "3075.50",
      created_at: "2026-12-12T10:00:00Z",
      triggered_at: "2026-12-12T10:00:10Z",
      triggered_price: "3076.10",
      email_status: "sent",
    },
  ];
  await expect(page.getByText("XAUUSD chạm 3.076,10", { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(page.locator(".al-row").filter({ hasText: "Đã gửi email" })).toBeVisible();

  // Tạo cảnh báo mới từ nút "Đặt cảnh báo Alt A" rồi hủy từ cột phải
  await page.getByRole("button", { name: /Đặt cảnh báo/ }).click();
  await expect(drawer).toBeVisible();
  await drawer.locator("#a2").fill("3090.00");
  await drawer.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect(drawer).toBeHidden();

  const cancelBtn = page.getByRole("button", { name: "Hủy cảnh báo XAUUSD tại 3.090,00" });
  await expect(cancelBtn).toBeVisible();
  await cancelBtn.click();
  await expect(page.getByText("Đã hủy cảnh báo XAUUSD")).toBeVisible();
  await expect(cancelBtn).toHaveCount(0);
});

test("stale refresh cannot resurrect cancelled alert or delete created alert, and pending AlertDrawer submit from user A does not affect user B", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  let currentUser = "u-a";
  let getCount = 0;
  let holdSecondGet = false;
  let heldGetStarted = false;
  let releaseHeldGetAlerts: (() => void) | null = null;
  let holdPostAlert = false;
  let heldPostStarted = false;
  let heldPostCsrf = "";
  let heldPostTarget = "";
  let releaseHeldPostAlert: (() => void) | null = null;

  const activeByUser: Record<string, AlertFixtureState["active"]> = {
    "u-a": [
      {
        id: 201,
        instrument_id: 5,
        symbol: "XAUUSD",
        source: "simulated",
        direction: "cross_up",
        status: "active",
        target_price: "3080.00",
        created_at: "2026-12-12T09:00:00Z",
        triggered_at: null,
        triggered_price: null,
        email_status: null,
      },
    ],
    "u-b": [],
  };

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname, searchParams } = new URL(req.url());
    const method = req.method();

    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: {
            id: currentUser,
            email: currentUser === "u-a" ? "a@example.test" : "b@example.test",
            display_name: currentUser === "u-a" ? "User A" : "User B",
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
    } else if (pathname === "/api/v1/price-alerts" && method === "GET") {
      const status = searchParams.get("status");
      getCount += 1;
      const snapshot = [...(activeByUser[currentUser] ?? [])];
      if (holdSecondGet) {
        holdSecondGet = false;
        heldGetStarted = true;
        await new Promise<void>((resolve) => {
          releaseHeldGetAlerts = resolve;
        });
      }
      await route.fulfill({ json: { items: status === "active" ? snapshot : snapshot } });
    } else if (pathname === "/api/v1/price-alerts" && method === "POST") {
      const body = req.postDataJSON() as { instrument_id: number; target_price: string };
      if (holdPostAlert) {
        holdPostAlert = false;
        heldPostStarted = true;
        heldPostCsrf = req.headers()["x-csrf-token"] ?? "";
        heldPostTarget = body.target_price;
        await new Promise<void>((resolve) => {
          releaseHeldPostAlert = resolve;
        });
      }
      const created = {
        id: heldPostStarted ? 999 : 202,
        instrument_id: body.instrument_id,
        symbol: "XAUUSD",
        source: "simulated",
        direction: "cross_up" as const,
        status: "active" as const,
        target_price: body.target_price,
        created_at: "2026-12-12T10:00:00Z",
        triggered_at: null,
        triggered_price: null,
        email_status: null,
      };
      activeByUser[currentUser] = [created, ...(activeByUser[currentUser] ?? [])];
      await route.fulfill({ status: 201, json: created });
    } else if (pathname.startsWith("/api/v1/price-alerts/") && method === "DELETE") {
      const id = Number(pathname.split("/").pop());
      activeByUser[currentUser] = (activeByUser[currentUser] ?? []).filter((a) => a.id !== id);
      await route.fulfill({ status: 204, body: "" });
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({ json: { items: [] } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await page.locator('button[data-sec="al"]').click();
  await expect(page.locator(".al-row").filter({ hasText: "3.080,00" })).toBeVisible();
  expect(getCount).toBeGreaterThanOrEqual(1);

  // Kích hoạt GET cũ (lượt poll 10s tiếp theo) và chờ tới khi GET cũ thực sự đang bị giữ
  holdSecondGet = true;
  await expect.poll(() => heldGetStarted, { timeout: 15_000 }).toBe(true);
  expect(releaseHeldGetAlerts).not.toBeNull();

  // Trong lúc GET cũ đang bị giữ: hủy alert 201 VÀ tạo alert 202
  await page.getByRole("button", { name: "Hủy cảnh báo XAUUSD tại 3.080,00" }).click();
  await expect(page.getByText("Đã hủy cảnh báo XAUUSD")).toBeVisible();
  await expect(page.locator(".al-row").filter({ hasText: "3.080,00" })).toHaveCount(0);

  await page.getByRole("button", { name: /Đặt cảnh báo/ }).click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  await drawer.locator("#a2").fill("3085.00");
  await drawer.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect(drawer).toBeHidden();
  await expect(page.locator(".al-row").filter({ hasText: "3.085,00" })).toBeVisible();

  // Nhả GET cũ (bị AbortController hủy phía trình duyệt) -> state mới [202] không bị ghi đè, 201 không hồi sinh
  releaseHeldGetAlerts!();
  await expect(page.locator(".al-row").filter({ hasText: "3.080,00" })).toHaveCount(0);
  await expect(page.locator(".al-row").filter({ hasText: "3.085,00" })).toBeVisible();

  // Tài khoản A submit AlertDrawer bị giữ -> xác nhận POST A đã bắt đầu -> chuyển sang tài khoản B và mở drawer B -> nhả POST A
  await page.getByRole("button", { name: /Đặt cảnh báo/ }).click();
  await expect(drawer).toBeVisible();
  await drawer.locator("#a2").fill("3095.00");
  holdPostAlert = true;
  await drawer.getByRole("button", { name: "Tạo cảnh báo", exact: true }).click();
  await expect.poll(() => heldPostStarted, { timeout: 5_000 }).toBe(true);
  expect(heldPostCsrf).toBe("csrf-u-a");
  expect(heldPostTarget).toBe("3095");
  expect(releaseHeldPostAlert).not.toBeNull();

  currentUser = "u-b";
  await page.goto("/#/ho-so");
  await expect(page.getByText("b@example.test")).toBeVisible();
  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await page.getByRole("button", { name: /Đặt cảnh báo/ }).click();
  await expect(page.getByRole("dialog")).toBeVisible();

  releaseHeldPostAlert!();
  // Drawer của B vẫn mở, không có toast của A và danh sách của B không có 3.095,00
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByText("Đã thêm cảnh báo XAUUSD tại 3.095,00")).toHaveCount(0);
  await expect(page.locator(".al-row").filter({ hasText: "3.095,00" })).toHaveCount(0);
});

test("quote crossing refresh (proven before 10s poll timer, ignoring wrong symbol/source/stale/down) is invalidated when leaving chart page", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.clock.install({ time: new Date("2026-12-13T10:00:00Z") });
  await page.clock.pauseAt(new Date("2026-12-13T10:00:00Z"));

  let initialAlertsDone = false;
  let initialCandlesDone = false;
  let getCount = 0;
  let streamConn = 0;
  let holdNextGet = false;
  let heldCrossingGetStarted = false;
  let releaseCrossingGet: (() => void) | null = null;

  let activeAlerts: AlertFixtureState["active"] = [
    {
      id: 301,
      instrument_id: 5,
      symbol: "XAUUSD",
      source: "simulated",
      direction: "cross_up",
      status: "active",
      target_price: "3080.00",
      created_at: "2026-12-12T09:00:00Z",
      triggered_at: null,
      triggered_price: null,
      email_status: null,
    },
  ];
  let triggeredLog: AlertFixtureState["log"] = [];

  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: { id: "u-cross", email: "cross@example.test", display_name: "Lan Anh", role: "user" },
          csrf_token: "csrf-cross",
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
      initialCandlesDone = true;
    } else if (pathname === "/api/v1/price-alerts") {
      getCount += 1;
      if (holdNextGet) {
        holdNextGet = false;
        heldCrossingGetStarted = true;
        await new Promise<void>((resolve) => {
          releaseCrossingGet = resolve;
        });
      }
      await route.fulfill({ json: { items: activeAlerts } });
      if (getCount === 1) initialAlertsDone = true;
    } else if (pathname === "/api/v1/price-alerts/log") {
      await route.fulfill({ json: { items: triggeredLog } });
    } else if (pathname === "/api/v1/stream") {
      streamConn += 1;
      const events: Array<Record<string, unknown>> = [];
      if (streamConn === 1) {
        // Mốc giá trước khi cắt (đúng mã, đúng nguồn, trạng thái simulated)
        events.push({ id: 5, symbol: "XAUUSD", source: "simulated", price: "3075.00", day_change_pct: "0.50", state: "simulated", ts: 1765530000 });
      } else if (streamConn === 2) {
        // Quote sai mã, sai nguồn, stale và down -> không được phát refresh
        events.push({ id: 1, symbol: "BTCUSDT", source: "binance_spot", price: "99999.00", day_change_pct: "1.00", state: "live", ts: 1765530001 });
        events.push({ id: 5, symbol: "XAUUSD", source: "binance_spot", price: "3085.00", day_change_pct: "0.90", state: "live", ts: 1765530002 });
        events.push({ id: 5, symbol: "XAUUSD", source: "simulated", price: "3085.00", day_change_pct: "0.90", state: "stale", ts: 1765530003 });
        events.push({ id: 5, symbol: "XAUUSD", source: "simulated", price: "3085.00", day_change_pct: "0.90", state: "down", ts: 1765530004 });
      } else if (streamConn === 3) {
        // Quote hợp lệ cắt qua mức 3080.00 -> phải phát GET ngay trước khi timer 10s chạy
        events.push({ id: 5, symbol: "XAUUSD", source: "simulated", price: "3085.00", day_change_pct: "0.90", state: "simulated", ts: 1765530005 });
      }
      const sseBody = events.map((ev) => `event: quote\ndata: ${JSON.stringify(ev)}\n\n`).join("");
      await route.fulfill({
        status: 200,
        contentType: "text/event-stream",
        body: sseBody,
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  // 1. Tải xong lịch sử và cảnh báo active ban đầu (t = 0s)
  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  const clockStart = await page.evaluate(() => Date.now());
  await expect.poll(() => initialAlertsDone && initialCandlesDone && streamConn >= 1, { timeout: 10_000 }).toBe(true);
  await expect(page.locator(".al-row").filter({ hasText: "3.080,00" })).toBeVisible();
  expect(getCount).toBe(1);

  // 2. Chờ SSE kết nối lại ở t = 3.1s (< 10s) để phát quote sai mã/sai nguồn/stale/down -> getCount vẫn là 1
  await page.clock.runFor(3_100);
  await expect.poll(() => streamConn >= 2, { timeout: 5_000 }).toBe(true);
  await page.clock.runFor(100);
  expect(getCount).toBe(1);

  // 3. Giữ GET tiếp theo, chạy tới t = 6.3s (< 10s polling) để SSE #3 phát quote cắt mức 3085.00
  holdNextGet = true;
  await page.clock.runFor(3_100);
  await expect.poll(() => streamConn >= 3 && heldCrossingGetStarted, { timeout: 5_000 }).toBe(true);
  const clockAtCrossing = await page.evaluate(() => Date.now());
  expect(clockAtCrossing - clockStart).toBeLessThan(10_000);
  expect(getCount).toBeGreaterThanOrEqual(2);
  expect(releaseCrossingGet).not.toBeNull();

  // 4. Rời #/bieu-do trong lúc GET do quote crossing đang chờ -> nhả response -> không có toast cũ
  activeAlerts = [];
  triggeredLog = [
    {
      id: 301,
      instrument_id: 5,
      symbol: "XAUUSD",
      source: "simulated",
      direction: "cross_up",
      status: "triggered",
      target_price: "3080.00",
      created_at: "2026-12-12T09:00:00Z",
      triggered_at: "2026-12-12T10:00:00Z",
      triggered_price: "3085.00",
      email_status: "sent",
    },
  ];
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  releaseCrossingGet!();
  await expect(page.getByText("XAUUSD chạm 3.085,00", { exact: true })).toHaveCount(0);
});
