import type { BenchmarkAnalytics, BenchmarkReason, BenchmarkSeriesPoint, BenchmarkStatus } from "../../api/types";

export const BENCHMARK_PERIODS = [
  { value: "1M", label: "1 tháng" },
  { value: "3M", label: "3 tháng" },
  { value: "6M", label: "6 tháng" },
  { value: "YTD", label: "Từ đầu năm" },
  { value: "1Y", label: "1 năm" },
  { value: "ALL", label: "Tất cả" },
] as const;

export type BenchmarkPeriod = (typeof BENCHMARK_PERIODS)[number]["value"];

const numberFormat = (decimals: number) =>
  new Intl.NumberFormat("vi-VN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

/** Chỉ số dạng tỷ lệ (beta, IR): hai chữ số lẻ, dấu phẩy thập phân. */
export function formatRatio(value: string | null | undefined, decimals = 2): string | null {
  if (value === null || value === undefined || value.trim() === "") return null;
  const number = Number(value);
  if (!Number.isFinite(number)) return null;
  return numberFormat(decimals).format(number);
}

/**
 * Tỷ lệ đổi sang phần trăm đúng một lần, ROUND_HALF_UP qua `Intl`, hai chữ số lẻ.
 * Alpha theo quy tắc đã duyệt: `0.00504000` → `0,50%`, `0` → `0,00%`, null → `—`.
 */
export function formatRatePercent(
  value: string | null | undefined,
  decimals = 2,
  signed = false,
): string | null {
  if (value === null || value === undefined || value.trim() === "") return null;
  const number = Number(value);
  if (!Number.isFinite(number)) return null;
  const percent = number * 100;
  const formatted = numberFormat(decimals).format(percent);
  return signed && percent > 0 ? `+${formatted}%` : `${formatted}%`;
}

export function benchmarkReasonText(
  reason: BenchmarkReason | null,
  status: BenchmarkStatus,
): string {
  if (reason === "zero_variance") return "Chỉ số phẳng: phương sai bằng 0 nên không xác định.";
  if (reason === "insufficient_observations") return "Thiếu quan sát: cần tối thiểu 20 cặp.";
  if (status === "missing_prices") return "Thiếu giá đóng cửa.";
  if (status === "insufficient_data") return "Thiếu quan sát: dưới 20 cặp.";
  if (status === "undefined") return "Không xác định từ dữ liệu hiện có.";
  return "Chưa xác định.";
}

/** Thông báo cấp phản hồi; null khi mọi thứ tính được. */
export function benchmarkStatusNotice(data: BenchmarkAnalytics): string | null {
  if (data.status === "insufficient_data") {
    return `Chưa đủ 20 cặp quan sát (hiện có ${data.observations} cặp). Các chỉ số cần tối thiểu 20 cặp nên chưa tính được.`;
  }
  if (data.status === "undefined") {
    return "Một số chỉ số không xác định; xem lý do trên từng thẻ.";
  }
  if (data.status === "missing_prices") {
    return "Thiếu giá đóng cửa trong kỳ nên một số chỉ số chưa tính được.";
  }
  return null;
}

/** Ghi chú tiền tệ theo API: chỉ số khác tiền cơ sở được quy đổi từng ngày. */
export function benchmarkCurrencyNote(data: BenchmarkAnalytics): string {
  if (data.converted_currency !== null) {
    return `Chỉ số niêm yết bằng ${data.converted_currency}; số liệu đã quy đổi về ${data.base_currency} theo tỷ giá từng ngày.`;
  }
  return `Danh mục và chỉ số cùng tiền cơ sở ${data.base_currency}; không quy đổi.`;
}

export function periodLabel(type: string): string {
  return BENCHMARK_PERIODS.find((item) => item.value === type)?.label ?? type;
}

export interface ChartPoint {
  date: string;
  portfolio: number;
  benchmark: number;
}

/** Điểm của biểu đồ; bỏ điểm thiếu hoặc không đọc được số. */
export function chartPoints(series: BenchmarkSeriesPoint[]): ChartPoint[] {
  const points: ChartPoint[] = [];
  for (const item of series) {
    const portfolio = Number(item.portfolio_index);
    const benchmark = Number(item.benchmark_index);
    if (!Number.isFinite(portfolio) || !Number.isFinite(benchmark)) continue;
    points.push({ date: item.date, portfolio, benchmark });
  }
  return points;
}
