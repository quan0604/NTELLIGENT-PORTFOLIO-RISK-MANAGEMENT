/**
 * Nhãn tiếng Việt cho mã máy mà máy chủ gửi (thông báo, báo cáo) và định dạng thời gian vi-VN.
 *
 * Chỉ thay các mã đã biết; mã lạ giữ nguyên, không suy diễn thêm. Hàm thuần, không phụ thuộc DOM.
 */

/** Loại cảnh báo (mã `kind` của quy tắc). */
export const ALERT_KIND_LABELS: Readonly<Record<string, string>> = {
  weight_above: "Tỷ trọng vượt ngưỡng",
  drawdown_below: "Sụt giảm",
  price_change: "Biến động giá",
  missing_price: "Thiếu giá",
  sync_failed: "Đồng bộ thất bại",
};

/** Loại kỳ của báo cáo (mã `period_kind`). */
export const REPORT_PERIOD_LABELS: Readonly<Record<string, string>> = {
  month: "Kỳ tháng",
  quarter: "Kỳ quý",
  year: "Kỳ năm",
  custom: "Kỳ tùy chọn",
};

const ALERT_CODE_PATTERN = new RegExp(`\\b(${Object.keys(ALERT_KIND_LABELS).join("|")})\\b`, "g");

/** Thay các mã cảnh báo đã biết trong tiêu đề hoặc nội dung thông báo; phần còn lại giữ nguyên. */
export function localizeAlertText(text: string): string {
  return text.replace(ALERT_CODE_PATTERN, (code) => ALERT_KIND_LABELS[code] ?? code);
}

/** Nhãn kỳ báo cáo; mã lạ hiện "Kỳ khác" thay vì lộ mã máy. */
export function reportPeriodLabel(kind: string): string {
  return REPORT_PERIOD_LABELS[kind] ?? "Kỳ khác";
}

const viDateTime = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

/**
 * Thời gian ISO của máy chủ (ví dụ 2026-12-10T13:14:01.913062Z) thành dạng vi-VN theo giờ Việt Nam.
 * Phần micro giây bị cắt xuống mili giây trước khi đọc; chuỗi không đọc được thì hiện "Không rõ thời gian".
 */
export function formatViDateTime(iso: string): string {
  const date = new Date(iso.replace(/(\.\d{3})\d+/, "$1"));
  if (Number.isNaN(date.getTime())) return "Không rõ thời gian";
  return viDateTime.format(date);
}
