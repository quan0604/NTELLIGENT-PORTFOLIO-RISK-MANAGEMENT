import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const loginPagePath = fileURLToPath(new URL("./LoginPage.tsx", import.meta.url));
const profilePagePath = fileURLToPath(new URL("./ProfilePage.tsx", import.meta.url));
const profileApiPath = fileURLToPath(new URL("./profile-api.ts", import.meta.url));

describe("v3 login and profile", () => {
  it("maps only allowlisted Google errors from the login hash and consumes untrusted or duplicate values safely", async () => {
    const { readGoogleErrorFromHash } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const expected = [
      ["cancelled", "Bạn đã hủy đăng nhập Google. Bạn có thể thử lại hoặc đăng nhập bằng email."],
      ["email_conflict", "Google không thể xác nhận phiên đăng nhập này. Hãy dùng phương thức đăng nhập đã đăng ký hoặc liên hệ quản trị viên."],
      ["provider_error", "Google không thể hoàn tất đăng nhập. Hãy thử lại sau."],
      ["login_failed", "Không thể xác minh luồng đăng nhập Google. Hãy bắt đầu lại từ nút Google."],
    ] as const;
    for (const [code, message] of expected) {
      expect(readGoogleErrorFromHash(`#/dang-nhap?google_error=${code}&keep=1`)).toEqual({
        message,
        cleanedHash: "#/dang-nhap?keep=1",
      });
    }
    expect(readGoogleErrorFromHash("#/dang-nhap?google_error=<img src=x onerror=alert(1)>")).toEqual({
      message: "Không thể hoàn tất đăng nhập Google. Hãy thử lại.",
      cleanedHash: "#/dang-nhap",
    });
    expect(readGoogleErrorFromHash("#/dang-nhap?google_error=cancelled&google_error=provider_error")).toEqual({
      message: "Không thể hoàn tất đăng nhập Google. Hãy thử lại.",
      cleanedHash: "#/dang-nhap",
    });
    for (const code of ["constructor", "__proto__", "toString", "hasOwnProperty", "valueOf", "", "unknown"])
      expect(readGoogleErrorFromHash(`#/dang-nhap?google_error=${code}`)).toEqual({
        message: "Không thể hoàn tất đăng nhập Google. Hãy thử lại.",
        cleanedHash: "#/dang-nhap",
      });
    expect(readGoogleErrorFromHash("#/tong-quan?google_error=cancelled")).toEqual({ message: null, cleanedHash: null });
    // Search parameters outside the hash route are intentionally not passed to the parser.
    expect(readGoogleErrorFromHash("#/dang-nhap")).toEqual({ message: null, cleanedHash: null });
  });

  it("preserves the consumed callback notice when StrictMode replays the effect", async () => {
    const { consumeGoogleErrorHash } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    const firstEffect = consumeGoogleErrorHash("#/dang-nhap?google_error=cancelled&keep=1", null);
    expect(firstEffect.message).toBe("Bạn đã hủy đăng nhập Google. Bạn có thể thử lại hoặc đăng nhập bằng email.");
    expect(firstEffect.cleanedHash).toBe("#/dang-nhap?keep=1");
    if (firstEffect.cleanedHash === null) throw new Error("expected the callback query to be consumed");

    const strictModeEffectReplay = consumeGoogleErrorHash(firstEffect.cleanedHash, firstEffect.lastConsumedHash);
    expect(strictModeEffectReplay.message).toBeUndefined();
    expect(strictModeEffectReplay.lastConsumedHash).toBe(firstEffect.cleanedHash);

    const laterHashNavigation = consumeGoogleErrorHash("#/dang-nhap?campaign=next", strictModeEffectReplay.lastConsumedHash);
    expect(laterHashNavigation.message).toBeNull();
    expect(laterHashNavigation.lastConsumedHash).toBeNull();
  });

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
    expect(withGoogle).toContain('type="button"');
    expect(withGoogle).toContain('id="gLogin"');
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

  it("extracts and consumes reset_token from login hash safely", async () => {
    const { readResetTokenFromHash } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");
    expect(readResetTokenFromHash("#/dang-nhap?reset_token=tok-abc-123&keep=1")).toEqual({
      token: "tok-abc-123",
      cleanedHash: "#/dang-nhap?keep=1",
    });
    expect(readResetTokenFromHash("#/dang-nhap?reset_token=")).toEqual({
      token: null,
      cleanedHash: "#/dang-nhap",
    });
    expect(readResetTokenFromHash("#/tong-quan?reset_token=tok-abc-123")).toEqual({
      token: null,
      cleanedHash: null,
    });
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

  it("renders active sessions with current marker, revoke action, and lost-device hint", async () => {
    const { ProfilePage } = await vi.importActual<typeof import("./ProfilePage")>("./ProfilePage");
    const html = renderToStaticMarkup(
      <ProfilePage
        userId="u-1"
        csrfToken="csrf-1"
        role="user"
        theme="dark"
        density="compact"
        onThemeChange={vi.fn()}
        onDensityChange={vi.fn()}
        onSignOut={vi.fn()}
        onNavigate={vi.fn()}
        onToast={vi.fn()}
        initialAccount={{
          user: { id: "u-1", email: "lan@vidu.vn", display_name: "Lan Anh", role: "user" },
          csrf_token: "csrf-1",
          session_expires_at: "2030-01-01T00:00:00Z",
          session_created_at: "2026-12-12T08:02:00Z",
          google_linked: false,
        }}
        initialProfile={{
          notify_email: true,
          notify_in_app: true,
          assistant_enabled: true,
          assistant_enabled_at: null,
        }}
        initialSessions={[
          {
            id: "s-cur",
            created_at: "2026-12-12T08:02:00Z",
            last_seen_at: "2026-12-12T09:00:00Z",
            expires_at: "2030-01-01T00:00:00Z",
            device: "Chrome trên Windows",
            is_current: true,
          },
          {
            id: "s-other",
            created_at: "2026-12-11T07:00:00Z",
            last_seen_at: "2026-12-12T08:30:00Z",
            expires_at: "2029-12-31T00:00:00Z",
            device: "Safari trên iOS",
            is_current: false,
          },
        ]}
      />,
    );
    expect(html).toContain("Phiên hiện tại");
    expect(html).toContain("Chrome trên Windows");
    expect(html).toContain("Safari trên iOS");
    expect(html).toContain("mất thiết bị");
    expect(html.match(/>Thu hồi</g) ?? []).toHaveLength(1);
    expect(html).toContain("Đăng xuất");
  });
});
