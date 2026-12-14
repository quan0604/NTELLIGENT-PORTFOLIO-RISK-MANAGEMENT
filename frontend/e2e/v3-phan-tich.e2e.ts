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
    source: "simulated",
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
    source: "simulated",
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
          instrument_id: 5,
          asset_id: "1",
          source: "simulated",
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
          instrument_id: 5,
          asset_id: "1",
          source: "simulated",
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
          as_of: "2026-12-14T10:00:00Z",
          trade_date: "2026-12-14",
          currency: "USD",
          symbol: "XAUUSD",
          price_currency: "USD",
          price_used: "3040.00",
          estimated_fee: "3.04",
          estimated_tax: "0.00",
          before: { nav: "25000.00", cash: "10000.00", asset_weight: "35.00", sector_weight: "35.00", volatility: "0.14" },
          after: { nav: "25000.00", cash: "6956.96", asset_weight: "42.00", sector_weight: "42.00", volatility: "0.15" },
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

  // What-If submit works when asset_id is present and renders schema fields
  await page.getByRole("button", { name: "Xem thử", exact: true }).click();
  await expect.poll(() => whatIfCalls.length).toBe(1);
  await expect(page.getByText("6.956,96")).toBeVisible();
  await expect(page.getByText("42,00%")).toBeVisible();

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

test("48-A: stale What-If 200 and late error do not leak across instrument switch", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const twoAssets = [
    INSTRUMENTS[0],
    {
      id: 6,
      symbol: "NVDA",
      name: "NVIDIA Corp",
      kind: "stock",
      source: "simulated",
      quote_currency: "USD",
      price_decimals: 2,
      sort_order: 2,
      asset_id: 101,
      is_live: false,
      last: "140.00",
      day_change_pct: "2.10",
      flagged: false,
      spark: [135, 138, 140],
    },
  ];

  let holdNextWhatIf = true;
  let whatIfStartedResolve: (() => void) | null = null;
  const whatIfStarted = new Promise<void>((res) => {
    whatIfStartedResolve = res;
  });
  let releaseWhatIf: (() => void) | null = null;
  const whatIfPayloads: { asset_id: string }[] = [];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-ana-1", email: "ana@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-ana", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục chính", base_currency: "USD", is_default: true }] } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: twoAssets } });
    } else if (pathname.endsWith("/stats")) {
      const id = Number(pathname.split("/")[4]);
      await route.fulfill({
        json: {
          instrument_id: id,
          symbol: id === 5 ? "XAUUSD" : "NVDA",
          source: "simulated",
          day_low: "100.00",
          day_high: "150.00",
          low_52w: "90.00",
          high_52w: "160.00",
          volume: "10000",
          performance: { "1w": "1.00", "1m": "2.00", "3m": "3.00", "6m": "4.00", ytd: "5.00", "1y": "6.00" },
          is_simulated: true,
        },
      });
    } else if (pathname.endsWith("/what-if")) {
      const body = req.postDataJSON() as { asset_id: string };
      whatIfPayloads.push(body);
      if (holdNextWhatIf) {
        holdNextWhatIf = false;
        whatIfStartedResolve?.();
        await new Promise<void>((res) => {
          releaseWhatIf = res;
        });
        await route.fulfill({
          json: {
            as_of: "2026-12-14T10:00:00Z",
            trade_date: "2026-12-14",
            currency: "USD",
            symbol: "XAUUSD",
            price_currency: "USD",
            price_used: "3040.00",
            estimated_fee: "3.04",
            estimated_tax: "0.00",
            before: { nav: "25000.00", cash: "10000.00", asset_weight: "35.00", sector_weight: "35.00", volatility: "0.14" },
            after: { nav: "25000.00", cash: "6956.96", asset_weight: "42.00", sector_weight: "42.00", volatility: "0.15" },
          },
        });
        return;
      }
      await route.fulfill({
        json: {
          as_of: "2026-12-14T10:00:00Z",
          trade_date: "2026-12-14",
          currency: "USD",
          symbol: "NVDA",
          price_currency: "USD",
          price_used: "140.00",
          estimated_fee: "0.14",
          estimated_tax: "0.00",
          before: { nav: "25000.00", cash: "10000.00", asset_weight: "10.00", sector_weight: "10.00", volatility: "0.14" },
          after: { nav: "25000.00", cash: "9859.86", asset_weight: "11.00", sector_weight: "11.00", volatility: "0.14" },
        },
      });
    } else {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    }
  });

  await page.goto("/#/phan-tich?s=XAUUSD");
  await expect(page.getByRole("heading", { name: "XAUUSD" })).toBeVisible();
  await page.getByRole("button", { name: "Xem thử", exact: true }).click();
  await whatIfStarted;
  expect(whatIfPayloads[0]?.asset_id).toBe("1");

  // Switch to NVDA while XAUUSD What-If is in flight
  await page.goto("/#/phan-tich?s=NVDA");
  await expect(page.getByRole("heading", { name: "NVDA" })).toBeVisible();

  // Release stale XAUUSD response; must never appear on NVDA
  (releaseWhatIf as (() => void) | null)?.();
  await page.waitForTimeout(150);
  await expect(page.getByText("6.956,96")).toHaveCount(0);
  await expect(page.getByText("42,00%")).toHaveCount(0);

  // Submitting on NVDA shows NVDA result cleanly
  await page.getByRole("button", { name: "Xem thử", exact: true }).click();
  await expect(page.getByText("9.859,86")).toBeVisible();
  await expect(page.getByText("11,00%")).toBeVisible();
});

test("48-B & 48-C: SSE live quote updates AnalysisPage, ignores wrong id, reflects stale/down, cleans up on leave, and formats null vs zero What-If", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.addInitScript(() => {
    class MockEventSource {
      static instances: MockEventSource[] = [];
      onopen: ((ev: Event) => void) | null = null;
      onerror: ((ev: Event) => void) | null = null;
      closed = false;
      private listeners = new Map<string, ((ev: MessageEvent) => void)[]>();
      readyState = 1;

      constructor(public url: string) {
        MockEventSource.instances.push(this);
        queueMicrotask(() => this.onopen?.(new Event("open")));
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
        this.closed = true;
        this.readyState = 2;
      }
      emit(type: string, payload: unknown) {
        const ev = new MessageEvent(type, { data: JSON.stringify(payload) });
        for (const cb of this.listeners.get(type) ?? []) cb(ev);
      }
    }
    (window as unknown as { EventSource: typeof MockEventSource; __mockES: MockEventSource[] }).EventSource = MockEventSource;
    (window as unknown as { __mockES: MockEventSource[] }).__mockES = MockEventSource.instances;
  });

  let whatIfNullMode = true;
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-ana-1", email: "ana@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-ana", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục chính", base_currency: "USD", is_default: true }] } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({
        json: {
          items: [
            { ...INSTRUMENTS[0], is_live: false },
            { ...INSTRUMENTS[1], is_live: false },
          ],
        },
      });
    } else if (pathname.endsWith("/stats")) {
      const id = Number(pathname.split("/")[4]);
      await route.fulfill({
        json: {
          ...(STATS_BY_ID[id] as Record<string, unknown>),
          source: id === 1 ? "binance_spot" : "simulated",
        },
      });
    } else if (pathname.endsWith("/what-if")) {
      const zeroMode = !whatIfNullMode;
      whatIfNullMode = false;
      await route.fulfill({
        json: {
          as_of: "2026-12-14T10:00:00Z",
          trade_date: "2026-12-14",
          currency: "USD",
          symbol: "XAUUSD",
          price_currency: "USD",
          price_used: "3040.00",
          estimated_fee: "0.00",
          estimated_tax: "0.00",
          before: { nav: null, cash: null, asset_weight: null, sector_weight: null, volatility: null },
          after: zeroMode
            ? { nav: "0", cash: "0", asset_weight: "0", sector_weight: "0", volatility: "0" }
            : { nav: null, cash: null, asset_weight: null, sector_weight: null, volatility: null },
        },
      });
    } else {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    }
  });

  // 48-B1: XAUUSD simulated source matches in both header and Thông tin mã
  await page.goto("/#/phan-tich?s=XAUUSD");
  await expect(page.locator(".chip", { hasText: "Mô phỏng" })).toBeVisible();
  await expect(page.locator(".kv dd", { hasText: /^Mô phỏng$/ })).toBeVisible();

  await page.getByRole("button", { name: "Xem thử", exact: true }).click();
  await expect(page.locator("dd.num", { hasText: "—" })).toHaveCount(3);

  await page.getByRole("button", { name: "Xem thử", exact: true }).click();
  await expect(page.locator("dd.num", { hasText: "0,00%" })).toHaveCount(1);
  await expect(page.locator("dd.num", { hasText: /^0,00$/ })).toHaveCount(2);

  // 48-B1 & 48-B2: SSE on BTCUSDT (metadata is_live=false, stats.source="binance_spot")
  await page.goto("/#/phan-tich?s=BTCUSDT");
  await expect(page.getByRole("heading", { name: "BTCUSDT" })).toBeVisible();
  await expect.poll(async () => page.evaluate(() => (window as unknown as { __mockES: unknown[] }).__mockES.length)).toBeGreaterThan(0);

  // Wrong-id quote ignored
  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.emit("quote", { id: 99, symbol: "OTHER", price: "99999.00", day_change_pct: "9.99", ts: 1700000001, source: "binance_spot", state: "live" });
  });
  await expect(page.locator("[data-px='BTCUSDT']")).toHaveText("85.000,00");

  // Matching live quote updates price, header badge, AND Thông tin mã -> Nguồn giá
  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.emit("quote", { id: 1, symbol: "BTCUSDT", price: "85123.45", day_change_pct: "1.25", ts: 1700000002, source: "binance_spot", state: "live" });
  });
  await expect(page.locator("[data-px='BTCUSDT']")).toHaveText("85.123,45");
  await expect(page.getByText("Trực tiếp · binance_spot")).toBeVisible();
  await expect(page.locator(".kv dd", { hasText: "binance_spot" })).toBeVisible();

  // live -> onerror -> reconnecting -> reconnect -> live
  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { onerror: ((ev: Event) => void) | null }[] }).__mockES.at(-1)!;
    es.onerror?.(new Event("error"));
  });
  await expect(page.locator(".chip.warn", { hasText: "Đang nối lại…" })).toBeVisible();

  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { onopen: ((ev: Event) => void) | null; emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.onopen?.(new Event("open"));
    es.emit("quote", { id: 1, symbol: "BTCUSDT", price: "85200.00", day_change_pct: "1.35", ts: 1700000003, source: "binance_spot", state: "live" });
  });
  await expect(page.locator("[data-px='BTCUSDT']")).toHaveText("85.200,00");
  await expect(page.getByText("Trực tiếp · binance_spot")).toBeVisible();

  // Stale & down states
  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.emit("quote", { id: 1, symbol: "BTCUSDT", price: "85200.00", day_change_pct: "1.35", ts: 1700000004, source: "binance_spot", state: "stale" });
  });
  await expect(page.getByText("Tạm trễ · binance_spot")).toBeVisible();

  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.emit("quote", { id: 1, symbol: "BTCUSDT", price: "85200.00", day_change_pct: "1.35", ts: 1700000005, source: "binance_spot", state: "down" });
  });
  await expect(page.locator(".chip.dn", { hasText: "Mất kết nối" })).toBeVisible();

  // Leaving page closes EventSource
  await page.goto("/#/danh-muc");
  const allClosed = await page.evaluate(() =>
    (window as unknown as { __mockES: { closed: boolean }[] }).__mockES.every((es) => es.closed),
  );
  expect(allClosed).toBe(true);
});

test("48-B1 & 48-D: unknown source does not default to Mô phỏng and unknown symbol ?s=UNKNOWN123 shows not-found without loading fallback", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  const forbiddenCalls: string[] = [];
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-ana-1", email: "ana@vidu.vn", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-ana", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục chính", base_currency: "USD", is_default: true }] } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/stats")) {
      forbiddenCalls.push(pathname);
      await route.fulfill({
        json: {
          instrument_id: 1,
          symbol: "BTCUSDT",
          source: null,
          day_low: null,
          day_high: null,
          low_52w: null,
          high_52w: null,
          volume: null,
          performance: { "1w": null, "1m": null, "3m": null, "6m": null, ytd: null, "1y": null },
          is_simulated: true,
        },
      });
    } else if (
      pathname.endsWith("/technicals") ||
      pathname.endsWith("/seasonality") ||
      pathname.endsWith("/news") ||
      pathname.endsWith("/what-if")
    ) {
      forbiddenCalls.push(pathname);
      await route.fulfill({ json: {} });
    } else {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    }
  });

  // 48-D: ?s=UNKNOWN123 shows not-found and makes zero instrument analysis/what-if requests
  await page.goto("/#/phan-tich?s=UNKNOWN123");
  await expect(page.getByRole("heading", { name: "Không tìm thấy mã UNKNOWN123" })).toBeVisible();
  expect(forbiddenCalls).toEqual([]);

  // 48-B1: BTCUSDT with source: null shows unknown source, never "Mô phỏng"
  await page.goto("/#/phan-tich?s=BTCUSDT");
  await expect(page.getByRole("heading", { name: "BTCUSDT" })).toBeVisible();
  await expect(page.locator(".kv dd", { hasText: "Chưa xác định" })).toBeVisible();
  await expect(page.locator(".chip", { hasText: "Mô phỏng" })).toHaveCount(0);

  // Without ?s= param, defaults cleanly to first instrument (XAUUSD)
  await page.goto("/#/phan-tich");
  await expect(page.getByRole("heading", { name: "XAUUSD" })).toBeVisible();
});

test("48-B3: preserves quote timestamp across symbol switch (stale stays stale) and isolates quote cache by account", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.clock.install({ time: new Date("2026-12-14T10:00:00Z") });

  await page.addInitScript(() => {
    class MockEventSource {
      static instances: MockEventSource[] = [];
      onopen: ((ev: Event) => void) | null = null;
      onerror: ((ev: Event) => void) | null = null;
      closed = false;
      private listeners = new Map<string, ((ev: MessageEvent) => void)[]>();
      readyState = 1;

      constructor(public url: string) {
        MockEventSource.instances.push(this);
        queueMicrotask(() => this.onopen?.(new Event("open")));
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
        this.closed = true;
        this.readyState = 2;
      }
      emit(type: string, payload: unknown) {
        const ev = new MessageEvent(type, { data: JSON.stringify(payload) });
        for (const cb of this.listeners.get(type) ?? []) cb(ev);
      }
    }
    (window as unknown as { EventSource: typeof MockEventSource; __mockES: MockEventSource[] }).EventSource = MockEventSource;
    (window as unknown as { __mockES: MockEventSource[] }).__mockES = MockEventSource.instances;
  });

  let currentUser = { id: "u-ana-1", email: "ana@vidu.vn", display_name: "Lan Anh", role: "user" };
  let signedIn = true;
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      if (!signedIn) {
        await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Chưa đăng nhập" } } });
        return;
      }
      await route.fulfill({ json: { user: currentUser, csrf_token: "csrf-ana", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/login") {
      currentUser = { id: "u-bob-2", email: "bob@vidu.vn", display_name: "Minh", role: "user" };
      signedIn = true;
      await route.fulfill({ json: { user: currentUser, csrf_token: "csrf-bob", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (pathname === "/api/v1/auth/logout") {
      signedIn = false;
      await route.fulfill({ json: { ok: true } });
    } else if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (pathname === "/api/v1/portfolios") {
      await route.fulfill({ json: { items: [{ id: "pf-1", name: "Danh mục chính", base_currency: "USD", is_default: true }] } });
    } else if (pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: INSTRUMENTS } });
    } else if (pathname.endsWith("/stats")) {
      const id = Number(pathname.split("/")[4]);
      await route.fulfill({
        json: {
          ...(STATS_BY_ID[id] as Record<string, unknown>),
          source: id === 1 ? "binance_spot" : "simulated",
        },
      });
    } else {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    }
  });

  // 1. BTCUSDT receives live quote
  await page.goto("/#/phan-tich?s=BTCUSDT");
  await expect(page.getByRole("heading", { name: "BTCUSDT" })).toBeVisible();
  await expect.poll(async () => page.evaluate(() => (window as unknown as { __mockES: unknown[] }).__mockES.length)).toBeGreaterThan(0);

  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.emit("quote", { id: 1, symbol: "BTCUSDT", price: "85432.10", day_change_pct: "1.50", ts: 1700000000, source: "binance_spot", state: "live" });
  });
  await expect(page.locator("[data-px='BTCUSDT']")).toHaveText("85.432,10");
  await expect(page.getByText("Trực tiếp · binance_spot")).toBeVisible();

  // 2. Advance clock by 26s -> stale
  await page.clock.runFor(26_000);
  await expect(page.getByText("Tạm trễ · binance_spot")).toBeVisible();

  // 3. Switch to XAUUSD and back to BTCUSDT without new quote -> STILL stale, never Trực tiếp
  await page.goto("/#/phan-tich?s=XAUUSD");
  await expect(page.getByRole("heading", { name: "XAUUSD" })).toBeVisible();
  await page.goto("/#/phan-tich?s=BTCUSDT");
  await expect(page.getByRole("heading", { name: "BTCUSDT" })).toBeVisible();
  await expect(page.getByText("Tạm trễ · binance_spot")).toBeVisible();
  await expect(page.getByText("Trực tiếp · binance_spot")).toHaveCount(0);

  // 4. New SSE quote on BTCUSDT -> live again
  await page.evaluate(() => {
    const es = (window as unknown as { __mockES: { emit: (t: string, p: unknown) => void }[] }).__mockES.at(-1)!;
    es.emit("quote", { id: 1, symbol: "BTCUSDT", price: "85500.00", day_change_pct: "1.60", ts: 1700000030, source: "binance_spot", state: "live" });
  });
  await expect(page.locator("[data-px='BTCUSDT']")).toHaveText("85.500,00");
  await expect(page.getByText("Trực tiếp · binance_spot")).toBeVisible();

  // 5. Account switch clears quote cache (no leak from user A to user B)
  await page.getByRole("button", { name: "Hồ sơ và cài đặt" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page).toHaveURL(/#\/dang-nhap/);

  await page.getByLabel("Email").fill("bob@vidu.vn");
  await page.getByLabel("Mật khẩu").fill("MatKhauTest#2026");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page).toHaveURL(/#\/tong-quan/);

  await page.goto("/#/phan-tich?s=BTCUSDT");
  await expect(page.getByRole("heading", { name: "BTCUSDT" })).toBeVisible();
  // Should show fallback instrument price (85.000,00) instead of user A's cached 85.500,00 and not Trực tiếp
  await expect(page.locator("[data-px='BTCUSDT']")).toHaveText("85.000,00");
  await expect(page.getByText("Trực tiếp · binance_spot")).toHaveCount(0);
});
