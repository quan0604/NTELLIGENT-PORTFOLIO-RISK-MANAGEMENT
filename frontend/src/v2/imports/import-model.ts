import { ApiError, messageWithRequestId } from "../../api/client";
import type { ImportBatch, ImportRowError } from "../../api/types";

/** Nhãn cột theo thứ tự quen thuộc của mẫu IPRM; cột lạ thêm sau. */
const COLUMN_LABELS: Record<string, string> = {
  row: "Dòng",
  external_id: "Mã GD",
  trade_date: "Ngày",
  type: "Loại",
  symbol: "Mã",
  exchange: "Sàn",
  quantity: "Khối lượng",
  price: "Giá",
  amount: "Số tiền",
  fee: "Phí",
  tax: "Thuế",
  currency: "Tiền tệ",
  note: "Ghi chú",
};

const COLUMN_ORDER = Object.keys(COLUMN_LABELS);

/** Câu UI cho mã lỗi dòng. Phản hồi engine có thể chỉ trả mã, nên UI tự diễn giải. */
const ROW_ERROR_TEXT: Record<string, string> = {
  non_trading_session: "Ngày không phải phiên giao dịch của sàn.",
  unknown_symbol: "Mã không tồn tại trong danh mục tài sản.",
  ambiguous_symbol: "Mã có ở nhiều sàn; cần chọn đúng tài sản.",
  insufficient_quantity: "Không đủ số lượng để bán.",
  insufficient_cash: "Không đủ tiền mặt cho giao dịch.",
  invalid_quantity: "Số lượng không hợp lệ.",
  invalid_price: "Giá không hợp lệ.",
  invalid_date: "Ngày không hợp lệ.",
  invalid_number: "Số không hợp lệ.",
  invalid_amount: "Số tiền không hợp lệ.",
  invalid_fee: "Phí không được âm.",
  invalid_tax: "Thuế không được âm.",
  invalid_currency: "Tiền tệ không hợp lệ.",
  duplicate_external_id: "Mã giao dịch bị trùng trong tệp.",
  duplicate_row: "Dòng bị trùng với dòng trước.",
  unsupported_type: "Loại giao dịch không được hỗ trợ.",
  missing_symbol: "Thiếu mã tài sản.",
  amount_not_allowed: "Loại giao dịch này không dùng số tiền.",
  symbol_not_allowed: "Loại giao dịch này không dùng mã tài sản.",
  fee_not_allowed: "Dòng tiền mặt không có phí.",
  tax_not_allowed: "Dòng này không có thuế.",
  formula_like: "Ô giống công thức; nhập giá trị thường.",
  currency_mismatch: "Tiền tệ không khớp với tài sản.",
  missing_fx: "Thiếu tỷ giá cho ngày giao dịch.",
  out_of_range: "Giá trị ngoài phạm vi cho phép.",
};

export function rowErrorReason(error: ImportRowError): string {
  const text = ROW_ERROR_TEXT[error.code];
  if (text) return text;
  if (error.message && error.message !== error.code) return error.message;
  return `Lỗi không xác định (${error.code}).`;
}

/** Cột của bảng mẫu: khóa quen thuộc trước, khóa lạ sau, giữ thứ tự xuất hiện. */
export function sampleColumns(rows: Record<string, unknown>[]): string[] {
  const seen = new Set<string>();
  for (const row of rows) {
    for (const key of Object.keys(row)) seen.add(key);
  }
  const known = COLUMN_ORDER.filter((key) => seen.has(key));
  const extra = [...seen].filter((key) => !COLUMN_ORDER.includes(key));
  return [...known, ...extra];
}

export function sampleColumnLabel(key: string): string {
  return COLUMN_LABELS[key] ?? key;
}

/** Giá trị ô mẫu; ô trống hiện "—". Số/chuỗi giữ nguyên văn để đối chiếu tệp. */
export function sampleValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function importStatusLabel(status: ImportBatch["status"]): string {
  switch (status) {
    case "preview": return "Chờ xác nhận";
    case "committed": return "Đã ghi";
    case "failed": return "Ghi thất bại";
  }
}

/** Thời điểm lô theo giờ Việt Nam (DO đã chốt Asia/Ho_Chi_Minh). */
export function formatImportTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

/**
 * Câu lỗi của luồng nhập theo hợp đồng: phân biệt danh mục giấy (403 forbidden),
 * danh mục ngoài quyền (404), tệp quá lớn, mẫu/tệp sai và hạn mức tải lên.
 */
export function importRequestError(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return messageWithRequestId(error, "Không tải được dữ liệu nhập sao kê.");
  }
  if (error.status === 403 && error.code === "forbidden") {
    return "Danh mục giấy của nhóm không nhận ghi sao kê. Quản lý giao dịch ở màn đặt lệnh giấy. (403 forbidden)";
  }
  if (error.status === 403 && error.code === "csrf_failed") {
    return "Mã bảo vệ phiên không còn hợp lệ. Đang làm mới phiên; thử lại thao tác. (403 csrf_failed)";
  }
  if (error.status === 404) {
    return "Không tìm thấy danh mục hoặc bạn không có quyền truy cập. (404 not_found)";
  }
  if (error.status === 413) {
    return error.code === "payload_too_large"
      ? "Tệp vượt giới hạn 3 MB của máy chủ biên; chọn tệp nhỏ hơn 2 MB. (413 payload_too_large)"
      : "Tệp vượt giới hạn 2 MB. Chia nhỏ tệp rồi tải lại. (413 file_too_large)";
  }
  if (error.status === 409 && error.code === "already_committed") {
    return "Lô này đã được ghi trước đó. Xem lịch sử nhập. (409 already_committed)";
  }
  if (error.status === 429) {
    const wait = error.retryAfterSeconds ?? null;
    return wait === null
      ? "Bạn tải lên quá nhiều tệp. Thử lại sau ít phút. (429 rate_limited)"
      : `Bạn tải lên quá nhiều tệp. Thử lại sau ${wait} giây. (429 rate_limited)`;
  }
  if (error.status === 422) {
    const detail = error.details[0];
    if (detail) {
      return `${detail.message} (${detail.code}${detail.field ? ` · ${detail.field}` : ""})`;
    }
  }
  return messageWithRequestId(error, "Không hoàn tất được yêu cầu nhập sao kê.");
}

/** Nhãn chế độ ghi. */
export const COMMIT_MODES = [
  { value: "valid_only", label: "Chỉ ghi dòng hợp lệ", help: "Bỏ qua dòng lỗi; dòng hợp lệ vẫn được ghi." },
  { value: "all_or_nothing", label: "Tất cả hoặc không gì", help: "Còn dòng lỗi thì không ghi dòng nào." },
] as const;
