import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import { reportFailureMessage, reportErrorMessage } from "./report-errors";

describe("lỗi báo cáo", () => {
  it("nêu riêng thời gian chờ cho giới hạn báo cáo 429", () => {
    expect(reportErrorMessage(new ApiError(429, {
      code: "rate_limited", message: "raw", retry_after_seconds: 61,
    }))).toContain("2 phút");
  });

  it("giải thích kỳ 422 và lý do job thất bại đã biết", () => {
    expect(reportErrorMessage(new ApiError(422, { code: "validation_error", message: "raw" })))
      .toContain("Kỳ báo cáo");
    expect(reportFailureMessage("missing_fx")).toContain("tỷ giá");
    expect(reportFailureMessage("unrecognized-internal-error"))
      .toBe("Báo cáo thất bại. Vui lòng thử lại sau.");
  });
});
