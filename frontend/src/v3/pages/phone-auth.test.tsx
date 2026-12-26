import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const phoneApiPath = fileURLToPath(new URL("../../api/phoneAuth.ts", import.meta.url));
const phoneFormPath = fileURLToPath(new URL("./PhoneAuthForm.tsx", import.meta.url));

describe("v3 phone auth", () => {
  it("exports all five phone auth API helpers and validation utilities", async () => {
    expect(existsSync(phoneApiPath), "implement frontend/src/api/phoneAuth.ts").toBe(true);
    if (!existsSync(phoneApiPath)) return;

    const mod = await vi.importActual<typeof import("../../api/phoneAuth")>("../../api/phoneAuth");
    expect(typeof mod.requestPhoneRegistration).toBe("function");
    expect(typeof mod.confirmPhoneRegistration).toBe("function");
    expect(typeof mod.loginByPhone).toBe("function");
    expect(typeof mod.requestPhonePasswordReset).toBe("function");
    expect(typeof mod.confirmPhonePasswordReset).toBe("function");

    expect(mod.validatePhoneInput("")).toBeTruthy();
    expect(mod.validatePhoneInput("0912345678")).toBeNull();
    expect(mod.validatePhoneInput("+84 912 345 678")).toBeNull();
    expect(mod.validateOtpCode("12345", "SMS")).toBeTruthy();
    expect(mod.validateOtpCode("012345", "SMS")).toBeNull();
    expect(mod.shouldClearChallengeOnChange({ email: "a@vidu.vn", phone: "0912345678" }, { email: "b@vidu.vn", phone: "0912345678" })).toBe(true);
    expect(shouldNotClear(mod)).toBe(false);
  });

  it("renders method toggles according to the three independent capabilities", async () => {
    expect(existsSync(phoneFormPath), "implement PhoneAuthForm.tsx").toBe(true);
    if (!existsSync(phoneFormPath)) return;

    const { LoginPage } = await vi.importActual<typeof import("./LoginPage")>("./LoginPage");

    // Only phone_login enabled (SMS gateway off)
    const loginOnly = renderToStaticMarkup(
      <LoginPage
        onSignedIn={vi.fn()}
        initialMode="login"
        initialPhoneProviders={{ phone_login: true, phone_registration: false, phone_password_reset: false }}
      />,
    );
    expect(loginOnly).toContain("Số điện thoại");
    expect(loginOnly).toContain("Email");

    const regDisabled = renderToStaticMarkup(
      <LoginPage
        onSignedIn={vi.fn()}
        initialMode="register"
        initialPhoneProviders={{ phone_login: true, phone_registration: false, phone_password_reset: false }}
      />,
    );
    expect(regDisabled).not.toContain("Đăng ký bằng số điện thoại");

    const regEnabled = renderToStaticMarkup(
      <LoginPage
        onSignedIn={vi.fn()}
        initialMode="register"
        initialPhoneProviders={{ phone_login: false, phone_registration: true, phone_password_reset: false }}
      />,
    );
    expect(regEnabled).toContain("Số điện thoại");

    const forgotEnabled = renderToStaticMarkup(
      <LoginPage
        onSignedIn={vi.fn()}
        initialMode="forgot"
        initialPhoneProviders={{ phone_login: false, phone_registration: false, phone_password_reset: true }}
      />,
    );
    expect(forgotEnabled).toContain("SMS");
  });

  it("renders mobile-friendly inputs and challenge confirmation fields in PhoneAuthForm", async () => {
    expect(existsSync(phoneFormPath), "implement PhoneAuthForm.tsx").toBe(true);
    if (!existsSync(phoneFormPath)) return;

    const { PhoneAuthForm } = await vi.importActual<typeof import("./PhoneAuthForm")>("./PhoneAuthForm");

    const loginHtml = renderToStaticMarkup(
      <PhoneAuthForm mode="login" onSignedIn={vi.fn()} onBackToLogin={vi.fn()} />,
    );
    expect(loginHtml).toContain('inputMode="tel"');
    expect(loginHtml).toContain("Số điện thoại");
    expect(loginHtml).toContain("Mật khẩu");

    const regWaiting = renderToStaticMarkup(
      <PhoneAuthForm
        mode="register"
        onSignedIn={vi.fn()}
        onBackToLogin={vi.fn()}
        initialEmail="moi@vidu.vn"
        initialPhone="0912345678"
        initialChallengeId="11111111-1111-4111-8111-111111111111"
      />,
    );
    expect(regWaiting).toContain("Mã xác minh SMS");
    expect(regWaiting).toContain("Mã xác minh email");
    expect(regWaiting).toContain('inputMode="numeric"');
    expect(regWaiting).toContain("Nhập lại mật khẩu");
    expect(regWaiting).toContain("Tạo tài khoản");
  });

  it("handles in-flight stale response guard and target-scoped cooldown formatting", async () => {
    const mod = await vi.importActual<typeof import("../../api/phoneAuth")>("../../api/phoneAuth");
    expect(mod.isChallengeResponseCurrent({ seq: 2, target: { email: "b@vidu.vn", phone: "0987654321" } }, 1, { email: "a@vidu.vn", phone: "0912345678" })).toBe(false);
    expect(mod.isChallengeResponseCurrent({ seq: 2, target: { email: "a@vidu.vn", phone: "0912345678" } }, 2, { email: "a@vidu.vn", phone: "0912345678" })).toBe(true);
    expect(mod.isChallengeResponseCurrent({ seq: 2, target: { email: "a@vidu.vn", phone: "0987654321" } }, 2, { email: "a@vidu.vn", phone: "0912345678" })).toBe(false);

    expect(mod.formatCooldownDuration(45)).toBe("45s");
    expect(mod.formatCooldownDuration(120)).toBe("2 phút");
    expect(mod.formatCooldownDuration(3540)).toBe("59 phút");
  });
});

function shouldNotClear(mod: { shouldClearChallengeOnChange: (a: { email: string; phone: string }, b: { email: string; phone: string }) => boolean }): boolean {
  return mod.shouldClearChallengeOnChange(
    { email: "a@vidu.vn", phone: "0912345678" },
    { email: "a@vidu.vn", phone: "0912345678" },
  );
}
