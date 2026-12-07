import { ApiError, fieldErrorsFrom, type ApiErrorDetail } from "../../api/client";
import { formatShortfall } from "../../features/transactions/transaction-model";

/** Câu UI riêng cho chi tiết 422 `non_trading_session` (mua/bán ngoài phiên XNYS). */
export const NON_TRADING_SESSION_MESSAGE =
  "Ngày đã chọn không phải phiên giao dịch của sàn XNYS. Chọn một ngày sàn mở cửa cho lệnh mua hoặc bán.";

/** Câu UI riêng cho chi tiết 422 `in_future`. */
export const IN_FUTURE_MESSAGE = "Ngày giao dịch không được sau hôm nay theo giờ New York.";

/** Trường và câu cho lỗi số dư 409, để gắn lỗi đúng ô nhập và tóm tắt số còn thiếu. */
export interface InsufficientIssue {
  detail: ApiErrorDetail;
  field: string;
  message: string;
}

export function isInsufficientError(error: unknown): error is ApiError {
  return (
    error instanceof ApiError &&
    (error.code === "insufficient_cash" || error.code === "insufficient_quantity")
  );
}

function insufficientMessage(code: string, detail: ApiErrorDetail): string {
  const head =
    code === "insufficient_quantity"
      ? "Không đủ số lượng để bán."
      : "Không đủ tiền mặt cho giao dịch này.";
  const shortfall = formatShortfall(detail);
  return shortfall ? `${head} Còn thiếu ${shortfall}.` : head;
}

/**
 * Lỗi số dư 409: dùng `field` của API (luôn là một trường trong yêu cầu vừa gửi) để gắn lỗi
 * cạnh ô nhập, kèm câu UI riêng và số còn thiếu.
 */
export function insufficientIssue(error: unknown): InsufficientIssue | null {
  if (!isInsufficientError(error)) return null;
  const detail = error.details.find((item) => Boolean(item.field)) ?? error.details[0];
  if (!detail) return null;
  return {
    detail,
    field: detail.field ?? "amount",
    message: insufficientMessage(error.code, detail),
  };
}

/**
 * Lỗi dùng để gắn vào ô nhập của form. Bắt đầu từ `fieldErrorsFrom` (giữ `detail.field`),
 * sau đó thay câu của các mã cần UI riêng: `non_trading_session`, `in_future`, lỗi số dư 409.
 */
export function formFieldErrors(error: unknown): Record<string, string> {
  const errors = { ...fieldErrorsFrom(error) };
  if (!(error instanceof ApiError)) return errors;

  for (const detail of error.details) {
    if (detail.code === "non_trading_session") {
      errors[detail.field ?? "trade_date"] = NON_TRADING_SESSION_MESSAGE;
    } else if (detail.code === "in_future") {
      errors[detail.field ?? "trade_date"] = IN_FUTURE_MESSAGE;
    }
  }

  const insufficient = insufficientIssue(error);
  if (insufficient) errors[insufficient.field] = insufficient.message;

  return errors;
}
