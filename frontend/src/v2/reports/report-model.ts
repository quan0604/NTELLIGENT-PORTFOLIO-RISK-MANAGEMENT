export type ReportPeriodKind = "month" | "quarter" | "year" | "custom";

export interface ReportPeriodPayload {
  period_kind: ReportPeriodKind;
  period_start: string;
  period_end: string;
}

export type ReportPeriodSelection =
  | { periodKind: "month"; month: string }
  | { periodKind: "quarter"; year: string; quarter: string }
  | { periodKind: "year"; year: string }
  | { periodKind: "custom"; periodStart: string; periodEnd: string };

export type ReportPeriodResult =
  | { ok: true; value: ReportPeriodPayload }
  | { ok: false; fieldErrors: Partial<Record<"period_start" | "period_end", string>> };

const isYear = (value: string): boolean => /^\d{4}$/.test(value) && Number(value) >= 1;
const pad = (value: number): string => String(value).padStart(2, "0");
const dayString = (year: number, month: number, day: number): string =>
  String(year).padStart(4, "0") + "-" + pad(month) + "-" + pad(day);

function monthLength(year: number, month: number): number {
  if ([4, 6, 9, 11].includes(month)) return 30;
  if (month !== 2) return 31;
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  return leap ? 29 : 28;
}

function validIsoDate(value: string): boolean {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  return isYear(match[1]) && month >= 1 && month <= 12 && day >= 1 && day <= monthLength(year, month);
}

export function buildReportPeriodPayload(selection: ReportPeriodSelection): ReportPeriodResult {
  if (selection.periodKind === "month") {
    const match = /^(\d{4})-(\d{2})$/.exec(selection.month);
    if (!match || !isYear(match[1]) || Number(match[2]) < 1 || Number(match[2]) > 12) {
      return { ok: false, fieldErrors: { period_start: "Chọn tháng hợp lệ." } };
    }
    const year = Number(match[1]);
    const month = Number(match[2]);
    return {
      ok: true,
      value: {
        period_kind: "month",
        period_start: dayString(year, month, 1),
        period_end: dayString(year, month, monthLength(year, month)),
      },
    };
  }

  if (selection.periodKind === "quarter") {
    const quarter = Number(selection.quarter);
    if (!isYear(selection.year) || !Number.isInteger(quarter) || quarter < 1 || quarter > 4) {
      return { ok: false, fieldErrors: { period_start: "Chọn quý và năm hợp lệ." } };
    }
    const year = Number(selection.year);
    const firstMonth = (quarter - 1) * 3 + 1;
    const lastMonth = firstMonth + 2;
    return {
      ok: true,
      value: {
        period_kind: "quarter",
        period_start: dayString(year, firstMonth, 1),
        period_end: dayString(year, lastMonth, monthLength(year, lastMonth)),
      },
    };
  }

  if (selection.periodKind === "year") {
    if (!isYear(selection.year)) return { ok: false, fieldErrors: { period_start: "Nhập năm hợp lệ." } };
    const year = Number(selection.year);
    return {
      ok: true,
      value: {
        period_kind: "year",
        period_start: dayString(year, 1, 1),
        period_end: dayString(year, 12, 31),
      },
    };
  }

  const fieldErrors: Partial<Record<"period_start" | "period_end", string>> = {};
  if (selection.periodStart === "") fieldErrors.period_start = "Nhập ngày bắt đầu.";
  else if (!validIsoDate(selection.periodStart)) fieldErrors.period_start = "Nhập ngày hợp lệ.";
  if (selection.periodEnd === "") fieldErrors.period_end = "Nhập ngày kết thúc.";
  else if (!validIsoDate(selection.periodEnd)) fieldErrors.period_end = "Nhập ngày hợp lệ.";
  if (Object.keys(fieldErrors).length > 0) return { ok: false, fieldErrors };
  if (selection.periodEnd < selection.periodStart) {
    return { ok: false, fieldErrors: { period_end: "Ngày kết thúc phải bằng hoặc sau ngày bắt đầu." } };
  }
  return {
    ok: true,
    value: {
      period_kind: "custom",
      period_start: selection.periodStart,
      period_end: selection.periodEnd,
    },
  };
}
