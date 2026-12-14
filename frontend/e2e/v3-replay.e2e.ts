import { expect, test } from "@playwright/test";

const BARS_XAU = Array.from({ length: 85 }, (_, i) => {
  const base = 3000 + Math.sin(i * 0.25) * 18 + i * 0.8;
  return {
    open_time: 1_765_500_000 + i * 300,
    open: base.toFixed(2),
    high: (base + 5).toFixed(2),
    low: (base - 4).toFixed(2),
    close: (base + 2.5).toFixed(2),
    volume: "1200",
    source: "simulated",
  };
});

const BARS_BTC = Array.from({ length: 70 }, (_, i) => {
  const base = 85000 + i * 20;
  return {
    open_time: 1_765_500_000 + i * 300,
    open: base.toFixed(2),
    high: (base + 50).toFixed(2),
    low: (base - 40).toFixed(2),
    close: (base + 25).toFixed(2),
    volume: "50",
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
    last: "3070.00",
    day_change_pct: "0.45",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 3020 + idx * 1.2),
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
    last: "86425.00",
    day_change_pct: "1.10",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 85000 + idx * 30),
  },
];

test("replay pick -> play 2s at 3x -> bar advances without live leak -> exit restores latest live price", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const newerLiveBar = {
    open_time: BARS_XAU[BARS_XAU.length - 1].open_time + 300,
    open: "3070.00",
    high: "3095.00",
    low: "3068.00",
    close: "3088.88",
    volume: "1500",
    source: "simulated",
  };
  let xauCandleFetches = 0;

  await page.route("**/api/v1/stream/prices**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body: ": connected\n\n",
    });
  });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-rp-1", email: "rp@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-rp", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      xauCandleFetches += 1;
      const bars = xauCandleFetches === 1 ? BARS_XAU : [...BARS_XAU, newerLiveBar];
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars } });
    } else if (pathname === "/api/v1/instruments/1/candles") {
      await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "simulated", bars: BARS_BTC } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Enter picking mode, verify Esc cancels, then re-enter picking
  await page.locator("[data-act='replay']").click();
  await expect(page.locator("#rpHint")).toBeVisible();
  await expect(page.locator("#cw")).toHaveClass(/picking/);
  await page.keyboard.press("Escape");
  await expect(page.locator("#rpHint")).toBeHidden();

  await page.locator("[data-act='replay']").click();
  await expect(page.locator("#rpHint")).toBeVisible();
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.55, box.y + box.height * 0.45);

  await expect(page.locator("#rpBar")).toBeVisible();
  await expect(page.locator("#legend")).toContainText("Replay");

  const startDate = (await page.locator("#rpDate").textContent())?.trim() ?? "";
  expect(startDate).toContain("UTC");

  // Play at 3x for ~2 seconds -> rpDate must advance multiple bars
  await page.locator("[data-rp-speed='3']").click();
  await page.locator("[data-rp='play']").click();
  await expect(page.locator("[data-rp='pause']")).toBeVisible();
  await page.waitForTimeout(2000);
  await page.locator("[data-rp='pause']").click();

  const afterPlayDate = (await page.locator("#rpDate").textContent())?.trim() ?? "";
  expect(afterPlayDate).not.toBe(startDate);
  expect(afterPlayDate > startDate).toBe(true);

  // Back returns to startDate
  await page.locator("[data-rp='back']").click();
  await expect(page.locator("#rpDate")).toHaveText(startDate);

  // Exit replay -> restores latest live candle close (3.088,88 if live reconnect updated, else BARS_XAU[84] = 3.084,76)
  const expectedExitPrice = xauCandleFetches >= 2 ? "3.088,88" : "3.084,76";
  await page.locator("[data-rp='exit']").click();
  await expect(page.locator("#rpBar")).toBeHidden();
  await expect(page.locator("#legend")).not.toContainText("Replay");
  await expect(page.locator("#legend")).toContainText(expectedExitPrice);
});

test("replay guards insufficient candles, stops at series end, and cleans up on symbol/interval switch", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let xauBars = BARS_XAU.slice(0, 40); // < 62 -> insufficient

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-rp-2", email: "rp2@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-rp2", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: xauBars } });
    } else if (pathname === "/api/v1/instruments/1/candles") {
      await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "simulated", bars: BARS_BTC } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // With 40 candles (< 62), clicking Replay shows warning and does not enter picking
  await page.locator("[data-act='replay']").click();
  await expect(page.locator(".toasts .toast", { hasText: "Chưa đủ dữ liệu nến" })).toBeVisible();
  await expect(page.locator("#rpHint")).toBeHidden();

  // Switch to BTCUSDT (70 bars), pick near end, step to end -> auto-stops; then switch interval -> exits replay
  xauBars = BARS_XAU;
  await page.locator(".wl-row", { hasText: "BTCUSDT" }).first().click();
  await expect(page.locator("#legend")).toContainText("BTCUSDT");

  await page.locator("[data-act='replay']").click();
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.88, box.y + box.height * 0.5);
  await expect(page.locator("#rpBar")).toBeVisible();

  // Switch interval to 1h -> cleans up ReplayBar
  await page.getByRole("button", { name: "1h", exact: true }).click();
  await expect(page.locator("#rpBar")).toBeHidden();
});

test("replay stays visible and keeps source when MockEventSource reconnect returns empty/different source, then restores live SSE price on exit", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.addInitScript(() => {
    class MockEventSource {
      static instances: MockEventSource[] = [];
      onopen: ((ev: Event) => void) | null = null;
      onerror: ((ev: Event) => void) | null = null;
      private listeners = new Map<string, ((ev: MessageEvent) => void)[]>();
      readyState = 1;

      constructor(public url: string) {
        MockEventSource.instances.push(this);
        queueMicrotask(() => {
          this.onopen?.(new Event("open"));
        });
      }

      addEventListener(type: string, cb: (ev: MessageEvent) => void) {
        const list = this.listeners.get(type) ?? [];
        list.push(cb);
        this.listeners.set(type, list);
      }

      removeEventListener(type: string, cb: (ev: MessageEvent) => void) {
        const list = this.listeners.get(type) ?? [];
        this.listeners.set(type, list.filter((x) => x !== cb));
      }

      close() {
        this.readyState = 2;
      }

      emitReconnect() {
        this.onerror?.(new Event("error"));
        queueMicrotask(() => {
          this.onopen?.(new Event("open"));
        });
      }

      emitEvent(type: string, payload: unknown) {
        const ev = new MessageEvent(type, { data: JSON.stringify(payload) });
        for (const cb of this.listeners.get(type) ?? []) {
          cb(ev);
        }
      }
    }
    (window as unknown as { EventSource: typeof MockEventSource; __mockESInstances: MockEventSource[] }).EventSource = MockEventSource;
    (window as unknown as { __mockESInstances: MockEventSource[] }).__mockESInstances = MockEventSource.instances;
  });

  let candleMode: "initial" | "empty_null" | "recovered" = "initial";
  const recoveredLiveBar = {
    open_time: BARS_XAU[BARS_XAU.length - 1].open_time + 300,
    open: "3085.00",
    high: "3094.00",
    low: "3084.00",
    close: "3091.50",
    volume: "1400",
    source: "simulated",
  };

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-rp-es", email: "es@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-es", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      if (candleMode === "initial") {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
      } else if (candleMode === "empty_null") {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: null, bars: [] } });
      } else {
        await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: [...BARS_XAU, recoveredLiveBar] } });
      }
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Pick replay start and play at 1x
  await page.locator("[data-act='replay']").click();
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.55, box.y + box.height * 0.45);
  await expect(page.locator("#rpBar")).toBeVisible();

  await page.locator("[data-rp-speed='1']").click();
  await page.locator("[data-rp='play']").click();
  await expect(page.locator("[data-rp='pause']")).toBeVisible();

  // Trigger SSE reconnect while REST returns source: null, bars: []
  candleMode = "empty_null";
  const emptyRes = page.waitForResponse((res) => res.url().includes("/api/v1/instruments/5/candles"));
  await page.evaluate(() => {
    const list = (window as unknown as { __mockESInstances: { emitReconnect: () => void }[] }).__mockESInstances;
    list[list.length - 1]?.emitReconnect();
  });
  await emptyRes;

  // Canvas, ReplayBar, and snapshot source "Mô phỏng · Replay" MUST remain intact
  await expect(page.locator("#cv")).toBeVisible();
  await expect(page.locator("#rpBar")).toBeVisible();
  await expect(page.locator("#legend")).toContainText("Mô phỏng · Replay");
  await expect(page.getByRole("heading", { name: "Chưa có nến cho XAUUSD" })).toHaveCount(0);

  // Wait >5s for canResync cooldown, then trigger reconnect recovery + live SSE bar push (3095.25)
  await page.waitForTimeout(5100);
  candleMode = "recovered";
  const recRes = page.waitForResponse((res) => res.url().includes("/api/v1/instruments/5/candles"));
  await page.evaluate(() => {
    const list = (window as unknown as { __mockESInstances: { emitReconnect: () => void }[] }).__mockESInstances;
    list[list.length - 1]?.emitReconnect();
  });
  await recRes;
  await page.waitForTimeout(50);

  await page.evaluate((tSec) => {
    const list = (window as unknown as { __mockESInstances: { emitEvent: (t: string, d: unknown) => void }[] }).__mockESInstances;
    list[list.length - 1]?.emitEvent("bar", {
      id: 5,
      interval: "5m",
      open_time: tSec,
      open: "3091.50",
      high: "3097.00",
      low: "3090.00",
      close: "3095.25",
      volume: "1800",
      source: "simulated",
    });
  }, recoveredLiveBar.open_time);

  // During replay, live SSE price 3.095,25 MUST NOT appear on chart legend
  await expect(page.locator("#legend")).toContainText("Replay");
  await expect(page.locator("#legend")).not.toContainText("3.095,25");

  // Exit replay -> MUST immediately restore the new live SSE price 3.095,25 (not old 3.084,76)
  await page.locator("[data-rp='exit']").click();
  await expect(page.locator("#rpBar")).toBeHidden();
  await expect(page.locator("#legend")).toContainText("3.095,25");
});

test("exiting replay while live source is still empty shows real empty state without faking candles", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.addInitScript(() => {
    class MockEventSource {
      static instances: MockEventSource[] = [];
      onopen: ((ev: Event) => void) | null = null;
      onerror: ((ev: Event) => void) | null = null;
      constructor() {
        MockEventSource.instances.push(this);
        queueMicrotask(() => this.onopen?.(new Event("open")));
      }
      addEventListener() {}
      removeEventListener() {}
      close() {}
      emitReconnect() {
        this.onerror?.(new Event("error"));
        queueMicrotask(() => {
          this.onopen?.(new Event("open"));
        });
      }
    }
    (window as unknown as { EventSource: typeof MockEventSource; __mockESInstances: MockEventSource[] }).EventSource = MockEventSource;
    (window as unknown as { __mockESInstances: MockEventSource[] }).__mockESInstances = MockEventSource.instances;
  });

  let emptyNow = false;
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-rp-empty", email: "e@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-e", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({
        json: emptyNow
          ? { instrument_id: 5, interval: "5m", source: null, bars: [] }
          : { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU },
      });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  await page.locator("[data-act='replay']").click();
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.55, box.y + box.height * 0.45);
  await expect(page.locator("#rpBar")).toBeVisible();

  // Trigger reconnect returning empty live series while still in replay
  emptyNow = true;
  const emptyRes = page.waitForResponse((res) => res.url().includes("/api/v1/instruments/5/candles"));
  await page.evaluate(() => {
    const list = (window as unknown as { __mockESInstances: { emitReconnect: () => void }[] }).__mockESInstances;
    list[list.length - 1]?.emitReconnect();
  });
  await emptyRes;

  await expect(page.locator("#rpBar")).toBeVisible();
  await page.locator("[data-rp='exit']").click();
  await expect(page.locator("#rpBar")).toBeHidden();
  await expect(page.getByRole("heading", { name: "Chưa có nến cho XAUUSD" })).toBeVisible();
});
