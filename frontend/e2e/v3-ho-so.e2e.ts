import { expect, test, type Page } from "@playwright/test";

function mockAuthRoutes(
  page: Page,
  options: {
    signedIn?: boolean;
    googleProvider?: boolean | "error";
    googleLinked?: boolean;
    hasPassword?: boolean;
    role?: "user" | "admin";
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
  let instrumentsCalledWhileSignedOut = false;

  const install = async () => {
    await page.route("**/api/v1/**", async (route) => {
      const request = route.request();
      const { pathname } = new URL(request.url());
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
      if (pathname === "/api/v1/auth/login") {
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

  // Forgot password flow
  await page.getByRole("link", { name: "Quên mật khẩu" }).click();
  await expect(page.getByRole("heading", { name: "Quên mật khẩu" })).toBeVisible();
  await page.locator("#em").fill("lananh@vidu.vn");
  await page.getByRole("button", { name: "Gửi liên kết đặt lại" }).click();
  await expect(
    page.getByText(
      "Nếu email tồn tại trong hệ thống, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Vui lòng kiểm tra hộp thư (kể cả thư rác).",
    ),
  ).toBeVisible();
  await page.getByRole("button", { name: "Quay lại đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();

  // Wrong password shows API error
  await page.locator("#pw").fill("wrong-pass");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.locator("#loginErr")).toContainText("Email hoặc mật khẩu không đúng.");

  // Switch between login and register in the same frame
  await page.getByRole("link", { name: "Đăng ký" }).click();
  await expect(page.getByRole("heading", { name: "Đăng ký" })).toBeVisible();
  await page.getByRole("link", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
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

test("change password card validates, handles wrong password, clears on success, and hides for Google-only accounts", async ({ page }) => {
  const api = mockAuthRoutes(page, { signedIn: true, hasPassword: true });
  await api.install();
  await page.goto("/#/ho-so");

  await expect(page.getByRole("heading", { name: "Mật khẩu" })).toBeVisible();

  await page.locator("#curPw").fill("wrong-current");
  await page.locator("#newPw").fill("mat-khau-moi-123");
  await page.locator("#confirmPw").fill("mat-khau-moi-123");
  await page.getByRole("button", { name: "Đổi mật khẩu" }).click();
  await expect(page.getByRole("alert")).toContainText("Mật khẩu hiện tại không đúng.");

  await page.locator("#curPw").fill("mat-khau-cu-123");
  await page.locator("#newPw").fill("mat-khau-moi-123");
  await page.locator("#confirmPw").fill("mat-khau-moi-123");
  await page.getByRole("button", { name: "Đổi mật khẩu" }).click();

  await expect(page.locator("#curPw")).toHaveValue("");
  await expect(page.locator("#newPw")).toHaveValue("");
  await expect(page.locator("#confirmPw")).toHaveValue("");
  await expect(page.getByText("Đã đổi mật khẩu")).toBeVisible();

  const googleOnlyPage = await page.context().newPage();
  const googleApi = mockAuthRoutes(googleOnlyPage, { signedIn: true, googleLinked: true, hasPassword: false });
  await googleApi.install();
  await googleOnlyPage.goto("/#/ho-so");

  await expect(
    googleOnlyPage.getByText("Tài khoản này đang đăng nhập bằng Google nên không sử dụng mật khẩu riêng."),
  ).toBeVisible();
  await expect(googleOnlyPage.locator("#curPw")).toHaveCount(0);
  await googleOnlyPage.close();
});
