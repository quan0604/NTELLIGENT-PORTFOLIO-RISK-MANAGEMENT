import { ApiError, messageWithRequestId } from "../../api/client";
import type { ScreenerFilters } from "../../api/resources";
import type { ScreenerItem } from "../../api/types";

export const SCREENER_TYPE_OPTIONS = [
  { value: "", label: "Tất cả loại" },
  { value: "stock", label: "Cổ phiếu" },
  { value: "etf", label: "ETF" },
  { value: "gold_etf", label: "ETF vàng" },
] as const;

const TYPE_LABELS: Record<string, string> = {
  stock: "Cổ phiếu",
  etf: "ETF",
  gold_etf: "ETF vàng",
  index: "Chỉ số",
};

export function screenerTypeLabel(value: string): string {
  return TYPE_LABELS[value] ?? value;
}

export interface ScreenerFilterValues {
  exchange: string;
  assetType: string;
  sector: string;
  priceMin: string;
  priceMax: string;
  changeDays: string;
  changeMin: string;
  changeMax: string;
}

export const EMPTY_SCREENER_FILTERS: ScreenerFilterValues = {
  exchange: "",
  assetType: "",
  sector: "",
  priceMin: "",
  priceMax: "",
  changeDays: "1",
  changeMin: "",
  changeMax: "",
};

/**
 * Chuẩn hóa số người dùng nhập cho tham số API: "10.000" (nhóm nghìn) → "10000",
 * "1,5" → "1.5", giữ dấu âm cho mức thay đổi. Rỗng trả về rỗng để bỏ tham số.
 */
export function normalizeScreenerNumber(raw: string): string {
  const text = raw.trim();
  if (text === "") return "";
  const negative = text.startsWith("-");
  const body = negative ? text.slice(1) : text;
  let normalized: string;
  if (body.includes(",")) {
    normalized = body.replace(/\./g, "").replace(",", ".");
  } else if (/^\d{1,3}(\.\d{3})+$/.test(body)) {
    normalized = body.replace(/\./g, "");
  } else {
    normalized = body;
  }
  return negative ? `-${normalized}` : normalized;
}

/** Tham số gửi `/screener` đúng tên trường OpenAPI; bỏ tham số rỗng. */
export function buildScreenerParams(
  filters: ScreenerFilterValues,
  page: number,
  pageSize: number,
): ScreenerFilters {
  const params: ScreenerFilters = {
    page: String(page),
    page_size: String(pageSize),
  };
  const exchange = filters.exchange.trim().toUpperCase();
  if (exchange !== "") params.exchange = exchange;
  if (filters.assetType !== "") params.asset_type = filters.assetType;
  const sector = filters.sector.trim();
  if (sector !== "") params.sector = sector;
  const priceMin = normalizeScreenerNumber(filters.priceMin);
  if (priceMin !== "") params.price_min = priceMin;
  const priceMax = normalizeScreenerNumber(filters.priceMax);
  if (priceMax !== "") params.price_max = priceMax;
  const changeDays = normalizeScreenerNumber(filters.changeDays);
  if (changeDays !== "") params.change_days = changeDays;
  const changeMin = normalizeScreenerNumber(filters.changeMin);
  if (changeMin !== "") params.change_min = changeMin;
  const changeMax = normalizeScreenerNumber(filters.changeMax);
  if (changeMax !== "") params.change_max = changeMax;
  return params;
}

export function totalPages(total: number, pageSize: number): number {
  if (pageSize <= 0) return 1;
  return Math.max(1, Math.ceil(total / pageSize));
}

/** Ngày chốt của một dòng: trường mở rộng `as_of` nếu API trả, nếu không để trống. */
export function screenerAsOf(item: ScreenerItem): string {
  return item.as_of ?? "—";
}

export function screenerError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return messageWithRequestId(error, "Không tải được kết quả bộ lọc.");
  }
  if (error.status === 422) {
    const detail = error.details[0];
    if (detail) {
      const field = detail.field ? ` · ${detail.field}` : "";
      return `Bộ lọc chưa hợp lệ: ${detail.message} (${detail.code}${field})`;
    }
  }
  return messageWithRequestId(error, "Không tải được kết quả bộ lọc.");
}
