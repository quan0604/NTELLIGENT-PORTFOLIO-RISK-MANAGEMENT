import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/client";
import type { AssistantFact, AssistantStatement } from "../../api/assistant";
import { assistantErrorMessage, evidenceForStatement, safeHttpUrl } from "./assistant-model";

describe("dữ kiện AI và nội dung tin an toàn", () => {
  it("nối từng fact_id tới đúng dữ kiện và giữ ID không tìm thấy", () => {
    const facts: AssistantFact[] = [
      { id: "nav", label: "Giá trị tài sản ròng", value: "271950000", unit: "VND", source: "FX-8", as_of: "2026-11-03" },
    ];
    const statement: AssistantStatement = { text: "NAV là 271950000 VND.", fact_ids: ["nav", "missing"] };

    expect(evidenceForStatement(statement, facts)).toEqual([
      { id: "nav", fact: facts[0] },
      { id: "missing", fact: null },
    ]);
  });

  it("chỉ chấp nhận liên kết tuyệt đối HTTP hoặc HTTPS", () => {
    expect(safeHttpUrl("https://example.com/story?a=1")).toBe("https://example.com/story?a=1");
    expect(safeHttpUrl("http://example.com")).toBe("http://example.com/");
    expect(safeHttpUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpUrl("//example.com")).toBeNull();
    expect(safeHttpUrl("data:text/html,unsafe")).toBeNull();
  });

  it("phân biệt chưa bật, hết hạn mức ngày, dịch vụ 503 và đầu ra 422", () => {
    expect(assistantErrorMessage(new ApiError(403, { code: "assistant_disabled", message: "raw" }))).toContain("Bật trợ lý AI");
    expect(assistantErrorMessage(new ApiError(429, { code: "ai_quota_exceeded", message: "raw" }))).toContain("hôm nay");
    expect(assistantErrorMessage(new ApiError(503, { code: "ai_unavailable", message: "raw" }))).toContain("tạm thời");
    expect(assistantErrorMessage(new ApiError(422, { code: "ai_output_rejected", message: "raw" }))).toContain("Không hiển thị");
  });
});
