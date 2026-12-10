import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Asset, Portfolio } from "../../api/types";
import { AlertRuleList, channelText, ruleTitle, scopeLabel, type Rule } from "./AlertsPage";

const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
/** Chỉ nội dung nhìn thấy: bỏ thẻ và thuộc tính (ví dụ value của option). */
const visibleText = (markup: string) => markup.replace(/<[^>]*>/g, " ");

const ASSET: Asset = { id: "7d3c2b1a-0000-4000-8000-000000000001", symbol: "MSA", name: "MSA", asset_type: "stock", sector: null, currency: "VND", exchange: "XSTC" };
const PORTFOLIO: Portfolio = { id: "4f4fa6e6-0000-4000-8000-000000000002", name: "Danh mục chính", description: null, base_currency: "VND", transaction_count: 0, created_at: "2026-01-01T00:00:00Z" } as Portfolio;

const RULES: Rule[] = [
  { id: "9a8b7c6d-0000-4000-8000-000000000003", kind: "weight_above", threshold: "20.00", channels: ["in_app", "email"], enabled: true, portfolio_id: PORTFOLIO.id, asset_id: null, cooldown_hours: 24 },
  { id: "9a8b7c6d-0000-4000-8000-000000000004", kind: "price_change", threshold: "1.00", channels: ["in_app"], enabled: false, asset_id: ASSET.id, cooldown_hours: 24 },
];

describe("nhãn trang Cảnh báo", () => {
  it("kênh hiện tên tiếng Việt, không hiện mã in_app hay email", () => {
    expect(channelText(["in_app", "email"])).toBe("Trong ứng dụng, Email");
    expect(channelText(["sms"])).toBe("Kênh khác");
    expect(channelText([])).toBe("Chưa chọn kênh");
  });

  it("tên quy tắc ghép loại với mã tài sản, không dùng mã định danh", () => {
    expect(ruleTitle(RULES[0], [ASSET])).toBe("Tỷ trọng vượt ngưỡng");
    expect(ruleTitle(RULES[1], [ASSET])).toBe("Biến động giá · MSA");
    expect(ruleTitle(RULES[1], [])).toBe("Biến động giá");
  });

  it("danh mục hiện tên, kèm trạng thái khi chưa chọn, đang tải hoặc không tìm thấy", () => {
    expect(scopeLabel(null, [PORTFOLIO])).toBe("Chưa chọn");
    expect(scopeLabel(PORTFOLIO.id, null)).toBe("Đang tải…");
    expect(scopeLabel(PORTFOLIO.id, [PORTFOLIO])).toBe("Danh mục chính");
    expect(scopeLabel("missing", [PORTFOLIO])).toBe("Không tìm thấy");
  });

  it("danh sách quy tắc không in UUID và không in mã kênh", () => {
    const markup = renderToStaticMarkup(
      <AlertRuleList rules={RULES} assets={[ASSET]} busy={false} onEdit={() => {}} onToggle={() => {}} onHistory={() => {}} />,
    );
    const text = visibleText(markup);
    expect(text).toContain("Tỷ trọng vượt ngưỡng · 20.00");
    expect(text).toContain("Trong ứng dụng, Email");
    expect(text).toContain("Biến động giá · MSA · 1.00");
    expect(text).toContain("Đang bật");
    expect(text).toContain("Đã tắt");
    expect(text).not.toMatch(UUID);
    expect(text).not.toMatch(/\bin_app\b|\bemail\b/);
  });
});
