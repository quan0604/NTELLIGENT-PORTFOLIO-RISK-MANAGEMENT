import { randomBytes, randomUUID } from "node:crypto";
import { expect, type Page } from "@playwright/test";
import { seed, test } from "./fixtures";

/**
 * B4 · kịch bản 13 của T37: trạng thái bật/tắt trợ lý AI thuộc từng tài khoản.
 * A bật rồi tải lại (tóm tắt chạy được), tắt rồi tải lại (bị chặn), sau đó B đăng nhập
 * ở phiên riêng và chỉ thấy trạng thái của B. Trạng thái đã lưu đối chiếu thêm qua GET /profile.
 *
 * Chỉ chạy trên stack HTTPS v2 với IPRM_AI_PROVIDER=stub và IPRM_E2E_V2=on.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const DISABLED_TEXT = "Trợ lý AI đang tắt.";

async function fillSecret(page: Page, selector: string, value: string): Promise<void> {
  await page.locator(selector).evaluate((element, secret) => {
    const input = element as HTMLInputElement;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (!setter) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
    setter.call(input, secret);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }, value);
}

/** Đăng ký rồi đăng nhập bằng form v2 thật; trả email để đối chiếu nếu cần. */
async function registerAndSignIn(page: Page): Promise<{ email: string; password: string }> {
  const account = { email: `t37-${randomUUID()}@example.com`, password: `Aa7!${randomBytes(18).toString("hex")}` };
  await page.goto("/");
  await page.getByRole("button", { name: "Đăng ký", exact: true }).click();
  await page.getByLabel("Email", { exact: true }).fill(account.email);
  await fillSecret(page, "#v2-auth-password", account.password);
  await fillSecret(page, "#v2-auth-confirmation", account.password);
  await page.getByRole("button", { name: "Tạo tài khoản", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Tạo tài khoản thành công." })).toBeVisible();
  await fillSecret(page, "#v2-auth-password", account.password);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
  return account;
}

interface AssistantSettings {
  assistant_enabled: boolean;
  assistant_enabled_at: string | null;
}

async function savedSettings(page: Page): Promise<AssistantSettings> {
  const reply = await page.request.get("/api/v1/profile");
  expect(reply.status(), "GET /profile đọc trạng thái đã lưu").toBe(200);
  return await reply.json() as AssistantSettings;
}

async function expectProfileStateFromGet(
  page: Page,
  expected: boolean,
  transition: "reload" | "navigate",
): Promise<void> {
  const profileGet = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/profile" && response.request().method() === "GET",
  );
  if (transition === "reload") await page.reload();
  else await page.goto("/#/ho-so-rui-ro");

  const response = await profileGet;
  expect(response.status(), "GET /profile đọc trạng thái đã lưu").toBe(200);
  expect(((await response.json()) as AssistantSettings).assistant_enabled, "GET /profile là nguồn trạng thái UI").toBe(expected);
  await expect(page.getByRole("heading", { name: "Hồ sơ rủi ro", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByLabel(expected ? "Bật trợ lý AI" : "Tắt trợ lý AI")).toBeChecked({ timeout: 10_000 });
  await expect(page.getByLabel(expected ? "Tắt trợ lý AI" : "Bật trợ lý AI")).not.toBeChecked();
}

/** Danh mục USD có sổ tối thiểu theo fixture seed để tóm tắt AI (stub) có dữ kiện. */
async function createSeededPortfolio(page: Page, name: string): Promise<string> {
  // Chỉ đọc CSRF một lần cho cả danh mục và hai giao dịch của nó.
  const session = await page.request.get("/api/v1/auth/me");
  expect(session.ok()).toBe(true);
  const csrf = ((await session.json()) as { csrf_token: string }).csrf_token;
  const created = await page.request.post("/api/v1/portfolios", {
    headers: { "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID(), Origin: origin },
    data: { name, base_currency: "USD" },
  });
  expect(created.status(), `tạo danh mục: ${await created.text()}`).toBe(201);
  const portfolioId = ((await created.json()) as { id: string }).id;
  for (const trade of [
    { type: "deposit", trade_date: seed.depositDate, amount: seed.deposit },
    {
      type: "buy", trade_date: seed.buyDate, symbol: seed.symbol,
      quantity: seed.buyQuantity, price: seed.buyPrice, fee: seed.buyFee,
    },
  ]) {
    const reply = await page.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
      headers: { "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID(), Origin: origin },
      data: trade,
    });
    expect(reply.status(), `ghi ${trade.type}: ${await reply.text()}`).toBe(201);
  }
  return portfolioId;
}

/** Mở Danh mục và đặt ngày chốt để thẻ Tóm tắt AI sẵn sàng gọi API. */
async function openAssistant(page: Page, portfolioId: string, asOf: string): Promise<void> {
  await page.goto(`/#/danh-muc?p=${encodeURIComponent(portfolioId)}`);
  // Danh sách danh mục được tải khi ứng dụng khởi động; danh mục tạo qua API sau đó chưa có trong danh sách
  // đang nằm trong bộ nhớ. Tải lại để đọc lại danh sách, không đổi điều kiện của ca.
  await page.reload();
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill(asOf);
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText(`Ngày chốt ${asOf}`, { exact: false }))
    .toBeVisible({ timeout: 20_000 });
}

async function expectSummaryBlocked(page: Page, portfolioId: string): Promise<void> {
  const reply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/assistant/summary` &&
    response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Tạo tóm tắt", exact: true }).click();
  expect((await reply).status(), "tài khoản đang tắt phải bị chặn").toBe(403);
  await expect(page.getByRole("alert").filter({ hasText: DISABLED_TEXT })).toBeVisible();
}

async function expectSummaryWorks(page: Page, portfolioId: string): Promise<void> {
  const reply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/assistant/summary` &&
    response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Tạo tóm tắt", exact: true }).click();
  const response = await reply;
  expect(response.status(), "tài khoản đang bật phải tạo được tóm tắt").toBe(200);
  const summary = (await response.json()) as { output: { headline: string } };
  await expect(page.getByRole("heading", { name: summary.output.headline, exact: true })).toBeVisible();
}

/** Bật/tắt qua Hồ sơ, chờ PATCH thật rồi đối chiếu thông báo xác nhận. */
async function setAssistant(page: Page, enabled: boolean): Promise<void> {
  await page.goto("/#/ho-so-rui-ro");
  await expect(page.getByRole("heading", { name: "Hồ sơ rủi ro", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel(enabled ? "Bật trợ lý AI" : "Tắt trợ lý AI").check();
  const reply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/profile" && response.request().method() === "PATCH",
  );
  await page.getByRole("button", { name: "Lưu lựa chọn", exact: true }).click();
  const response = await reply;
  expect(response.status()).toBe(200);
  expect(((await response.json()) as AssistantSettings).assistant_enabled).toBe(enabled);
  await expect(
    page.getByRole("status").filter({ hasText: `Máy chủ xác nhận đã lưu: trợ lý AI ${enabled ? "đang bật." : "đang tắt."}` }),
  ).toBeVisible();
}

test("B4 FX-8 · A bật/tắt trợ lý AI qua tải lại; B đăng nhập thấy đúng trạng thái của B", async ({ page, browser }) => {
  test.setTimeout(120_000);
  await registerAndSignIn(page);
  const portfolioA = await createSeededPortfolio(page, `T37 AI A ${Date.now().toString(36)}`);
  expect((await savedSettings(page)).assistant_enabled, "tài khoản mới mặc định tắt").toBe(false);
  await openAssistant(page, portfolioA, seed.demoAsOf);
  await expectSummaryBlocked(page, portfolioA);

  // A bật, tải lại trang: trạng thái đã lưu ở máy chủ và tóm tắt chạy được sau tải lại.
  await setAssistant(page, true);
  expect((await savedSettings(page)).assistant_enabled).toBe(true);
  await page.reload();
  await openAssistant(page, portfolioA, seed.demoAsOf);
  await expectSummaryWorks(page, portfolioA);

  // A tắt, tải lại trang: trạng thái đã tắt vẫn giữ và tóm tắt bị chặn.
  await setAssistant(page, false);
  expect((await savedSettings(page)).assistant_enabled).toBe(false);
  await page.reload();
  await openAssistant(page, portfolioA, seed.demoAsOf);
  await expectSummaryBlocked(page, portfolioA);

  // Nginx api_by_ip là 120r/m (2 req/s, burst=60). Phần A đã dùng ~60 lượt gọi qua cùng IP;
  // chờ cửa sổ nạp lại trước khi mở phiên B độc lập để không nới chính sách ingress.
  await page.waitForTimeout(30_000);

  // B ở phiên riêng: mặc định tắt, bật thì chạy; A vẫn tắt, B tải lại vẫn bật.
  const contextB = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const pageB = await contextB.newPage();
  try {
    await registerAndSignIn(pageB);
    const portfolioB = await createSeededPortfolio(pageB, `T37 AI B ${Date.now().toString(36)}`);
    expect((await savedSettings(pageB)).assistant_enabled, "B mặc định tắt").toBe(false);
    await openAssistant(pageB, portfolioB, seed.demoAsOf);
    await expectSummaryBlocked(pageB, portfolioB);

    await setAssistant(pageB, true);
    expect((await savedSettings(pageB)).assistant_enabled).toBe(true);
    await openAssistant(pageB, portfolioB, seed.demoAsOf);
    await expectSummaryWorks(pageB, portfolioB);

    expect((await savedSettings(page)).assistant_enabled, "bật của B không đổi trạng thái của A").toBe(false);

    await pageB.waitForTimeout(10_000);
    await pageB.reload();
    await openAssistant(pageB, portfolioB, seed.demoAsOf);
    await expectSummaryWorks(pageB, portfolioB);
  } finally {
    await contextB.close();
  }
});

test("B4 FX-8 · GET /profile giữ công tắc sau reload và đổi tài khoản", async ({ page }) => {
  test.setTimeout(60_000);
  // Chờ cửa sổ api_by_ip nạp lại đầy sau ca A/B phía trước trên cùng IP loopback.
  await page.waitForTimeout(30_000);
  await registerAndSignIn(page);
  await setAssistant(page, true);
  await expectProfileStateFromGet(page, true, "reload");

  await setAssistant(page, false);
  await expectProfileStateFromGet(page, false, "reload");

  // Đổi tài khoản: B mặc định tắt và công tắc phải hiện trạng thái của B, không phải của A.
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible({ timeout: 20_000 });
  await registerAndSignIn(page);
  await expectProfileStateFromGet(page, false, "navigate");
});
