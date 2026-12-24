import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, test, vi } from "vitest";

const resetPagePath = fileURLToPath(new URL("./ResetPasswordPage.tsx", import.meta.url));

describe("ResetPasswordPage", () => {
  test("validates new password length bounds and confirmation match", async () => {
    expect(existsSync(resetPagePath), "implement ResetPasswordPage.tsx").toBe(true);
    if (!existsSync(resetPagePath)) return;
    const { validateNewPasswordForm } = await vi.importActual<typeof import("./ResetPasswordPage")>(
      "./ResetPasswordPage",
    );
    expect(validateNewPasswordForm("short", "short")).toBe("Mật khẩu mới cần tối thiểu 10 ký tự.");
    expect(validateNewPasswordForm("a".repeat(129), "a".repeat(129))).toBe(
      "Mật khẩu mới tối đa 128 ký tự.",
    );
    expect(validateNewPasswordForm("mat-khau-moi-10", "khac-nhau-10")).toBe(
      "Mật khẩu nhập lại chưa khớp.",
    );
    expect(validateNewPasswordForm("mat-khau-moi-10", "mat-khau-moi-10")).toBeNull();
  });

  test("renders invalid state when token is missing or empty", async () => {
    expect(existsSync(resetPagePath), "implement ResetPasswordPage.tsx").toBe(true);
    if (!existsSync(resetPagePath)) return;
    const { ResetPasswordPage } = await vi.importActual<typeof import("./ResetPasswordPage")>(
      "./ResetPasswordPage",
    );
    const html = renderToStaticMarkup(<ResetPasswordPage token={null} onGoToLogin={vi.fn()} />);
    expect(html).toContain("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.");
    expect(html).toContain("Quay lại đăng nhập");
    expect(html).not.toContain('type="password"');
  });

  test("renders form, success, and expired-token states cleanly", async () => {
    expect(existsSync(resetPagePath), "implement ResetPasswordPage.tsx").toBe(true);
    if (!existsSync(resetPagePath)) return;
    const { ResetPasswordPage } = await vi.importActual<typeof import("./ResetPasswordPage")>(
      "./ResetPasswordPage",
    );

    const form = renderToStaticMarkup(
      <ResetPasswordPage token="valid-tok" onGoToLogin={vi.fn()} />,
    );
    expect(form).toContain("Đặt lại mật khẩu");
    expect(form).toContain("Mật khẩu mới");
    expect(form).toContain("Nhập lại mật khẩu mới");

    const success = renderToStaticMarkup(
      <ResetPasswordPage token="valid-tok" onGoToLogin={vi.fn()} initialStatus="success" />,
    );
    expect(success).toContain("Đặt lại mật khẩu thành công");
    expect(success).toContain("Đăng nhập");

    const failed = renderToStaticMarkup(
      <ResetPasswordPage
        token="expired"
        onGoToLogin={vi.fn()}
        initialStatus="error"
        initialError="Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."
      />,
    );
    expect(failed).toContain("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.");
    expect(failed).toContain("Yêu cầu liên kết mới");
  });
});
