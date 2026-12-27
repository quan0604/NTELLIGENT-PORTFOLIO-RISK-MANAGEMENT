import type { EconomicEvent } from "../../api/market";
import type { Currency } from "../../api/types";
import type { InstrumentRow } from "../../api/workspace";
import { nf } from "../design/format";

export type OverviewPeriod = "1M" | "3M" | "6M" | "YTD" | "1Y";

export const OVERVIEW_PERIODS: readonly { id: OverviewPeriod; label: string }[] = [
  { id: "1M", label: "1T" },
  { id: "3M", label: "3T" },
  { id: "6M", label: "6T" },
  { id: "YTD", label: "YTD" },
  { id: "1Y", label: "1N" },
];

const SECTOR_COLORS = ["#2bc48a", "#f57c20", "#10b981", "#f06560", "#f0b429", "#3b82f6", "#a855f7"] as const;
const CASH_COLOR = "#64748B";

export interface SectorSlice {
  label: string;
  value: number;
  pct: number;
  color: string;
}

export type VarRiskLevel = "Thấp" | "Trung bình" | "Cao";

export interface VarDisplay {
  available: boolean;
  amountText: string;
  level: VarRiskLevel | null;
  chipClass: "up" | "warn" | "dn" | null;
}

/** Sắp theo độ lớn biến động ngày (gồm cả mã giảm), lấy tối đa `n` mã. */
export function topMovers(rows: readonly InstrumentRow[], n: number): InstrumentRow[] {
  return rows
    .filter((row) => row.day_change_pct !== null && Number.isFinite(Number(row.day_change_pct)))
    .slice()
    .sort((a, b) => {
      const diff = Math.abs(Number(b.day_change_pct)) - Math.abs(Number(a.day_change_pct));
      return diff !== 0 ? diff : a.sort_order - b.sort_order;
    })
    .slice(0, Math.max(0, n));
}

/** Gộp các ngành và dòng Tiền mặt, bảo toàn tổng phần trăm đúng 100. */
export function sectorSlices(
  holdings: readonly { label: string; value: number }[],
  cash: number,
): SectorSlice[] {
  const safeCash = Math.max(0, Number.isFinite(cash) ? cash : 0);
  const items = holdings
    .filter((item) => Number.isFinite(item.value) && item.value > 0)
    .map((item, index) => ({
      label: item.label,
      value: item.value,
      color: SECTOR_COLORS[index % SECTOR_COLORS.length],
    }));

  const total = items.reduce((sum, item) => sum + item.value, 0) + safeCash;
  if (total <= 0) return [];

  const all = [...items, { label: "Tiền mặt", value: safeCash, color: CASH_COLOR }];
  const tenths = all.map((item) => Math.round((item.value / total) * 1000));
  const diff = 1000 - tenths.reduce((sum, v) => sum + v, 0);
  if (diff !== 0 && all.length > 0) {
    let maxIdx = 0;
    for (let i = 1; i < all.length; i += 1) {
      if (all[i].value > all[maxIdx].value) maxIdx = i;
    }
    tenths[maxIdx] = Math.max(0, tenths[maxIdx] + diff);
  }

  return all.map((item, idx) => ({
    label: item.label,
    value: item.value,
    pct: tenths[idx] / 10,
    color: item.color,
  }));
}

/** Phân mức VaR theo K6: dưới 1% Thấp, 1% đến hết 2,5% Trung bình, trên 2,5% Cao. */
export function varLevel(ratio: number): VarRiskLevel {
  if (ratio < 0.01) return "Thấp";
  if (ratio <= 0.025) return "Trung bình";
  return "Cao";
}

export function formatMoneyCompact(value: number, currency: Currency): string {
  const abs = Math.abs(value);
  if (currency === "VND") {
    if (abs >= 1e9) return `${nf(abs / 1e9, 2)} tỷ`;
    if (abs >= 1e6) return `${nf(abs / 1e6, 1)} tr`;
    return `${nf(abs, 0)} đ`;
  }
  if (abs >= 1e9) return `$${nf(abs / 1e9, 2)} tỷ`;
  if (abs >= 1e6) return `$${nf(abs / 1e6, 2)} tr`;
  return `$${nf(abs, 2)}`;
}

export function formatSignedMoneyCompact(value: number, currency: Currency): string {
  const sign = value > 0 ? "+" : value < 0 ? "\u2212" : "";
  return `${sign}${formatMoneyCompact(value, currency)}`;
}

export function computeVarDisplay(
  varRatioText: string | null | undefined,
  navText: string | null | undefined,
  currency: Currency,
): VarDisplay {
  if (varRatioText == null || navText == null) {
    return { available: false, amountText: "Chưa đủ dữ liệu", level: null, chipClass: null };
  }
  const ratio = Number(varRatioText);
  const nav = Number(navText);
  if (!Number.isFinite(ratio) || !Number.isFinite(nav) || nav <= 0) {
    return { available: false, amountText: "Chưa đủ dữ liệu", level: null, chipClass: null };
  }
  const level = varLevel(ratio);
  const chipClass = level === "Thấp" ? "up" : level === "Trung bình" ? "warn" : "dn";
  return {
    available: true,
    amountText: formatMoneyCompact(ratio * nav, currency),
    level,
    chipClass,
  };
}

/** Đọc trực tiếp daily_return của phiên cuối theo điểm phần trăm; phiên cuối null thì trả null. */
export function latestDailyReturnPct(
  series: readonly { daily_return: string | null }[],
): number | null {
  if (series.length === 0) return null;
  const raw = series[series.length - 1]?.daily_return;
  if (raw === null || raw === undefined) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

import { getActiveTimeZone } from "../design/timezone";

function activeDateKey(date: Date): string {
  return new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone: getActiveTimeZone(),
  }).format(date);
}

/** Lọc sự kiện đúng ngày hiện tại theo múi giờ đang chọn rồi mới cắt tối đa 4 sự kiện theo giờ công bố. */
export function filterTodayVnEvents(
  events: readonly EconomicEvent[],
  now: Date = new Date(),
): EconomicEvent[] {
  const todayKey = activeDateKey(now);
  return events
    .filter((event) => {
      const parsed = new Date(event.release_at);
      return !Number.isNaN(parsed.getTime()) && activeDateKey(parsed) === todayKey;
    })
    .slice()
    .sort((a, b) => Date.parse(a.release_at) - Date.parse(b.release_at))
    .slice(0, 4);
}
