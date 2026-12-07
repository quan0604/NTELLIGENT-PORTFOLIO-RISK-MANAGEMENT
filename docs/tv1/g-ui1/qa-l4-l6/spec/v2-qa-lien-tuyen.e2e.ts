import { randomBytes, randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

/**
 * QA liên tuyến L4–L6 trên cây ghép: đăng nhập bằng form v2 (SessionProvider), chọn danh mục,
 * sang Giao dịch, mở Rủi ro theo danh mục đang chọn, lưu hồ sơ rủi ro, rồi đăng xuất.
 * Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;

async function fillPassword(page: Page, selector: string, password: string) {
  await page.locator(selector).evaluate((element, value) => {
    const input = element as HTMLInputElement;
    const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (!setValue) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
    setValue.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }, password);
}

async function register(page: Page, email: string, password: string) {
  const reply = await page.request.post("/api/v1/auth/register", {
    headers: { Origin: origin },
    data: { email, password },
  });
  expect(reply.status(), `đăng ký ${email}: ${await reply.text()}`).toBe(201);
}

async function signInV2(page: Page, email: string, password: string) {
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await page.locator("#v2-auth-email").fill(email);
  await fillPassword(page, "#v2-auth-password", password);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
}

function navLink(page: Page, name: string) {
  return page.getByRole("navigation", { name: "Điều hướng chính" }).getByRole("link", { name, exact: true }).filter({ visible: true });
}

test("QA liên tuyến · SessionProvider, danh mục xuyên tuyến, CSRF, hồ sơ và đăng xuất", async ({ page }) => {
  const email = `qa-lt-${randomUUID()}@example.com`;
  const password = `Aa7!${randomBytes(18).toString("hex")}`;
  await register(page, email, password);

  await page.goto("/");
  await signInV2(page, email, password);

  // Dựng hai danh mục qua API để lựa chọn trên thanh trên có ý nghĩa (mục tiêu không đứng đầu).
  const me = await page.request.get("/api/v1/auth/me");
  expect(me.ok()).toBe(true);
  const { csrf_token: csrf } = (await me.json()) as { csrf_token: string };
  const headers = () => ({ "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID(), Origin: origin });
  const tag = `${Date.now().toString(36)}${randomUUID().slice(0, 4)}`;
  const fillerName = `0 QA đầu ${tag}`;
  const targetName = `QA liên tuyến ${tag}`;
  const filler = await page.request.post("/api/v1/portfolios", { headers: headers(), data: { name: fillerName, base_currency: "USD" } });
  expect(filler.status()).toBe(201);
  const created = await page.request.post("/api/v1/portfolios", { headers: headers(), data: { name: targetName, base_currency: "USD" } });
  expect(created.status()).toBe(201);
  const targetId = ((await created.json()) as { id: string }).id;
  for (const trade of [
    { type: "deposit", trade_date: "2026-10-13", amount: "1000.00" },
    { type: "buy", trade_date: "2026-10-14", symbol: "AAPL", quantity: "5", price: "100.00", fee: "2.00" },
  ]) {
    const reply = await page.request.post(`/api/v1/portfolios/${targetId}/transactions`, { headers: headers(), data: trade });
    expect(reply.status(), `seed ${trade.type}: ${await reply.text()}`).toBe(201);
  }

  // Tải lại để danh sách danh mục của shell có dữ liệu vừa tạo, rồi chọn danh mục đích.
  await page.reload();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
  const select = page.locator("#v2-portfolio");
  await expect(select).toBeEnabled({ timeout: 20_000 });
  await expect(select.locator(`option[value="${targetId}"]`)).toHaveCount(1);
  await select.selectOption(targetId);
  await expect(page).toHaveURL(new RegExp(`p=${targetId}`));

  // Danh mục → Giao dịch: lựa chọn còn đúng và ghi qua form là ghi có CSRF.
  await navLink(page, "Giao dịch").click();
  await expect(page).toHaveURL(new RegExp(`#/giao-dich\\?p=${targetId}`));
  await expect(page.locator("#v2-portfolio")).toHaveValue(targetId);
  const rows = page.getByRole("table", { name: "Lịch sử giao dịch" }).locator("tbody tr");
  await expect(rows).toHaveCount(2);

  const writeRequest = page.waitForRequest((request) =>
    request.method() === "POST" && new URL(request.url()).pathname === `/api/v1/portfolios/${targetId}/transactions`,
  );
  await page.getByRole("button", { name: "＋ Thêm giao dịch", exact: true }).click();
  await page.locator("#transaction-type").selectOption("deposit");
  await page.locator("#transaction-date").fill("2026-10-15");
  await page.locator("#transaction-amount").fill("200.00");
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  const depositRequest = await writeRequest;
  expect(depositRequest.headers()["x-csrf-token"], "thao tác ghi từ SessionProvider phải mang CSRF").toBe(csrf);
  await expect(page.getByRole("status").filter({ hasText: "Giao dịch đã được ghi. Lịch sử và số dư đã được tải lại." }))
    .toBeVisible({ timeout: 15_000 });
  await expect(rows).toHaveCount(3);

  // Giao dịch → Rủi ro theo danh mục đang chọn.
  const riskReply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${targetId}/risk` && response.request().method() === "GET",
  );
  await navLink(page, "Rủi ro").click();
  await expect(page).toHaveURL(new RegExp(`#/rui-ro\\?p=${targetId}`));
  expect((await riskReply).status()).toBe(200);
  await expect(page.getByRole("heading", { name: "Rủi ro danh mục" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Rủi ro danh mục" })).toBeVisible();
  await expect(page.locator("#v2-portfolio")).toHaveValue(targetId);
  // Đối chiếu danh mục của số liệu với danh mục đang chọn.
  const riskReplyBody = await (await riskReply).json() as { portfolio_id: string };
  expect(riskReplyBody.portfolio_id).toBe(targetId);

  // Rủi ro → Hồ sơ rủi ro: lưu bằng CSRF của phiên, rồi tải lại thấy giá trị đã lưu.
  const profileLoaded = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/profile/risk" && response.request().method() === "GET",
  );
  await navLink(page, "Hồ sơ rủi ro").click();
  await expect(page).toHaveURL(new RegExp(`#/ho-so-rui-ro\\?p=${targetId}`));
  expect((await profileLoaded).status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Hồ sơ rủi ro" })).toBeVisible();

  const saveReply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/profile/risk" && response.request().method() === "PUT",
  );
  const saveRequest = page.waitForRequest((request) =>
    new URL(request.url()).pathname === "/api/v1/profile/risk" && request.method() === "PUT",
  );
  await page.locator("#v2-risk-goal").selectOption("balanced_growth");
  await page.locator("#v2-risk-horizon").fill("12");
  await page.locator("#v2-risk-volatility").selectOption("medium");
  await page.locator("#v2-risk-loss").fill("25.00");
  await page.locator("#v2-risk-liquidity").selectOption("medium");
  await page.locator("#v2-risk-style").selectOption("mixed");
  await page.getByRole("button", { name: "Lưu hồ sơ", exact: true }).click();
  expect((await saveRequest).headers()["x-csrf-token"], "lưu hồ sơ phải mang CSRF").toBe(csrf);
  expect((await saveReply).status()).toBe(200);
  await expect(page.getByRole("status").filter({ hasText: "Hồ sơ rủi ro đã được lưu." })).toBeVisible();

  await page.reload();
  await expect(page.locator("#v2-risk-horizon")).toHaveValue("12");
  await expect(page.locator("#v2-risk-loss")).toHaveValue("25.00");
  await expect(page.locator("#v2-risk-goal")).toHaveValue("balanced_growth");

  // Đăng xuất: 204, mất điều hướng; tải lại nhận /auth/me 401 và vẫn ở màn đăng nhập.
  const logoutReply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/auth/logout" && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  expect((await logoutReply).status()).toBe(204);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);

  const sessionReply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/auth/me",
  );
  await page.reload();
  expect((await sessionReply).status()).toBe(401);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);

  // Tài khoản khác đăng nhập không thấy trạng thái của tài khoản cũ.
  const emailB = `qa-lt-b-${randomUUID()}@example.com`;
  const passwordB = `Aa7!${randomBytes(18).toString("hex")}`;
  await register(page, emailB, passwordB);
  const oldAccountCalls: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.includes(targetId)) oldAccountCalls.push(`${request.method()} ${path}`);
  });
  await signInV2(page, emailB, passwordB);
  console.log(`[QA] Sau đăng nhập tài khoản mới, URL còn giữ: ${page.url()}`);
  // Yêu cầu: trạng thái tài khoản cũ phải bị xóa sau đăng xuất; URL còn p=<id cũ> là trạng thái còn sót.
  expect.soft(page.url(), "URL còn giữ danh mục của tài khoản cũ").not.toContain(targetId);
  await expect(page.locator("#v2-portfolio")).not.toContainText(targetName);
  await expect(page.locator("#v2-portfolio")).not.toContainText(fillerName);
  await navLink(page, "Hồ sơ rủi ro").click();
  await expect(page.getByRole("status").filter({ hasText: "Bạn chưa thiết lập hồ sơ." })).toBeVisible();
  await expect(page.locator("#v2-risk-horizon")).not.toHaveValue("12");
  console.log(`[QA] Số yêu cầu chạm danh mục của tài khoản cũ sau khi đăng nhập tài khoản mới: ${oldAccountCalls.length}`);
  expect(oldAccountCalls, "không gọi API tới danh mục của tài khoản cũ").toEqual([]);
});
