import { expect, test, type Page } from "@playwright/test";

declare global {
  interface Window {
    pendingRouteTransitions: Array<() => void>;
  }
}

function mockAuthRoutes(
  page: Page,
  options: {
    signedIn?: boolean;
    googleProvider?: boolean | "error";
    googleLinked?: boolean;
    hasPassword?: boolean;
    role?: "user" | "admin";
    googleStartDelayMs?: number;
    googleStartNoContent?: boolean;
  } = {},
) {
  let signedIn = options.signedIn ?? false;
  let profile = {
    notify_email: true,
    notify_in_app: true,
    assistant_enabled: true,
    assistant_enabled_at: null as string | null,
  };
  const patches: Array<{ csrf: string | undefined; body: Record<string, unknown> }> = [];
  const googleStartRequests: string[] = [];
  const authFormRequests: string[] = [];
  let instrumentsCalledWhileSignedOut = false;

  const install = async () => {
    await page.route("**/api/v1/**", async (route) => {
      const request = route.request();
      const requestUrl = new URL(request.url());
      const { pathname } = requestUrl;
      if (pathname === "/api/v1/auth/google/start") {
        googleStartRequests.push(requestUrl.pathname + requestUrl.search);
        if (options.googleStartDelayMs) await new Promise((resolve) => setTimeout(resolve, options.googleStartDelayMs));
        if (options.googleStartNoContent) await route.fulfill({ status: 204, body: "" });
        else await route.fulfill({ status: 200, contentType: "text/html", body: "<!doctype html><title>Mock OAuth boundary</title>OAuth transport intercepted." });
        return;
      }
      if (pathname === "/api/v1/auth/providers") {
        if (options.googleProvider === "error") {
          await route.fulfill({ status: 503, json: { error: { code: "unavailable", message: "Service unavailable" } } });
        } else {
          await route.fulfill({ json: { google: options.googleProvider === true } });
        }
        return;
      }
      if (pathname === "/api/v1/auth/me") {
        if (!signedIn) {
          await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } } });
        } else {
          await route.fulfill({
            json: {
              user: { id: "u-35", email: "lananh@vidu.vn", display_name: "Lan Anh", role: options.role ?? "user" },
              csrf_token: "csrf-35",
              session_expires_at: "2030-01-01T00:00:00Z",
              session_created_at: "2026-12-12T08:02:00Z",
              google_linked: options.googleLinked ?? false,
              has_password: options.hasPassword ?? true,
            },
          });
        }
        return;
      }
      if (pathname === "/api/v1/auth/register") {
        authFormRequests.push("/api/v1/auth/register");
        await route.fulfill({ status: 201, json: { id: "u-new", email: "new@vidu.vn" } });
        return;
      }
      if (pathname === "/api/v1/auth/login") {
        authFormRequests.push("/api/v1/auth/login");
        const body = request.postDataJSON() as { email?: string; password?: string };
        if (body.password === "wrong-pass") {
          await route.fulfill({
            status: 401,
            json: { error: { code: "invalid_credentials", message: "Email hoặc mật khẩu không đúng.", request_id: "req-badpw" } },
          });
        } else {
          signedIn = true;
          await route.fulfill({
            json: {
              user: { id: "u-35", email: body.email ?? "lananh@vidu.vn", display_name: "Lan Anh", role: options.role ?? "user" },
              csrf_token: "csrf-35",
              session_expires_at: "2030-01-01T00:00:00Z",
            },
          });
        }
        return;
      }
      if (pathname === "/api/v1/auth/logout") {
        signedIn = false;
        await route.fulfill({ status: 204, body: "" });
        return;
      }
      if (pathname === "/api/v1/auth/forgot-password") {
        await route.fulfill({
          json: {
            message:
              "Nếu email tồn tại trong hệ thống, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Vui lòng kiểm tra hộp thư (kể cả thư rác).",
          },
        });
        return;
      }
      if (pathname === "/api/v1/auth/change-password") {
        const body = request.postDataJSON() as { current_password?: string; new_password?: string };
        if (body.current_password === "wrong-current") {
          await route.fulfill({
            status: 400,
            json: {
              error: {
                code: "invalid_current_password",
                message: "Mật khẩu hiện tại không đúng.",
                request_id: "req-bad-cur",
              },
            },
          });
        } else {
          await route.fulfill({
            json: { changed: true, revoked_other_sessions: 1 },
          });
        }
        return;
      }
      if (pathname === "/api/v1/profile") {
        if (request.method() === "GET") {
          await route.fulfill({ json: profile });
        } else if (request.method() === "PATCH") {
          const body = request.postDataJSON() as Record<string, boolean>;
          patches.push({ csrf: request.headers()["x-csrf-token"], body });
          profile = { ...profile, ...body };
          await route.fulfill({ json: profile });
        }
        return;
      }
      if (pathname === "/api/v1/instruments") {
        if (!signedIn) instrumentsCalledWhileSignedOut = true;
        await route.fulfill({ json: { items: [] } });
        return;
      }
      if (pathname === "/api/v1/notifications") {
        await route.fulfill({ json: { items: [], unread_count: 0 } });
        return;
      }
      await route.fulfill({ json: { items: [] } });
    });
  };

  return {
    install,
    getPatches: () => patches,
    getGoogleStartRequests: () => googleStartRequests,
    getAuthFormRequests: () => authFormRequests,
    wasInstrumentsCalledWhileSignedOut: () => instrumentsCalledWhileSignedOut,
  };
}

test("login form validation, API error, mode switch, forgot password, and Google visibility", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: true });
  await api.install();
  await page.goto("/");

  // Guest ticker shows fixed symbols without calling /instruments
  await expect(page.locator(".ticker")).toContainText("BTCUSDT");
  expect(api.wasInstrumentsCalledWhileSignedOut()).toBe(false);

  // Google button shown when enabled
  await expect(page.getByRole("button", { name: "Tiếp tục với Google" })).toBeVisible();

  // Empty submit focuses email
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.locator("#loginErr")).toContainText("Nhập email và mật khẩu để đăng nhập.");
  await expect(page.locator("#em")).toBeFocused();

  // Email filled, password empty focuses password
  await page.locator("#em").fill("lananh@vidu.vn");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.locator("#loginErr")).toContainText("Nhập email và mật khẩu để đăng nhập.");
  await expect(page.locator("#pw")).toBeFocused();

  // Forgot password switches to reset request mode, hides Google, and returns to login
  await page.getByRole("link", { name: "Quên mật khẩu" }).click();
  await expect(page.getByRole("heading", { name: "Quên mật khẩu" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tiếp tục với Google" })).toHaveCount(0);
  await page.getByRole("button", { name: "Quay lại đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  await page.locator("#em").fill("lananh@vidu.vn");

  // Wrong password shows API error
  await page.locator("#pw").fill("wrong-pass");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.locator("#loginErr")).toContainText("Email hoặc mật khẩu không đúng.");

  // Switch between login and register in the same frame; Google stays visible on both tabs
  await page.getByRole("link", { name: "Đăng ký" }).click();
  await expect(page.getByRole("heading", { name: "Đăng ký" })).toBeVisible();
  await expect(page.locator("#gLogin")).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Tiếp tục với Google" })).toBeVisible();
  await page.getByRole("link", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  await expect(page.locator("#gLogin")).toHaveCount(1);
});

test("Google is available on register and starts the existing V3 flow once", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: true, googleStartDelayMs: 400, googleStartNoContent: true });
  await api.install();
  await page.goto("/#/dang-nhap");

  await expect(page.locator("#gLogin")).toHaveCount(1);
  await expect(page.locator("#gLogin")).toBeVisible();

  await page.getByRole("link", { name: "Đăng ký" }).click();
  await expect(page.getByRole("heading", { name: "Đăng ký" })).toBeVisible();

  const google = page.locator("#gLogin");
  await expect(google).toHaveCount(1);
  await expect(google).toBeVisible();
  await expect(google).toHaveText("Tiếp tục với Google");
  await expect(google).toHaveAttribute("type", "button");

  // Fill valid register values to verify Google button never submits the password registration form.
  await page.locator("#em").fill("newuser@vidu.vn");
  await page.locator("#pw").fill("valid-password-123");
  await page.locator("#pw2").fill("valid-password-123");

  await google.focus();
  await page.keyboard.press("Enter");
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(1);
  await expect(google).toBeDisabled();
  await expect(google).toHaveAttribute("aria-busy", "true");
  await expect(google).toHaveText("Đang kết nối với Google...");

  await page.keyboard.press("Enter");
  await page.keyboard.press("Space");
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(1);

  const retry = page.locator("#gLoginRetry");
  await expect(retry).toHaveText("Không được chuyển hướng? Thử lại");
  await retry.click();
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(2);
  await expect(retry).toBeDisabled();
  await expect(retry).toContainText("Đã thử lại.");
  await retry.focus();
  await page.keyboard.press("Space");
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(2);

  // Reload and double-click on register tab: only one start request is sent per fresh page.
  await page.reload();
  await page.getByRole("link", { name: "Đăng ký" }).click();
  await expect(page.locator("#gLogin")).toHaveCount(1);
  await page.evaluate(() => {
    const button = document.querySelector<HTMLButtonElement>("#gLogin");
    button?.click();
    button?.click();
  });
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(3);

  expect(api.getGoogleStartRequests()).toEqual([
    "/api/v1/auth/google/start?ui=v3",
    "/api/v1/auth/google/start?ui=v3",
    "/api/v1/auth/google/start?ui=v3",
  ]);
  expect(api.getAuthFormRequests()).toEqual([]);

  // Google stays hidden on forgot password and reset password modes even when provider is enabled.
  await page.getByRole("link", { name: "Đăng nhập" }).click();
  await page.getByRole("link", { name: "Quên mật khẩu" }).click();
  await expect(page.getByRole("heading", { name: "Quên mật khẩu" })).toBeVisible();
  await expect(page.locator("#gLogin")).toHaveCount(0);

  await page.goto("/#/dat-lai-mat-khau?token=valid-reset-token-fixture");
  await expect(page.getByRole("heading", { name: "Đặt lại mật khẩu", level: 1 })).toBeVisible();
  await expect(page.locator("#gLogin")).toHaveCount(0);
});

for (const providerState of [false, "error"] as const) {
  test(`Google button stays hidden on login and register when provider is ${String(providerState)}`, async ({ page }) => {
    const api = mockAuthRoutes(page, { signedIn: false, googleProvider: providerState });
    await api.install();
    await page.goto("/#/dang-nhap");

    await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
    await expect(page.locator("#gLogin")).toHaveCount(0);

    await page.getByRole("link", { name: "Đăng ký" }).click();
    await expect(page.getByRole("heading", { name: "Đăng ký" })).toBeVisible();
    await expect(page.locator("#gLogin")).toHaveCount(0);

    await page.getByRole("link", { name: "Đăng nhập" }).click();
    await page.getByRole("link", { name: "Quên mật khẩu" }).click();
    await expect(page.getByRole("heading", { name: "Quên mật khẩu" })).toBeVisible();
    await expect(page.locator("#gLogin")).toHaveCount(0);

    await page.goto("/#/dat-lai-mat-khau?token=valid-reset-token-fixture");
    await expect(page.getByRole("heading", { name: "Đặt lại mật khẩu", level: 1 })).toBeVisible();
    await expect(page.locator("#gLogin")).toHaveCount(0);
  });
}

test("late provider response arriving after switching to register shows Google button once", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.addInitScript(() => {
    const target = window as Window & { providerPending?: boolean; resolveLateProvider?: () => void };
    const originalFetch = window.fetch.bind(window);
    window.fetch = ((input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      if (url === "/api/v1/auth/providers") {
        target.providerPending = true;
        return new Promise<Response>((resolve) => {
          target.resolveLateProvider = () => resolve(new Response(JSON.stringify({ google: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }));
        });
      }
      return originalFetch(input, init);
    }) as typeof window.fetch;
  });
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: false, googleStartDelayMs: 300, googleStartNoContent: true });
  await api.install();
  await page.goto("/#/dang-nhap");
  await page.waitForFunction(() => (window as Window & { providerPending?: boolean }).providerPending === true);
  await expect(page.locator("#gLogin")).toHaveCount(0);

  await page.getByRole("link", { name: "Đăng ký" }).click();
  await expect(page.getByRole("heading", { name: "Đăng ký" })).toBeVisible();
  await expect(page.locator("#gLogin")).toHaveCount(0);

  await page.evaluate(() => (window as Window & { resolveLateProvider?: () => void }).resolveLateProvider?.());
  const google = page.locator("#gLogin");
  await expect(google).toHaveCount(1);
  await expect(google).toBeVisible();
  await expect(google).toHaveAttribute("type", "button");
  await expect(google).toHaveText("Tiếp tục với Google");

  await page.locator("#em").fill("lateuser@vidu.vn");
  await page.locator("#pw").fill("valid-password-123");
  await page.locator("#pw2").fill("valid-password-123");

  await google.focus();
  await page.keyboard.press("Space");
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(1);
  expect(api.getGoogleStartRequests()).toEqual(["/api/v1/auth/google/start?ui=v3"]);
  expect(api.getAuthFormRequests()).toEqual([]);
  expect(pageErrors).toEqual([]);
});

test("login password form works when Google provider fails", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: "error" });
  await api.install();
  await page.goto("/");

  await expect(page.getByRole("button", { name: "Tiếp tục với Google" })).toHaveCount(0);
  await page.locator("#em").fill("lananh@vidu.vn");
  await page.locator("#pw").fill("valid-password-123");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
});

test("Google button uses the V3 start URL once and supports keyboard activation", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: true, googleStartDelayMs: 400, googleStartNoContent: true });
  await api.install();
  await page.goto("/#/dang-nhap");

  const google = page.locator("#gLogin");
  await expect(google).toBeVisible();
  for (const theme of ["dark", "light"] as const) {
    await page.evaluate((value) => { document.documentElement.dataset.theme = value; }, theme);
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    await expect(google).toBeVisible();
  }
  await google.focus();
  await page.keyboard.press("Enter");
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(1);
  await expect(google).toBeDisabled();
  const retry = page.locator("#gLoginRetry");
  await expect(retry).toHaveText("Không được chuyển hướng? Thử lại");
  await page.keyboard.press("Space");
  await expect(page).toHaveURL(/#\/dang-nhap$/);
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(1);
  await retry.click();
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(2);
  await expect(retry).toBeDisabled();
  await expect(retry).toContainText("Đã thử lại.");
  await retry.focus();
  await page.keyboard.press("Space");
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(2);
  await page.reload();
  await expect(page.locator("#gLogin")).toBeVisible();
  await page.evaluate(() => {
    const button = document.querySelector<HTMLButtonElement>("#gLogin");
    button?.click();
    button?.click();
  });
  await expect.poll(() => api.getGoogleStartRequests().length).toBe(3);
  expect(api.getGoogleStartRequests()).toEqual([
    "/api/v1/auth/google/start?ui=v3",
    "/api/v1/auth/google/start?ui=v3",
    "/api/v1/auth/google/start?ui=v3",
  ]);
});

test("Google callback messages are safe, read from the hash, and consumed after use", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: true });
  await api.install();

  const cases = [
    ["cancelled", "Bạn đã hủy đăng nhập bằng Google."],
    ["email_conflict", "Không thể đăng nhập bằng Google. Vui lòng thử lại."],
    ["provider_error", "Không thể đăng nhập bằng Google. Vui lòng thử lại."],
    ["login_failed", "Không thể đăng nhập bằng Google. Vui lòng thử lại."],
  ] as const;
  for (const [code, safeText] of cases) {
    await page.goto(`/#/dang-nhap?google_error=${code}&untrusted=%3Cscript%3Ealert(1)%3C%2Fscript%3E`);
    await expect(page.locator("#loginErr")).toContainText(safeText);
    await expect(page.locator("#loginErr")).not.toContainText("<script>");
    await expect(page).toHaveURL(/#\/dang-nhap$/);
    await page.reload();
    await expect(page.locator("#loginErr")).not.toContainText(safeText);
  }

  await page.goto("/?google_error=provider_error#/dang-nhap");
  await expect(page.locator("#loginErr")).not.toContainText("Google không thể hoàn tất đăng nhập.");
  await page.goto("/#/dang-nhap?google_error=provider_error&google_error=cancelled");
  await expect(page.locator("#loginErr")).toContainText("Không thể đăng nhập bằng Google. Vui lòng thử lại.");
  for (const code of ["constructor", "__proto__", "toString", "hasOwnProperty", "valueOf", "", "unknown"]) {
    await page.goto(`/#/dang-nhap?google_error=${code}`);
    await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
    await expect(page.locator("#loginErr")).toContainText("Không thể đăng nhập bằng Google. Vui lòng thử lại.");
  }
  expect(pageErrors).toEqual([]);
  await page.getByRole("link", { name: "Đăng ký" }).click();
  await expect(page.getByRole("heading", { name: "Đăng ký" })).toBeVisible();
  await expect(page.locator("#loginErr")).not.toContainText("Không thể đăng nhập bằng Google. Vui lòng thử lại.");
});

test("returning from a failed OAuth start unlocks the Google button", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: true });
  await api.install();
  await page.goto("/#/dang-nhap");
  await page.getByRole("button", { name: "Tiếp tục với Google" }).click();
  await expect(page).toHaveURL(/\/api\/v1\/auth\/google\/start\?ui=v3$/);
  await page.goBack();
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();
  await expect(page.locator("#gLogin")).toBeEnabled();
  expect(api.getGoogleStartRequests()).toEqual(["/api/v1/auth/google/start?ui=v3"]);
});

test("late provider response that ignores abort cannot change a signed-in view", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.addInitScript(() => {
    const target = window as Window & { providerPending?: boolean; resolveLateProvider?: () => void };
    const originalFetch = window.fetch.bind(window);
    window.fetch = ((input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      if (url === "/api/v1/auth/providers") {
        target.providerPending = true;
        return new Promise<Response>((resolve) => {
          target.resolveLateProvider = () => resolve(new Response(JSON.stringify({ google: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }));
        });
      }
      return originalFetch(input, init);
    }) as typeof window.fetch;
  });
  const api = mockAuthRoutes(page, { signedIn: false, googleProvider: false });
  await api.install();
  await page.goto("/");
  await page.waitForFunction(() => (window as Window & { providerPending?: boolean }).providerPending === true);
  await page.locator("#em").fill("lananh@vidu.vn");
  await page.locator("#pw").fill("valid-password-123");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
  await page.evaluate(() => (window as Window & { resolveLateProvider?: () => void }).resolveLateProvider?.());
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
  expect(pageErrors).toEqual([]);
});

test("profile preferences persist false values after reload, theme/density persist, and sign-out returns to login", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: true, googleProvider: false, googleLinked: true });
  await api.install();
  await page.goto("/#/ho-so");

  await expect(page.getByRole("heading", { name: "Hồ sơ và cài đặt" })).toBeVisible();
  await expect(page.getByText("Đã liên kết Google")).toBeVisible();
  await expect(page.getByText(/Đăng nhập lúc .* trên trình duyệt này/)).toBeVisible();

  const emailBox = page.getByLabel("Gửi email khi cảnh báo giá kích hoạt");
  const inAppBox = page.getByLabel("Hiện thông báo trong ứng dụng");
  const aiBox = page.getByLabel(/Bật trợ lý AI/);

  await expect(emailBox).toBeChecked();
  await expect(inAppBox).toBeChecked();
  await expect(aiBox).toBeChecked();

  await emailBox.uncheck();
  await inAppBox.uncheck();
  await aiBox.uncheck();

  await page.getByRole("button", { name: "Lưu thay đổi" }).click();
  await expect.poll(() => api.getPatches().length).toBe(1);
  expect(api.getPatches()[0]).toEqual({
    csrf: "csrf-35",
    body: { notify_email: false, notify_in_app: false, assistant_enabled: false },
  });

  // Theme & density
  await page.getByRole("button", { name: "Sáng", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: "Thoáng", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-density", "roomy");

  // Reload and verify persisted state
  await page.reload();
  await expect(page.getByRole("heading", { name: "Hồ sơ và cài đặt" })).toBeVisible();
  await expect(page.getByLabel("Gửi email khi cảnh báo giá kích hoạt")).not.toBeChecked();
  await expect(page.getByLabel("Hiện thông báo trong ứng dụng")).not.toBeChecked();
  await expect(page.getByLabel(/Bật trợ lý AI/)).not.toBeChecked();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.locator("html")).toHaveAttribute("data-density", "roomy");

  // Sign out
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
});

test("stale profile response from previous account does not leak into new account", async ({ page }) => {
  let activeAccount = "A";
  let releaseStaleProfile!: () => void;
  const staleProfileGate = new Promise<void>((resolve) => { releaseStaleProfile = resolve; });
  let staleProfileRequested!: () => void;
  const staleProfileRequestedPromise = new Promise<void>((resolve) => { staleProfileRequested = resolve; });

  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        json: activeAccount === "A"
          ? {
              user: { id: "u-A", email: "a@vidu.vn", display_name: "Tài khoản A", role: "user" },
              csrf_token: "csrf-A",
              session_expires_at: "2030-01-01T00:00:00Z",
              session_created_at: "2026-12-12T08:02:00Z",
              google_linked: false,
            }
          : {
              user: { id: "u-B", email: "b@vidu.vn", display_name: "Tài khoản B", role: "user" },
              csrf_token: "csrf-B",
              session_expires_at: "2030-01-01T00:00:00Z",
              session_created_at: "2026-12-12T09:15:00Z",
              google_linked: true,
            },
      });
      return;
    }
    if (pathname === "/api/v1/profile") {
      if (activeAccount === "A") {
        staleProfileRequested();
        await staleProfileGate;
        await route.fulfill({ json: { notify_email: false, notify_in_app: false, assistant_enabled: false } });
      } else {
        await route.fulfill({ json: { notify_email: true, notify_in_app: true, assistant_enabled: true } });
      }
      return;
    }
    if (pathname === "/api/v1/auth/logout") {
      activeAccount = "B";
      await route.fulfill({ status: 204, body: "" });
      return;
    }
    if (pathname === "/api/v1/auth/login") {
      activeAccount = "B";
      await route.fulfill({
        json: {
          user: { id: "u-B", email: "b@vidu.vn", display_name: "Tài khoản B", role: "user" },
          csrf_token: "csrf-B",
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
      return;
    }
    if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
      return;
    }
    if (pathname === "/api/v1/notifications") {
      await route.fulfill({ json: { items: [], unread_count: 0 } });
      return;
    }
    await route.fulfill({ json: { items: [] } });
  });

  await page.goto("/#/ho-so");
  await staleProfileRequestedPromise;

  // Sign out while account A's GET /profile is still pending, then sign in as B
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await page.locator("#em").fill("b@vidu.vn");
  await page.locator("#pw").fill("password-b-123");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Hồ sơ và cài đặt", exact: true }).click();

  await expect(page.getByText("Tài khoản B")).toBeVisible();
  await expect(page.getByLabel("Gửi email khi cảnh báo giá kích hoạt")).toBeChecked();

  // Release A's stale response; B's state must remain untouched
  releaseStaleProfile();
  await page.waitForTimeout(150);
  await expect(page.getByText("Tài khoản B")).toBeVisible();
  await expect(page.getByLabel("Gửi email khi cảnh báo giá kích hoạt")).toBeChecked();
  await expect(page.getByLabel(/Bật trợ lý AI/)).toBeChecked();
});

test("forgot password reset link survives an older pending login redirect", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.addInitScript(() => {
    const probe = window;
    probe.pendingRouteTransitions = [];
    Object.defineProperty(document, "startViewTransition", {
      configurable: true,
      value: (callback: () => void) => {
        probe.pendingRouteTransitions.push(callback);
        return { ready: Promise.resolve(), finished: Promise.resolve() };
      },
    });
  });
  const api = mockAuthRoutes(page);
  await api.install();
  await page.goto("/#/tong-quan");
  await expect.poll(() => page.evaluate(() => window.pendingRouteTransitions.length)).toBeGreaterThan(0);

  const hashes = await page.evaluate(() => {
    const probe = window;
    const before = window.location.hash;
    window.location.hash = "/dat-lai-mat-khau?token=expired-token-fixture";
    const opened = window.location.hash;
    // Run the old transition before the browser delivers the new hashchange.
    for (const callback of probe.pendingRouteTransitions.splice(0)) callback();
    return { before, opened, after: window.location.hash };
  });
  expect(hashes).toEqual({
    before: "#/tong-quan",
    opened: "#/dat-lai-mat-khau?token=expired-token-fixture",
    after: "#/dat-lai-mat-khau?token=expired-token-fixture",
  });
  await expect(page.getByRole("heading", { name: "Đặt lại mật khẩu", level: 1 })).toBeVisible();
});

test("expired session still redirects to login", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: true });
  await api.install();
  await page.goto("/#/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new CustomEvent("iprm:session-expired")));
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  await expect(page).toHaveURL(/#\/dang-nhap$/);
  await expect(page.locator("#loginErr")).toContainText("Phiên đăng nhập đã hết hạn");
});

test("forgot password request, reset_token consumption, confirm, and expired token handling", async ({ page }) => {
  let resetUsed = false;
  let signedIn = false;
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({ json: { google: false } });
      return;
    }
    if (pathname === "/api/v1/auth/me") {
      if (!signedIn) {
        await route.fulfill({ status: 401, json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } } });
      } else {
        await route.fulfill({
          json: {
            user: { id: "u-35", email: "lananh@vidu.vn", display_name: "Lan Anh", role: "user" },
            csrf_token: "csrf-35",
            session_expires_at: "2030-01-01T00:00:00Z",
            session_created_at: "2026-12-12T08:02:00Z",
            google_linked: false,
          },
        });
      }
      return;
    }
    if (pathname === "/api/v1/auth/forgot-password") {
      await route.fulfill({
        json: { message: "Nếu email tồn tại và đủ điều kiện, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu." },
      });
      return;
    }
    if (pathname === "/api/v1/auth/reset-password") {
      const body = request.postDataJSON() as { token?: string; new_password?: string };
      if (resetUsed || body.token !== "valid-reset-token-123456") {
        await route.fulfill({
          status: 400,
          json: { error: { code: "invalid_or_expired_token", message: "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn." } },
        });
      } else {
        resetUsed = true;
        await route.fulfill({ json: { reset: true } });
      }
      return;
    }
    if (pathname === "/api/v1/auth/login") {
      const body = request.postDataJSON() as { email?: string; password?: string };
      if (body.password === "mat-khau-moi-1234") {
        signedIn = true;
        await route.fulfill({
          json: {
            user: { id: "u-35", email: body.email ?? "lananh@vidu.vn", display_name: "Lan Anh", role: "user" },
            csrf_token: "csrf-35",
            session_expires_at: "2030-01-01T00:00:00Z",
          },
        });
      } else {
        await route.fulfill({ status: 401, json: { error: { code: "invalid_credentials", message: "Email hoặc mật khẩu không đúng." } } });
      }
      return;
    }
    await route.fulfill({ json: { items: [] } });
  });

  await page.goto("/");
  await page.getByRole("link", { name: "Quên mật khẩu" }).click();
  await page.locator("#em").fill("lananh@vidu.vn");
  await page.getByRole("button", { name: "Gửi liên kết đặt lại" }).click();
  await expect(page.locator("#loginErr")).toContainText("Nếu email tồn tại và đủ điều kiện");

  await page.goto("/#/dat-lai-mat-khau?token=valid-reset-token-123456");
  await expect(page.getByRole("heading", { name: "Đặt lại mật khẩu", level: 1 })).toBeVisible();

  await page.locator("#resetPasswordInput").fill("mat-khau-moi-1234");
  await page.locator("#resetPasswordConfirmInput").fill("mat-khau-moi-1234");
  await page.getByRole("button", { name: "Đặt lại mật khẩu" }).click();
  await expect(page.getByText("Đặt lại mật khẩu thành công.")).toBeVisible();
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();

  // Đăng nhập bằng mật khẩu mới
  await page.locator("#em").fill("lananh@vidu.vn");
  await page.locator("#pw").fill("mat-khau-moi-1234");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();

  // Đăng xuất và thử token hết hạn/đã dùng trên phiên đã thoát
  signedIn = false;
  await page.reload();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  await page.goto("/#/dat-lai-mat-khau?token=expired-token-123456");
  await expect(page.getByRole("heading", { name: "Đặt lại mật khẩu", level: 1 })).toBeVisible();
  await page.locator("#resetPasswordInput").fill("mat-khau-moi-1234");
  await page.locator("#resetPasswordConfirmInput").fill("mat-khau-moi-1234");
  await page.getByRole("button", { name: "Đặt lại mật khẩu" }).click();
  await expect(page.getByText("không hợp lệ hoặc đã hết hạn")).toBeVisible();
});
