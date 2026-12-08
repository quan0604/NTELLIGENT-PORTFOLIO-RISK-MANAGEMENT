import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AssistantConsentCard } from "./AssistantConsentCard";

describe("đồng ý trợ lý AI trong Hồ sơ", () => {
  it("không tự chọn trạng thái chưa đọc được và nêu rõ quyền riêng tư", () => {
    const html = renderToStaticMarkup(<AssistantConsentCard csrfToken="csrf-test" />);
    expect(html).toContain("Trạng thái đã lưu chưa được tải từ máy chủ.");
    expect(html).toContain("Tài khoản mới mặc định tắt");
    expect(html).toContain("đã bỏ tên mã và được nhóm theo loại tài sản");
    expect(html).toContain("Bật trợ lý AI");
    expect(html).toContain("Tắt trợ lý AI");
    expect(html).not.toMatch(/<input[^>]*type="radio"[^>]*checked=/);
  });

  it("giữ lời giải thích nhưng khóa lưu nếu không có CSRF token", () => {
    const html = renderToStaticMarkup(<AssistantConsentCard csrfToken={null} />);
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Lưu lựa chọn<\/button>/);
  });
});
