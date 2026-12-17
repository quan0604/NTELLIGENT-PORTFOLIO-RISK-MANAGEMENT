import { expect, test } from "@playwright/test";
import { writeFileSync } from "node:fs";
import { join } from "node:path";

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

test("preserves drawings on slow GET, serializes slow consecutive PUTs (0 -> 1), and reloads all", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let serverDoc: { version: number; drawings: { id: string; tool: string }[] } = { version: 0, drawings: [] };
  let releaseInitialGet!: () => void;
  const initialGetStarted = new Promise<void>((res) => {
    /* resolved when GET arrives */
    void res;
  });
  let markGetStarted!: () => void;
  const getStartedPromise = new Promise<void>((res) => { markGetStarted = res; });
  const holdInitialGetPromise = new Promise<void>((res) => { releaseInitialGet = res; });
  let getCount = 0;

  let releaseFirstPut!: () => void;
  let markFirstPutStarted!: () => void;
  const firstPutStartedPromise = new Promise<void>((res) => { markFirstPutStarted = res; });
  const holdFirstPutPromise = new Promise<void>((res) => { releaseFirstPut = res; });
  const putCalls: { base_version: number; tools: string[] }[] = [];
  void initialGetStarted;

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-drw-2", email: "drw2@vidu.vn", display_name: "Minh", role: "user" }, csrf_token: "csrf-drw2", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname.endsWith("/drawings") && req.method() === "GET") {
      getCount += 1;
      if (getCount === 1) {
        markGetStarted();
        await holdInitialGetPromise;
      }
      await route.fulfill({ json: serverDoc });
    } else if (pathname.endsWith("/drawings") && req.method() === "PUT") {
      const body = req.postDataJSON() as { base_version: number; drawings: { id: string; tool: string }[] };
      putCalls.push({ base_version: body.base_version, tools: body.drawings.map((d) => d.tool) });
      if (putCalls.length === 1) {
        markFirstPutStarted();
        await holdFirstPutPromise;
      }
      if (body.base_version !== serverDoc.version) {
        await route.fulfill({ status: 409, json: { error: { code: "drawings_conflict", message: "conflict" } } });
        return;
      }
      serverDoc = { version: serverDoc.version + 1, drawings: body.drawings };
      await route.fulfill({ json: serverDoc });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();
  await getStartedPromise;

  // Draw Fibonacci retracement while initial GET is still held
  await page.locator(".ws-tools [data-group='fib']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Fibonacci thoái lui/ }).click();
  const box = (await page.locator("#cv").boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.35, box.y + box.height * 0.6);
  await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.35);

  // Release empty GET -> fib-retracement must remain
  releaseInitialGet();
  await expect.poll(() => putCalls.length, { timeout: 3000 }).toBe(1);
  await firstPutStartedPromise;
  expect(putCalls[0]).toEqual({ base_version: 0, tools: ["fib-retracement"] });

  // While PUT #1 is still in flight, draw horizontal line -> must NOT abort PUT #1 or send PUT #2 with version 0
  await page.keyboard.press("Alt+H");
  await page.mouse.click(box.x + box.width * 0.5, box.y + box.height * 0.5);
  await page.waitForTimeout(950);
  expect(putCalls).toHaveLength(1);

  // Release PUT #1 -> PUT #2 must automatically send base_version: 1 with both drawings
  releaseFirstPut();
  await expect.poll(() => putCalls.length, { timeout: 3000 }).toBe(2);
  expect(putCalls[1]).toEqual({ base_version: 1, tools: ["fib-retracement", "horizontal"] });

  // Reload and verify both drawings persist
  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();
  expect(serverDoc.version).toBe(2);
  expect(serverDoc.drawings.map((d) => d.tool)).toEqual(["fib-retracement", "horizontal"]);
});

test("creates, selects, drags anchor, locks, hides, deletes Fibonacci retracement and persists on reload", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let serverDoc: { version: number; drawings: { id: string; tool: string; points: { t: number; p: number }[]; locked: boolean; hidden: boolean }[] } = {
    version: 0,
    drawings: [],
  };
  const putHistory: { version: number; drawings: typeof serverDoc.drawings }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-fib-1", email: "fib@vidu.vn", display_name: "Lan", role: "user" }, csrf_token: "csrf-fib", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname.endsWith("/drawings") && req.method() === "GET") {
      await route.fulfill({ json: serverDoc });
    } else if (pathname.endsWith("/drawings") && req.method() === "PUT") {
      const body = req.postDataJSON() as { base_version: number; drawings: typeof serverDoc.drawings };
      serverDoc = { version: body.base_version + 1, drawings: body.drawings };
      putHistory.push(serverDoc);
      await route.fulfill({ json: serverDoc });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  const box = (await page.locator("#cv").boundingBox())!;
  const p0x = box.x + box.width * 0.35;
  const p0y = box.y + box.height * 0.6;
  const p1x = box.x + box.width * 0.65;
  const p1y = box.y + box.height * 0.3;

  // 1. Create fib-retracement
  await page.locator(".ws-tools [data-group='fib']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Fibonacci thoái lui/ }).click();
  await page.mouse.click(p0x, p0y);
  await page.mouse.click(p1x, p1y);
  await expect.poll(() => putHistory.length, { timeout: 3000 }).toBe(1);
  const origP0 = { ...serverDoc.drawings[0].points[0] };

  // 2. Deselect via Escape, then select by clicking on the rendered 0.5 level band (horizontal segment)
  await page.keyboard.press("Escape");
  const lockBtn = page.locator(".ws-tools [aria-label='Khóa nét vẽ']");
  await expect(lockBtn).toHaveAttribute("aria-pressed", "false");
  // Click at p1x + 20, midpoint y (on the 0.5 horizontal level band, NOT on an anchor)
  await page.mouse.click(p1x + 20, (p0y + p1y) / 2);

  // 3. Drag anchor 0 to a new position
  await page.mouse.move(p0x, p0y);
  await page.mouse.down();
  await page.mouse.move(p0x, p0y + 40, { steps: 4 });
  await page.mouse.up();
  await expect.poll(() => putHistory.length, { timeout: 3000 }).toBe(2);
  const movedP0 = { ...serverDoc.drawings[0].points[0] };
  expect(movedP0.p).not.toBe(origP0.p);

  // 4. Lock drawing -> dragging anchor 0 must NOT change coordinates
  await lockBtn.click();
  await expect(lockBtn).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => putHistory.length, { timeout: 3000 }).toBe(3);
  await page.mouse.move(p0x, p0y + 40);
  await page.mouse.down();
  await page.mouse.move(p0x, p0y + 80, { steps: 4 });
  await page.mouse.up();
  await page.waitForTimeout(900);
  expect(putHistory).toHaveLength(3);

  // 5. Hide all drawings, then unhide
  const hideBtn = page.locator(".ws-tools [aria-label='Ẩn tất cả nét vẽ']");
  await hideBtn.click();
  await expect(hideBtn).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => putHistory.length, { timeout: 3000 }).toBe(4);
  await hideBtn.click();
  await expect(hideBtn).toHaveAttribute("aria-pressed", "false");
  await expect.poll(() => putHistory.length, { timeout: 3000 }).toBe(5);

  // 6. Re-select on moved 0.5 level and delete, then reload and verify empty
  await page.mouse.click(p1x + 20, (p0y + 40 + p1y) / 2);
  await page.locator(".ws-tools [aria-label='Xóa nét vẽ đang chọn']").click();
  await expect.poll(() => putHistory.length, { timeout: 3000 }).toBe(6);
  expect(serverDoc.drawings).toHaveLength(0);

  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();
  expect(serverDoc.drawings).toHaveLength(0);
});

test("BUG 28-F: reloads XAUUSD drawings after XAUUSD -> BTCUSDT -> XAUUSD while initial GET is pending and saves all edits", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const events: Record<string, unknown>[] = [];
  const record = (event: Record<string, unknown>) => events.push({ ...event, seq: events.length + 1 });

  let getXauCount = 0;
  let releaseXauGet1!: () => void;
  let markXauGet1!: () => void;
  const xauGet1Started = new Promise<void>((res) => { markXauGet1 = res; });
  const xauGet1Hold = new Promise<void>((res) => { releaseXauGet1 = res; });
  let serverXau: { version: number; drawings: { id: string; tool: string }[] } = { version: 0, drawings: [] };
  const putCalls: { instId: number; base_version: number; drawings: { id: string; tool: string }[] }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-28f", email: "f@vidu.vn", display_name: "An", role: "user" }, csrf_token: "csrf-28f", session_expires_at: "2030-01-01T00:00:00Z" } });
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
    } else if (pathname === "/api/v1/instruments/5/drawings" && req.method() === "GET") {
      getXauCount += 1;
      record({ stage: "GET", instrumentId: 5, number: getXauCount });
      if (getXauCount === 1) {
        markXauGet1();
        await xauGet1Hold;
      }
      await route.fulfill({ json: serverXau });
    } else if (pathname === "/api/v1/instruments/1/drawings" && req.method() === "GET") {
      record({ stage: "GET", instrumentId: 1 });
      await route.fulfill({ json: { version: 0, drawings: [] } });
    } else if (pathname === "/api/v1/instruments/5/drawings" && req.method() === "PUT") {
      const body = req.postDataJSON() as { base_version: number; drawings: { id: string; tool: string }[] };
      record({ stage: "PUT", instrumentId: 5, base_version: body.base_version, drawings: body.drawings.map(({ id, tool }) => ({ id, tool })) });
      putCalls.push({ instId: 5, base_version: body.base_version, drawings: body.drawings.map(({ id, tool }) => ({ id, tool })) });
      serverXau = { version: body.base_version + 1, drawings: body.drawings };
      await route.fulfill({ json: serverXau });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  try {
    await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
    await expect(page.locator("#cv")).toBeVisible();
    await xauGet1Started;

    // Draw Fibonacci while initial GET XAUUSD #1 is pending.
    record({ stage: "draw-fib" });
    await page.locator(".ws-tools [data-group='fib']").click();
    await page.locator("#flyout.open").getByRole("menuitem", { name: /Fibonacci thoái lui/ }).click();
    const box = (await page.locator("#cv").boundingBox())!;
    await page.mouse.click(box.x + box.width * 0.35, box.y + box.height * 0.6);
    await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.35);

    record({ stage: "switch-btc" });
    await page.locator(".wl-row", { hasText: "BTCUSDT" }).first().click();
    await expect(page.locator("#legend")).toContainText("BTCUSDT");
    await expect(page.locator("#cv")).toBeVisible();
    record({ stage: "switch-xau" });
    await page.locator(".wl-row", { hasText: "XAUUSD" }).first().click();
    await expect(page.locator("#legend")).toContainText("XAUUSD");
    await expect(page.locator("#cv")).toBeVisible();

    await expect.poll(() => getXauCount, { timeout: 3000 }).toBe(2);
    releaseXauGet1();
    record({ stage: "release-get1" });

    record({ stage: "draw-horizontal" });
    await page.keyboard.press("Alt+H");
    await page.locator("#cv").click({ position: { x: Math.round(box.width * 0.5), y: Math.round(box.height * 0.5) } });
    await expect.poll(() => serverXau.drawings.length, { timeout: 4000 }).toBe(2);
    const lastPut = putCalls[putCalls.length - 1];
    expect(lastPut.drawings.map((d) => d.tool)).toEqual(["fib-retracement", "horizontal"]);
    expect(serverXau.drawings.map((d) => d.tool)).toEqual(["fib-retracement", "horizontal"]);
    expect(lastPut.drawings.map((d) => d.id)).toEqual(serverXau.drawings.map((d) => d.id));
  } finally {
    if (process.env.IPRM_BUG28F_EVIDENCE) {
      writeFileSync(join(process.env.IPRM_BUG28F_EVIDENCE, `run-${testInfo.repeatEachIndex}.json`), JSON.stringify(events, null, 2));
    }
  }
});

test("BUG 28-G: refresh GET resolving after deleting drawing does not resurrect deleted drawing", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let getXauCount = 0;
  let releaseRefreshGet!: () => void;
  let markRefreshGetStarted!: () => void;
  const refreshGetStarted = new Promise<void>((res) => { markRefreshGetStarted = res; });
  const refreshGetHold = new Promise<void>((res) => { releaseRefreshGet = res; });
  let serverXau: { version: number; drawings: { id: string; tool: string }[] } = { version: 0, drawings: [] };
  const putCalls: { base_version: number; count: number }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-28g", email: "g@vidu.vn", display_name: "Bình", role: "user" }, csrf_token: "csrf-28g", session_expires_at: "2030-01-01T00:00:00Z" } });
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
    } else if (pathname === "/api/v1/instruments/5/drawings" && req.method() === "GET") {
      getXauCount += 1;
      if (getXauCount === 2) {
        const snapshot = { version: serverXau.version, drawings: [...serverXau.drawings] };
        markRefreshGetStarted();
        await refreshGetHold;
        await route.fulfill({ json: snapshot });
        return;
      }
      await route.fulfill({ json: serverXau });
    } else if (pathname === "/api/v1/instruments/1/drawings" && req.method() === "GET") {
      await route.fulfill({ json: { version: 0, drawings: [] } });
    } else if (pathname === "/api/v1/instruments/5/drawings" && req.method() === "PUT") {
      const body = req.postDataJSON() as { base_version: number; drawings: { id: string; tool: string }[] };
      putCalls.push({ base_version: body.base_version, count: body.drawings.length });
      serverXau = { version: body.base_version + 1, drawings: body.drawings };
      await route.fulfill({ json: serverXau });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // 1. Create & save Fibonacci A
  await page.locator(".ws-tools [data-group='fib']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Fibonacci thoái lui/ }).click();
  const box = (await page.locator("#cv").boundingBox())!;
  const p0x = box.x + box.width * 0.35;
  const p0y = box.y + box.height * 0.6;
  const p1x = box.x + box.width * 0.65;
  const p1y = box.y + box.height * 0.35;
  await page.mouse.click(p0x, p0y);
  await page.mouse.click(p1x, p1y);
  await expect.poll(() => putCalls.length, { timeout: 3000 }).toBe(1);
  expect(serverXau.version).toBe(1);

  // 2. Switch to BTCUSDT and back to XAUUSD; hold refresh GET #2 and wait for XAUUSD canvas
  await page.locator(".wl-row", { hasText: "BTCUSDT" }).first().click();
  await expect(page.locator("#legend")).toContainText("BTCUSDT");
  await expect(page.locator("#cv")).toBeVisible();
  await page.locator(".wl-row", { hasText: "XAUUSD" }).first().click();
  await expect(page.locator("#legend")).toContainText("XAUUSD");
  await expect(page.locator("#cv")).toBeVisible();
  await refreshGetStarted;

  // 3. Select & delete Fibonacci A while refresh GET #2 is still held
  await page.locator("#cv").click({
    position: { x: Math.round(box.width * 0.65) + 15, y: Math.round(box.height * 0.475) },
  });
  await page.locator(".ws-tools [aria-label='Xóa nét vẽ đang chọn']").click();

  // 4. Release stale refresh GET #2 (which contains Fibonacci A at version 1)
  releaseRefreshGet();
  await expect.poll(() => putCalls.length, { timeout: 4000 }).toBe(2);
  expect(putCalls[1]).toEqual({ base_version: 1, count: 0 });
  expect(serverXau.drawings).toHaveLength(0);

  // 5. Reload and verify Fibonacci A remains deleted
  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();
  expect(serverXau.drawings).toHaveLength(0);
});

test("BUG 28-H: refresh GET with newer server version during local edit adopts server state, warns user, and does not overwrite", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let getXauCount = 0;
  let releaseRefreshGet!: () => void;
  let markRefreshGetStarted!: () => void;
  const refreshGetStarted = new Promise<void>((res) => { markRefreshGetStarted = res; });
  const refreshGetHold = new Promise<void>((res) => { releaseRefreshGet = res; });
  let serverXau: { version: number; drawings: { id: string; tool: string; points: { t: number; p: number }[] }[] } = {
    version: 0,
    drawings: [],
  };
  const putCalls: { base_version: number; tools: string[] }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-28h", email: "h@vidu.vn", display_name: "Chi", role: "user" }, csrf_token: "csrf-28h", session_expires_at: "2030-01-01T00:00:00Z" } });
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
    } else if (pathname === "/api/v1/instruments/5/drawings" && req.method() === "GET") {
      getXauCount += 1;
      if (getXauCount === 2) {
        markRefreshGetStarted();
        await refreshGetHold;
        // Another session updated server to version 2 (kept only A, deleted B / modified)
        serverXau = {
          version: 2,
          drawings: [serverXau.drawings[0]],
        };
        await route.fulfill({ json: serverXau });
        return;
      }
      await route.fulfill({ json: serverXau });
    } else if (pathname === "/api/v1/instruments/1/drawings" && req.method() === "GET") {
      await route.fulfill({ json: { version: 0, drawings: [] } });
    } else if (pathname === "/api/v1/instruments/5/drawings" && req.method() === "PUT") {
      const body = req.postDataJSON() as { base_version: number; drawings: { id: string; tool: string; points: { t: number; p: number }[] }[] };
      putCalls.push({ base_version: body.base_version, tools: body.drawings.map((d) => d.tool) });
      serverXau = { version: body.base_version + 1, drawings: body.drawings };
      await route.fulfill({ json: serverXau });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  // 1. Create A (fib-retracement) and B (horizontal) -> save to version 1
  const box = (await page.locator("#cv").boundingBox())!;
  await page.locator(".ws-tools [data-group='fib']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Fibonacci thoái lui/ }).click();
  await page.mouse.click(box.x + box.width * 0.35, box.y + box.height * 0.6);
  await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.35);
  await page.keyboard.press("Alt+H");
  await page.locator("#cv").click({ position: { x: Math.round(box.width * 0.5), y: Math.round(box.height * 0.25) } });
  await expect.poll(() => putCalls.length, { timeout: 3000 }).toBe(1);
  expect(serverXau.version).toBe(1);
  expect(serverXau.drawings.map((d) => d.tool)).toEqual(["fib-retracement", "horizontal"]);

  // 2. Switch BTCUSDT -> XAUUSD; hold refresh GET #2
  await page.locator(".wl-row", { hasText: "BTCUSDT" }).first().click();
  await expect(page.locator("#legend")).toContainText("BTCUSDT");
  await expect(page.locator("#cv")).toBeVisible();
  await page.locator(".wl-row", { hasText: "XAUUSD" }).first().click();
  await expect(page.locator("#legend")).toContainText("XAUUSD");
  await expect(page.locator("#cv")).toBeVisible();
  await refreshGetStarted;

  // 3. Local user deletes A while refresh GET #2 is pending
  await page.locator("#cv").click({
    position: { x: Math.round(box.width * 0.65) + 15, y: Math.round(box.height * 0.475) },
  });
  await page.locator(".ws-tools [aria-label='Xóa nét vẽ đang chọn']").click();

  // 4. Release refresh GET #2 returning server v2 (other session kept A and deleted B)
  releaseRefreshGet();
  await expect(page.locator(".toasts .toast", { hasText: "Bản vẽ đã thay đổi ở nơi khác" })).toBeVisible({ timeout: 4000 });

  // Wait past 800ms debounce to prove NO PUT overwrote server v2
  await page.waitForTimeout(950);
  expect(putCalls).toHaveLength(1);
  expect(serverXau.version).toBe(2);

  // 5. Next edit uses base_version=2
  await page.keyboard.press("Alt+V");
  await page.locator("#cv").click({ position: { x: Math.round(box.width * 0.45), y: Math.round(box.height * 0.5) } });
  await expect.poll(() => putCalls.length, { timeout: 3000 }).toBe(2);
  expect(putCalls[1].base_version).toBe(2);
  expect(putCalls[1].tools).toEqual(["fib-retracement", "vertical"]);
});

test("Task 30: draws rectangle, gann-fan, ignores empty text note, saves valid text note and persists on reload", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  let serverDoc: { version: number; drawings: { id: string; tool: string; text?: string }[] } = {
    version: 0,
    drawings: [],
  };
  const putCalls: { base_version: number; tools: string[] }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-t30", email: "t30@vidu.vn", display_name: "Lan", role: "user" }, csrf_token: "csrf-t30", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname.endsWith("/drawings") && req.method() === "GET") {
      await route.fulfill({ json: serverDoc });
    } else if (pathname.endsWith("/drawings") && req.method() === "PUT") {
      const body = req.postDataJSON() as { base_version: number; drawings: { id: string; tool: string; text?: string }[] };
      putCalls.push({ base_version: body.base_version, tools: body.drawings.map((d) => d.tool) });
      serverDoc = { version: body.base_version + 1, drawings: body.drawings };
      await route.fulfill({ json: serverDoc });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();
  const box = (await page.locator("#cv").boundingBox())!;

  // 1. Empty text note must NOT save
  await page.locator(".ws-tools [data-group='shape']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Ghi chú chữ/ }).click();
  await page.locator("#cv").click({ position: { x: Math.round(box.width * 0.4), y: Math.round(box.height * 0.4) } });
  const noteInput = page.getByLabel("Nội dung ghi chú");
  await expect(noteInput).toBeVisible();
  await noteInput.fill("   ");
  await noteInput.press("Enter");
  await expect(noteInput).toHaveCount(0);
  await page.waitForTimeout(950);
  expect(putCalls).toHaveLength(0);

  // 2. Valid text note saves
  await page.locator(".ws-tools [data-group='shape']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Ghi chú chữ/ }).click();
  await page.locator("#cv").click({ position: { x: Math.round(box.width * 0.4), y: Math.round(box.height * 0.4) } });
  await page.getByLabel("Nội dung ghi chú").fill("Vùng hỗ trợ");
  await page.getByLabel("Nội dung ghi chú").press("Enter");

  // 3. Draw rectangle (reversed drag) and gann-fan
  await page.locator(".ws-tools [data-group='shape']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Hình chữ nhật/ }).click();
  await page.mouse.click(box.x + box.width * 0.65, box.y + box.height * 0.65);
  await page.mouse.click(box.x + box.width * 0.35, box.y + box.height * 0.35);

  await page.locator(".ws-tools [data-group='fib']").click();
  await page.locator("#flyout.open").getByRole("menuitem", { name: /Quạt Gann/ }).click();
  await page.mouse.click(box.x + box.width * 0.3, box.y + box.height * 0.7);
  await page.mouse.click(box.x + box.width * 0.6, box.y + box.height * 0.4);

  await expect.poll(() => serverDoc.drawings.length, { timeout: 4000 }).toBe(3);
  expect(serverDoc.drawings.map((d) => d.tool)).toEqual(["text", "rectangle", "gann-fan"]);
  expect(serverDoc.drawings[0].text).toBe("Vùng hỗ trợ");

  // Reload preserves all 3
  await page.reload();
  await expect(page.locator("#cv")).toBeVisible();
  expect(serverDoc.drawings).toHaveLength(3);
});

test("Task 31: toggles FVG, Order Block, and Liquidity layers with neutral labels and no buy/sell advice", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-t31", email: "t31@vidu.vn", display_name: "Minh", role: "user" }, csrf_token: "csrf-t31", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname === "/api/v1/instruments/5/candles") {
      await route.fulfill({ json: { instrument_id: 5, interval: "5m", source: "simulated", bars: BARS_XAU } });
    } else if (pathname.endsWith("/drawings")) {
      await route.fulfill({ json: { version: 0, drawings: [] } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });

  await page.goto("/#/bieu-do?s=XAUUSD&i=5m");
  await expect(page.locator("#cv")).toBeVisible();

  const paBtn = page.locator(".ws-tools [aria-label='Lớp price action tự phát hiện']");
  await paBtn.click();
  const paMenu = page.locator("#paMenu");
  await expect(paMenu).toBeVisible();
  await expect(paMenu).not.toContainText(/mua|bán/i);

  const fvgSwitch = paMenu.getByRole("switch", { name: /Vùng chênh lệch giá/ });
  const obSwitch = paMenu.getByRole("switch", { name: /Khối lệnh/ });
  const liqSwitch = paMenu.getByRole("switch", { name: /Thanh khoản/ });

  await fvgSwitch.click();
  await obSwitch.click();
  await liqSwitch.click();
  await expect(fvgSwitch).toHaveAttribute("aria-checked", "true");
  await expect(obSwitch).toHaveAttribute("aria-checked", "true");
  await expect(liqSwitch).toHaveAttribute("aria-checked", "true");
  await expect(paBtn).toHaveAttribute("aria-pressed", "true");

  // Toggle off and close via Escape
  await fvgSwitch.click();
  await expect(fvgSwitch).toHaveAttribute("aria-checked", "false");
  await page.keyboard.press("Escape");
  await expect(paMenu).toHaveCount(0);
});
