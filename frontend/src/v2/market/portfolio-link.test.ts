import { describe, expect, it } from "vitest";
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
