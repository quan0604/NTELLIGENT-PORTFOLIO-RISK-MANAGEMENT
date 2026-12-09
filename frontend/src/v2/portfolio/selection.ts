import type { Portfolio } from "../../api/types";

export interface PortfolioSelectionInput {
  loading: boolean;
  error: unknown;
  items: Portfolio[];
}

/**
 * Danh mục đang chọn trong phiên v2. `chosenId` là lựa chọn gần nhất của người dùng (ô chọn, liên kết hoặc hash).
 * - Đang tải lại hoặc lỗi: giữ nguyên lựa chọn, không ghi đè bằng danh mục đầu tiên.
 * - Đã tải xong và lựa chọn còn trong danh sách: dùng lựa chọn đó.
 * - Đã tải xong nhưng lựa chọn không còn (không được phép truy cập hoặc đã xóa): dùng danh mục đầu tiên.
 * - Không còn danh mục nào: null, các màn hình hiện trạng thái rỗng.
 */
export function resolveSelectedId(chosenId: string | null, list: PortfolioSelectionInput): string | null {
  if (list.loading || list.error !== null) return chosenId;
  if (chosenId !== null && list.items.some((item) => item.id === chosenId)) return chosenId;
  return list.items[0]?.id ?? null;
}
