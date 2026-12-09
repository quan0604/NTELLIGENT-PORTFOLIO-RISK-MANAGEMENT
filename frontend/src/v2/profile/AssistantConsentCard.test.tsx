import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AssistantConsentCard } from "./AssistantConsentCard";

describe("đồng ý trợ lý AI trong Hồ sơ", () => {
  it("hiện trạng thái đang tải, chưa chọn công tắc trước khi đọc máy chủ, và nêu rõ quyền riêng tư", () => {
    const html = renderToStaticMarkup(<AssistantConsentCard csrfToken="csrf-test" />);
    expect(html).toContain("Đang tải trạng thái đã lưu từ máy chủ");
    expect(html).toContain("Tài khoản mới mặc định tắt");
    expect(html).toContain("đã bỏ tên mã và được nhóm theo loại tài sản");
    expect(html).toContain("Bật trợ lý AI");
    expect(html).toContain("Tắt trợ lý AI");
    expect(html).not.toMatch(/<input[^>]*type="radio"[^>]*checked=/);
    expect(html.match(/<input[^>]*type="radio"[^>]*disabled=""/g)).toHaveLength(2);
  });

  it("giữ lời giải thích và khóa thao tác khi chưa đọc được trạng thái", () => {
    const html = renderToStaticMarkup(<AssistantConsentCard csrfToken={null} />);
    expect(html).toContain("Đang tải trạng thái đã lưu từ máy chủ");
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Đang tải trạng thái…<\/button>/);
  });
});
