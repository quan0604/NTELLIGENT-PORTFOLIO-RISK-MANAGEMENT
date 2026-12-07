import { randomBytes, randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

/**
 * F4 · đổi tài khoản trong cùng trình duyệt (QA lượt 2, dùng cho #79 và cây ghép).
 * A chọn danh mục X qua tuyến có ?p=X → đăng xuất → B đăng nhập:
 * B phải về tuyến mặc định, URL hết ?p=, không có request nào chạm X, danh mục đang hiển thị thuộc B.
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
  return page
    .getByRole("navigation", { name: "Điều hướng chính" })
    .getByRole("link", { name, exact: true })
    .filter({ visible: true });
}

test("F4 · A chọn ?p=X, đăng xuất; B đăng nhập về mặc định, không chạm X", async ({ page, playwright }) => {
  const tag = `${Date.now().toString(36)}${randomUUID().slice(0, 4)}`;
  const emailA = `qa-f4-a-${randomUUID()}@example.com`;
  const passwordA = `Aa7!${randomBytes(18).toString("hex")}`;
  const emailB = `qa-f4-b-${randomUUID()}@example.com`;
  const passwordB = `Aa7!${randomBytes(18).toString("hex")}`;
  await register(page, emailA, passwordA);
  await register(page, emailB, passwordB);

  // B có sẵn danh mục Y qua phiên API riêng của B để kiểm "danh mục đang hiển thị thuộc B".
  const apiB = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const yName = `QA B ${tag}`;
  const yId = await (async () => {
    const login = await apiB.post("/api/v1/auth/login", { data: { email: emailB, password: passwordB }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API của B").toBe(200);
    const { csrf_token: csrf } = (await (await apiB.get("/api/v1/auth/me")).json()) as { csrf_token: string };
    const created = await apiB.post("/api/v1/portfolios", {
      headers: { "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID(), Origin: origin },
      data: { name: yName, base_currency: "USD" },
    });
    expect(created.status(), `tạo danh mục B: ${await created.text()}`).toBe(201);
    return ((await created.json()) as { id: string }).id;
  })();
  await apiB.dispose();

  // A đăng nhập, tạo X, chọn X từ thanh trên và đi tới tuyến mang ?p=X.
  await page.goto("/");
  await signInV2(page, emailA, passwordA);
  const me = await page.request.get("/api/v1/auth/me");
  const { csrf_token: csrfA } = (await me.json()) as { csrf_token: string };
  const xName = `QA A ${tag}`;
  const createdX = await page.request.post("/api/v1/portfolios", {
    headers: { "X-CSRF-Token": csrfA, "Idempotency-Key": randomUUID(), Origin: origin },
    data: { name: xName, base_currency: "USD" },
  });
  expect(createdX.status(), `tạo danh mục A: ${await createdX.text()}`).toBe(201);
  const xId = ((await createdX.json()) as { id: string }).id;

  await page.reload();
  const select = page.locator("#v2-portfolio");
  await expect(select.locator(`option[value="${xId}"]`)).toHaveCount(1, { timeout: 20_000 });
  await select.selectOption(xId);
  await expect(page).toHaveURL(new RegExp(`p=${xId}`));
  await navLink(page, "Hồ sơ rủi ro").click();
  await expect(page).toHaveURL(new RegExp(`#/ho-so-rui-ro\\?p=${xId}`));
  await expect(select).toHaveValue(xId);

  // Theo dõi request chạm X từ trước khi đăng xuất; chỉ tính các request sau khi B bắt đầu đăng nhập.
  const touchesX: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.includes(xId)) touchesX.push(`${request.method()} ${path}`);
  });

  const logoutReply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/auth/logout" && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  expect((await logoutReply).status()).toBe(204);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();

  touchesX.length = 0;
  await signInV2(page, emailB, passwordB);
  // Cho các request trễ (nếu trạng thái cũ còn sót) lộ diện trước khi kết luận.
  await page.waitForTimeout(800);

  console.log(`[F4] URL sau khi B đăng nhập: ${page.url()}`);
  expect(page.url(), "B phải về tuyến mặc định, không còn danh mục của A").not.toContain(xId);
  expect(page.url(), "URL không còn tham số ?p=").not.toContain("p=");
  await expect(page.getByRole("heading", { name: "Khung và trạng thái dùng chung" })).toBeVisible();
  const bSelect = page.locator("#v2-portfolio");
  await expect(bSelect).toHaveValue(yId, { timeout: 20_000 });
  await expect(bSelect.locator(`option[value="${yId}"]`)).toHaveText(yName);
  await expect(bSelect).not.toContainText(xName);
  expect(touchesX, "không có request nào chạm danh mục X sau khi B đăng nhập").toEqual([]);

  // Luồng phiên thứ hai: phiên mới mở thẳng URL còn hash cũ (không có phiên), rồi đăng nhập.
  // Bản sửa phải cập nhật điều hướng ở cả đăng xuất lẫn đăng nhập mới.
  const logoutB = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/auth/logout" && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  expect((await logoutB).status()).toBe(204);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();

  touchesX.length = 0;
  await page.goto(`/#/ho-so-rui-ro?p=${xId}`);
  const sessionProbe = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/v1/auth/me");
  await page.reload();
  expect((await sessionProbe).status()).toBe(401);
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  expect(page.url(), "URL mở đầu vẫn còn hash cũ trước khi đăng nhập").toContain(xId);

  await signInV2(page, emailB, passwordB);
  await page.waitForTimeout(800);
  console.log(`[F4] URL sau khi đăng nhập mới từ hash cũ: ${page.url()}`);
  expect(page.url(), "Đăng nhập mới từ hash cũ phải bỏ danh mục của phiên trước").not.toContain(xId);
  expect(page.url(), "Đăng nhập mới từ hash cũ không còn ?p=").not.toContain("p=");
  await expect(page.getByRole("heading", { name: "Khung và trạng thái dùng chung" })).toBeVisible();
  await expect(page.locator("#v2-portfolio")).toHaveValue(yId);
  expect(touchesX, "không có request nào chạm X khi đăng nhập mới từ hash cũ").toEqual([]);
});
