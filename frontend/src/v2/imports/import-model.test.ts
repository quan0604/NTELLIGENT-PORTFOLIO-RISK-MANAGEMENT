import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import {
  formatImportTime,
  importRequestError,
  importStatusLabel,
  rowErrorReason,
  sampleColumns,
  sampleColumnLabel,
  sampleValue,
} from "./import-model";

describe("mẫu xem trước sao kê", () => {
  it("xếp cột quen thuộc trước, cột lạ sau", () => {
    const rows = [{ note: "x", symbol: "ABC", row: 1, extra: "y" }];
    expect(sampleColumns(rows)).toEqual(["row", "symbol", "note", "extra"]);
    expect(sampleColumnLabel("external_id")).toBe("Mã GD");
    expect(sampleColumnLabel("extra")).toBe("extra");
  });

  it("ô trống hiện —, số 0 vẫn hiện 0", () => {
    expect(sampleValue(null)).toBe("—");
    expect(sampleValue(undefined)).toBe("—");
    expect(sampleValue("")).toBe("—");
    expect(sampleValue(0)).toBe("0");
    expect(sampleValue("10100")).toBe("10100");
  });
});

describe("lý do lỗi dòng FX-4", () => {
  it("diễn giải đúng năm mã của fixture", () => {
    expect(rowErrorReason({ row: 26, code: "non_trading_session", message: "non_trading_session" }))
      .toContain("phiên giao dịch");
    expect(rowErrorReason({ row: 27, code: "unknown_symbol", message: "unknown_symbol" }))
      .toContain("không tồn tại");
    expect(rowErrorReason({ row: 28, code: "insufficient_quantity" })).toContain("Không đủ số lượng");
    expect(rowErrorReason({ row: 29, code: "invalid_quantity" })).toContain("Số lượng không hợp lệ");
    expect(rowErrorReason({ row: 30, code: "duplicate_external_id" })).toContain("bị trùng");
  });

  it("ưu tiên câu của API khi mã lạ", () => {
    expect(rowErrorReason({ row: 1, code: "custom_code", message: "Câu riêng" })).toBe("Câu riêng");
    expect(rowErrorReason({ row: 1, code: "custom_code" })).toBe("Lỗi không xác định (custom_code).");
  });
});

describe("lỗi yêu cầu nhập", () => {
  it("403 forbidden nói rõ danh mục giấy, 404 nói ngoài quyền", () => {
    expect(importRequestError(new ApiError(403, { code: "forbidden" }))).toContain("Danh mục giấy");
    expect(importRequestError(new ApiError(404, { code: "not_found" }))).toContain("không có quyền truy cập");
  });

  it("429 dùng retry_after_seconds và 413 phân biệt ứng dụng với biên", () => {
    const limited = new ApiError(429, { code: "rate_limited", retry_after_seconds: 600 });
    expect(importRequestError(limited)).toContain("600 giây");
    expect(importRequestError(new ApiError(413, { code: "file_too_large" }))).toContain("2 MB");
    expect(importRequestError(new ApiError(413, { code: "payload_too_large" }))).toContain("3 MB");
  });

  it("422 hiện chi tiết mẫu/tệp", () => {
    const error = new ApiError(422, {
      code: "validation_error",
      details: [{ field: "file", code: "invalid_file_type", message: "Tệp không phải CSV UTF-8." }],
    });
    expect(importRequestError(error)).toBe("Tệp không phải CSV UTF-8. (invalid_file_type · file)");
  });
});

describe("nhãn trạng thái và thời gian", () => {
  it("dịch trạng thái lô", () => {
    expect(importStatusLabel("preview")).toBe("Chờ xác nhận");
    expect(importStatusLabel("committed")).toBe("Đã ghi");
    expect(importStatusLabel("failed")).toBe("Ghi thất bại");
  });

  it("đổi thời điểm sang giờ Việt Nam", () => {
    expect(formatImportTime("2026-11-17T09:00:00Z")).toMatch(/17\/11\/2026/);
    expect(formatImportTime(null)).toBe("—");
  });
});
