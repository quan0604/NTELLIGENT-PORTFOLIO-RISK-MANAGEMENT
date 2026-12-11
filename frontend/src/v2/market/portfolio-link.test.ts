import { describe, expect, it } from "vitest";
import { newRuleBody, ruleDetail, ruleScope } from "./alert-form";
import { whatIfPriceLine, whatIfRows } from "./what-if-model";

const snap = { nav: "1000", cash: "500", asset_weight: "12.00", sector_weight: "35.00", volatility: "18.40" };
// Mua 1 AAPL trong danh mục cơ sở VND: giá và phí theo USD, tiền mặt theo VND.
const aaplInVnd = {
  currency: "VND" as const,
  price_currency: "USD" as const,
  price_used: "106.3",
  estimated_fee: "1.25",
  before: snap,
  after: snap,
};

describe("đơn vị giá và phí của mã khác tiền cơ sở", () => {
  it("phí hiện theo đồng tiền của mã, không theo tiền cơ sở", () => {
    expect(whatIfPriceLine(aaplInVnd)).toEqual({ price: "106,3 USD", fee: "1,25 USD" });
  });
  it("phí 0 vẫn hiện theo đồng tiền của mã", () => {
    expect(whatIfPriceLine({ ...aaplInVnd, estimated_fee: "0" }).fee).toBe("0 USD");
  });
  it("dòng tiền mặt vẫn dùng tiền cơ sở của danh mục", () => {
    expect(whatIfRows(aaplInVnd)[2]).toEqual({ label: "Tiền mặt", before: "500 VND", after: "500 VND" });
  });
});

describe("thử trước khi mua", () => {
  it("bốn dòng đúng thứ tự, thiếu số thì ghi rõ", () => {
    const rows = whatIfRows({ currency: "VND", before: snap, after: { ...snap, volatility: null } });
    expect(rows.map((r) => r.label)).toEqual(["Tỷ trọng mã", "Tỷ trọng ngành", "Tiền mặt", "Độ biến động (năm)"]);
    expect(rows[0].before).toBe("12%");
    expect(rows[2].before).toBe("500 VND");
    expect(rows[3].after).toBe("Chưa đủ dữ liệu");
  });
});

describe("cảnh báo theo chỉ báo", () => {
  it("phạm vi theo loại", () => {
    expect(ruleScope("rsi_above", "9", "p")).toEqual({ asset_id: "9", portfolio_id: null });
    expect(ruleScope("weight_above", "9", "p")).toEqual({ asset_id: null, portfolio_id: "p" });
  });
  it("loại đường trung bình gửi ngưỡng 0 và số phiên", () => {
    const body = newRuleBody({ kind: "price_below_sma", threshold: "", windowDays: 200, assetId: "9", portfolioId: null, channels: ["in_app"] });
    expect(body).toMatchObject({ threshold: "0", window_days: 200 });
    const rsi = newRuleBody({ kind: "rsi_above", threshold: "70", windowDays: 20, assetId: "9", portfolioId: null, channels: ["in_app"] });
    expect(rsi).not.toHaveProperty("window_days");
  });
  it("chữ chi tiết", () => {
    expect(ruleDetail({ kind: "price_below_sma", threshold: "0", window_days: 200 })).toBe("200 phiên");
    expect(ruleDetail({ kind: "rsi_above", threshold: "70" })).toBe("70");
  });
});
