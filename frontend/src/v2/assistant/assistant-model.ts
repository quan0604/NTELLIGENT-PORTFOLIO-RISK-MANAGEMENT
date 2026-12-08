import { ApiError, messageWithRequestId } from "../../api/client";
import type { AssistantFact, AssistantStatement } from "../../api/assistant";

export type AssistantTab = "summary" | "news";

export function assistantTabForKey(current: AssistantTab, key: string): AssistantTab | null {
  if (key === "Home") return "summary";
  if (key === "End") return "news";
  if (key === "ArrowLeft" || key === "ArrowRight") return current === "summary" ? "news" : "summary";
  return null;
}

export function evidenceForStatement(
  statement: AssistantStatement,
  facts: AssistantFact[],
): Array<{ id: string; fact: AssistantFact | null }> {
  const byId = new Map(facts.map((fact) => [fact.id, fact]));
  return statement.fact_ids.map((id) => ({ id, fact: byId.get(id) ?? null }));
}

export function safeHttpUrl(value: string): string | null {
  try {
    const url = new URL(value);
    if ((url.protocol !== "http:" && url.protocol !== "https:") || url.username !== "" || url.password !== "") {
      return null;
    }
    return url.href;
  } catch {
    return null;
  }
}

export function assistantErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403 && error.code === "assistant_disabled") {
      return "Trợ lý AI đang tắt. Bật trợ lý AI trong Hồ sơ để tạo tóm tắt hoặc xem tin tức.";
    }
    if (error.status === 429 && error.code === "ai_quota_exceeded") {
      return "Đã dùng hết lượt trợ lý AI hôm nay. Hạn mức được làm mới vào ngày mai.";
    }
    if (error.status === 503 || error.code === "ai_unavailable") {
      return "Trợ lý AI tạm thời chưa sẵn sàng. Thử lại sau.";
    }
    if (error.status === 422 && error.code === "ai_output_rejected") {
      return "Không thể xác nhận đầu ra theo quy tắc an toàn. Không hiển thị tóm tắt này.";
    }
    if (error.status === 422) {
      return "Ngày chốt hoặc kỳ xem không hợp lệ. Kiểm tra lựa chọn rồi thử lại.";
    }
    return messageWithRequestId(error, "Không thể tải nội dung trợ lý AI.");
  }
  return messageWithRequestId(error, "Không thể tải nội dung trợ lý AI.");
}
