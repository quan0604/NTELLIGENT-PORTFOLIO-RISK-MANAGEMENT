import { expect, test, type Page } from "@playwright/test";
import { QUOTE_STALE_MS, staleState } from "../src/v2/workspace/live-model";

type Account = "A" | "B";
type Outcome = 200 | 401 | 500;

const accounts = {
  A: { id: "u-a", email: "a@example.test", name: "Alpha A", csrf: "csrf-a", portfolio: "Danh mục A" },
  B: { id: "u-b", email: "b@example.test", name: "Beta B", csrf: "csrf-b", portfolio: "Danh mục B" },
} as const;

function gate() {
  let release!: () => void;
  const promise = new Promise<void>((resolve) => { release = resolve; });
  return { promise, release };
}

async function installIsolationFixture(
  page: Page,
  outcome: Outcome,
  options?: { holdSessionsForA?: boolean; withInstrument?: boolean; skipHoldPortfolios?: boolean },
) {
  let active: Account | null = "A";
  let generation = 1;
  let held = false;
  const requested = gate();
  const resume = gate();
  const sessionsRequested = gate();
  const sessionsResume = gate();
  let sessionsHeld = false;
  let streamProbes = 0;
  let expireStream = false;
  const writes: { account: Account | null; csrf: string | undefined; path: string; body: unknown }[] = [];

  // Deliberately model a transport that completes even after the caller aborts.
  await page.addInitScript(() => {
    const nativeFetch = window.fetch.bind(window);
    const state = window as unknown as {
      __f08Consumed: number;
      __sseCreated: number;
      __sseLast: { readyState: number; dispatchEvent: (event: Event) => boolean; onerror: ((event: Event) => void) | null } | null;
    };
    state.__f08Consumed = 0;
    state.__sseCreated = 0;
    state.__sseLast = null;
    window.fetch = async (input, init) => {
      const { signal: _signal, ...withoutSignal } = init ?? {};
      const response = await nativeFetch(input, withoutSignal);
      if (response.headers.get("x-f08-held") === "yes") {
        const readJson = response.json.bind(response);
        response.json = async () => {
          const body = await readJson();
          state.__f08Consumed += 1;
          return body;
        };
      }
      return response;
    };
    class FixtureStream extends EventTarget {
      static CONNECTING = 0;
      static OPEN = 1;
      static CLOSED = 2;
      readyState = 1;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor(_url: string | URL) {
        super();
        state.__sseCreated += 1;
        state.__sseLast = this;
        setTimeout(() => {
          if (this.readyState === 1) this.onopen?.(new Event("open"));
        }, 0);
      }
      close() { this.readyState = 2; }
    }
    (window as unknown as { EventSource: typeof EventSource }).EventSource = FixtureStream as unknown as typeof EventSource;
  });

  const session = (key: Account) => ({
    user: { id: accounts[key].id, email: accounts[key].email, display_name: accounts[key].name, role: "user" },
    csrf_token: accounts[key].csrf,
    session_expires_at: "2030-01-01T00:00:00Z",
  });
  const portfolio = (key: Account, version: number) => ({
    id: `p-${key}`, name: key === "A" && version > 1 ? "Danh mục A mới" : accounts[key].portfolio,
    description: null, base_currency: "USD", transaction_count: key === "A" ? 1 : 2,
    created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
  });

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === "/api/v1/auth/me") {
      await route.fulfill(active ? { json: session(active) } : { status: 401, json: { error: { code: "unauthenticated" } } });
    } else if (path === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
    } else if (path === "/api/v1/auth/login" && req.method() === "POST") {
      const body = req.postDataJSON() as { email: string };
      active = body.email === accounts.A.email ? "A" : body.email === accounts.B.email ? "B" : null;
      if (!active) { await route.fulfill({ status: 401, json: { error: { code: "invalid_credentials" } } }); return; }
      generation += 1;
      await route.fulfill({ json: session(active) });
    } else if (path === "/api/v1/auth/logout") {
      active = null;
      await route.fulfill({ status: 204 });
    } else if (path === "/api/v1/profile" && req.method() === "GET") {
      await route.fulfill({ json: { notify_email: true, notify_in_app: true, assistant_enabled: true } });
    } else if (path === "/api/v1/auth/sessions" && req.method() === "GET") {
      const owner = active;
      if (!owner) {
        await route.fulfill({ status: 401, json: { error: { code: "session_expired" } } });
        return;
      }
      const listFor = (key: Account) => ({
        items: [{
          id: `s-${key}`,
          created_at: "2026-12-12T08:00:00Z",
          last_seen_at: "2026-12-12T08:30:00Z",
          expires_at: "2030-01-01T00:00:00Z",
          device: key === "A" ? "A-Secret-Device" : "B-Device",
          is_current: true,
        }],
      });
      if (owner === "A" && !sessionsHeld && options?.holdSessionsForA) {
        sessionsHeld = true;
        sessionsRequested.release();
        await sessionsResume.promise;
        await route.fulfill({ headers: { "x-f08-held": "yes" }, json: listFor("A") });
        return;
      }
      await route.fulfill({ json: listFor(owner) });
    } else if (/^\/api\/v1\/auth\/sessions\/[^/]+$/.test(path) && req.method() === "DELETE") {
      if (!active || req.headers()["x-csrf-token"] !== accounts[active].csrf) {
        await route.fulfill({ status: 403, json: { error: { code: "csrf_failed" } } });
        return;
      }
      await route.fulfill({ status: 204 });
    } else if (path === "/api/v1/stream" && req.method() === "GET") {
      streamProbes += 1;
      if (expireStream || !active) {
        active = null;
        await route.fulfill({ status: 401, json: { error: { code: "session_expired", message: "Phiên đăng nhập đã hết hạn." } } });
        return;
      }
      await route.fulfill({ status: 200, contentType: "text/event-stream", body: ": ok\n\n" });
    } else if (path === "/api/v1/instruments" && req.method() === "GET" && options?.withInstrument) {
      await route.fulfill({
        json: {
          items: [{
            id: 1,
            symbol: "BTCUSD",
            name: "Bitcoin",
            kind: "crypto",
            source: "simulated",
            quote_currency: "USD",
            price_decimals: 2,
            sort_order: 1,
            asset_id: null,
            is_live: false,
            last: "95000",
            day_change_pct: "1.2",
            flagged: true,
          }],
        },
      });
    } else if (path === "/api/v1/portfolios" && req.method() === "GET") {
      const owner = active;
      const version = generation;
      if (owner === "A" && !held && !options?.skipHoldPortfolios) {
        held = true;
        requested.release();
        await resume.promise;
        if (outcome !== 200) {
          await route.fulfill({ status: outcome, headers: { "x-f08-held": "yes" }, json: {
            error: { code: outcome === 401 ? "session_expired" : "fixture_failure", message: "Lỗi cũ của A" },
          } });
          return;
        }
        await route.fulfill({ headers: { "x-f08-held": "yes" }, json: { items: [portfolio(owner, version)] } });
      } else {
        await route.fulfill({ json: { items: owner ? [portfolio(owner, version)] : [] } });
      }
    } else if (/^\/api\/v1\/portfolios\/p-[AB]\/transactions$/.test(path) && req.method() === "POST") {
      const csrf = req.headers()["x-csrf-token"];
      const owner = path.includes("/p-A/") ? "A" : "B";
      if (!active || active !== owner || csrf !== accounts[owner].csrf) {
        await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
        return;
      }
      const body = req.postDataJSON() as Record<string, unknown>;
      writes.push({ account: active, csrf, path, body });
      await route.fulfill({ status: 201, json: { id: "tx-b", portfolio_id: "p-B", ...body } });
    } else if (req.method() !== "GET") {
      writes.push({ account: active, csrf: req.headers()["x-csrf-token"], path, body: req.postDataJSON() });
      await route.fulfill({ status: 204 });
    } else if (path === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
    } else {
      await route.fulfill({ json: { items: [] } });
    }
  });
  return {
    requested: requested.promise,
    release: resume.release,
    sessionsRequested: sessionsRequested.promise,
    releaseSessions: sessionsResume.release,
    triggerStreamExpiry: () => { expireStream = true; },
    getStreamProbes: () => streamProbes,
    writes,
  };
}

async function signIn(page: Page, key: Account) {
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
  await page.locator("#em").fill(accounts[key].email);
  await page.locator("#pw").fill("fixture-password-123");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("button", { name: `Tài khoản ${accounts[key].name}` })).toBeVisible();
}

async function signOut(page: Page, key: Account) {
  await page.getByRole("button", { name: `Tài khoản ${accounts[key].name}` }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
}

async function openPortfolio(page: Page) {
  await page.evaluate(() => { window.location.hash = "#/danh-muc"; });
}

for (const outcome of [200, 401, 500] as const) {
  test(`delayed account responses do not change the active account (${outcome})`, async ({ page }) => {
    const fixture = await installIsolationFixture(page, outcome);
    await page.goto("/#/danh-muc");
    await fixture.requested;
    await signOut(page, "A");
    await signIn(page, "B");
    await openPortfolio(page);
    await expect(page.locator(".crumb")).toHaveText("Danh mục B");
    fixture.release();
    await page.waitForFunction(() => (window as unknown as { __f08Consumed: number }).__f08Consumed > 0);
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    await expect(page.getByRole("button", { name: "Tài khoản Beta B" })).toBeVisible();
    await expect(page.locator(".crumb")).toHaveText("Danh mục B");
    await expect(page.getByText("Danh mục A", { exact: true })).toHaveCount(0);
    await expect(page.locator(".toasts .toast")).toHaveCount(0);
  });
}

test("an earlier A session cannot replace a later A session after A/B/A", async ({ page }) => {
  const fixture = await installIsolationFixture(page, 200);
  await page.goto("/#/danh-muc");
  await fixture.requested;
  await signOut(page, "A");
  await signIn(page, "B");
  await signOut(page, "B");
  await signIn(page, "A");
  await openPortfolio(page);
  await expect(page.locator(".crumb")).toHaveText("Danh mục A mới");
  fixture.release();
  await page.waitForFunction(() => (window as unknown as { __f08Consumed: number }).__f08Consumed > 0);
  await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  await expect(page.locator(".crumb")).toHaveText("Danh mục A mới");
  await expect(page.locator(".toasts .toast")).toHaveCount(0);
});

test("quote freshness uses the 20-second boundary", () => {
  expect(QUOTE_STALE_MS).toBe(20_000);
  expect(staleState(1_000, 20_000, QUOTE_STALE_MS)).toBe("live");
  expect(staleState(1_000, 21_000, QUOTE_STALE_MS)).toBe("live");
  expect(staleState(1_000, 21_001, QUOTE_STALE_MS)).toBe("stale");
});

test("a late A response cannot redirect a B transaction or change its selection", async ({ page }) => {
  const fixture = await installIsolationFixture(page, 200);
  try {
    await page.goto("/#/danh-muc");
    await fixture.requested;
    await signOut(page, "A");
    await signIn(page, "B");
    await openPortfolio(page);
    await expect(page.locator(".crumb")).toHaveText("Danh mục B");
    await page.getByRole("button", { name: "Thêm giao dịch", exact: true }).first().click();
    const drawer = page.getByRole("dialog", { name: "Thêm giao dịch" });
    await drawer.locator("#f1").selectOption("deposit");
    await drawer.locator("#f4").fill("25");
    await drawer.locator("#f5").fill("13/10/2026");
    const submitted = page.waitForResponse((response) =>
      response.request().method() === "POST" && new URL(response.url()).pathname.endsWith("/transactions"));
    await drawer.getByRole("button", { name: "Lưu giao dịch" }).click();
    expect((await submitted).status()).toBe(201);
    await expect(drawer).toBeHidden();
    expect(fixture.writes).toHaveLength(1);
    expect(fixture.writes[0]).toMatchObject({
      account: "B", csrf: "csrf-b", path: "/api/v1/portfolios/p-B/transactions",
      body: { type: "deposit" },
    });
    fixture.release();
    await page.waitForFunction(() => (window as unknown as { __f08Consumed: number }).__f08Consumed > 0);
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    await expect(page.locator(".crumb")).toHaveText("Danh mục B");
    await expect(page.getByRole("button", { name: "Tài khoản Beta B" })).toBeVisible();
    expect(fixture.writes).toHaveLength(1);
  } finally {
    fixture.release();
  }
});

test("revoked or expired SSE stream stops reconnecting and redirects to sign-in", async ({ page }) => {
  const fixture = await installIsolationFixture(page, 200, { withInstrument: true, skipHoldPortfolios: true });
  await page.goto("/#/canh-bao");
  await expect(page.getByRole("button", { name: "Tài khoản Alpha A" })).toBeVisible();
  await page.waitForFunction(() => (window as unknown as { __sseCreated: number }).__sseCreated === 1);

  fixture.triggerStreamExpiry();
  await page.evaluate(() => {
    const state = window as unknown as {
      __sseLast: { readyState: number; onerror: ((event: Event) => void) | null } | null;
    };
    const stream = state.__sseLast;
    if (!stream) throw new Error("SSE stream was not created");
    stream.readyState = 2;
    stream.onerror?.(new Event("error"));
  });

  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
  expect(fixture.getStreamProbes()).toBe(1);
  const createdAfterExpiry = await page.evaluate(() => (window as unknown as { __sseCreated: number }).__sseCreated);
  await page.waitForTimeout(200);
  const createdLater = await page.evaluate(() => (window as unknown as { __sseCreated: number }).__sseCreated);
  expect(createdLater).toBe(createdAfterExpiry);
});

test("late session list response from A does not bleed into B profile", async ({ page }) => {
  const fixture = await installIsolationFixture(page, 200, { holdSessionsForA: true });
  try {
    await page.goto("/#/ho-so");
    await fixture.sessionsRequested;
    await signOut(page, "A");
    await signIn(page, "B");
    await page.evaluate(() => { window.location.hash = "#/ho-so"; });
    await expect(page.getByText("B-Device", { exact: true })).toBeVisible();
    fixture.releaseSessions();
    await page.waitForFunction(() => (window as unknown as { __f08Consumed: number }).__f08Consumed > 0);
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    await expect(page.getByText("B-Device", { exact: true })).toBeVisible();
    await expect(page.getByText("A-Secret-Device", { exact: true })).toHaveCount(0);
    await expect(page.locator(".toasts .toast")).toHaveCount(0);
  } finally {
    fixture.releaseSessions();
  }
});
