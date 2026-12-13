import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const modelPath = fileURLToPath(new URL("./overview-model.ts", import.meta.url));

describe("v3 overview model", () => {
  it("ranks topMovers by absolute change including negative movers", async () => {
    expect(existsSync(modelPath), "implement overview-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { topMovers } = await vi.importActual<typeof import("./overview-model")>("./overview-model");
    const rows = [
      { id: 1, symbol: "AAA", name: "Alpha", kind: "stock", source: "sim", quote_currency: "USD", price_decimals: 2, sort_order: 1, asset_id: null, is_live: false, last: "100", day_change_pct: "0.50", flagged: false },
      { id: 2, symbol: "BBB", name: "Beta", kind: "crypto", source: "sim", quote_currency: "USDT", price_decimals: 2, sort_order: 2, asset_id: null, is_live: false, last: "200", day_change_pct: "-3.40", flagged: true },
      { id: 3, symbol: "CCC", name: "Gamma", kind: "forex", source: "sim", quote_currency: "USD", price_decimals: 4, sort_order: 3, asset_id: null, is_live: false, last: "1.1", day_change_pct: "2.10", flagged: false },
      { id: 4, symbol: "DDD", name: "Delta", kind: "stock", source: "sim", quote_currency: "USD", price_decimals: 2, sort_order: 4, asset_id: null, is_live: false, last: "50", day_change_pct: null, flagged: false },
    ];
    const movers = topMovers(rows, 2);
    expect(movers.map((r) => r.symbol)).toEqual(["BBB", "CCC"]);
  });

  it("builds sectorSlices with Tiền mặt summing to 100", async () => {
    expect(existsSync(modelPath), "implement overview-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { sectorSlices } = await vi.importActual<typeof import("./overview-model")>("./overview-model");
    const slices = sectorSlices(
      [
        { label: "Công nghệ", value: 333 },
        { label: "Ngân hàng", value: 333 },
      ],
      334,
    );
    const cash = slices.find((item) => item.label === "Tiền mặt");
    expect(cash).toBeDefined();
    const totalPct = slices.reduce((sum, item) => sum + item.pct, 0);
    expect(Number(totalPct.toFixed(1))).toBe(100);
  });

  it("classifies varLevel with exact boundaries 0.01 and 0.025", async () => {
    expect(existsSync(modelPath), "implement overview-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { varLevel } = await vi.importActual<typeof import("./overview-model")>("./overview-model");
    expect(varLevel(0.0099)).toBe("Thấp");
    expect(varLevel(0.01)).toBe("Trung bình");
    expect(varLevel(0.0186)).toBe("Trung bình");
    expect(varLevel(0.025)).toBe("Trung bình");
    expect(varLevel(0.0251)).toBe("Cao");
  });

  it("shows missing-data state instead of 0 when VaR or NAV is missing", async () => {
    expect(existsSync(modelPath), "implement overview-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { computeVarDisplay } = await vi.importActual<typeof import("./overview-model")>("./overview-model");
    expect(computeVarDisplay(null, "1000000000", "VND")).toEqual({
      available: false,
      amountText: "Chưa đủ dữ liệu",
      level: null,
      chipClass: null,
    });
    expect(computeVarDisplay("0.018600", null, "VND")).toEqual({
      available: false,
      amountText: "Chưa đủ dữ liệu",
      level: null,
      chipClass: null,
    });
    const ready = computeVarDisplay("0.018600", "2400000000", "VND");
    expect(ready.available).toBe(true);
    expect(ready.level).toBe("Trung bình");
    expect(ready.chipClass).toBe("warn");
  });
});
