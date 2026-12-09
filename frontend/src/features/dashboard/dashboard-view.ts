import type { Currency } from "../../api/types";
import type { DataReason, Dimension, Performance, PeriodChoice, SeriesPoint } from "./dashboard-data";

export const dimensionLabels: Record<Dimension, string> = {
  symbol: "Mã", asset_type: "Loại", sector: "Ngành", exchange: "Sàn", currency: "Tiền tệ",
};

export const reasonText: Record<DataReason, string> = {
  no_transactions: "Chưa có giao dịch tính đến ngày chốt.",
  no_nav_baseline: "Chưa có NAV đầu kỳ dương để tính lợi suất.",
  missing_prices: "Thiếu giá đóng cửa để tính kết quả.",
  missing_fx: "Thiếu tỷ giá để quy đổi kết quả.",
};

export function formatDecimal(value: string | null, unit: Currency | "%", signed = false): string {
  if (value === null) return "—";
  const [integer, fraction] = value.split(".");
  const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const sign = signed && Number(value) > 0 ? "+" : "";
  if (unit === "VND") return `${sign}${grouped} VND`;
  return `${sign}${grouped},${fraction}${unit === "USD" ? " USD" : "%"}`;
}

function dailyReason(performance: Performance, series: SeriesPoint[], point: SeriesPoint | undefined): string | null {
  if (point && point.daily_return !== null) return null;
  if (!point) return performance.data_reason ? reasonText[performance.data_reason] : "Chưa có dữ liệu cho phiên chốt.";
  const previous = series.at(-2);
  if (point.nav === null || (previous ? previous.nav === null : performance.baseline?.nav === null)) {
    return performance.data_reason === "missing_fx" ? reasonText.missing_fx : reasonText.missing_prices;
  }
  return reasonText.no_nav_baseline;
}

export function getPerformanceView(performance: Performance, period: PeriodChoice) {
  const series = [...performance.series].sort((left, right) => left.date.localeCompare(right.date));
  const day = period === "1D";
  const point = series.at(-1)?.date === performance.as_of ? series.at(-1) : undefined;
  const points = day ? (point ? [point] : []) : series;

  return {
    start: day ? performance.as_of : performance.period.start,
    end: performance.period.end,
    value: day ? point?.daily_return ?? null : performance.twr.value,
    flow: day ? point?.net_cash_flow ?? (performance.data_reason === "no_transactions" ? "0.00" : null) : performance.net_cash_flow_total,
    reason: day
      ? dailyReason(performance, series, point)
      : performance.twr.reason ? reasonText[performance.twr.reason] : null,
    points,
    hasChart: points.some(item => item.daily_return !== null),
  };
}
