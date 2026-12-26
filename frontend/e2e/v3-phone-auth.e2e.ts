import { expect, test } from "@playwright/test";

test("phone registration, change invalidation, SMS reset, and phone login work end-to-end with mocked API", async ({
  page,
}) => {
  let resetDone = false;
  let challengeCounter = 0;

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const { pathname } = new URL(req.url());
    const body = req.postDataJSON?.() as Record<string, unknown> | undefined;

    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        status: 401,
        json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } },
      });
      return;
    }
    if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({
        json: {
          google: false,
          phone_login: true,
          phone_registration: true,
          phone_password_reset: true,
        },
      });
      return;
    }
    if (pathname === "/api/v1/auth/phone/registration/request") {
      challengeCounter += 1;
      await route.fulfill({
        status: 202,
        json: {
          challenge_id: `00000000-0000-4000-8000-00000000000${challengeCounter}`,
          message: "Yêu cầu xác minh đã được tiếp nhận.",
        },
      });
      return;
    }
    if (pathname === "/api/v1/auth/phone/registration/confirm") {
      expect(body?.sms_code).toBe("012345");
      expect(body?.email_code).toBe("654321");
      await route.fulfill({
        status: 201,
        json: {
          user: { id: "u-phone-1", email: "moi@vidu.vn", display_name: "Lan", role: "user" },
          verification_required: false,
        },
      });
      return;
    }
    if (pathname === "/api/v1/auth/phone/password-reset/request") {
      await route.fulfill({
        status: 202,
        json: {
          challenge_id: "00000000-0000-4000-8000-000000000099",
          message: "Nếu số điện thoại đủ điều kiện, mã SMS sẽ được gửi.",
        },
      });
      return;
    }
    if (pathname === "/api/v1/auth/phone/password-reset/confirm") {
      resetDone = true;
      await route.fulfill({ json: { reset: true } });
      return;
    }
    if (pathname === "/api/v1/auth/phone/login") {
      if (resetDone && body?.password === "mat-khau-moi-123") {
        await route.fulfill({
          json: {
            user: { id: "u-phone-1", email: "moi@vidu.vn", display_name: "Lan", role: "user" },
            csrf_token: "csrf-phone",
            session_expires_at: "2030-01-01T00:00:00Z",
          },
        });
        return;
      }
      await route.fulfill({
        status: 401,
        json: { error: { code: "invalid_credentials", message: "Thông tin đăng nhập không đúng." } },
      });
      return;
    }
    await route.fulfill({ json: { items: [] } });
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Đăng nhập", exact: true })).toBeVisible();

  // Registration via phone with both codes + change invalidates challenge
  await page.getByRole("link", { name: "Đăng ký" }).click();
  await page.getByRole("tab", { name: "Số điện thoại" }).click();
  await page.getByLabel("Số điện thoại Việt Nam").fill("0912345678");
  await page.getByLabel("Email").fill("moi@vidu.vn");
  await page.getByRole("button", { name: "Gửi mã xác minh" }).click();
  await expect(page.getByLabel("Mã xác minh SMS")).toBeVisible();

  // Changing phone cancels prior challenge state
  await page.getByLabel("Số điện thoại Việt Nam").fill("0987654321");
  await expect(page.getByLabel("Mã xác minh SMS")).toBeHidden();
  await expect(page.getByText("Thông tin liên hệ đã thay đổi")).toBeVisible();

  // Reset password via SMS and sign in with the new password
  await page.getByRole("link", { name: "Đăng nhập" }).click();
  await page.getByRole("link", { name: "Quên mật khẩu" }).click();
  await page.getByRole("tab", { name: "SMS" }).click();
  await page.getByLabel("Số điện thoại Việt Nam").fill("0912345678");
  await page.getByRole("button", { name: "Gửi mã SMS" }).click();
  await page.getByLabel("Mã xác minh SMS").fill("012345");
  await page.getByLabel("Mật khẩu mới", { exact: true }).fill("mat-khau-moi-123");
  await page.getByLabel("Xác nhận mật khẩu mới", { exact: true }).fill("mat-khau-moi-123");
  await page.getByRole("button", { name: "Đặt lại mật khẩu" }).click();
  await expect(page.getByText("Đặt lại mật khẩu thành công")).toBeVisible();

  await page.getByRole("tab", { name: "Số điện thoại" }).click();
  await page.getByLabel("Số điện thoại Việt Nam").fill("0912345678");
  await page.getByLabel("Mật khẩu").fill("mat-khau-moi-123");
  await page.getByRole("button", { name: "Đăng nhập bằng số điện thoại" }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
});

test("phone login remains usable when SMS gateway capabilities are disabled", async ({ page }) => {
  await page.route("**/api/v1/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname === "/api/v1/auth/me") {
      await route.fulfill({
        status: 401,
        json: { error: { code: "unauthenticated", message: "Chưa đăng nhập." } },
      });
      return;
    }
    if (pathname === "/api/v1/auth/providers") {
      await route.fulfill({
        json: {
          google: false,
          phone_login: true,
          phone_registration: false,
          phone_password_reset: false,
        },
      });
      return;
    }
    if (pathname === "/api/v1/auth/phone/login") {
      await route.fulfill({
        json: {
          user: { id: "u-phone-2", email: "cu@vidu.vn", display_name: "An", role: "user" },
          csrf_token: "csrf-phone-2",
          session_expires_at: "2030-01-01T00:00:00Z",
        },
      });
      return;
    }
    await route.fulfill({ json: { items: [] } });
  });

  await page.goto("/");
  await page.getByRole("tab", { name: "Số điện thoại" }).click();
  await page.getByLabel("Số điện thoại Việt Nam").fill("+84 912 345 678");
  await page.getByLabel("Mật khẩu").fill("mat-khau-cu-123");
  await page.getByRole("button", { name: "Đăng nhập bằng số điện thoại" }).click();
  await expect(page.getByRole("heading", { name: "Tổng quan", exact: true })).toBeVisible();
});
