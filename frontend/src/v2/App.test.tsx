import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { NAV_ITEMS, V2App, pageFromHash } from "./App";
import { THEME_LABELS } from "./theme";

function render(): string {
  return renderToStaticMarkup(<V2App />).replace(/<!-- -->/g, "");
}

describe("khung v2 (L1)", () => {
  it("có thanh trên với logo, tìm mã, chọn danh mục, thông báo và tài khoản", () => {
    const html = render();
    expect(html).toContain('<header class="v2-topbar"');
    expect(html).toContain("IPRM");
    expect(html).toContain('aria-label="Tìm mã nhanh"');
    expect(html).toContain('for="v2-portfolio"');
    expect(html).toContain("Chọn danh mục");
    expect(html).toContain('aria-label="Thông báo, chưa có thông báo mới"');
    expect(html).toContain('aria-label="Tài khoản"');
  });

  it("chọn danh mục còn vô hiệu cho tới L3, và nói rõ điều đó", () => {
    const html = render();
    expect(html).toMatch(/<select[^>]*disabled/);
    expect(html).toContain("Danh sách danh mục sẽ nối vào ở lát L3.");
  });

  it("có sidebar thu gọn và thanh điều hướng dưới", () => {
    const html = render();
    expect(html).toContain('class="v2-sidebar"');
    expect(html).toContain('aria-expanded="true"');
    expect(html).toContain('class="v2-bottom-nav"');
    expect(html).toContain('aria-label="Điều hướng chính"');
  });

  it("chủ đề có ba lựa chọn đúng nhãn, mặc định theo hệ điều hành", () => {
    const html = render();
    expect(html).toContain(THEME_LABELS.system);
    expect(html).toContain(THEME_LABELS.light);
    expect(html).toContain(THEME_LABELS.dark);
    const systemInput = html.match(/<input[^>]*value="system"[^>]*>/)?.[0] ?? "";
    expect(systemInput).toContain('checked=""');
  });

  it("mỗi mục điều hướng có nhãn tiếng Việt và lát phụ trách", () => {
    expect(NAV_ITEMS.map((item) => item.label)).toEqual([
      "Khung và trạng thái",
      "Danh mục",
      "Giao dịch",
      "Rủi ro",
      "Hồ sơ rủi ro",
      "Quản trị",
    ]);
    expect(NAV_ITEMS.map((item) => item.slice)).toEqual(["L1", "L3", "L4", "L5", "L5", "L6"]);
  });

  it("mặc định mở trang khung và có khối trạng thái dùng chung", () => {
    const html = render();
    expect(html).toContain("Khung và trạng thái dùng chung");
    expect(html).toContain("Tệp vượt 2 MB (2.097.152 byte)");
    expect(html).toContain("Quá nhiều yêu cầu");
  });
});

describe("chọn trang theo hash", () => {
  it("hash hợp lệ chọn đúng trang", () => {
    expect(pageFromHash("#/giao-dich")).toBe("giao-dich");
    expect(pageFromHash("#danh-muc")).toBe("danh-muc");
  });

  it("hash lạ hoặc rỗng về trang khung", () => {
    expect(pageFromHash("")).toBe("khung");
    expect(pageFromHash("#/khong-co")).toBe("khung");
  });
});
