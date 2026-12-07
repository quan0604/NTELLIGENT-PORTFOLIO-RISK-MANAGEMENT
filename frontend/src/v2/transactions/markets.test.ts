import { describe, expect, it } from "vitest";
import type { Asset, FeeSchedule } from "../../api/types";
import {
  assetsForExchange,
  compactDecimal,
  exchangeMicOf,
  fxTargetAmount,
  latestRateOnOrBefore,
  previewFees,
  rateReferenceText,
  selectFeeSchedule,
} from "./markets";

const schedule: FeeSchedule = {
  id: "fee-xstc",
  exchange_mic: "XSTC",
  broker_code: "DEMO",
  buy_fee_rate: "0.0015",
  sell_fee_rate: "0.0015",
  min_fee: "0",
  sell_tax_rate: "0.001",
  effective_from: "2026-11-01",
};

describe("B1 · biểu phí và phí/thuế dự kiến", () => {
  it("FX-1: mua 1.000 ABC giá 25.000 có phí 37.500 VND", () => {
    const preview = previewFees({ side: "buy", quantity: "1000", price: "25000", currency: "VND", schedule });
    expect(preview).toMatchObject({ status: "ok", currency: "VND", fee: "37500", tax: "0" });
  });

  it("FX-1: bán 400 giá 30.000 có phí 18.000 và thuế 12.000 VND", () => {
    const preview = previewFees({ side: "sell", quantity: "400", price: "30000", currency: "VND", schedule });
    expect(preview).toMatchObject({ status: "ok", fee: "18000", tax: "12000" });
  });

  it("thiếu biểu phí thì không đoán phí/thuế", () => {
    const preview = previewFees({ side: "buy", quantity: "1", price: "1", currency: "USD", schedule: null });
    expect(preview.status).toBe("missing_schedule");
    expect(preview.fee).toBeNull();
    expect(preview.message).toContain("Chưa có biểu phí");
  });

  it("chọn biểu phí hiệu lực muộn nhất không sau ngày giao dịch của đúng sàn", () => {
    const newer = { ...schedule, id: "newer", effective_from: "2026-12-01", buy_fee_rate: "0.002" };
    expect(selectFeeSchedule([schedule, newer], "XSTC", "2026-11-15")?.id).toBe("fee-xstc");
    expect(selectFeeSchedule([schedule, newer], "XSTC", "2026-12-02")?.id).toBe("newer");
    expect(selectFeeSchedule([schedule], "XNYS", "2026-11-15")).toBeNull();
  });
});

describe("B1 · đổi ngoại tệ", () => {
  it("VND→USD chia tỷ giá, làm tròn USD 2 chữ số", () => {
    expect(fxTargetAmount("25400000", "VND", "USD", "25400")).toBe("1000.00");
  });

  it("USD→VND nhân tỷ giá, làm tròn VND 0 chữ số", () => {
    expect(fxTargetAmount("1000", "USD", "VND", "25400")).toBe("25400000");
  });

  it("tỷ giá tham chiếu lấy bản gần nhất không sau ngày giao dịch", () => {
    const rates = [
      { base: "USD", quote: "VND", rate_date: "2026-11-02", rate: "25400" },
      { base: "USD", quote: "VND", rate_date: "2026-11-03", rate: "25900" },
    ];
    expect(latestRateOnOrBefore(rates, "2026-11-02")?.rate).toBe("25400");
    expect(latestRateOnOrBefore(rates, "2026-11-05")?.rate).toBe("25900");
    expect(latestRateOnOrBefore(rates, "2026-11-01")).toBeNull();
    expect(rateReferenceText({ rate_date: "2026-11-02", rate: "25400" })).toBe("1 USD = 25.400 VND · ngày 2026-11-02");
  });
});

describe("B1 · lọc tài sản theo sàn", () => {
  const assets: Asset[] = [
    { symbol: "AAPL", name: "Apple", asset_type: "stock", sector: null, currency: "USD", exchange: "NASDAQ" },
    { symbol: "ABC", name: "ABC", asset_type: "stock", sector: null, currency: "VND", exchange: "XSTC" },
  ];

  it("ánh xạ tên sàn cũ sang MIC và lọc đúng mã", () => {
    expect(exchangeMicOf("NASDAQ")).toBe("XNAS");
    expect(exchangeMicOf("XSTC")).toBe("XSTC");
    expect(assetsForExchange(assets, "XNAS").map((asset) => asset.symbol)).toEqual(["AAPL"]);
    expect(assetsForExchange(assets, "XSTC").map((asset) => asset.symbol)).toEqual(["ABC"]);
  });
});

describe("B1 · chuỗi Decimal điền vào ô nhập", () => {
  it("bỏ số 0 thừa của tỷ giá API", () => {
    expect(compactDecimal("25400.00000000")).toBe("25400");
    expect(compactDecimal("25900.50000000")).toBe("25900.5");
    expect(compactDecimal("25400")).toBe("25400");
  });
});
