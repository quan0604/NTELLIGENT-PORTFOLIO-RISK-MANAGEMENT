import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const verifyPagePath = fileURLToPath(new URL("./VerifyEmailPage.tsx", import.meta.url));

describe("VerifyEmailPage", () => {
  it("renders missing/invalid message with resend form when token is empty", async () => {
    expect(existsSync(verifyPagePath), "implement VerifyEmailPage.tsx").toBe(true);
    if (!existsSync(verifyPagePath)) return;
    const { VerifyEmailPage } = await vi.importActual<typeof import("./VerifyEmailPage")>("./VerifyEmailPage");
    const html = renderToStaticMarkup(<VerifyEmailPage token={null} onGoToLogin={vi.fn()} />);
    expect(html).toContain("Liên kết xác thực không hợp lệ hoặc đã hết hạn.");
    expect(html).toContain("Gửi lại email xác thực");
    expect(html).toContain("Quay lại đăng nhập");
  });

  it("renders verifying, success, and error states cleanly", async () => {
    const { VerifyEmailPage } = await vi.importActual<typeof import("./VerifyEmailPage")>("./VerifyEmailPage");

    const verifying = renderToStaticMarkup(
      <VerifyEmailPage token="abc123" onGoToLogin={vi.fn()} initialStatus="verifying" />,
    );
    expect(verifying).toContain("Đang xác thực email...");

    const success = renderToStaticMarkup(
      <VerifyEmailPage token="abc123" onGoToLogin={vi.fn()} initialStatus="success" />,
    );
    expect(success).toContain("Xác thực email thành công");
    expect(success).toContain("Đăng nhập");

    const failed = renderToStaticMarkup(
      <VerifyEmailPage
        token="expired"
        onGoToLogin={vi.fn()}
        initialStatus="error"
        initialError="Liên kết xác thực đã hết hạn."
      />,
    );
    expect(failed).toContain("Liên kết xác thực đã hết hạn.");
    expect(failed).toContain("Gửi lại email xác thực");
  });

  it("guards verification call so StrictMode double-effect invokes verifyEmail only once", async () => {
    const { shouldStartVerification } = await vi.importActual<typeof import("./VerifyEmailPage")>("./VerifyEmailPage");
    const ref = { current: null as string | null };
    expect(shouldStartVerification(ref, "tok-1")).toBe(true);
    ref.current = "tok-1";
    expect(shouldStartVerification(ref, "tok-1")).toBe(false);
    expect(shouldStartVerification(ref, "tok-2")).toBe(true);
    expect(shouldStartVerification(ref, "   ")).toBe(false);
    expect(shouldStartVerification(ref, null)).toBe(false);
  });
});
