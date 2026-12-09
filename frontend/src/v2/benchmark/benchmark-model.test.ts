import { describe, expect, it } from "vitest";
import type { BenchmarkAnalytics } from "../../api/types";
import {
  benchmarkCurrencyNote,
  benchmarkReasonText,
  benchmarkStatusNotice,
  chartPoints,
  formatRatePercent,
  formatRatio,
  periodLabel,
} from "./benchmark-model";

function analytics(overrides: Partial<BenchmarkAnalytics> = {}): BenchmarkAnalytics {
  return {
    portfolio_id: "p1",
    benchmark: "SPX",
    as_of: "2026-11-17",
    period: { type: "ALL", start: "2026-10-01", end: "2026-11-17" },
    base_currency: "USD",
    status: "ok",
    reason: null,
    observations: 25,
    beta: "1.20000000",
    alpha: "0.00504000",
    tracking_error: "0.03549648",
    information_ratio: "0.14198591",
    excess_return: "-0.00003996",
    twr_portfolio: "-0.00123930",
    twr_benchmark: "-0.00119934",
    series: [],
    converted_currency: null,
    is_simulated: true,
    beta_status: "ok",
    alpha_status: "ok",
    tracking_error_status: "ok",
    information_ratio_status: "ok",
    excess_return_status: "ok",
    beta_reason: null,
    alpha_reason: null,
    tracking_error_reason: null,
    information_ratio_reason: null,
    excess_return_reason: null,
    ...overrides,
  };
}

describe("định dạng chỉ số FX-5", () => {
  it("beta hai chữ số lẻ: 1.20 → 1,20", () => {
    expect(formatRatio("1.20000000")).toBe("1,20");
    expect(formatRatio("1.2")).toBe("1,20");
    expect(formatRatio(null)).toBeNull();
  });

  it("alpha quy đổi phần trăm đúng một lần, hai chữ số lẻ", () => {
    expect(formatRatePercent("0.00504000", 2)).toBe("0,50%");
    expect(formatRatePercent("0.00000000", 2)).toBe("0,00%");
    expect(formatRatePercent(null)).toBeNull();
  });

  it("lợi suất vượt giữ bốn chữ số lẻ và dấu", () => {
    expect(formatRatePercent("-0.00003996", 4, true)).toBe("-0,0040%");
    expect(formatRatePercent("0.0012", 4, true)).toBe("+0,1200%");
  });

  it("IR hai chữ số lẻ", () => {
    expect(formatRatio("0.14198591")).toBe("0,14");
  });
});

describe("lý do và trạng thái chỉ số", () => {
  it("ca phẳng: beta không xác định vì zero_variance", () => {
    const flat = analytics({ beta: null, beta_status: "undefined", beta_reason: "zero_variance" });
    expect(benchmarkReasonText(flat.beta_reason, flat.beta_status)).toContain("phương sai bằng 0");
    expect(benchmarkStatusNotice(flat)).toBeNull();
    expect(flat.observations).toBe(25);
  });

  it("ca dưới 20 cặp: thiếu quan sát", () => {
    const short = analytics({
      status: "insufficient_data",
      reason: "insufficient_observations",
      observations: 19,
      beta: null,
      beta_status: "insufficient_data",
      beta_reason: "insufficient_observations",
    });
    expect(benchmarkReasonText(short.beta_reason, short.beta_status)).toContain("tối thiểu 20 cặp");
    expect(benchmarkStatusNotice(short)).toContain("19 cặp");
  });

  it("thiếu giá dùng trạng thái riêng", () => {
    expect(benchmarkReasonText(null, "missing_prices")).toBe("Thiếu giá đóng cửa.");
  });

  it("ghi chú quy đổi tiền và kỳ", () => {
    expect(benchmarkCurrencyNote(analytics())).toContain("USD");
    expect(benchmarkCurrencyNote(analytics({ converted_currency: "VND", base_currency: "USD" })))
      .toContain("VND");
    expect(periodLabel("ALL")).toBe("Tất cả");
  });
});

describe("điểm biểu đồ", () => {
  it("bỏ điểm không đọc được số", () => {
    expect(chartPoints([
      { date: "2026-11-02", portfolio_index: "1.01", benchmark_index: "1.02" },
      { date: "2026-11-03", portfolio_index: "x", benchmark_index: "1.03" },
    ])).toEqual([{ date: "2026-11-02", portfolio: 1.01, benchmark: 1.02 }]);
  });
});
