import { getHoldings, getTransactions } from "../../api/resources";
import type { Holdings, Transaction } from "../../api/types";
import { sortTransactions } from "../../features/transactions/transaction-model";

/** Số dòng mỗi trang lịch sử. Nằm trong biên hợp đồng `limit` 1…500 của GET transactions. */
export const HISTORY_PAGE_SIZE = 20;

export interface LedgerSnapshot {
  transactions: Transaction[];
  total: number;
  limit: number;
  offset: number;
  holdings: Holdings;
}

/**
 * Tải một trang lịch sử và số dư. Hợp đồng GET /portfolios/{id}/transactions sắp xếp theo
 * `trade_date` rồi `sequence`, tăng dần; mỗi trang vẫn giữ đúng thứ tự đó.
 */
export async function loadLedgerPage(
  portfolioId: string,
  page: number,
  signal?: AbortSignal,
): Promise<LedgerSnapshot> {
  const offset = Math.max(0, Math.floor(page)) * HISTORY_PAGE_SIZE;
  const [list, holdings] = await Promise.all([
    getTransactions(portfolioId, { limit: HISTORY_PAGE_SIZE, offset, signal }),
    getHoldings(portfolioId, signal),
  ]);
  return {
    transactions: sortTransactions(list.items),
    total: list.total,
    limit: list.limit,
    offset: list.offset,
    holdings,
  };
}

/** Chỉ số trang (0-based) chứa phần tử cuối cùng của `total` dòng. */
export function lastPageIndex(total: number, limit = HISTORY_PAGE_SIZE): number {
  if (!Number.isFinite(total) || total <= 0) return 0;
  return Math.floor((total - 1) / limit);
}

/** Kẹp chỉ số trang vào khoảng [0, lastPage]. */
export function clampPage(page: number, total: number, limit = HISTORY_PAGE_SIZE): number {
  if (!Number.isFinite(page)) return 0;
  const last = lastPageIndex(total, limit);
  return Math.min(Math.max(0, Math.floor(page)), last);
}

export interface PageWindow {
  /** Trang hiện tại (0-based) suy từ offset đã tải, không từ yêu cầu đang chờ. */
  currentPage: number;
  totalPages: number;
  hasPrev: boolean;
  hasNext: boolean;
  /** Số thứ tự 1-based của dòng đầu/cuối đang hiện; 0 khi danh sách rỗng. */
  rangeStart: number;
  rangeEnd: number;
}

/** Cửa sổ phân trang suy từ phản hồi API (offset/limit/total) để nhãn khớp đúng dữ liệu đang hiện. */
export function pageWindow(offset: number, limit: number, total: number, shown: number): PageWindow {
  const safeLimit = limit > 0 ? limit : HISTORY_PAGE_SIZE;
  const currentPage = Math.floor(offset / safeLimit);
  const totalPages = Math.max(1, Math.ceil(total / safeLimit));
  const rangeStart = total === 0 || shown === 0 ? 0 : offset + 1;
  const rangeEnd = offset + shown;
  return {
    currentPage,
    totalPages,
    hasPrev: offset > 0,
    hasNext: offset + safeLimit < total,
    rangeStart,
    rangeEnd,
  };
}
