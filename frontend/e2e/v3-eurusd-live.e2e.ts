import { expect, test, type Page } from "@playwright/test";

async function installEurusdFixture(
  page: Page,
  options: { liveSource: string | null; marketClosed: boolean },
) {
  const eurusd = {
    id: 6,
    symbol: "EURUSD",
    name: "Euro / Mỹ kim",
    kind: "forex",
    source: options.liveSource ?? "twelvedata",
    quote_currency: "USD",
    price_decimals: 5,
    sort_order: 6,
    asset_id: null,
    is_live: true,
    last: options.liveSource ? "1.08025" : null,
    day_change_pct: options.liveSource ? "0.12" : null,
    flagged: true,
  };

  await page.addInitScript((closed: boolean) => {
    class FixtureStream extends EventTarget {
      static CONNECTING = 0;
      static OPEN = 1;
      static CLOSED = 2;
      readyState = 1;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor(_url: string | URL) {
        super();
        setTimeout(() => {
          this.onopen?.(new Event("open"));
          this.dispatchEvent(
            new MessageEvent("status", {
              data: JSON.stringify({ mode: "live", state: "live", updated_at: 1797822000 }),
            }),
          );
          this.dispatchEvent(
            new MessageEvent("quote", {
              data: JSON.stringify({
                id: 6,
                symbol: "EURUSD",
                price: "1.08025",
                ts: 1797822000,
                state: "live",
                source: "twelvedata",
                day_change_pct: "0.12",
                ...(closed ? { market_closed: true } : {}),
              }),
            }),
          );
        }, 0);
      }
      close() {
        this.readyState = 2;
      }
    }
    (window as unknown as { EventSource: typeof EventSource }).EventSource =
      FixtureStream as unknown as typeof EventSource;
  }, options.marketClosed);

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === "/api/v1/auth/me") {
      await route.fulfill({
        json: {
          user: { id: "u-fx", email: "fx@example.test", display_name: "FX Tester", role: "user" },
          csrf_token: "csrf-fx",
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
    } else if (path === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (path === "/api/v1/instruments") {
      await route.fulfill({ json: { items: [eurusd] } });
    } else if (path === "/api/v1/instruments/6/candles") {
      const interval = new URL(req.url()).searchParams.get("interval") ?? "1m";
      if (options.liveSource === null) {
        await route.fulfill({
          json: { instrument_id: 6, symbol: "EURUSD", interval, source: null, bars: [] },
        });
        return;
      }
      await route.fulfill({
        json: {
          instrument_id: 6,
          symbol: "EURUSD",
          interval,
          source: options.liveSource,
          bars: [
            {
              open_time: 1797821940,
              open: "1.08000",
              high: "1.08030",
              low: "1.07990",
              close: "1.08015",
              volume: "12",
              source: options.liveSource,
            },
            {
              open_time: 1797822000,
              open: "1.08015",
              high: "1.08040",
              low: "1.08010",
              close: "1.08025",
              volume: "8",
              source: options.liveSource,
            },
          ],
        },
      });
    } else if (path === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
}

test("EURUSD live shows Twelve Data attribution and market closed badge", async ({ page }) => {
  await installEurusdFixture(page, { liveSource: "twelvedata", marketClosed: true });
  await page.goto("/#/bieu-do?s=EURUSD&i=1m");
  await expect(page.getByText("Twelve Data").first()).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Đóng cửa thị trường" })).toBeVisible();
  await expect(page.getByText("Mô phỏng", { exact: true })).toHaveCount(0);
});

test("EURUSD live does not fall back to simulated label when twelvedata bars are absent across timeframes", async ({ page }) => {
  await installEurusdFixture(page, { liveSource: null, marketClosed: false });
  await page.goto("/#/bieu-do?s=EURUSD&i=1m");
  await expect(page.getByText("Chưa rõ nguồn").first()).toBeVisible();
  await expect(page.getByText("Mô phỏng", { exact: true })).toHaveCount(0);

  await page.evaluate(() => {
    window.location.hash = "#/bieu-do?s=EURUSD&i=5m";
  });
  await expect(page.getByText("Chưa rõ nguồn").first()).toBeVisible();
  await expect(page.getByText("Mô phỏng", { exact: true })).toHaveCount(0);
});

test("EURUSD chart opened on empty DB receives first twelvedata SSE bar and ignores simulated bars", async ({ page }) => {
  await installEurusdFixture(page, { liveSource: null, marketClosed: false });
  await page.addInitScript(() => {
    let instance: EventTarget | null = null;
    const Orig = (window as unknown as { EventSource: typeof EventSource }).EventSource;
    class ControllableStream extends (Orig as unknown as { new (url: string | URL): EventTarget }) {
      constructor(url: string | URL) {
        super(url);
        instance = this;
      }
    }
    (window as unknown as { EventSource: typeof EventSource }).EventSource =
      ControllableStream as unknown as typeof EventSource;
    (window as unknown as { __emitBar?: (bar: Record<string, unknown>) => void }).__emitBar = (bar) => {
      instance?.dispatchEvent(new MessageEvent("bar", { data: JSON.stringify(bar) }));
    };
  });

  await page.goto("/#/bieu-do?s=EURUSD&i=1m");
  await expect(page.getByText("Chưa rõ nguồn").first()).toBeVisible();

  // Gửi nến SSE simulated khi EURUSD đang live -> phải bị từ chối
  await page.evaluate(() => {
    (window as unknown as { __emitBar: (b: Record<string, unknown>) => void }).__emitBar({
      id: 6,
      interval: "1m",
      source: "simulated",
      open_time: 1797822000,
      open: "1.99999",
      high: "1.99999",
      low: "1.99999",
      close: "1.99999",
      volume: "1",
    });
  });
  await expect(page.getByText("Chưa rõ nguồn").first()).toBeVisible();
  await expect(page.getByText("Mô phỏng", { exact: true })).toHaveCount(0);

  // Chuyển REST sang trả nến twelvedata và gửi frame SSE bar twelvedata đầu tiên trong khi giữ nguyên trang
  await page.route("**/api/v1/instruments/6/candles*", async (route) => {
    const interval = new URL(route.request().url()).searchParams.get("interval") ?? "1m";
    await route.fulfill({
      json: {
        instrument_id: 6,
        symbol: "EURUSD",
        interval,
        source: "twelvedata",
        bars: [
          {
            open_time: 1797822000,
            open: "1.08015",
            high: "1.08040",
            low: "1.08010",
            close: "1.08025",
            volume: "0",
            source: "twelvedata",
          },
        ],
      },
    });
  });
  await page.evaluate(() => {
    (window as unknown as { __emitBar: (b: Record<string, unknown>) => void }).__emitBar({
      id: 6,
      interval: "1m",
      source: "twelvedata",
      open_time: 1797822000,
      open: "1.08015",
      high: "1.08040",
      low: "1.08010",
      close: "1.08025",
      volume: "0",
    });
  });
  await expect(page.getByText("Twelve Data").first()).toBeVisible();
  await expect(page.getByText("Chưa rõ nguồn")).toHaveCount(0);
  await expect(page.getByText("Mô phỏng", { exact: true })).toHaveCount(0);
});
