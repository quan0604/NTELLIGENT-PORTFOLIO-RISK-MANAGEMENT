import { describe, expect, it } from "vitest";
import { buildReportPeriodPayload } from "./report-model";

describe("khoảng ngày báo cáo theo hợp đồng", () => {
  it("tính đúng đầu và cuối tháng nhuận", () => {
    expect(buildReportPeriodPayload({ periodKind: "month", month: "2024-02" })).toEqual({
      ok: true,
      value: { period_kind: "month", period_start: "2024-02-01", period_end: "2024-02-29" },
    });
  });

  it("tính đúng quý IV", () => {
    expect(buildReportPeriodPayload({ periodKind: "quarter", year: "2026", quarter: "4" })).toEqual({
      ok: true,
      value: { period_kind: "quarter", period_start: "2026-10-01", period_end: "2026-12-31" },
    });
  });

  it("tính đúng khoảng cả năm", () => {
    expect(buildReportPeriodPayload({ periodKind: "year", year: "2026" })).toEqual({
      ok: true,
      value: { period_kind: "year", period_start: "2026-01-01", period_end: "2026-12-31" },
    });
  });

  it("giữ ngày kỳ tùy chọn và gắn lỗi vào trường kết thúc khi đảo thứ tự", () => {
    expect(buildReportPeriodPayload({ periodKind: "custom", periodStart: "2026-11-02", periodEnd: "2026-11-11" })).toEqual({
      ok: true,
      value: { period_kind: "custom", period_start: "2026-11-02", period_end: "2026-11-11" },
    });
    expect(buildReportPeriodPayload({ periodKind: "custom", periodStart: "2026-11-11", periodEnd: "2026-11-02" })).toEqual({
      ok: false,
      fieldErrors: { period_end: "Ngày kết thúc phải bằng hoặc sau ngày bắt đầu." },
    });
  });

  it("yêu cầu nhập đủ hai ngày cho kỳ tùy chọn", () => {
    expect(buildReportPeriodPayload({ periodKind: "custom", periodStart: "", periodEnd: "" })).toEqual({
      ok: false,
      fieldErrors: {
        period_start: "Nhập ngày bắt đầu.",
        period_end: "Nhập ngày kết thúc.",
      },
    });
  });
});
