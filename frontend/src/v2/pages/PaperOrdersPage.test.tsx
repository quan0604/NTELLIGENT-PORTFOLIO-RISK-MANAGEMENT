import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { PaperGroup } from "../../api/types";
import { PaperOrdersPage, resolvePaperGroup } from "./PaperOrdersPage";

const A: PaperGroup = { id: "g-a", name: "Lớp A", join_code: "AAAA1111", portfolio_id: "p-a", start_cash: "100000000", currency: "VND", start_date: "2026-01-01", end_date: "2026-12-31" };
const B: PaperGroup = { ...A, id: "g-b", name: "Lớp B", join_code: null, portfolio_id: "p-b" };
const STALE: PaperGroup = { ...A, id: "g-gone", name: "Nhóm đã rời", portfolio_id: "p-gone" };

describe("chọn nhóm cho lệnh giấy", () => {
  it("khi danh sách chưa tải xong thì giữ nhóm đang mở", () => {
    expect(resolvePaperGroup(null, A, null)).toBe(A);
    expect(resolvePaperGroup(null, null, null)).toBeNull();
  });

  it("nhóm chọn trong ô thắng nhóm đang mở; nhóm đang mở còn trong danh sách thì dùng nó", () => {
    expect(resolvePaperGroup([A, B], A, "g-b")).toBe(B);
    expect(resolvePaperGroup([A, B], B, null)).toBe(B);
  });

  it("nhóm đang mở không còn trong danh sách thì chuyển sang nhóm đầu tiên của máy chủ", () => {
    expect(resolvePaperGroup([A, B], STALE, null)).toBe(A);
  });

  it("danh sách rỗng mà vẫn có nhóm đang mở (vừa tạo) thì dùng nhóm đang mở", () => {
    expect(resolvePaperGroup([], A, null)).toBe(A);
    expect(resolvePaperGroup([], null, null)).toBeNull();
  });

  it("lần đầu mở trang (sau khi tải lại) chưa báo thiếu nhóm khi danh sách chưa về", () => {
    const markup = renderToStaticMarkup(<PaperOrdersPage group={null} csrfToken="csrf" />);
    expect(markup).toContain("Đang tải nhóm giấy");
    expect(markup).not.toContain("Hãy tạo hoặc tham gia");
  });
});
