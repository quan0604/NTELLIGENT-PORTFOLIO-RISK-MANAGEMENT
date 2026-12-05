import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Portfolio } from "../../api/types";
import { BottomNav, NAV_ITEMS } from "../App";
import { resolveSelectedId } from "./selection";

function portfolio(id: string, name: string): Portfolio {
  return {
    id,
    name,
    description: "",
    base_currency: "USD",
    transaction_count: 0,
    created_at: "2026-10-01T00:00:00Z",
    updated_at: "2026-10-01T00:00:00Z",
  };
}

const first = portfolio("p-first", "Danh mục đầu");
const t17 = portfolio("p-t17", "T17");
const loaded = { loading: false, error: null, items: [first, t17] };

describe("chọn danh mục trong phiên v2", () => {
  it("giữ lựa chọn không nằm đầu danh sách (T17) khi danh sách đã tải xong", () => {
    expect(resolveSelectedId("p-t17", loaded)).toBe("p-t17");
  });

  it("không có lựa chọn thì dùng danh mục đầu tiên", () => {
    expect(resolveSelectedId(null, loaded)).toBe("p-first");
  });

  it("lựa chọn không còn trong danh sách được phép thì dùng quy tắc mặc định", () => {
    expect(resolveSelectedId("p-da-xoa", loaded)).toBe("p-first");
  });

  it("không còn danh mục nào thì trả về null để hiện trạng thái rỗng", () => {
    expect(resolveSelectedId("p-t17", { loading: false, error: null, items: [] })).toBeNull();
  });

  it("đang tải lại thì giữ lựa chọn, không ghi đè bằng danh mục đầu tiên", () => {
    expect(resolveSelectedId("p-t17", { loading: true, error: null, items: [first, t17] })).toBe("p-t17");
    expect(resolveSelectedId("p-t17", { loading: true, error: null, items: [] })).toBe("p-t17");
  });

  it("lỗi tải danh sách thì giữ lựa chọn để trang lỗi còn đúng danh mục", () => {
    expect(resolveSelectedId("p-t17", { loading: false, error: new Error("x"), items: [] })).toBe("p-t17");
  });
});

describe("liên kết điều hướng giữ danh mục đã chọn", () => {
  it("liên kết thanh dưới mang ?p= để quay lại Danh mục vẫn đúng danh mục", () => {
    const html = renderToStaticMarkup(
      <BottomNav page="khung" items={NAV_ITEMS} query="?p=p-t17" />,
    );
    expect(html).toContain('href="#/danh-muc?p=p-t17"');
    expect(html).toContain('href="#/khung?p=p-t17"');
  });

  it("không có danh mục thì liên kết không thêm ?p=", () => {
    const html = renderToStaticMarkup(<BottomNav page="khung" items={NAV_ITEMS} />);
    expect(html).toContain('href="#/danh-muc"');
    expect(html).not.toContain("?p=");
  });
});
