import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { AssistantSummary } from "../../api/assistant";
import { AssistantCard, AssistantSummaryBody } from "./AssistantCard";
import { assistantTabForKey } from "./assistant-model";
import { NewsTab } from "./NewsTab";

const disclaimer = "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.";

function summary(overrides: Partial<AssistantSummary> = {}): AssistantSummary {
  return {
    id: "summary-1",
    portfolio_id: "p-1",
    kind: "portfolio",
    as_of: "2026-11-03",
    output: {
      headline: "Tóm tắt danh mục ngày 2026-11-03.",
      statements: [{ text: "NAV là 11000.00 USD.", fact_ids: ["nav"] }],
      facts: [{ id: "nav", label: "NAV", value: "11000.00", unit: "USD", source: "fixture FX-8", as_of: "2026-11-03" }],
      data_gaps: [{ text: "Thiếu dữ liệu tỷ giá." }],
    },
    guard_status: "filtered",
    cached: false,
    disclaimer,
    ...overrides,
  };
}

describe("thẻ Tóm tắt AI FX-8", () => {
  it("điều hướng tab bằng phím mũi tên, Home và End", () => {
    expect(assistantTabForKey("summary", "ArrowRight")).toBe("news");
    expect(assistantTabForKey("news", "ArrowRight")).toBe("summary");
    expect(assistantTabForKey("summary", "ArrowLeft")).toBe("news");
    expect(assistantTabForKey("news", "ArrowLeft")).toBe("summary");
    expect(assistantTabForKey("news", "Home")).toBe("summary");
    expect(assistantTabForKey("summary", "End")).toBe("news");
    expect(assistantTabForKey("summary", "Enter")).toBeNull();
  });

  it("giữ hai tabpanel có liên kết ARIA và chỉ ẩn panel chưa chọn", () => {
    const html = renderToStaticMarkup(
      <AssistantCard portfolioId="p-1" period="1M" asOf="2026-11-03" csrfToken="csrf" />,
    );
    expect(html).toContain('aria-controls="v2-assistant-summary-panel"');
    expect(html).toContain('aria-controls="v2-assistant-news-panel"');
    expect(html).toContain('id="v2-assistant-summary-panel" role="tabpanel" aria-labelledby="v2-assistant-summary-tab"');
    expect(html).toContain('id="v2-assistant-news-panel" role="tabpanel" aria-labelledby="v2-assistant-news-tab"');
    expect(html).toContain('id="v2-assistant-news-panel" role="tabpanel" aria-labelledby="v2-assistant-news-tab" tabindex="0" hidden=""');
  });

  it("giữ disclaimer nguyên văn, câu, dữ kiện, mục thiếu và trạng thái filtered", () => {
    const html = renderToStaticMarkup(<AssistantSummaryBody summary={summary()} />);
    expect(html).toContain(disclaimer);
    expect(html).toContain("Đã lọc một số nội dung theo quy tắc an toàn.");
    expect(html).toContain("NAV là 11000.00 USD.");
    expect(html).toContain("11000.00 USD");
    expect(html).toContain("fixture FX-8");
    expect(html).toContain("2026-11-03");
    expect(html).toContain("Thiếu dữ liệu tỷ giá.");
  });

  it("báo dữ kiện không tìm thấy và vẫn có disclaimer khi không còn câu nào", () => {
    const missing = summary({ output: { ...summary().output, statements: [{ text: "Không có fact.", fact_ids: ["missing-id"] }] } });
    expect(renderToStaticMarkup(<AssistantSummaryBody summary={missing} />)).toContain("Không tìm thấy dữ kiện: missing-id");
    const empty = summary({ output: { ...summary().output, statements: [] }, disclaimer: "" });
    const emptyHtml = renderToStaticMarkup(<AssistantSummaryBody summary={empty} />);
    expect(emptyHtml).toContain("Không có câu tóm tắt được giữ lại.");
    expect(emptyHtml).toContain(disclaimer);
  });

  it("tab Tin tức thể hiện trạng thái tải riêng", () => {
    expect(renderToStaticMarkup(<NewsTab portfolioId="p-1" asOf="2026-11-03" />)).toContain("Đang tải tin tức…");
  });
});
