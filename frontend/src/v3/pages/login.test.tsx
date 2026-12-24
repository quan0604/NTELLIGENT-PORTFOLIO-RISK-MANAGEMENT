import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const loginPagePath = fileURLToPath(new URL("./LoginPage.tsx", import.meta.url));
const profilePagePath = fileURLToPath(new URL("./ProfilePage.tsx", import.meta.url));
const profileApiPath = fileURLToPath(new URL("./profile-api.ts", import.meta.url));

describe("v3 login and profile", () => {
  it("hides Google button when disabled and shows it when enabled", async () => {
    expect(existsSync(loginPagePath), "implement LoginPage.tsx").toBe(true);
    if (!existsSync(loginPagePath)) return;
    const { LoginPage } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const withoutGoogle = renderToStaticMarkup(<LoginPage onSignedIn={vi.fn()} />);
    expect(withoutGoogle).not.toContain("Tiếp tục với Google");
    expect(withoutGoogle).toContain("Theo dõi giá, danh mục và rủi ro trên một màn hình");
    expect(withoutGoogle).toContain("Quên mật khẩu");
    expect(withoutGoogle).toContain("Đăng ký");
    // Dòng mã trang khách không hiện giá giả
    expect(withoutGoogle).toContain("BTCUSDT");
    expect(withoutGoogle).not.toMatch(/47\.305|65\.000/);

    const withGoogle = renderToStaticMarkup(<LoginPage onSignedIn={vi.fn()} initialGoogleEnabled />);
    expect(withGoogle).toContain("Tiếp tục với Google");
  });

  it("validates empty login form and picks the missing field to focus", async () => {
    expect(existsSync(loginPagePath), "implement LoginPage.tsx").toBe(true);
    if (!existsSync(loginPagePath)) return;
    const { validateLoginForm } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    expect(validateLoginForm("", "")).toEqual({
      message: "Nhập email và mật khẩu để đăng nhập.",
      focusField: "email",
    });
    expect(validateLoginForm("lan@vidu.vn", "")).toEqual({
      message: "Nhập email và mật khẩu để đăng nhập.",
      focusField: "password",
    });
    expect(validateLoginForm("lan@vidu.vn", "secret")).toBeNull();
  });

  it("renders forgot-password mode in LoginPage and marks dat-lai-mat-khau as public route", async () => {
    const { LoginPage } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const { isPublicRoute, parseRoute } = await vi.importActual<typeof import("../router")>("../router");

    const html = renderToStaticMarkup(
      <LoginPage onSignedIn={vi.fn()} initialMode="forgot" initialGoogleEnabled />,
    );
    expect(html).toContain("Quên mật khẩu");
    expect(html).toContain("Gửi liên kết đặt lại");
    expect(html).toContain("Quay lại đăng nhập");
    expect(html).not.toContain('id="pw"');
    expect(html).not.toContain("Tiếp tục với Google");

    expect(isPublicRoute("dat-lai-mat-khau")).toBe(true);
    expect(parseRoute("#/dat-lai-mat-khau?token=abc").id).toBe("dat-lai-mat-khau");
  });

  it("diffs profile settings including false values and renders profile cards", async () => {
    expect(existsSync(profileApiPath), "implement profile-api.ts").toBe(true);
    expect(existsSync(profilePagePath), "implement ProfilePage.tsx").toBe(true);
    if (!existsSync(profileApiPath) || !existsSync(profilePagePath)) return;

    const { diffProfileSettings } = await vi.importActual<typeof import("./profile-api")>("./profile-api");
    expect(
      diffProfileSettings(
        { notify_email: true, notify_in_app: true, assistant_enabled: true },
        { notify_email: false, notify_in_app: false, assistant_enabled: false },
      ),
    ).toEqual({ notify_email: false, notify_in_app: false, assistant_enabled: false });
    expect(
      diffProfileSettings(
        { notify_email: true, notify_in_app: true, assistant_enabled: true },
        { notify_email: true, notify_in_app: false, assistant_enabled: true },
      ),
    ).toEqual({ notify_in_app: false });

    const { ProfilePage } = await vi.importActual<typeof import("./ProfilePage")>("./ProfilePage");
    const baseProps = {
      userId: "u-1",
      csrfToken: "csrf-1",
      role: "user" as const,
      theme: "dark" as const,
      density: "compact" as const,
      onThemeChange: vi.fn(),
      onDensityChange: vi.fn(),
      onSignOut: vi.fn(),
      onNavigate: vi.fn(),
      onToast: vi.fn(),
      initialAccount: {
        user: { id: "u-1", email: "lan@vidu.vn", display_name: "Lan Anh", role: "user" as const },
        csrf_token: "csrf-1",
        session_expires_at: "2030-01-01T00:00:00Z",
        session_created_at: "2026-12-12T08:02:00Z",
        google_linked: false,
      },
      initialProfile: {
        notify_email: true,
        notify_in_app: true,
        assistant_enabled: true,
        assistant_enabled_at: null,
      },
    };
    const userHtml = renderToStaticMarkup(<ProfilePage {...baseProps} />);
    expect(userHtml).toContain("Lan Anh");
    expect(userHtml).toContain("lan@vidu.vn");
    expect(userHtml).not.toContain("Đã liên kết Google");
    expect(userHtml).toContain("Công cụ khác");
    expect(userHtml).toContain("Nhóm giấy");
    expect(userHtml).not.toContain("Quản trị");

    const adminGoogleHtml = renderToStaticMarkup(
      <ProfilePage
        {...baseProps}
        role="admin"
        initialAccount={{ ...baseProps.initialAccount, google_linked: true }}
      />,
    );
    expect(adminGoogleHtml).toContain("Đã liên kết Google");
    expect(adminGoogleHtml).toContain("Quản trị");
  });

  it("renders pending email verification view after register with resend action", async () => {
    const { LoginPage } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const html = renderToStaticMarkup(
      <LoginPage onSignedIn={vi.fn()} initialPendingVerificationEmail="moi@vidu.vn" />,
    );
    expect(html).toContain("moi@vidu.vn");
    expect(html).toContain("Kiểm tra email của bạn");
    expect(html).toContain("Gửi lại email");
    expect(html).toContain("Quay lại đăng nhập");
  });

  it("renders inline resend button on login when email is not verified", async () => {
    const { LoginPage } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const html = renderToStaticMarkup(
      <LoginPage
        onSignedIn={vi.fn()}
        initialError="Email chưa được xác thực."
        initialShowResendForLogin
      />,
    );
    expect(html).toContain("Email chưa được xác thực.");
    expect(html).toContain("Gửi lại email xác thực");
  });

  it("shows Google button on register tab, removes v2 copy, and maps google login/link error messages", async () => {
    const { LoginPage } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const { googleLoginErrorMessage, googleLinkErrorMessage, GOOGLE_LINKED_SUCCESS_MESSAGE } =
      await vi.importActual<typeof import("./google-messages")>("./google-messages");

    const loginHtml = renderToStaticMarkup(<LoginPage onSignedIn={vi.fn()} initialGoogleEnabled />);
    expect(loginHtml).toContain("Tiếp tục với Google");
    expect(loginHtml).not.toContain("từ v2");

    const registerHtml = renderToStaticMarkup(
      <LoginPage onSignedIn={vi.fn()} initialGoogleEnabled initialMode="register" />,
    );
    expect(registerHtml).toContain("Tiếp tục với Google");

    const cancelledHtml = renderToStaticMarkup(
      <LoginPage onSignedIn={vi.fn()} googleError="cancelled" />,
    );
    expect(cancelledHtml).toContain("Bạn đã hủy đăng nhập bằng Google.");

    const conflictHtml = renderToStaticMarkup(
      <LoginPage onSignedIn={vi.fn()} googleError="email_registered_with_password" />,
    );
    expect(conflictHtml).toContain("Email này đã được đăng ký bằng mật khẩu.");

    expect(googleLoginErrorMessage("failed")).toBe("Không thể đăng nhập bằng Google. Vui lòng thử lại.");
    expect(googleLoginErrorMessage(null)).toBeNull();
    expect(googleLinkErrorMessage("email_mismatch")).toBe("Email Google phải trùng với email tài khoản IPRM hiện tại.");
    expect(googleLinkErrorMessage("google_already_used")).toBe("Tài khoản Google này đã được liên kết với tài khoản khác.");
    expect(googleLinkErrorMessage("failed")).toBe("Không thể liên kết tài khoản Google. Vui lòng thử lại.");
    expect(GOOGLE_LINKED_SUCCESS_MESSAGE).toBe("Đã liên kết tài khoản Google thành công.");
  });

  it("renders Link Google button and callback notices in ProfilePage", async () => {
    const { ProfilePage } = await vi.importActual<typeof import("./ProfilePage")>("./ProfilePage");
    const baseProps = {
      userId: "u1",
      csrfToken: "csrf-1",
      role: "user" as const,
      theme: "dark" as const,
      density: "compact" as const,
      onThemeChange: vi.fn(),
      onDensityChange: vi.fn(),
      onSignOut: vi.fn(),
      onNavigate: vi.fn(),
      onToast: vi.fn(),
      initialAccount: {
        user: { id: "u1", email: "lan@vidu.vn", display_name: "Lan Anh", role: "user" as const },
        csrf_token: "csrf-1",
        session_expires_at: "2026-12-20T00:00:00Z",
        session_created_at: "2026-12-19T00:00:00Z",
        google_linked: false,
      },
      initialProfile: {
        notify_email: true,
        notify_in_app: true,
        assistant_enabled: true,
        assistant_enabled_at: null,
      },
    };

    const eligibleHtml = renderToStaticMarkup(<ProfilePage {...baseProps} initialGoogleEnabled />);
    expect(eligibleHtml).toContain("Liên kết Google");

    const disabledHtml = renderToStaticMarkup(<ProfilePage {...baseProps} initialGoogleEnabled={false} />);
    expect(disabledHtml).not.toContain("Liên kết Google");

    const adminHtml = renderToStaticMarkup(<ProfilePage {...baseProps} role="admin" initialGoogleEnabled />);
    expect(adminHtml).not.toContain("Liên kết Google");

    const linkedHtml = renderToStaticMarkup(
      <ProfilePage
        {...baseProps}
        initialGoogleEnabled
        initialAccount={{ ...baseProps.initialAccount, google_linked: true }}
        googleLinkedNotice
      />,
    );
    expect(linkedHtml).not.toContain(">Liên kết Google<");
    expect(linkedHtml).toContain("Đã liên kết tài khoản Google thành công.");

    const errHtml = renderToStaticMarkup(
      <ProfilePage {...baseProps} initialGoogleEnabled googleError="email_mismatch" />,
    );
    expect(errHtml).toContain("Email Google phải trùng với email tài khoản IPRM hiện tại.");
  });

  it("validates change password form and renders password card based on has_password", async () => {
    const { ProfilePage, validateChangePasswordForm } = await vi.importActual<typeof import("./ProfilePage")>("./ProfilePage");
    expect(validateChangePasswordForm("", "mat-khau-moi-10", "mat-khau-moi-10")).toBe("Nhập mật khẩu hiện tại.");
    expect(validateChangePasswordForm("mat-khau-cu-10", "short", "short")).toBe("Mật khẩu mới cần tối thiểu 10 ký tự.");
    expect(validateChangePasswordForm("mat-khau-cu-10", "mat-khau-cu-10", "mat-khau-cu-10")).toBe(
      "Mật khẩu mới phải khác mật khẩu hiện tại.",
    );
    expect(validateChangePasswordForm("mat-khau-cu-10", "mat-khau-moi-10", "khac-nhau-10")).toBe(
      "Mật khẩu nhập lại chưa khớp.",
    );
    expect(validateChangePasswordForm("mat-khau-cu-10", "mat-khau-moi-10", "mat-khau-moi-10")).toBeNull();

    const baseProps = {
      userId: "u1",
      csrfToken: "csrf-1",
      role: "user" as const,
      theme: "dark" as const,
      density: "compact" as const,
      onThemeChange: vi.fn(),
      onDensityChange: vi.fn(),
      onSignOut: vi.fn(),
      onNavigate: vi.fn(),
      onToast: vi.fn(),
      initialAccount: {
        user: { id: "u1", email: "lan@vidu.vn", display_name: "Lan Anh", role: "user" as const },
        csrf_token: "csrf-1",
        session_expires_at: "2026-12-20T00:00:00Z",
        session_created_at: "2026-12-19T00:00:00Z",
        google_linked: false,
        has_password: true,
      },
      initialProfile: {
        notify_email: true,
        notify_in_app: true,
        assistant_enabled: true,
        assistant_enabled_at: null,
      },
    };

    const withPasswordHtml = renderToStaticMarkup(<ProfilePage {...baseProps} />);
    expect(withPasswordHtml).toContain("Mật khẩu");
    expect(withPasswordHtml).toContain("Mật khẩu hiện tại");
    expect(withPasswordHtml).toContain("Mật khẩu mới");
    expect(withPasswordHtml).toContain("Nhập lại mật khẩu mới");
    expect(withPasswordHtml).toContain("Đổi mật khẩu");

    const googleOnlyHtml = renderToStaticMarkup(
      <ProfilePage
        {...baseProps}
        initialAccount={{ ...baseProps.initialAccount, google_linked: true, has_password: false }}
      />,
    );
    expect(googleOnlyHtml).toContain(
      "Tài khoản này đang đăng nhập bằng Google nên không sử dụng mật khẩu riêng.",
    );
    expect(googleOnlyHtml).not.toContain("Mật khẩu hiện tại");
  });
});
