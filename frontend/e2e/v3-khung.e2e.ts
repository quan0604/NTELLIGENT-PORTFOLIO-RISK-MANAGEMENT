import { expect, test, type Page } from "@playwright/test";

const instruments = [
  { id: 101, symbol: "BTCUSDT", name: "Bitcoin", kind: "crypto", source: "simulated", quote_currency: "USDT", price_decimals: 2, sort_order: 1, asset_id: null, is_live: false, last: "65000", day_change_pct: "1.2", flagged: false },
  { id: 102, symbol: "NVDA", name: "NVIDIA Corporation", kind: "stock", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 2, asset_id: null, is_live: false, last: "138", day_change_pct: "0.4", flagged: false },
  { id: 103, symbol: "EURUSD", name: "Euro / US Dollar", kind: "forex", source: "simulated", quote_currency: "USD", price_decimals: 5, sort_order: 3, asset_id: null, is_live: false, last: "1.08", day_change_pct: "-0.1", flagged: false },
];

async function installFixtures(page: Page): Promise<void> {
  await page.addInitScript(() => {
    class FixtureEventSource extends EventTarget {
      static CONNECTING = 0;
      static OPEN = 1;
      static CLOSED = 2;
      CONNECTING = FixtureEventSource.CONNECTING;
      OPEN = FixtureEventSource.OPEN;
      CLOSED = FixtureEventSource.CLOSED;
      readyState = FixtureEventSource.OPEN;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor(_url: string | URL) {
        super();
        setTimeout(() => {
          this.onopen?.(new Event("open"));
          this.dispatchEvent(new MessageEvent("status", { data: JSON.stringify({ mode: "simulated", state: "simulated", updated_at: Date.now() }) }));
        }, 0);
      }
      close(): void { this.readyState = FixtureEventSource.CLOSED; }
    }
    (window as unknown as { EventSource: typeof EventSource }).EventSource = FixtureEventSource as unknown as typeof EventSource;
  });

  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: "u-1", email: "lan@example.test", display_name: "Lan Anh", role: "user" }, csrf_token: "csrf-fixture", session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (url.pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (url.pathname === "/api/v1/instruments") {
      await route.fulfill({ json: { items: instruments } });
    } else if (url.pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 2 } });
    } else if (/^\/api\/v1\/instruments\/\d+\/flag$/.test(url.pathname)) {
      await route.fulfill({ status: 204, body: "" });
    } else if (url.pathname === "/api/v1/stream") {
      await route.fulfill({ status: 204, body: "" });
    } else {
      await route.fulfill({ status: 200, json: { items: [] } });
    }
  });
}

test("khung v3 điều hướng tám mục và giữ đúng màn cuối khi bấm nhanh", async ({ page }) => {
  const consoleErrors: string[] = [];
  page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
  page.on("pageerror", (error) => consoleErrors.push(error.message));
  await installFixtures(page);
  await page.goto("/");

  const navigation = [
    ["Tổng quan", "tong-quan"], ["Bàn biểu đồ", "bieu-do"], ["Phân tích mã", "phan-tich"],
    ["Danh mục", "danh-muc"], ["Giao dịch", "giao-dich"], ["Rủi ro", "rui-ro"],
    ["Cảnh báo", "canh-bao"], ["Báo cáo", "bao-cao"],
  ] as const;
  for (const [label, route] of navigation) {
    await page.getByRole("button", { name: label, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`#/${route}$`));
    await expect(page.getByRole("button", { name: label, exact: true })).toHaveAttribute("aria-current", "page");
  }

  const startedAt = Date.now();
  await page.evaluate(() => {
    for (const label of ["Bàn biểu đồ", "Phân tích mã", "Danh mục", "Giao dịch", "Báo cáo"]) {
      const button = [...document.querySelectorAll<HTMLButtonElement>(".rail-btn")].find((item) => item.getAttribute("aria-label") === label);
      button?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    }
  });
  await expect(page).toHaveURL(/#\/bao-cao$/);
  expect(Date.now() - startedAt).toBeLessThan(1_000);
  await expect(page.getByRole("heading", { name: "Báo cáo", exact: true })).toBeVisible();
  expect(consoleErrors).toEqual([]);
});

test("Ctrl+K tìm mã, chạy hành động gắn cờ và trả focus khi đóng", async ({ page }) => {
  const flagRequests: string[] = [];
  await installFixtures(page);
  page.on("request", (request) => {
    if (/\/api\/v1\/instruments\/\d+\/flag$/.test(new URL(request.url()).pathname)) flagRequests.push(request.method());
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  await page.keyboard.press("Control+k");
  const palette = page.getByRole("dialog", { name: "Bảng lệnh" });
  await expect(palette).toBeVisible();
  await page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh").fill("eur");
  await expect(palette.getByRole("option").first()).toContainText("EURUSD");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/bieu-do\?s=EURUSD$/);

  const searchButton = page.getByRole("button", { name: /Tìm mã/ });
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await expect(page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh")).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await expect(palette.getByRole("option").nth(1)).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Alt+f");
  await expect.poll(() => flagRequests.length).toBe(1);
  await expect.poll(() => flagRequests[0]).toBe("PUT");
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(searchButton).toBeFocused();
});
