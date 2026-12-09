import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import {
  EMPTY_SCREENER_FILTERS,
  buildScreenerParams,
  normalizeScreenerNumber,
  screenerError,
  screenerTypeLabel,
  totalPages,
} from "./screener-model";

describe("tham số bộ lọc", () => {
  it("dùng đúng tên trường OpenAPI và bỏ giá trị rỗng", () => {
    const params = buildScreenerParams(
      {
        exchange: " xstc ",
        assetType: "stock",
        sector: " Ngân hàng ",
        priceMin: "10.000",
        priceMax: "50.000",
        changeDays: "5",
        changeMin: "-2,5",
        changeMax: "3",
      },
      1,
      20,
    );
    expect(params).toEqual({
      exchange: "XSTC",
      asset_type: "stock",
      sector: "Ngân hàng",
      price_min: "10000",
      price_max: "50000",
      change_days: "5",
      change_min: "-2.5",
      change_max: "3",
      page: "1",
      page_size: "20",
    });
  });

  it("bộ lọc trống chỉ gửi phân trang và số phiên mặc định", () => {
    expect(buildScreenerParams(EMPTY_SCREENER_FILTERS, 2, 50)).toEqual({
      page: "2",
      page_size: "50",
      change_days: "1",
    });
  });

  it("chuẩn hóa số vi-VN", () => {
    expect(normalizeScreenerNumber("10.000")).toBe("10000");
    expect(normalizeScreenerNumber("1,5")).toBe("1.5");
    expect(normalizeScreenerNumber("-2,5")).toBe("-2.5");
    expect(normalizeScreenerNumber("10100.5")).toBe("10100.5");
    expect(normalizeScreenerNumber("")).toBe("");
  });
});

describe("phân trang và nhãn", () => {
  it("tính số trang tối thiểu một", () => {
    expect(totalPages(0, 20)).toBe(1);
    expect(totalPages(21, 20)).toBe(2);
    expect(totalPages(40, 20)).toBe(2);
  });

  it("dịch loại tài sản", () => {
    expect(screenerTypeLabel("gold_etf")).toBe("ETF vàng");
    expect(screenerTypeLabel("stock")).toBe("Cổ phiếu");
  });
});

describe("lỗi bộ lọc", () => {
  it("gắn lỗi tham số 422", () => {
    const error = new ApiError(422, {
      code: "validation_error",
      details: [{ field: "price_min", code: "out_of_range", message: "price_min không được lớn hơn price_max." }],
    });
    expect(screenerError(error)).toContain("price_min");
    expect(screenerError(error)).toContain("out_of_range");
  });
});
