import { describe, expect, it } from "vitest";
import { whatIfRows } from "./what-if-model";

const snap = { nav: "1000", cash: "500", asset_weight: "12.00", sector_weight: "35.00", volatility: "18.40" };

describe("thử trước khi mua", () => {
  it("bốn dòng đúng thứ tự, thiếu số thì ghi rõ", () => {
    const rows = whatIfRows({ currency: "VND", before: snap, after: { ...snap, volatility: null } });
    expect(rows.map((r) => r.label)).toEqual(["Tỷ trọng mã", "Tỷ trọng ngành", "Tiền mặt", "Độ biến động (năm)"]);
    expect(rows[0].before).toBe("12%");
    expect(rows[2].before).toBe("500 VND");
    expect(rows[3].after).toBe("Chưa đủ dữ liệu");
  });
});
