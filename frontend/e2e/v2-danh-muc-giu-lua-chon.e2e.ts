import { randomUUID } from "node:crypto";
import { expect, test, type APIRequestContext, type Browser } from "@playwright/test";

/**
 * Hồi quy G-UI1-IMP-2-R1: chọn danh mục không đứng đầu (T17) rồi mở Khung và trạng thái, quay lại Danh mục.
 * Ô chọn ở thanh trên, số liệu và liên kết điều hướng phải vẫn trỏ đến T17.
 * Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on (xem playwright.config.ts).
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const tag = Date.now().toString(36);
// Danh mục trống đặt tên bắt đầu bằng chữ số để đứng đầu cả khi sắp theo tên lẫn theo thời điểm tạo.
const FILLER_NAME = `0 Danh mục đầu ${tag}`;
const T17_NAME = `R1 T17 ${tag}`;

let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>>;
let t17Id = "";

test.beforeAll(async ({ playwright }) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD cho tài khoản quản trị thử nghiệm.");
  }
  // Một lần đăng nhập cho cả ca, vì giới hạn đăng nhập là 5 lần/phút mỗi IP. Trạng thái phiên chỉ giữ trong bộ nhớ.
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    const { csrf_token: csrf } = await (await api.get("/api/v1/auth/me")).json() as { csrf_token: string };
    const headers = () => ({ "X-CSRF-Token": csrf, "Idempotency-Key": randomUUID(), Origin: origin });

    const filler = await api.post("/api/v1/portfolios", { headers: headers(), data: { name: FILLER_NAME, base_currency: "USD" } });
    expect(filler.status(), "tạo danh mục đầu").toBe(201);

    const t17 = await api.post("/api/v1/portfolios", { headers: headers(), data: { name: T17_NAME, base_currency: "USD" } });
    expect(t17.status(), "tạo T17").toBe(201);
    t17Id = (await t17.json() as { id: string }).id;

    const deposit = await api.post(`/api/v1/portfolios/${t17Id}/transactions`, {
      headers: headers(),
      data: { type: "deposit", trade_date: "2026-10-13", amount: "1000.00" },
    });
    expect(deposit.status(), "nạp tiền T17").toBe(201);
    const buy = await api.post(`/api/v1/portfolios/${t17Id}/transactions`, {
      headers: headers(),
      data: { type: "buy", trade_date: "2026-10-14", symbol: "AAPL", quantity: "5", price: "100.00", fee: "2.00" },
    });
    expect(buy.status(), "mua AAPL T17").toBe(201);

    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

const variants = [
  { device: "desktop", viewport: { width: 1280, height: 720 }, isMobile: false },
  { device: "mobile-390", viewport: { width: 390, height: 844 }, isMobile: true },
] as const;

for (const scheme of ["light", "dark"] as const) {
  for (const variant of variants) {
    test(`giữ T17 qua Khung và trạng thái → Danh mục (${variant.device}, ${scheme})`, async ({ browser }) => {
      const context = await openContext(browser, variant, scheme);
      const page = await context.newPage();
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(String(error)));
      try {
        await page.goto("/#/danh-muc");
        const select = page.locator("#v2-portfolio");
        await expect(select).toBeEnabled({ timeout: 20_000 });

        // T17 không đứng đầu danh sách: điều kiện của ca hồi quy.
        const values = await select.locator("option").evaluateAll((options) => options.map((o) => (o as HTMLOptionElement).value));
        expect(values.indexOf(t17Id), "T17 phải có trong ô chọn").toBeGreaterThan(0);

        await select.selectOption(t17Id);
        await expect(page).toHaveURL(new RegExp(`p=${t17Id}`));
        await expect(page.getByRole("heading", { name: T17_NAME, level: 1 })).toBeVisible({ timeout: 20_000 });
        await expect(page.locator("main")).toContainText("498,00 USD", { timeout: 20_000 });

        await page.getByRole("link", { name: "Khung và trạng thái" }).filter({ visible: true }).click();
        await expect(page).toHaveURL(new RegExp(`#/khung\\?p=${t17Id}`));
        await expect(select).toHaveValue(t17Id);

        await page.getByRole("link", { name: "Danh mục", exact: true }).filter({ visible: true }).click();
        await expect(page).toHaveURL(new RegExp(`#/danh-muc\\?p=${t17Id}`));
        await expect(select).toHaveValue(t17Id);
        await expect(page.getByRole("heading", { name: T17_NAME, level: 1 })).toBeVisible({ timeout: 20_000 });
        // Số liệu phải của T17 (tiền mặt 498,00), không phải danh mục đầu (tiền mặt 0,00).
        await expect(page.locator("main")).toContainText("498,00 USD");
        await expect(page.getByRole("heading", { name: FILLER_NAME, level: 1 })).toHaveCount(0);

        expect(errors, "không có lỗi trang").toEqual([]);
      } finally {
        await context.close();
      }
    });
  }
}

async function openContext(
  browser: Browser,
  variant: (typeof variants)[number],
  scheme: "light" | "dark",
) {
  return browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: true,
    storageState,
    colorScheme: scheme,
    viewport: variant.viewport,
    isMobile: variant.isMobile,
    hasTouch: variant.isMobile,
  });
}
