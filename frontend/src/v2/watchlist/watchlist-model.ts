import { ApiError, messageWithRequestId } from "../../api/client";
import type { Asset, Quote, Watchlist, WatchlistItem } from "../../api/types";

export const ASSET_TYPE_LABELS: Record<string, string> = {
  stock: "Cổ phiếu",
  etf: "ETF",
  gold_etf: "ETF vàng",
  index: "Chỉ số",
};

export function assetTypeLabel(value: string): string {
  return ASSET_TYPE_LABELS[value] ?? value;
}

/** Nhãn tài sản kèm sàn để phân biệt hai mã trùng tên. */
export function assetOptionLabel(asset: Asset): string {
  const parts = [asset.symbol, asset.exchange, assetTypeLabel(asset.asset_type)];
  if (asset.sector) parts.push(asset.sector);
  return parts.join(" · ");
}

/** Ghép giá theo mã và sàn; mã trùng sàn khác không lấy nhầm giá của nhau. */
export function quoteForItem(item: WatchlistItem, quotes: Quote[]): Quote | null {
  const symbol = item.symbol.trim().toUpperCase();
  const exchange = item.exchange?.trim().toUpperCase() ?? null;
  return (
    quotes.find((quote) => {
      if (quote.symbol.trim().toUpperCase() !== symbol) return false;
      if (exchange === null || !quote.exchange) return true;
      return quote.exchange.trim().toUpperCase() === exchange;
    }) ?? null
  );
}

export interface WatchlistRow {
  item: WatchlistItem;
  quote: Quote | null;
  /** Giá thiếu khi lô không có quote hoặc quote không có close. */
  missing: boolean;
}

export function watchlistRows(watchlist: Watchlist, quotes: Quote[]): WatchlistRow[] {
  return watchlist.items.map((item) => {
    const quote = quoteForItem(item, quotes);
    return { item, quote, missing: quote === null || quote.close === null };
  });
}

/** Tiền của mã theo giá; phản hồi quote có `currency`, nếu thiếu thì dùng tiền của tài sản. */
export function quoteCurrency(
  quote: Quote | null,
  assetCurrency: string | undefined,
): string | null {
  return quote?.currency ?? assetCurrency ?? null;
}

export interface QuotesStateLike {
  watchlistId: string | null;
  loading: boolean;
  items: Quote[];
  error: unknown;
}

/**
 * Chỉ nhận phản hồi nếu nó thuộc danh sách đang chọn. Phản hồi đến muộn của danh sách trước
 * bị bỏ, nên bảng giá không bị ghi đè bằng dữ liệu của danh sách khác.
 */
export function quotesAfterFetch(
  previous: QuotesStateLike,
  requestedId: string,
  items: Quote[] | null,
  error: unknown,
): QuotesStateLike {
  if (previous.watchlistId !== requestedId) return previous;
  return {
    watchlistId: requestedId,
    loading: false,
    items: items ?? previous.items,
    error,
  };
}

/** Câu lỗi của danh sách theo dõi: giới hạn 422, không tìm thấy, CSRF và lỗi còn lại. */
export function watchlistError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return messageWithRequestId(error, "Không tải được danh sách theo dõi.");
  }
  if (error.status === 404) {
    return "Không tìm thấy danh sách hoặc mã trong danh sách. (404 not_found)";
  }
  if (error.status === 403 && error.code === "csrf_failed") {
    return "Mã bảo vệ phiên không còn hợp lệ. Đang làm mới phiên; thử lại thao tác. (403 csrf_failed)";
  }
  if (error.status === 403) {
    return "Bạn không có quyền thao tác danh sách này. (403 forbidden)";
  }
  if (error.status === 422) {
    const detail = error.details[0];
    if (detail?.code === "limit_reached") {
      return detail.field === "asset_id"
        ? "Danh sách đã đủ 100 mã. Bỏ bớt mã trước khi thêm. (422 limit_reached)"
        : "Mỗi người dùng tối đa 10 danh sách. Xóa bớt một danh sách rồi tạo lại. (422 limit_reached)";
    }
    if (detail) {
      return `${detail.message} (${detail.code}${detail.field ? ` · ${detail.field}` : ""})`;
    }
  }
  return messageWithRequestId(error, "Không hoàn tất được thao tác với danh sách theo dõi.");
}
