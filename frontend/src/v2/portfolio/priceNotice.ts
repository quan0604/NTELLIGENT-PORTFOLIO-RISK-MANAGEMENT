/** Phần của trạng thái giá (/prices/status) mà T10 cần hiển thị. Mọi ngày đều lấy từ API. */
export interface PriceStatusView {
  latest_session_date: string | null;
  expected_session_date: string;
  is_stale: boolean;
}

/**
 * Thông báo khi kho giá chưa tới phiên kỳ vọng (T10). Trả về `null` khi kho giá đã đủ.
 * Nội dung giữ nguyên câu của v1, chỉ thay ngày bằng giá trị API trả về.
 */
export function priceNotice(status: PriceStatusView): string | null {
  if (!status.is_stale) return null;
  return status.latest_session_date
    ? `Kho giá mới có đến ${status.latest_session_date}. Phiên kỳ vọng là ${status.expected_session_date}.`
    : `Kho giá chưa có dữ liệu. Phiên kỳ vọng là ${status.expected_session_date}.`;
}
