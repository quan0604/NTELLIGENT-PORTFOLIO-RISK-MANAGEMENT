import { expect, test } from "@playwright/test";

const BARS_XAU = Array.from({ length: 65 }, (_, i) => {
  const base = 3000 + Math.sin(i * 0.2) * 20 + i * 0.6;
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

const BARS_BTC = Array.from({ length: 65 }, (_, i) => {
  const base = 85000 + i * 25;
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
    last: "3040.00",
    day_change_pct: "0.45",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 3020 + idx * 0.8),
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
    last: "86625.00",
    day_change_pct: "1.10",
    flagged: true,
    spark: Array.from({ length: 24 }, (_, idx) => 85000 + idx * 30),
  },
];

test("draws trend & horizontal lines, auto-saves after 800ms, persists across reload, isolates by symbol, and reloads on 409", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const docsByInstrument = new Map<number, { version: number; drawings: unknown[] }>([
    [5, { version: 0, drawings: [] }],
    [1, { version: 0, drawings: [] }],
  ]);
  const putCalls: { instId: number; csrf: string | null; base_version: number; count: number }[] = [];
  let forceNextConflict = false;

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-drw-1", email: "drw@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-drw", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname === "/api/v1/instruments/1/candles") {
      await route.fulfill({ json: { instrument_id: 1, interval: "5m", source: "simulated", bars: BARS_BTC } });
    } else if (pathname.endsWith("/drawings") && req.method() === "GET") {
      const instId = Number(pathname.split("/")[4]);
      const doc = docsByInstrument.get(instId) ?? { version: 0, drawings: [] };
      await route.fulfill({ json: doc });
    } else if (pathname.endsWith("/drawings") && req.method() === "PUT") {
      const instId = Number(pathname.split("/")[4]);
      const body = req.postDataJSON() as { base_version: number; drawings: unknown[] };
      const csrf = req.headers()["x-csrf-token"] ?? null;
      putCalls.push({ instId, csrf, base_version: body.base_version, count: body.drawings.length });
      if (forceNextConflict) {
        forceNextConflict = false;
        docsByInstrument.set(instId, { version: 9, drawings: [] });
        await route.fulfill({
          status: 409,
          json: { error: { code: "drawings_conflict", message: "Bản vẽ đã thay đổi." } },
        });
        return;
      }
      const next = { version: body.base_version + 1, drawings: body.drawings };
      docsByInstrument.set(instId, next);
      await route.fulfill({ json: next });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // Open Lines flyout, verify search works and no "Giai đoạn 7" label, then pick Trend line
  await page.locator(".ws-tools [data-group='lines']").click();
  const flyout = page.locator("#flyout.open");
  await expect(flyout).toBeVisible();
  await expect(flyout).not.toContainText("Giai đoạn 7");
  await flyout.getByRole("menuitem", { name: /Đường xu hướng/ }).click();
  await expect(flyout).toHaveCount(0);

  // Draw a 2-point trend line on canvas
  const box = await page.locator("#cv").boundingBox();
  if (!box) throw new Error("Canvas boundingBox is null");
  await page.mouse.click(box.x + box.width * 0.35, box.y + box.height * 0.55);
  await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.35);

  // Debounced auto-save at 800ms sends PUT /instruments/5/drawings with CSRF & ms Point.t
  await expect.poll(() => putCalls.length, { timeout: 3000 }).toBe(1);
  expect(putCalls[0]).toEqual({ instId: 5, csrf: "csrf-drw", base_version: 0, count: 1 });
  const savedDoc = docsByInstrument.get(5)!;
  expect((savedDoc.drawings[0] as { points: { t: number }[] }).points[0].t).toBeGreaterThan(1_700_000_000_000);

  // Reload page -> GET /instruments/5/drawings restores version 1 with 1 drawing
  const get5Promise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/instruments/5/drawings") && res.request().method() === "GET",
  );
  await page.reload();
  const get5Body = await (await get5Promise).json() as { version: number; drawings: unknown[] };
  expect(get5Body.version).toBe(1);
  expect(get5Body.drawings).toHaveLength(1);

  // Switch to BTCUSDT -> loads instrument 1 drawings (0 drawings) without leaking XAUUSD drawings
  const get1Promise = page.waitForResponse((res) =>
    res.url().includes("/api/v1/instruments/1/drawings") && res.request().method() === "GET",
  );
  await page.locator(".wl-row", { hasText: "BTCUSDT" }).first().click();
  const get1Body = await (await get1Promise).json() as { version: number; drawings: unknown[] };
  expect(get1Body.drawings).toEqual([]);
  await expect(page.locator("#legend")).toContainText("BTCUSDT");
  await expect(page.locator("#cv")).toBeVisible();

  // Trigger 409 drawings_conflict on BTCUSDT horizontal line -> reloads latest version & shows warning toast
  forceNextConflict = true;
  await page.keyboard.press("Alt+H");
  await expect(page.locator(".ws-tools [data-group='lines']")).toHaveAttribute("aria-pressed", "true");
  const btcBox = await page.locator("#cv").boundingBox();
  if (!btcBox) throw new Error("Canvas boundingBox is null");
  await page.locator("#cv").click({
    position: { x: Math.round(btcBox.width * 0.5), y: Math.round(btcBox.height * 0.45) },
  });
  await expect(page.locator(".toasts .toast", { hasText: "Bản vẽ đã thay đổi ở nơi khác" })).toBeVisible({ timeout: 5000 });
});
