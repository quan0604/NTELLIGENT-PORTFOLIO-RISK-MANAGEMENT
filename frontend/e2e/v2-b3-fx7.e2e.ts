import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { createAdmin, psql, psqlScript, stackConfig, workerOnce, writeBackendFile, type StackConfig } from "./v2-b3-stack";

/**
 * FX-7 trên stack HTTPS thật: worker `evaluate-alerts` với `--as-of`/`--observations` cho ba phiên lịch sử,
 * đối chiếu bằng/dưới/trên ngưỡng, chống trùng và cooldown; lịch sử quy tắc và chuông thông báo qua API thật;
 * endpoint admin trên ngày backend hiện tại; đổi tài khoản A→B khi phản hồi của A tới muộn.
 *
 * Chạy khi IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT trỏ tới stack; thiếu thì skip.
 */

const fixturePath = resolve(process.cwd(), "..", "docs", "tv3", "v2", "fixtures", "fx7_alerts.json");
const FIX = JSON.parse(readFileSync(fixturePath, "utf8")) as {
  sessions: string[];
  cooldown_hours: number;
  rules: Array<{ id: string; kind: string; threshold: string }>;
  observations: Array<{ rule_id: string; date: string; value: string }>;
};
const ANSWER_KEYS = ["W-OVER:2026-11-02", "DD-EQ:2026-11-02", "DD-OVER:2026-11-02", "P-EQ:2026-11-02",
  "P-OVER:2026-11-02", "M-YES:2026-11-02", "S-PART:2026-11-02", "S-FAIL:2026-11-02", "W-OVER:2026-11-04"];
const cfg: StackConfig | null = stackConfig();

async function signIn(page: Page, email: string, password: string): Promise<void> {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.locator("#v2-auth-password").evaluate((element, value) => {
    const input = element as HTMLInputElement;
    const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (!setValue) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
    setValue.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }, password);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
}

async function register(context: BrowserContext, origin: string): Promise<{ email: string; password: string }> {
  const email = `b3-fx7-${randomUUID()}@example.com`;
  const password = `Aa1!${randomUUID()}`;
  expect((await context.request.post("/api/v1/auth/register", { data: { email, password }, headers: { Origin: origin } })).status()).toBe(201);
  return { email, password };
}

async function csrfOf(page: Page): Promise<string> {
  return ((await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string }).csrf_token;
}

interface SessionPair { evaluation: string; previous: string }

/** Ngày theo múi giờ sàn XSTC (giống `local_today` của backend), không dựa vào đồng hồ của máy chạy Playwright. */
function exchangeLocalDate(stack: StackConfig): string {
  return psql(stack, "WITH e AS (SELECT timezone tz FROM exchanges WHERE mic='XSTC') SELECT (now() AT TIME ZONE e.tz)::date::text FROM e")[0];
}

/** Hai phiên cuối không sau `localDate` theo đúng lịch XSTC: [phiên đánh giá, phiên liền trước]. */
function sessionsUpTo(stack: StackConfig, localDate: string): SessionPair {
  const rows = psql(stack, `WITH e AS (SELECT calendar_id cal FROM exchanges WHERE mic='XSTC') SELECT tc.session_date::text FROM trading_calendars tc, e WHERE tc.calendar_id=e.cal AND tc.session_date <= DATE '${localDate}' ORDER BY tc.session_date DESC LIMIT 2`);
  expect(rows.length, `lịch XSTC phải có ít nhất hai phiên không sau ${localDate}`).toBe(2);
  return { evaluation: rows[0], previous: rows[1] };
}

/** Nạp ABC/XSTC ở phiên liền trước 10.000 và phiên đánh giá 10.200; trả cặp phiên đã nạp. */
/** Cặp phiên FX-7 đã nạp giá; xóa khi xong file để không để lại giá ABC ở phiên VN hôm nay. */
let casePairs: SessionPair | null = null;

function ensureAdminCasePrices(stack: StackConfig): SessionPair {
  const pair = sessionsUpTo(stack, exchangeLocalDate(stack));
  const abc = psql(stack, "SELECT id FROM assets WHERE symbol='ABC' AND exchange='XSTC' AND is_active");
  expect(abc.length).toBe(1);
  psqlScript(stack, [
    `INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency) VALUES (${abc[0]}, DATE '${pair.previous}', 10000, 'fixture', true, 'VND') ON CONFLICT (asset_id, session_date) DO UPDATE SET close=excluded.close;`,
    `INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency) VALUES (${abc[0]}, DATE '${pair.evaluation}', 10200, 'fixture', true, 'VND') ON CONFLICT (asset_id, session_date) DO UPDATE SET close=excluded.close;`,
  ].join("\n"));
  casePairs = pair;
  return pair;
}

/**
 * Xóa hai dòng giá FX-7 đã nạp. Lý do: ngày "phiên đánh giá" theo giờ sàn VN có thể sau ngày New York
 * trong khoảng 00:00–05:00 UTC; mặc định định giá (phiên có giá mới nhất toàn kho) sẽ chọn ngày đó và các
 * ca chạy sau (B1, T10, giữ T17) gặp 422 `in_future` ở allocation. Chỉ xóa dòng fixture do ca này nạp.
 */
function removeAdminCasePrices(stack: StackConfig, pair: SessionPair): void {
  psqlScript(stack, `DELETE FROM price_history WHERE source='fixture' AND is_simulated AND asset_id=(SELECT id FROM assets WHERE symbol='ABC' AND exchange='XSTC' AND is_active) AND session_date IN (DATE '${pair.previous}', DATE '${pair.evaluation}');`);
}

test.afterAll(() => {
  if (cfg && casePairs) removeAdminCasePrices(cfg, casePairs);
});

/** Khoảng trống gần nhất trên lịch (cuối tuần/nghỉ) trong 20 phiên gần đây. */
function nearestGapProbe(stack: StackConfig): { before: string; nonTradingDay: string } {
  const row = psql(stack, [
    "WITH e AS (SELECT timezone tz, calendar_id cal FROM exchanges WHERE mic='XSTC'),",
    "s AS (SELECT session_date, LAG(session_date) OVER (ORDER BY session_date) AS prev FROM trading_calendars, e WHERE calendar_id=cal AND session_date <= (now() AT TIME ZONE tz)::date)",
    "SELECT session_date::text, prev::text, (prev + INTERVAL '1 day')::date::text FROM s",
    "WHERE prev IS NOT NULL AND session_date - prev > 1 ORDER BY session_date DESC LIMIT 1",
  ].join(" "))[0];
  expect(row, "lịch phải có ít nhất một khoảng cuối tuần/nghỉ gần đây").toBeTruthy();
  const [, before, nonTradingDay] = row.split("|");
  return { before, nonTradingDay };
}

test("FX-7 · worker lịch sử khớp đáp án, lịch sử quy tắc và chuông qua API thật", async ({ browser, baseURL }) => {
  // Ca này chạy `evaluate-alerts` qua exec cho từng phiên (mỗi lần 3–5 s) rồi đếm DB; log đã vượt 45 s ở bước cuối.
  test.setTimeout(120_000);
  test.skip(!cfg, "Cần IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT cho stack thử nghiệm.");
  const stack = cfg as StackConfig;
  const origin = new URL(baseURL ?? "https://localhost:8443").origin;
  const contexts: BrowserContext[] = [];
  try {
    const email = `fx7-owner-${randomUUID()}@example.com`;
    const password = `Aa1!${randomUUID()}`;
    createAdmin(stack, email, password);
    const userId = psql(stack, `SELECT id FROM users WHERE email='${email}'`)[0];
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
    contexts.push(context);
    const page = await context.newPage();
    await signIn(page, email, password);
    const csrf = await csrfOf(page);

    const portfolio = await page.request.post("/api/v1/portfolios", {
      data: { name: "Danh mục FX-7", base_currency: "VND" }, headers: { Origin: origin, "X-CSRF-Token": csrf },
    });
    expect(portfolio.status()).toBe(201);
    const portfolioId = ((await portfolio.json()) as { id: string }).id;
    const assetId = psql(stack, "SELECT id FROM assets WHERE symbol='ABC' AND exchange='XSTC' AND is_active")[0];

    // 15 quy tắc fixture, ánh xạ id. sync_failed chỉ admin được đặt nên chủ quy tắc là admin.
    const idmap: Record<string, string> = {};
    for (const rule of FIX.rules) {
      const body: Record<string, unknown> = {
        kind: rule.kind, threshold: rule.threshold,
        channels: ["M-YES", "S-FAIL"].includes(rule.id) ? ["in_app", "email"] : ["in_app"],
        cooldown_hours: FIX.cooldown_hours, enabled: true,
      };
      if (["weight_above", "drawdown_below", "missing_price"].includes(rule.kind)) body.portfolio_id = portfolioId;
      if (rule.kind === "price_change") body.asset_id = assetId;
      const response = await page.request.post("/api/v1/alert-rules", { data: body, headers: { Origin: origin, "X-CSRF-Token": csrf } });
      expect(response.status(), rule.id).toBe(201);
      idmap[rule.id] = ((await response.json()) as { id: string }).id;
    }
    expect(Object.keys(idmap)).toHaveLength(15);

    const feed = JSON.stringify(FIX.observations.map((row) => ({ rule_id: Number(idmap[row.rule_id]), date: row.date, value: row.value })));
    writeBackendFile(stack, "/tmp/fx7_observations.json", feed);

    const summaries = FIX.sessions.map((day) => workerOnce(stack, "evaluate-alerts", day, "/tmp/fx7_observations.json"))
      .map((result) => result.detail as Record<string, unknown>);
    expect(summaries.map((s) => s.fired)).toEqual([8, 0, 1]);
    expect(summaries.map((s) => s.suppressed)).toEqual([1, 1, 0]);
    expect(summaries[0].suppressed_reasons).toEqual({ duplicate_dedupe_key: 1 });
    expect(summaries[1].suppressed_reasons).toEqual({ cooldown: 1 });

    const events = psql(stack, `SELECT e.dedupe_key, e.status, e.delivery FROM alert_events e JOIN alert_rules r ON r.id=e.rule_id WHERE r.user_id='${userId}' ORDER BY e.id`);
    expect(events).toHaveLength(9);
    const ruleOf = new Map(Object.entries(idmap).map(([key, value]) => [value, key]));
    expect(events.map((row) => row.split("|")[0]).map((key) => { const [id, day] = key.split(":"); return `${ruleOf.get(id)}:${day}`; })).toEqual(ANSWER_KEYS);
    expect(events.filter((row) => row.endsWith("|email_failed"))).toHaveLength(2);

    const notifications = (await (await page.request.get("/api/v1/notifications")).json()) as { unread_count: number; items: unknown[] };
    expect(notifications.unread_count).toBe(9);
    expect(notifications.items).toHaveLength(9);

    // UI: danh sách quy tắc và lịch sử W-OVER (chỉ sự kiện đã bắn/sent, không có sự kiện bị chặn).
    await page.goto("/#/canh-bao");
    await expect(page.getByRole("heading", { name: "Quy tắc cảnh báo" })).toBeVisible();
    const ruleItems = page.locator("li").filter({ has: page.getByRole("button", { name: "Lịch sử" }) });
    await expect(ruleItems).toHaveCount(15);
    const wOver = ruleItems.filter({ hasText: "Tỷ trọng vượt ngưỡng · 20.00" }).nth(2);
    await wOver.getByRole("button", { name: "Lịch sử" }).click();
    const history = page.getByRole("heading", { name: `Lịch sử quy tắc ${idmap["W-OVER"]}` }).locator("..");
    await expect(history).toContainText("Phiên 2026-11-02");
    await expect(history).toContainText("Phiên 2026-11-04");
    await expect(history).not.toContainText("Phiên 2026-11-03");

    // Chuông: 9 chưa đọc, đánh dấu 1 đã đọc còn 8, tải lại vẫn 8. Chuông chỉ tải lại khi đổi người dùng
    // hoặc sau khi đánh dấu, nên tải lại trang một lần để nhận số mới sau khi worker đã bắn thông báo.
    await page.reload();
    const bell = page.getByRole("button", { name: "Thông báo, 9 chưa đọc" });
    await expect(bell).toBeVisible();
    await bell.click();
    await expect(page.locator("#v2-notifications article")).toHaveCount(9);
    await page.getByRole("button", { name: "Đánh dấu đã đọc" }).first().click();
    await expect(page.getByRole("button", { name: "Thông báo, 8 chưa đọc" })).toBeVisible();
    expect(((await (await page.request.get("/api/v1/notifications")).json()) as { unread_count: number }).unread_count).toBe(8);
    await page.reload();
    await expect(page.getByRole("button", { name: "Thông báo, 8 chưa đọc" })).toBeVisible();

    // Chạy lại cả ba phiên: không thêm sự kiện hay thông báo.
    for (const day of FIX.sessions) workerOnce(stack, "evaluate-alerts", day, "/tmp/fx7_observations.json");
    expect(psql(stack, `SELECT count(*) FROM alert_events e JOIN alert_rules r ON r.id=e.rule_id WHERE r.user_id='${userId}'`)[0]).toBe("9");
    expect(((await (await page.request.get("/api/v1/notifications")).json()) as { unread_count: number }).unread_count).toBe(8);
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});

test("FX-7 · endpoint admin, đánh dấu đã đọc và đổi tài khoản A→B với phản hồi tới muộn", async ({ browser, baseURL }) => {
  test.skip(!cfg, "Cần IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT cho stack thử nghiệm.");
  const adminEmail = process.env.IPRM_E2E_ADMIN_EMAIL;
  const adminPassword = process.env.IPRM_E2E_ADMIN_PASSWORD;
  test.skip(!adminEmail || !adminPassword, "Cần IPRM_E2E_ADMIN_EMAIL/PASSWORD cho endpoint admin.");
  const stack = cfg as StackConfig;
  const origin = new URL(baseURL ?? "https://localhost:8443").origin;
  const contexts: BrowserContext[] = [];
  try {
    const pair = ensureAdminCasePrices(stack);
    // Ngày không giao dịch (cuối tuần/nghỉ) chọn về phiên trước khoảng trống, không phải chính ngày đó.
    const gap = nearestGapProbe(stack);
    const snapped = sessionsUpTo(stack, gap.nonTradingDay);
    expect(snapped.evaluation).toBe(gap.before);
    expect(snapped.evaluation).not.toBe(gap.nonTradingDay);
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
    contexts.push(context);

    // Tài khoản A (người dùng thường) tạo 2 quy tắc price_change qua UI.
    const credentialsA = await register(context, origin);
    const page = await context.newPage();
    await signIn(page, credentialsA.email, credentialsA.password);
    await page.goto("/#/canh-bao");
    await expect(page.getByRole("heading", { name: "Quy tắc cảnh báo" })).toBeVisible();
    for (let index = 0; index < 2; index += 1) {
      await page.getByLabel("Loại").selectOption("price_change");
      await page.getByRole("textbox", { name: "Ngưỡng" }).fill("1");
      const option = page.getByLabel("Tài sản").locator("option").filter({ hasText: "ABC · XSTC" }).first();
      await page.getByLabel("Tài sản").selectOption((await option.getAttribute("value")) ?? "");
      const saving = page.waitForResponse((r) => r.url().endsWith("/alert-rules") && r.request().method() === "POST");
      await page.getByRole("button", { name: "Lưu", exact: true }).click();
      expect((await saving).status()).toBe(201);
    }
    await expect(page.locator("li").filter({ has: page.getByRole("button", { name: "Lịch sử" }) })).toHaveCount(2);

    // Endpoint admin trên ngày backend hiện tại; thông báo tới tài khoản A.
    const adminContext = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
    contexts.push(adminContext);
    const login = await adminContext.request.post("/api/v1/auth/login", { data: { email: adminEmail, password: adminPassword }, headers: { Origin: origin } });
    expect(login.status()).toBe(200);
    const adminCsrf = ((await login.json()) as { csrf_token: string }).csrf_token;
    const evaluated = await adminContext.request.post("/api/v1/admin/alerts/evaluate", { headers: { Origin: origin, "X-CSRF-Token": adminCsrf } });
    expect(evaluated.status()).toBe(202);
    const summary = (await evaluated.json()) as { fired: number; as_of: string };
    // as_of phải đúng phiên đã nạp giá 10.200 (phiên gần nhất không sau ngày backend).
    expect(summary.as_of).toBe(pair.evaluation);
    expect(summary.fired).toBeGreaterThanOrEqual(2);

    // Chuông của A: 2 chưa đọc, đánh dấu 1 còn 1.
    await page.reload();
    const bellA = page.getByRole("button", { name: "Thông báo, 2 chưa đọc" });
    await expect(bellA).toBeVisible();
    await bellA.click();
    await expect(page.locator("#v2-notifications article")).toHaveCount(2);
    await page.getByRole("button", { name: "Đánh dấu đã đọc" }).first().click();
    await expect(page.getByRole("button", { name: "Thông báo, 1 chưa đọc" })).toBeVisible();
    expect(((await (await page.request.get("/api/v1/notifications")).json()) as { unread_count: number }).unread_count).toBe(1);
    await page.keyboard.press("Escape");

    // Đổi tài khoản A→B: B có 0 thông báo. Giữ phản hồi (thật) của A lại, đăng nhập B, rồi mới thả ra.
    const credentialsB = await register(context, origin);
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolveGate) => { release = resolveGate; });
    let caughtA: () => void = () => undefined;
    const caught = new Promise<void>((resolveCaught) => { caughtA = resolveCaught; });
    let holdNext = true;
    await page.route("**/api/v1/notifications", async (route) => {
      if (route.request().method() !== "GET" || !holdNext) return route.continue();
      holdNext = false;
      const response = await route.fetch();
      caughtA();
      await gate;
      try { await route.fulfill({ response }); } catch { /* phiên A đã đóng; phản hồi muộn bị bỏ */ }
    });
    await page.reload({ waitUntil: "domcontentloaded" });
    await caught;
    await page.getByRole("button", { name: "Đăng xuất" }).click();
    await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
    await page.getByLabel("Email", { exact: true }).fill(credentialsB.email);
    await page.locator("#v2-auth-password").evaluate((element, value) => {
      const input = element as HTMLInputElement;
      const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
      if (!setValue) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
      setValue.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }, credentialsB.password);
    await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
    await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
    await expect(page.getByRole("button", { name: "Thông báo, 0 chưa đọc" })).toBeVisible();

    release();
    await page.waitForTimeout(800);
    // Danh sách và số chưa đọc vẫn thuộc B (0), không bị phản hồi muộn của A (1) ghi đè.
    await expect(page.getByRole("button", { name: "Thông báo, 0 chưa đọc" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Thông báo, 1 chưa đọc" })).toHaveCount(0);
    await page.getByRole("button", { name: "Thông báo, 0 chưa đọc" }).click();
    await expect(page.getByText("Chưa có thông báo.")).toBeVisible();
    await page.unroute("**/api/v1/notifications");
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});
