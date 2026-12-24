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

type AccountFixture = {
  id: string;
  email: string;
  name: string;
  csrf: string;
  unread: number;
  instruments: typeof instruments;
  portfolios: { id: string; name: string }[];
};

type Deferred<T> = { promise: Promise<T>; resolve: (value: T) => void };

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

type ReadResource = "instruments" | "portfolios" | "notifications";
type HeldRead = { requested: Promise<void>; release: () => void };
type FlagRequest = { userId: string; csrf: string | undefined; method: string };
type HeldFlag = { requested: Promise<FlagRequest>; release: (outcome: "success" | "error") => void };

async function installAccountFixtures(page: Page, accounts: AccountFixture[]) {
  let activeAccount = accounts[0];
  const readGates = new Map<string, { requested: Deferred<void>; released: Deferred<void> }>();
  const flagRequests: FlagRequest[] = [];
  let heldFlag: {
    userId: string;
    requested: Deferred<FlagRequest>;
    released: Deferred<"success" | "error">;
  } | null = null;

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
    const nativeFetch = window.fetch.bind(window);
    window.fetch = async (...args: Parameters<typeof window.fetch>) => {
      const response = await nativeFetch(...args);
      const input = args[0];
      const requestUrl = input instanceof Request ? input.url : String(input);
      if (new URL(requestUrl, window.location.href).pathname.endsWith("/flag")) {
        const readJson = response.json.bind(response);
        response.json = async () => {
          const body = await readJson();
          window.dispatchEvent(new Event("iprm:test-flag-error-body-read"));
          return body;
        };
      }
      return response;
    };
  });

  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    const method = route.request().method();
    if (path === "/api/v1/auth/me") {
      await route.fulfill({ json: { user: { id: activeAccount.id, email: activeAccount.email, display_name: activeAccount.name, role: "user" }, csrf_token: activeAccount.csrf, session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (path === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (path === "/api/v1/auth/login" && method === "POST") {
      const body = route.request().postDataJSON() as { email?: string };
      const next = accounts.find((item) => item.email === body.email);
      if (!next) {
        await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Sai thông tin đăng nhập" } } });
        return;
      }
      activeAccount = next;
      await route.fulfill({ json: { user: { id: next.id, email: next.email, display_name: next.name, role: "user" }, csrf_token: next.csrf, session_expires_at: "2030-01-01T00:00:00Z" } });
    } else if (path === "/api/v1/instruments" && method === "GET") {
      const gate = readGates.get(`${activeAccount.id}:instruments`);
      if (gate) { gate.requested.resolve(); await gate.released.promise; }
      await route.fulfill({ json: { items: activeAccount.instruments } }).catch(() => {});
    } else if (path === "/api/v1/portfolios" && method === "GET") {
      const gate = readGates.get(`${activeAccount.id}:portfolios`);
      if (gate) { gate.requested.resolve(); await gate.released.promise; }
      await route.fulfill({ json: { items: activeAccount.portfolios } }).catch(() => {});
    } else if (path === "/api/v1/notifications" && method === "GET") {
      const gate = readGates.get(`${activeAccount.id}:notifications`);
      if (gate) { gate.requested.resolve(); await gate.released.promise; }
      await route.fulfill({ json: { items: [], unread_count: activeAccount.unread } }).catch(() => {});
    } else if (/^\/api\/v1\/instruments\/\d+\/flag$/.test(path)) {
      const request = { userId: activeAccount.id, csrf: route.request().headers()["x-csrf-token"], method };
      flagRequests.push(request);
      if (heldFlag?.userId === activeAccount.id) {
        heldFlag.requested.resolve(request);
        const outcome = await heldFlag.released.promise;
        if (outcome === "error") {
          await route.fulfill({ status: 500, json: { error: { code: "fixture_failure", message: "Fixture flag failure" } } }).catch(() => {});
        } else {
          await route.fulfill({ status: 204, body: "" }).catch(() => {});
        }
      } else {
        await route.fulfill({ status: 204, body: "" });
      }
    } else if (path === "/api/v1/stream") {
      await route.fulfill({ status: 204, body: "" });
    } else {
      await route.fulfill({ status: 200, json: { items: [] } });
    }
  });

  return {
    holdRead(userId: string, resource: ReadResource): HeldRead {
      const gate = { requested: deferred<void>(), released: deferred<void>() };
      readGates.set(`${userId}:${resource}`, gate);
      return { requested: gate.requested.promise, release: () => gate.released.resolve() };
    },
    holdNextFlag(userId: string): HeldFlag {
      const gate = { userId, requested: deferred<FlagRequest>(), released: deferred<"success" | "error">() };
      heldFlag = gate;
      return { requested: gate.requested.promise, release: (outcome) => gate.released.resolve(outcome) };
    },
    flagRequests,
  };
}

function accountFixture(overrides: Partial<AccountFixture> & Pick<AccountFixture, "id" | "email" | "name" | "csrf">): AccountFixture {
  return {
    unread: 0,
    instruments: [],
    portfolios: [],
    ...overrides,
  };
}

function instrumentFixture(id: number, symbol: string, name: string, flagged = false): AccountFixture["instruments"][number] {
  return { id, symbol, name, kind: "stock", source: "simulated", quote_currency: "USD", price_decimals: 2, sort_order: 1, asset_id: null, is_live: false, last: "100", day_change_pct: "0", flagged };
}

async function switchAccount(page: Page, account: AccountFixture): Promise<void> {
  await page.evaluate(() => window.dispatchEvent(new CustomEvent("iprm:session-expired")));
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Mật khẩu").fill("fixture-password");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("button", { name: `Tài khoản ${account.name}` })).toBeVisible();
}

async function openPaletteFor(page: Page, query: string): Promise<void> {
  await page.keyboard.press("Control+k");
  await page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh").fill(query);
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

test("Ctrl+K đóng bằng phím tắt, Esc ngoài khung, đổi route và đổi tài khoản không rò listener", async ({ page }) => {
  const accountA = accountFixture({
    id: "account-a", email: "a@example.test", name: "Alpha A", csrf: "csrf-a", unread: 2,
    instruments: [instrumentFixture(101, "BTCUSDT", "Bitcoin")],
    portfolios: [{ id: "portfolio-a", name: "Danh mục Alpha" }],
  });
  const accountB = accountFixture({
    id: "account-b", email: "b@example.test", name: "Beta B", csrf: "csrf-b", unread: 1,
    instruments: [instrumentFixture(102, "NVDA", "NVIDIA Corporation")],
    portfolios: [{ id: "portfolio-b", name: "Danh mục Beta" }],
  });
  await installAccountFixtures(page, [accountA, accountB]);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  const searchButton = page.getByRole("button", { name: /Tìm mã/ });
  const palette = page.getByRole("dialog", { name: "Bảng lệnh" });
  const main = page.locator(".main");

  // 1. Mở rồi đóng bằng Ctrl+K phải trả focus về nút tìm kiếm và đặt inert cho .main khi mở
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await expect(main).toHaveAttribute("inert", "");
  await page.keyboard.press("Control+k");
  await expect(palette).toBeHidden();
  await expect(main).not.toHaveAttribute("inert", "");
  await expect(searchButton).toBeFocused();

  // 2. Khi focus rời khỏi .palette (vd sang .scrim), Esc vẫn phải đóng bảng lệnh và trả focus
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.locator("button.scrim").first().focus();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(searchButton).toBeFocused();

  // 3. Đổi route bên ngoài (hashchange) khi bảng lệnh đang mở phải tự đóng bảng lệnh
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.evaluate(() => { window.location.hash = "#/danh-muc"; });
  await expect(page).toHaveURL(/#\/danh-muc$/);
  await expect(palette).toBeHidden();

  // 4. Hết phiên / đổi tài khoản không nhân đôi handler Ctrl+K
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await switchAccount(page, accountB);
  await expect(palette).toBeHidden();

  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
});

test("đổi user khi các request của B còn chờ thì shell không hiện state của A", async ({ page }) => {
  const accountA = accountFixture({
    id: "account-a", email: "a@example.test", name: "Alpha A", csrf: "csrf-a", unread: 9,
    instruments: [instrumentFixture(201, "A-ONLY", "Private A")],
    portfolios: [{ id: "portfolio-a", name: "Danh mục Alpha" }],
  });
  const accountB = accountFixture({
    id: "account-b", email: "b@example.test", name: "Beta B", csrf: "csrf-b", unread: 2,
    instruments: [instrumentFixture(202, "B-ONLY", "Private B")],
    portfolios: [{ id: "portfolio-b", name: "Danh mục Beta" }],
  });
  const fixtures = await installAccountFixtures(page, [accountA, accountB]);
  const pendingReads = (["instruments", "portfolios", "notifications"] as const).map((resource) => fixtures.holdRead(accountB.id, resource));
  await page.goto("/#/danh-muc?p=portfolio-a");
  await expect(page.getByRole("button", { name: "Tài khoản Alpha A" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Thông báo, 9 chưa đọc" })).toBeVisible();
  await expect(page.locator(".crumb")).toHaveText("Danh mục Alpha");

  await openPaletteFor(page, "A-ONLY");
  const aOption = page.getByRole("option");
  await expect(aOption).toHaveCount(1);
  await page.keyboard.press("Alt+f");
  await expect(aOption.getByRole("button", { name: "Bỏ A-ONLY khỏi yêu thích" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("status").filter({ hasText: "Đã gắn cờ A-ONLY" })).toBeVisible();
  await page.keyboard.press("Escape");

  await switchAccount(page, accountB);
  await Promise.all(pendingReads.map((gate) => gate.requested));
  await expect(page.getByRole("button", { name: "Tài khoản Beta B" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Thông báo", exact: true })).toBeVisible();
  await expect(page.locator(".crumb")).toHaveCount(0);
  await expect(page.getByRole("status").filter({ hasText: "Đã gắn cờ A-ONLY" })).toHaveCount(0);
  await openPaletteFor(page, "A-ONLY");
  await expect(page.getByRole("option")).toHaveCount(0);

  pendingReads.forEach((gate) => gate.release());
  await page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh").fill("B-ONLY");
  await expect(page.getByRole("option")).toContainText("B-ONLY");
  await expect(page.getByRole("button", { name: "Thông báo, 2 chưa đọc" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.evaluate(() => { window.location.hash = "#/danh-muc?p=portfolio-b"; });
  await expect(page.locator(".crumb")).toHaveText("Danh mục Beta");
});

for (const outcome of ["success", "error"] as const) {
  test(`bỏ qua phản hồi ${outcome} cờ của A đến muộn và vẫn gắn cờ được bằng B`, async ({ page }) => {
    const accountA = accountFixture({
      id: "account-a", email: "a@example.test", name: "Alpha A", csrf: "csrf-a",
      instruments: [instrumentFixture(301, "SHARED", "Shared security")],
    });
    const accountB = accountFixture({
      id: "account-b", email: "b@example.test", name: "Beta B", csrf: "csrf-b",
      instruments: [instrumentFixture(301, "SHARED", "Shared B security")],
    });
    const fixtures = await installAccountFixtures(page, [accountA, accountB]);
    const delayedFlag = fixtures.holdNextFlag(accountA.id);
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Tài khoản Alpha A" })).toBeVisible();

    await openPaletteFor(page, "SHARED");
    await expect(page.getByRole("option")).toHaveCount(1);
    await page.keyboard.press("Alt+f");
    const staleRequest = await delayedFlag.requested;
    expect(staleRequest).toEqual({ userId: accountA.id, csrf: accountA.csrf, method: "PUT" });
    await page.keyboard.press("Escape");
    await expect(page.locator(".toasts .toast")).toHaveCount(0);

    await switchAccount(page, accountB);
    await openPaletteFor(page, "SHARED");
    const sharedOption = page.getByRole("option");
    const bFlagButton = sharedOption.locator("button.flag");
    await expect(sharedOption).toContainText("Shared B security");
    await expect(bFlagButton).toHaveAttribute("aria-pressed", "false");
    if (outcome === "error") {
      await page.evaluate(() => {
        const testState = window as unknown as { __iprmFlagErrorBodyRead?: boolean };
        testState.__iprmFlagErrorBodyRead = false;
        window.addEventListener("iprm:test-flag-error-body-read", () => { testState.__iprmFlagErrorBodyRead = true; }, { once: true });
      });
    }
    const finishedStaleFlag = page.waitForEvent("requestfinished", (request) =>
      request.url().includes("/api/v1/instruments/301/flag") && request.headers()["x-csrf-token"] === accountA.csrf,
    );
    delayedFlag.release(outcome);
    await finishedStaleFlag;
    if (outcome === "error") {
      await page.waitForFunction(() => (window as unknown as { __iprmFlagErrorBodyRead?: boolean }).__iprmFlagErrorBodyRead === true);
    }
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    await expect(bFlagButton).toHaveAttribute("aria-pressed", "false");
    await expect(page.locator(".toasts .toast")).toHaveCount(0);

    await page.keyboard.press("Alt+f");
    await expect(bFlagButton).toHaveAttribute("aria-pressed", "true");
    await expect.poll(() => fixtures.flagRequests.filter((request) => request.userId === accountB.id).length).toBe(1);
    expect(fixtures.flagRequests.at(-1)).toEqual({ userId: accountB.id, csrf: accountB.csrf, method: "PUT" });
    await expect(page.getByRole("status").filter({ hasText: "Đã gắn cờ SHARED" })).toBeVisible();
    await expect(page.locator(".toasts .toast")).toHaveCount(1);
  });
}

const F16_BARS = Array.from({ length: 65 }, (_, i) => {
  const base = 130 + Math.sin(i * 0.2) * 3 + i * 0.1;
  return {
    open_time: 1_765_500_000 + i * 300,
    open: base.toFixed(2),
    high: (base + 1.5).toFixed(2),
    low: (base - 1.2).toFixed(2),
    close: (base + 0.5).toFixed(2),
    volume: "1200",
    source: "simulated",
  };
});

async function installF16Fixtures(page: Page): Promise<void> {
  await installFixtures(page);
  await page.route("**/api/v1/instruments/*/candles**", async (route) => {
    const url = new URL(route.request().url());
    const id = Number(url.pathname.split("/")[4] ?? "101");
    await route.fulfill({
      json: {
        instrument_id: id,
        interval: url.searchParams.get("interval") ?? "5m",
        source: "simulated",
        bars: F16_BARS,
      },
    });
  });
  await page.route("**/api/v1/scripts**", async (route) => {
    await route.fulfill({ json: { items: [] } });
  });
}

async function openScriptEditorViaPalette(page: Page, trigger: "keyboard" | "mouse" = "keyboard"): Promise<void> {
  const palette = page.getByRole("dialog", { name: "Bảng lệnh" });
  if (trigger === "keyboard") await page.keyboard.press("Control+k");
  else await page.getByRole("button", { name: /Tìm mã/ }).click();
  await expect(palette).toBeVisible();
  const input = page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh");
  await expect(input).toBeFocused();
  await input.fill("Mở trình soạn script");
  const scriptOption = palette.getByRole("option", { name: /Mở trình soạn script/ });
  await expect(scriptOption).toHaveCount(1);
  await expect(scriptOption).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Enter");
  await expect(palette).toBeHidden();
}

test("F16: từ Tổng quan dùng Ctrl+K chọn Mở trình soạn script rồi Enter mở đúng trình soạn script", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("v3-ws-dock-open", "false"));
  await installF16Fixtures(page);
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  await openScriptEditorViaPalette(page, "keyboard");

  await expect(page).toHaveURL(/#\/bieu-do$/);
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  await expect(page.locator('button[data-dtab="ed"]')).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#codeIn")).toBeVisible();
  await expect(page.locator("#codeIn")).toBeFocused();
  await expect(page.locator(".toasts .toast").filter({ hasText: "Công cụ soạn script chưa khả dụng." })).toHaveCount(0);
});

test("F16: từ Bàn biểu đồ dùng Ctrl+K mở trình soạn script giữ nguyên mã và khung giờ", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("v3-ws-dock-open", "false"));
  await installF16Fixtures(page);
  await page.goto("/#/bieu-do?s=NVDA&i=1h");
  await expect(page.locator("#cv")).toBeVisible();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "false");

  await openScriptEditorViaPalette(page, "keyboard");

  await expect(page).toHaveURL(/#\/bieu-do\?s=NVDA&i=1h$/);
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  await expect(page.locator('button[data-dtab="ed"]')).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#codeIn")).toBeVisible();
  await expect(page.locator("#codeIn")).toBeFocused();
  await expect(page.locator(".toasts .toast").filter({ hasText: "Công cụ soạn script chưa khả dụng." })).toHaveCount(0);
});

test("F16: Tab và Shift+Tab giữ focus trong hộp thoại bảng lệnh kể cả qua phần tử đầu và cuối", async ({ page }) => {
  await installF16Fixtures(page);
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  await page.keyboard.press("Control+k");
  const palette = page.getByRole("dialog", { name: "Bảng lệnh" });
  const input = page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh");
  await expect(palette).toBeVisible();
  await expect(input).toBeFocused();

  const lastFocusableInPalette = () => palette.evaluate((el) => {
    const items = [...el.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )].filter((node) => node.tabIndex >= 0 && !node.closest("[hidden], [aria-hidden='true'], [inert]") && node.getClientRects().length > 0);
    return items.at(-1)?.getAttribute("aria-label") ?? items.at(-1)?.textContent?.trim() ?? null;
  });

  // Chờ danh sách mã bất đồng bộ render xong trước khi chụp phần tử focus cuối.
  await expect(palette.getByRole("button", { name: "Thêm EURUSD khỏi yêu thích" })).toBeVisible();
  // Shift+Tab từ phần tử đầu (input) phải quay về phần tử cuối bên trong dialog
  const lastLabelAll = await lastFocusableInPalette();
  expect(lastLabelAll).toBeTruthy();
  await page.keyboard.press("Shift+Tab");
  const afterShiftTab = await page.evaluate(() => ({
    insideDialog: Boolean(document.activeElement?.closest('[role="dialog"].palette')),
    label: document.activeElement?.getAttribute("aria-label") ?? document.activeElement?.textContent?.trim() ?? null,
    isScrim: Boolean(document.activeElement?.classList.contains("scrim")),
  }));
  expect(afterShiftTab).toEqual({ insideDialog: true, label: lastLabelAll, isScrim: false });

  // Tab từ phần tử cuối phải quay về phần tử đầu (input)
  await page.keyboard.press("Tab");
  await expect(input).toBeFocused();

  // Lọc chỉ còn hành động (không có nút flag) rồi lặp qua toàn bộ vòng Tab và Shift+Tab
  await input.fill("Mở trình soạn script");
  const countFiltered = await palette.evaluate((el) =>
    [...el.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )].filter((node) => node.tabIndex >= 0 && !node.closest("[hidden], [aria-hidden='true'], [inert]") && node.getClientRects().length > 0).length,
  );
  expect(countFiltered).toBeGreaterThanOrEqual(2);
  for (let step = 0; step < countFiltered; step += 1) {
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => Boolean(document.activeElement?.closest('[role="dialog"].palette')))).toBe(true);
  }
  await expect(input).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  expect(await page.evaluate(() => Boolean(document.activeElement?.closest('[role="dialog"].palette')))).toBe(true);
  expect(await page.evaluate(() => Boolean(document.activeElement?.classList.contains("scrim")))).toBe(false);
});

test("F16: mở bằng chuột/phím, Esc trả focus đúng phần tử mở, fallback về searchButton khi opener biến mất hoặc disabled", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("v3-ws-dock-open", "false"));
  await installF16Fixtures(page);
  await page.goto("/#/bieu-do?s=NVDA&i=1h");
  await expect(page.locator("#cv")).toBeVisible();

  const palette = page.getByRole("dialog", { name: "Bảng lệnh" });
  const searchButton = page.getByRole("button", { name: /Tìm mã/ });
  const symButton = page.locator("#symBtn");
  const danhMucRail = page.getByRole("button", { name: "Danh mục", exact: true });

  // 1. Mở bằng chuột từ #symBtn -> Esc trả focus về #symBtn
  await symButton.click();
  await expect(palette).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(symButton).toBeFocused();

  // 2. Mở bằng bàn phím khi focus ở nút điều hướng -> Esc trả focus về nút đó
  await danhMucRail.focus();
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(danhMucRail).toBeFocused();

  // 3. Mở bằng chuột từ searchButton -> Esc trả focus về searchButton
  await searchButton.click();
  await expect(palette).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(searchButton).toBeFocused();

  // 4. Opener bị gỡ khỏi DOM khi bảng lệnh đang mở -> Esc không lỗi và fallback về searchButton
  await page.evaluate(() => {
    const temp = document.createElement("button");
    temp.id = "f16-temp-opener";
    temp.type = "button";
    temp.textContent = "Tạm";
    document.querySelector(".topbar")?.appendChild(temp);
    temp.focus();
  });
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.evaluate(() => { document.getElementById("f16-temp-opener")?.remove(); });
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(searchButton).toBeFocused();

  // 5. Opener bị disabled khi bảng lệnh đang mở -> Esc fallback về searchButton
  await page.evaluate(() => {
    const temp = document.createElement("button");
    temp.id = "f16-disabled-opener";
    temp.type = "button";
    temp.textContent = "Tạm vô hiệu";
    document.querySelector(".topbar")?.appendChild(temp);
    temp.focus();
  });
  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.evaluate(() => {
    const btn = document.getElementById("f16-disabled-opener") as HTMLButtonElement | null;
    if (btn) btn.disabled = true;
  });
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(searchButton).toBeFocused();
  await page.evaluate(() => { document.getElementById("f16-disabled-opener")?.remove(); });

  // 6. Đóng/mở lại: chọn script bằng chuột -> #codeIn focus -> mở lại Ctrl+K -> Esc trả focus về #codeIn
  await searchButton.click();
  await page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh").fill("Mở trình soạn script");
  await palette.getByRole("option", { name: /Mở trình soạn script/ }).click();
  await expect(palette).toBeHidden();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  await expect(page.locator("#codeIn")).toBeFocused();

  await page.keyboard.press("Control+k");
  await expect(palette).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
  await expect(page.locator("#codeIn")).toBeFocused();
});

async function installSlowInstrumentsF16Fixtures(page: Page) {
  let releaseInstruments!: () => void;
  const gate = new Promise<void>((resolve) => { releaseInstruments = resolve; });
  let instrumentsRequested!: () => void;
  const requested = new Promise<void>((resolve) => { instrumentsRequested = resolve; });
  let instrumentsCount = 0;

  await installF16Fixtures(page);
  await page.route("**/api/v1/instruments", async (route) => {
    instrumentsCount += 1;
    instrumentsRequested();
    await gate;
    await route.fulfill({ json: { items: instruments } }).catch(() => {});
  });

  return {
    requested,
    release: () => releaseInstruments(),
    getCount: () => instrumentsCount,
  };
}

test("F16: thu gọn dock rồi mở lại trình soạn script nhiều lần bằng Enter và chuột đều mở và focus đúng", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("v3-ws-dock-open", "false"));
  await installF16Fixtures(page);
  await page.goto("/#/bieu-do?s=NVDA&i=1h");
  await expect(page.locator("#cv")).toBeVisible();
  const dock = page.locator(".dock");
  const toggle = page.locator("[data-dock-toggle]");
  const codeIn = page.locator("#codeIn");
  const palette = page.getByRole("dialog", { name: "Bảng lệnh" });
  const input = page.getByPlaceholder("Tìm mã, màn hình hoặc lệnh");

  await expect(dock).toHaveAttribute("data-open", "false");

  const sequences: Array<"keyboard-kbar" | "keyboard-enter-2" | "mouse-kbar" | "mouse-symbtn"> = [
    "keyboard-kbar",
    "keyboard-enter-2",
    "mouse-kbar",
    "mouse-symbtn",
  ];
  for (const mode of sequences) {
    if (mode === "keyboard-kbar" || mode === "keyboard-enter-2") {
      await page.keyboard.press("Control+k");
    } else if (mode === "mouse-kbar") {
      await page.getByRole("button", { name: /Tìm mã/ }).click();
    } else {
      await page.locator("#symBtn").click();
    }
    await expect(palette).toBeVisible();
    await input.fill("Mở trình soạn script");
    const option = palette.getByRole("option", { name: /Mở trình soạn script/ });
    await expect(option).toHaveCount(1);
    if (mode === "keyboard-kbar" || mode === "keyboard-enter-2") {
      await page.keyboard.press("Enter");
    } else {
      await option.click();
    }
    await expect(palette).toBeHidden();
    await expect(page).toHaveURL(/#\/bieu-do\?s=NVDA&i=1h$/);
    await expect(dock).toHaveAttribute("data-open", "true");
    await expect(page.locator('button[data-dtab="ed"]')).toHaveAttribute("aria-selected", "true");
    await expect(codeIn).toBeVisible();
    await expect(codeIn).toBeFocused();

    await toggle.click();
    await expect(dock).toHaveAttribute("data-open", "false");
  }
});

for (const leaveMode of ["rail", "hashchange"] as const) {
  test(`F16: yêu cầu mở script khi instruments chậm rồi rời sang Danh mục (${leaveMode}) thì quay lại biểu đồ không tự mở`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("v3-ws-dock-open", "false"));
    const slow = await installSlowInstrumentsF16Fixtures(page);
    await page.goto("/#/tong-quan");
    await slow.requested;
    await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

    await openScriptEditorViaPalette(page, "keyboard");
    await expect(page).toHaveURL(/#\/bieu-do$/);

    if (leaveMode === "rail") {
      await page.getByRole("button", { name: "Danh mục", exact: true }).click();
    } else {
      await page.evaluate(() => { window.location.hash = "#/danh-muc"; });
    }
    await expect(page).toHaveURL(/#\/danh-muc$/);

    slow.release();
    await expect(page.getByRole("heading", { name: "Danh mục", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Bàn biểu đồ", exact: true }).click();
    await expect(page).toHaveURL(/#\/bieu-do$/);
    await expect(page.locator("#cv")).toBeVisible();
    await expect(page.locator(".dock")).toHaveAttribute("data-open", "false");
    await expect(page.locator("#codeIn")).not.toBeFocused();
    expect(slow.getCount()).toBe(1);
  });
}

test("F16: đối chứng instruments tải chậm nhưng ở nguyên Bàn biểu đồ vẫn mở trình soạn script đúng một lần", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("v3-ws-dock-open", "false"));
  const slow = await installSlowInstrumentsF16Fixtures(page);
  await page.goto("/#/tong-quan");
  await slow.requested;
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  await openScriptEditorViaPalette(page, "keyboard");
  await expect(page).toHaveURL(/#\/bieu-do$/);

  slow.release();
  await expect(page.locator("#cv")).toBeVisible();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "true");
  await expect(page.locator('button[data-dtab="ed"]')).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#codeIn")).toBeFocused();
  expect(slow.getCount()).toBe(1);

  await page.locator("[data-dock-toggle]").click();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "false");
  await page.getByRole("button", { name: "Danh mục", exact: true }).click();
  await expect(page).toHaveURL(/#\/danh-muc$/);
  await page.getByRole("button", { name: "Bàn biểu đồ", exact: true }).click();
  await expect(page.locator("#cv")).toBeVisible();
  await expect(page.locator(".dock")).toHaveAttribute("data-open", "false");
  expect(slow.getCount()).toBe(1);
});
