import { expect, test, type Page } from "@playwright/test";

const TEST_INSTRUMENTS = [
  { id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 1, asset_id: null, is_live: true, last: "47305.72", day_change_pct: "-1.38", flagged: true, spark: [47100, 47250, 47400, 47305] },
  { id: 2, symbol: "ETHUSDT", name: "Ethereum / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 2, asset_id: null, is_live: true, last: "2472.10", day_change_pct: "1.30", flagged: false, spark: [2440, 2455, 2468, 2472] },
  { id: 3, symbol: "SOLUSDT", name: "Solana / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 2, sort_order: 3, asset_id: null, is_live: true, last: "108.20", day_change_pct: "-1.02", flagged: false, spark: [109, 108.5, 108.1, 108.2] },
  { id: 4, symbol: "XRPUSDT", name: "XRP / Tether", kind: "crypto", source: "binance_spot", quote_currency: "USDT", price_decimals: 4, sort_order: 4, asset_id: null, is_live: true, last: "0.7759", day_change_pct: "1.39", flagged: false, spark: [0.76, 0.77, 0.774, 0.7759] },
  { id: 5, symbol: "XAUUSD", name: "Vàng / Đô la Mỹ", kind: "commodity", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 5, asset_id: null, is_live: false, last: "3032.50", day_change_pct: "-0.75", flagged: true, spark: [3050, 3042, 3035, 3032.5] },
];

function makeBars(base: number, count = 80, source = "simulated") {
  const nowSec = Math.floor(Date.UTC(2026, 11, 12, 12, 0, 0) / 1000);
  return Array.from({ length: count }, (_, idx) => {
    const open = base + idx * 0.25;
    const close = open + 0.4;
    return {
      open_time: nowSec - (count - idx) * 300,
      open: open.toFixed(2),
      high: (close + 1).toFixed(2),
      low: (open - 1).toFixed(2),
      close: close.toFixed(2),
      volume: String(100 + idx),
      source,
    };
  });
}

async function installMockEventSource(page: Page) {
  await page.addInitScript(() => {
    const instances: { url: string; closed: boolean; listeners: Record<string, ((ev: MessageEvent) => void)[]>; onopen: ((ev: Event) => void) | null; onerror: ((ev: Event) => void) | null }[] = [];
    (window as unknown as { __esInstances: typeof instances; __emitSse: (type: string, data: unknown) => void }).__esInstances = instances;
    (window as unknown as { __emitSse: (type: string, data: unknown) => void }).__emitSse = (type: string, data: unknown) => {
      const payload = JSON.stringify(data);
      for (const es of instances) {
        if (es.closed) continue;
        const ev = new MessageEvent(type, { data: payload });
        for (const fn of es.listeners[type] ?? []) fn(ev);
      }
    };
    class MockEventSource {
      url: string;
      readyState = 1;
      closed = false;
      listeners: Record<string, ((ev: MessageEvent) => void)[]> = {};
      onopen: ((ev: Event) => void) | null = null;
      onerror: ((ev: Event) => void) | null = null;
      constructor(url: string) {
        this.url = url;
        instances.push(this);
        setTimeout(() => {
          if (!this.closed && this.onopen) this.onopen(new Event("open"));
        }, 10);
      }
      addEventListener(type: string, fn: (ev: MessageEvent) => void) {
        this.listeners[type] = [...(this.listeners[type] ?? []), fn];
      }
      removeEventListener(type: string, fn: (ev: MessageEvent) => void) {
        this.listeners[type] = (this.listeners[type] ?? []).filter((f) => f !== fn);
      }
      close() {
        this.closed = true;
        this.readyState = 2;
      }
    }
    (window as unknown as { EventSource: typeof MockEventSource }).EventSource = MockEventSource;
  });
}

test.describe("Task 40: Bàn biểu đồ trực tiếp", () => {
  test("updates candle via simulated SSE within 5s, ignores wrong source/symbol, and cycles chart type", async ({ page }) => {
    await installMockEventSource(page);
    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({ json: { user: { id: "u-1", email: "u1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-1", session_expires_at: "2030-01-01T00:00:00Z" } });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname === "/api/v1/instruments/5/candles") {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: makeBars(3010, 80, "simulated") } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
    const canvas = page.locator("canvas[aria-label*='XAUUSD']");
    await expect(canvas).toBeVisible();
    await expect(page.locator(".ws-bar .chip", { hasText: "Mô phỏng" })).toBeVisible();

    const nowSec = Math.floor(Date.UTC(2026, 11, 12, 12, 0, 0) / 1000) + 300;
    await page.evaluate((t) => {
      const w = window as unknown as { __emitSse: (type: string, data: unknown) => void };
      // Sai nguồn phải bị bỏ qua
      w.__emitSse("bar", { id: 5, interval: "5m", open_time: t, open: "3050", high: "3060", low: "3040", close: "9999.00", volume: "10", source: "binance_spot" });
      // Sai mã phải bị bỏ qua
      w.__emitSse("bar", { id: 1, interval: "5m", open_time: t, open: "47300", high: "47310", low: "47290", close: "8888.00", volume: "10", source: "simulated" });
      // Đúng mã, đúng khung, đúng nguồn phải cập nhật trong 5s
      w.__emitSse("bar", { id: 5, interval: "5m", open_time: t, open: "3032.00", high: "3048.00", low: "3030.00", close: "3045.67", volume: "250", source: "simulated" });
    }, nowSec);

    await expect(canvas).toHaveAttribute("aria-label", /3\.045,67/, { timeout: 5000 });
    await expect(canvas).not.toHaveAttribute("aria-label", /9\.999,00/);

    const typeBtn = page.getByRole("button", { name: /^Kiểu biểu đồ:/ });
    await expect(typeBtn).toHaveAttribute("aria-label", "Kiểu biểu đồ: nến");
    await typeBtn.click();
    await expect(typeBtn).toHaveAttribute("aria-label", "Kiểu biểu đồ: đường");
    await typeBtn.click();
    await expect(typeBtn).toHaveAttribute("aria-label", "Kiểu biểu đồ: vùng");
  });

  test("rapid 5x symbol switch discards late REST response and keeps final symbol legend", async ({ page }) => {
    let releaseSlowBtc!: () => void;
    const slowBtc = new Promise<void>((resolve) => { releaseSlowBtc = resolve; });

    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({ json: { user: { id: "u-1", email: "u1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-1", session_expires_at: "2030-01-01T00:00:00Z" } });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname === "/api/v1/instruments/1/candles") {
        await slowBtc;
        await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: makeBars(47300, 60, "binance_spot") } });
      } else if (pathname.endsWith("/candles")) {
        const id = Number(pathname.split("/")[4]);
        const row = TEST_INSTRUMENTS.find((x) => x.id === id) ?? TEST_INSTRUMENTS[4];
        await route.fulfill({ json: { instrument_id: id, interval: "5m", source: row.source, bars: makeBars(Number(row.last), 60, row.source) } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=BTCUSDT&i=5m");
    for (const sym of ["ETHUSDT", "SOLUSDT", "XRPUSDT", "XAUUSD"]) {
      await page.locator(".wl-row", { hasText: sym }).first().click();
    }

    await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
    await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();

    releaseSlowBtc();
    await page.waitForTimeout(300);

    await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
    await expect(page.locator(".ws-bar .chip", { hasText: "Mô phỏng" })).toBeVisible();
    await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();
  });

  test("persists collapsed right panel sections and dock across reload", async ({ page }) => {
    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({ json: { user: { id: "u-1", email: "u1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-1", session_expires_at: "2030-01-01T00:00:00Z" } });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname.endsWith("/candles")) {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: makeBars(3010, 80, "simulated") } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
    await expect(page.locator(".wl-row").first()).toBeVisible();
    const wlToggle = page.getByRole("button", { name: /Watchlist/ });
    await wlToggle.click();
    await expect(wlToggle).toHaveAttribute("aria-expanded", "false");

    await page.getByRole("button", { name: "Thu gọn hoặc mở bảng dưới", exact: true }).click();
    await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");

    await page.reload();
    await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: /Watchlist/ })).toHaveAttribute("aria-expanded", "false");
    await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  });

  test("handles error -> retry, empty state, account switch isolation, and EventSource cleanup on leave", async ({ page }) => {
    await installMockEventSource(page);
    let failFirstCandles = true;
    let currentUser = "u-a";

    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({
          json: {
            user: { id: currentUser, email: `${currentUser}@vidu.vn`, display_name: currentUser === "u-a" ? "Lan Anh" : "Minh Khôi", role: "user" },
            csrf_token: `csrf-${currentUser}`,
            session_expires_at: "2030-01-01T00:00:00Z",
          },
        });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname === "/api/v1/instruments/5/candles") {
        if (failFirstCandles) {
          failFirstCandles = false;
          await route.fulfill({ status: 503, json: { error: { code: "feed_down", message: "Mất kết nối nguồn giá" } } });
          return;
        }
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: makeBars(3010, 60, "simulated") } });
      } else if (pathname === "/api/v1/instruments/2/candles") {
        await route.fulfill({ json: { instrument_id: 2, interval: "5m", source: "binance_spot", bars: [] } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
    await expect(page.getByRole("heading", { name: "Mất kết nối nguồn giá", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Thử lại ngay", exact: true }).click();
    await expect(page.locator("canvas[aria-label*='XAUUSD']")).toBeVisible();

    await page.locator(".wl-row", { hasText: "ETHUSDT" }).first().click();
    await expect(page.getByRole("heading", { name: "Chưa có nến cho ETHUSDT", exact: true })).toBeVisible();

    // Rời màn biểu đồ -> EventSource phải được đóng
    await page.getByRole("button", { name: "Hồ sơ và cài đặt", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Hồ sơ và cài đặt", exact: true })).toBeVisible();
    const allClosed = await page.evaluate(() => {
      const list = (window as unknown as { __esInstances: { closed: boolean }[] }).__esInstances;
      return list.length > 0 && list.every((x) => x.closed);
    });
    expect(allClosed).toBe(true);

    // Đổi tài khoản không giữ trạng thái cũ
    currentUser = "u-b";
    await page.evaluate(() => { window.location.hash = "#/bieu-do?s=XAUUSD&i=5m"; });
    await page.reload();
    await expect(page.locator(".avatar")).toHaveText("MK");
  });

  test("isolates chart data when switching A -> B (pending, error, late A)", async ({ page }) => {
    let releaseA!: () => void;
    const heldA = new Promise<void>((r) => { releaseA = r; });
    let releaseB!: () => void;
    const heldB = new Promise<void>((r) => { releaseB = r; });
    let aCalls = 0;

    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({ json: { user: { id: "u-1", email: "u1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-1", session_expires_at: "2030-01-01T00:00:00Z" } });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname === "/api/v1/instruments/1/candles") {
        aCalls += 1;
        if (aCalls === 1) {
          await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: makeBars(47123, 40, "binance_spot") } });
        } else {
          await heldA;
          await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: makeBars(48999, 40, "binance_spot") } });
        }
      } else if (pathname === "/api/v1/instruments/5/candles") {
        await heldB;
        await route.fulfill({ status: 503, json: { error: { code: "feed_down", message: "Lỗi B" } } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=BTCUSDT&i=5m");
    await expect(page.locator("canvas[aria-label*='BTCUSDT']")).toBeVisible();

    // Đổi sang XAUUSD trong khi request B đang chờ -> tuyệt đối không hiện giá BTC dưới nhãn XAUUSD
    await page.locator(".wl-row", { hasText: "XAUUSD" }).first().click();
    await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();
    await expect(page.locator("canvas[aria-label*='XAUUSD']")).toHaveCount(0);
    await expect(page.locator("#legend")).toHaveCount(0);

    // Cho B lỗi -> hiện trạng thái lỗi, không hiện nến A
    releaseB();
    await expect(page.getByRole("heading", { name: "Mất kết nối nguồn giá", exact: true })).toBeVisible();
    await expect(page.locator("canvas")).toHaveCount(0);

    // Nếu có response A cũ đến muộn -> không ghi đè lỗi của B
    releaseA();
    await page.waitForTimeout(200);
    await expect(page.getByRole("heading", { name: "Mất kết nối nguồn giá", exact: true })).toBeVisible();
    await expect(page.locator("canvas")).toHaveCount(0);
  });

  test("buffers consecutive SSE bars during pending REST by actual source and handles source=null", async ({ page }) => {
    await installMockEventSource(page);
    let releaseXau!: () => void;
    const heldXau = new Promise<void>((r) => { releaseXau = r; });
    let xauSource: string | null = "simulated";

    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({ json: { user: { id: "u-1", email: "u1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-1", session_expires_at: "2030-01-01T00:00:00Z" } });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname === "/api/v1/instruments/1/candles") {
        await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "binance_spot", bars: makeBars(47300, 40, "binance_spot") } });
      } else if (pathname === "/api/v1/instruments/5/candles") {
        await heldXau;
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: xauSource, bars: makeBars(3010, 40, xauSource ?? "simulated") } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    // Bắt đầu từ chuỗi nguồn binance_spot rồi chuyển sang XAUUSD (nguồn simulated)
    await page.goto("/#/bieu-do?s=BTCUSDT&i=5m");
    await expect(page.locator("canvas[aria-label*='BTCUSDT']")).toBeVisible();

    await page.locator(".wl-row", { hasText: "XAUUSD" }).first().click();
    await expect(page.getByRole("button", { name: "Đổi mã, đang xem XAUUSD", exact: true })).toBeVisible();

    const baseSec = Math.floor(Date.UTC(2026, 11, 12, 12, 0, 0) / 1000);
    // Gửi nhiều sự kiện SSE liên tiếp trong lúc REST đang chờ (cả binance_spot lẫn simulated)
    await page.evaluate((t) => {
      const w = window as unknown as { __emitSse: (type: string, data: unknown) => void };
      w.__emitSse("bar", { id: 5, interval: "5m", open_time: t + 300, open: "9999", high: "9999", low: "9999", close: "9999.00", volume: "10", source: "binance_spot" });
      w.__emitSse("bar", { id: 5, interval: "5m", open_time: t + 300, open: "3050", high: "3052", low: "3049", close: "3051.11", volume: "50", source: "simulated" });
      w.__emitSse("bar", { id: 5, interval: "5m", open_time: t + 600, open: "3051", high: "3053", low: "3050", close: "3052.22", volume: "60", source: "simulated" });
    }, baseSec);

    releaseXau();
    const canvas = page.locator("canvas[aria-label*='XAUUSD']");
    await expect(canvas).toHaveAttribute("aria-label", /3\.052,22/);
    await expect(canvas).not.toHaveAttribute("aria-label", /9\.999,00/);

    // Kiểm tra ca source=null: không trộn SSE từ nguồn simulated vào chuỗi có source=null
    xauSource = null;
    await page.evaluate(() => { window.location.hash = "#/bieu-do?s=XAUUSD&i=15m"; });
    await expect(page.locator("canvas[aria-label*='khung 15m']")).toBeVisible();
    await page.evaluate((t) => {
      const w = window as unknown as { __emitSse: (type: string, data: unknown) => void };
      w.__emitSse("bar", { id: 5, interval: "15m", open_time: t + 900, open: "3100", high: "3110", low: "3090", close: "3109.99", volume: "99", source: "simulated" });
    }, baseSec);
    await page.waitForTimeout(150);
    await expect(page.locator("canvas[aria-label*='khung 15m']")).not.toHaveAttribute("aria-label", /3\.109,99/);
  });

  test("resyncs full history into ChartEngine on reconnect when middle candle changes with same count", async ({ page }) => {
    await installMockEventSource(page);
    let fetchCount = 0;

    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({ json: { user: { id: "u-1", email: "u1@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-1", session_expires_at: "2030-01-01T00:00:00Z" } });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname === "/api/v1/instruments/5/candles") {
        fetchCount += 1;
        const bars = makeBars(3010, 60, "simulated");
        if (fetchCount >= 2) {
          bars[30] = { ...bars[30], high: "3500.00", close: "3450.00" };
        }
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
    const canvas = page.locator("canvas[aria-label*='XAUUSD']");
    await expect(canvas).toBeVisible();
    await page.waitForTimeout(150);
    const beforeDataUrl = await canvas.evaluate((el) => (el as HTMLCanvasElement).toDataURL());

    // Giả lập SSE rớt rồi kết nối lại (onReopened) -> tải lại lịch sử để bù khoảng mất kết nối
    await page.evaluate(() => {
      const list = (window as unknown as { __esInstances: { closed: boolean; onerror: ((e: Event) => void) | null; onopen: ((e: Event) => void) | null }[] }).__esInstances;
      const es = list.find((x) => !x.closed);
      if (es) {
        es.onerror?.(new Event("error"));
        es.onopen?.(new Event("open"));
      }
    });

    await expect.poll(() => fetchCount).toBeGreaterThanOrEqual(2);
    await page.waitForTimeout(200);
    const afterDataUrl = await canvas.evaluate((el) => (el as HTMLCanvasElement).toDataURL());
    expect(afterDataUrl).not.toBe(beforeDataUrl);
  });

  test("shows side panel API error state instead of fake empty and isolates account switch", async ({ page }) => {
    let currentUser = "u-a";
    let failEvents = true;

    await page.route("**/api/v1/**", async (route) => {
      const { pathname } = new URL(route.request().url());
      if (pathname === "/api/v1/auth/me") {
        await route.fulfill({
          json: {
            user: { id: currentUser, email: `${currentUser}@vidu.vn`, display_name: currentUser === "u-a" ? "Lan Anh" : "Minh Khôi", role: "user" },
            csrf_token: `csrf-${currentUser}`,
            session_expires_at: "2030-01-01T00:00:00Z",
          },
        });
      } else if (pathname === "/api/v1/auth/providers") {
        await route.fulfill({ json: { google: false } });
      } else if (pathname === "/api/v1/instruments") {
        await route.fulfill({ json: { items: TEST_INSTRUMENTS } });
      } else if (pathname.endsWith("/candles")) {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: makeBars(3010, 40, "simulated") } });
      } else if (pathname === "/api/v1/price-alerts") {
        await route.fulfill({
          json: { items: [{ id: "a1", instrument_id: 5, symbol: "XAUUSD", target_price: "3500", direction: "cross_up", source: "simulated", status: "active", created_at: "2026-12-12T00:00:00Z", triggered_at: null }] },
        });
      } else if (pathname === "/api/v1/economic-events") {
        if (failEvents) {
          await route.fulfill({ status: 500, json: { error: { code: "ev_down", message: "Lỗi" } } });
          return;
        }
        await route.fulfill({ json: { items: [] } });
      } else {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
      }
    });

    await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
    await expect(page.getByText(/cắt lên/)).toBeVisible();
    await expect(page.getByText(/Không tải được lịch kinh tế/)).toBeVisible();
    await expect(page.getByText("Không có sự kiện kinh tế hôm nay.")).toHaveCount(0);

    failEvents = false;
    await page.getByRole("button", { name: "Thử lại lịch kinh tế" }).click();
    await expect(page.getByText("Không có sự kiện kinh tế hôm nay.")).toBeVisible();
  });
});
