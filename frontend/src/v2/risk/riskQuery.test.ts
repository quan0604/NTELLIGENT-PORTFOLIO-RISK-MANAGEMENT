import { describe, expect, it } from "vitest";
import type { RiskAnalytics } from "../../features/risk/risk-data";
import { riskHref, riskKeyId, riskPeriodFromHash, toRiskPeriod, viewForKey, type RiskLoad } from "./riskQuery";

describe("kỳ tính và liên kết vào Rủi ro (T13)", () => {
  it("kỳ của Danh mục có trong rủi ro giữ nguyên; kỳ 1D không có ở rủi ro thì về Tất cả", () => {
    expect(toRiskPeriod("3M")).toBe("3M");
    expect(toRiskPeriod("YTD")).toBe("YTD");
    expect(toRiskPeriod("1D")).toBe("ALL");
    expect(toRiskPeriod(null)).toBe("ALL");
    expect(toRiskPeriod("abc")).toBe("ALL");
  });

  it("đọc kỳ từ hash để giữ kỳ đang xem khi mở Rủi ro từ Danh mục", () => {
    expect(riskPeriodFromHash("#/rui-ro?p=abc&period=1Y")).toBe("1Y");
    expect(riskPeriodFromHash("#/rui-ro?p=abc")).toBe("ALL");
    expect(riskPeriodFromHash("#/rui-ro")).toBe("ALL");
  });

  it("liên kết giữ đúng ID danh mục đã mã hóa và kỳ đang xem", () => {
    expect(riskHref("p/a b", "1M")).toBe("#/rui-ro?p=p%2Fa%20b&period=1M");
    expect(riskHref("p-1", "1D")).toBe("#/rui-ro?p=p-1&period=ALL");
  });
});

describe("kết quả của lựa chọn cũ không ghi đè màn hiện tại", () => {
  const oldKey = riskKeyId("danh-muc-a", "ALL", "", 0);
  const newKey = riskKeyId("danh-muc-b", "ALL", "", 0);

  it("mã khóa khác nhau khi đổi danh mục, kỳ, ngày chốt hoặc lần thử lại", () => {
    const keys = new Set([
      riskKeyId("p", "ALL", "", 0),
      riskKeyId("q", "ALL", "", 0),
      riskKeyId("p", "1M", "", 0),
      riskKeyId("p", "ALL", "2026-10-15", 0),
      riskKeyId("p", "ALL", "", 1),
    ]);
    expect(keys.size).toBe(5);
  });

  it("kết quả đã tải của lựa chọn trước bị bỏ qua: màn hình chờ, không hiện số liệu cũ", () => {
    const stale: RiskLoad = {
      keyId: oldKey,
      status: "ready",
      data: { portfolio_id: "danh-muc-a" } as RiskAnalytics,
    };
    expect(viewForKey(stale, newKey)).toEqual({ keyId: newKey, status: "loading" });
  });

  it("khi mã khóa khớp thì dùng đúng kết quả đó", () => {
    const current: RiskLoad = { keyId: newKey, status: "error", error: new Error("x") };
    expect(viewForKey(current, newKey)).toBe(current);
  });

  it("chưa có kết quả nào thì hiện đang tải", () => {
    expect(viewForKey(null, newKey)).toEqual({ keyId: newKey, status: "loading" });
  });
});
