import { ApiError, messageWithRequestId } from "../../api/client";

export function reportErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 429 && error.code === "rate_limited") {
    const minutes = error.retryAfterSeconds === undefined
      ? null
      : Math.max(1, Math.ceil(error.retryAfterSeconds / 60));
    return minutes === null
      ? "Đã đạt giới hạn tạo báo cáo. Vui lòng chờ trước khi thử lại."
      : "Đã đạt giới hạn tạo báo cáo. Thử lại sau khoảng " + minutes + " phút.";
  }
  if (error instanceof ApiError && error.status === 422) {
    return "Kỳ báo cáo không hợp lệ. Kiểm tra ngày bắt đầu và kết thúc theo kỳ đã chọn.";
  }
  return messageWithRequestId(error, "Không thể tạo hoặc tải danh sách báo cáo.");
}

export function reportFailureMessage(reason: string | null | undefined): string {
  switch (reason) {
    case "missing_fx":
      return "Báo cáo thiếu tỷ giá tại ngày chốt.";
    case "missing_prices":
      return "Báo cáo thiếu giá tại ngày chốt.";
    case "assistant_disabled":
      return "Báo cáo thất bại vì trợ lý AI đang tắt. Có thể tạo báo cáo mới mà không kèm tóm tắt AI.";
    case "report_generation_failed":
      return "Không thể tạo tệp báo cáo. Vui lòng thử lại sau.";
    default:
      return "Báo cáo thất bại. Vui lòng thử lại sau.";
  }
}
