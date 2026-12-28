import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import { formatReportError, syncPeriodRangeForKind } from "./ReportDrawer";

describe("ReportDrawer period sync & 422 error handling", () => {
  it("syncs start and end dates to 01/01–31/12 when switching to yearly report", () => {
    expect(syncPeriodRangeForKind("year", "01/11/2026", "30/11/2026")).toEqual({
      startText: "01/01/2026",
      endText: "31/12/2026",
    });
  });

  it("syncs start and end dates to full month when switching back to monthly report", () => {
    expect(syncPeriodRangeForKind("month", "01/01/2026", "31/12/2026")).toEqual({
      startText: "01/01/2026",
      endText: "31/01/2026",
    });
    // Năm nhuận tháng 2
    expect(syncPeriodRangeForKind("month", "15/02/2024", "31/12/2024")).toEqual({
      startText: "01/02/2024",
      endText: "29/02/2024",
    });
  });

  it("syncs quarter dates and preserves custom dates", () => {
    expect(syncPeriodRangeForKind("quarter", "01/11/2026", "30/11/2026")).toEqual({
      startText: "01/10/2026",
      endText: "31/12/2026",
    });
    expect(syncPeriodRangeForKind("custom", "05/11/2026", "20/11/2026")).toEqual({
      startText: "05/11/2026",
      endText: "20/11/2026",
    });
  });

  it("surfaces 422 error.details[0].message instead of generic validation text", () => {
    const err = new ApiError(422, {
      code: "validation_error",
      message: "Dữ liệu không hợp lệ.",
      request_id: "req_rep_422",
      details: [
        {
          field: "period_end",
          code: "invalid_period",
          message: "Kỳ năm phải từ 01-01 đến 31-12 cùng năm.",
        },
      ],
    });

    const formatted = formatReportError(err);
    expect(formatted).toContain("Kỳ năm phải từ 01-01 đến 31-12 cùng năm.");
    expect(formatted).toContain("req_rep_422");
    expect(formatted).not.toContain("Dữ liệu không hợp lệ.");
  });

  it("falls back to generic message when API error has no details", () => {
    const err = new ApiError(500, {
      code: "internal_error",
      message: "Lỗi máy chủ.",
      request_id: "req_rep_500",
    });

    expect(formatReportError(err)).toBe("Lỗi máy chủ. (Mã yêu cầu: req_rep_500)");
  });
});
