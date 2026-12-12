import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { LoginPage } from "./LoginPage";

function render(notice: string | null = null): string {
  return renderToStaticMarkup(<LoginPage onSignedIn={() => undefined} notice={notice} />).replace(/<!-- -->/g, "");
}

describe("cổng đăng nhập v2", () => {
  it("có form đăng nhập thật với nhãn tiếng Việt và nút Đăng nhập", () => {
    const html = render();
    expect(html).toContain('<h2>Chào mừng trở lại</h2>');
    expect(html).toContain('for="v2-auth-email"');
    expect(html).toContain('for="v2-auth-password"');
    expect(html).toContain('type="email"');
    expect(html).toContain('type="password"');
    expect(html).toContain('autoComplete="current-password"');
    expect(html).toMatch(/<button[^>]*type="submit"[^>]*>Đăng nhập<\/button>/);
    expect(html).toContain("Đăng ký");
    expect(html).toContain("cookie HttpOnly");
  });

  it("mặc định ẩn Google khi chưa nhận danh sách provider và vẫn hiện mật khẩu", () => {
    const html = render();
    expect(html).not.toContain("Đăng nhập với Google");
    expect(html).toContain('id="v2-auth-password"');
  });

  it("hiện ghi chú phiên hết hạn ở vai trò thông báo", () => {
    const html = render("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.");
    expect(html).toContain('role="status"');
    expect(html).toContain("Phiên đăng nhập đã hết hạn");
  });

  it("không chứa mã CSRF hay chuỗi bí mật trong markup máy chủ", () => {
    const html = render();
    expect(html.toLowerCase()).not.toContain("csrf");
    expect(html).not.toContain("password=");
  });
});
