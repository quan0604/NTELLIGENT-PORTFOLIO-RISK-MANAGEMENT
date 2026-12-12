import { ApiError, messageWithRequestId } from "../../api/client";
import type { PriceAlert, PriceAlertDirection, PriceAlertEmailStatus, PriceAlertSource } from "../../api/workspace";
import { normalizeTargetPrice } from "../../api/workspace";

export { normalizeTargetPrice };

const DIRECTION_LABELS: Record<PriceAlertDirection, string> = {
  cross_up: "vượt lên",
  cross_down: "xuống dưới",
};

const EMAIL_LABELS: Record<PriceAlertEmailStatus, string> = {
  pending: "Đang gửi",
  sent: "Đã gửi email",
  failed: "Gửi email lỗi",
  skipped: "Chưa cấu hình email",
};

const SOURCE_LABELS: Record<PriceAlertSource, string> = {
  binance_spot: "Binance Spot",
  binance_futures: "Hợp đồng Binance",
  simulated: "Mô phỏng",
};

export function directionLabel(direction: PriceAlertDirection): string {
  return DIRECTION_LABELS[direction] ?? direction;
}

/** Nhãn email của cảnh báo đã kích hoạt. Cảnh báo chưa kích hoạt (null) không có nhãn. */
export function emailStatusLabel(status: PriceAlertEmailStatus | null): string {
  if (status === null) return "";
  return EMAIL_LABELS[status] ?? "";
}

export function sourceLabel(source: PriceAlertSource): string {
  return SOURCE_LABELS[source] ?? source;
}

function decimalPlaces(value: string): number {
  const dot = value.indexOf(".");
  return dot < 0 ? 0 : value.length - dot - 1;
}

/** Giá theo định dạng tiếng Việt, giữ đúng số chữ số lẻ của chuỗi gốc (tối đa 8). */
export function formatPriceText(value: string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return value;
  return number.toLocaleString("vi-VN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: Math.min(8, decimalPlaces(value)),
  });
}

/** Dòng cảnh báo: mã, hướng và mức, ví dụ "BTCUSDT vượt lên 67.005,37". */
export function formatAlertLine(alert: Pick<PriceAlert, "symbol" | "direction" | "target_price">): string {
  return `${alert.symbol} ${directionLabel(alert.direction)} ${formatPriceText(alert.target_price)}`;
}

/** Nguồn có tồn tại để đối chiếu với `series.coordinateToPrice`. */
export interface PriceReader {
  coordinateToPrice(y: number): number | null;
}

/**
 * Đổi toạ độ Y (px trong chart) sang giá của series đang hiển thị, cùng cách cho nến và đường.
 * Trả null khi toạ độ không hữu hạn hoặc series chưa có giá dương tại vị trí đó.
 */
export function priceAtY(series: PriceReader, y: number): number | null {
  if (!Number.isFinite(y)) return null;
  const price = series.coordinateToPrice(y);
  if (price === null || !Number.isFinite(price) || price <= 0) return null;
  return price;
}

/** Điểm x nằm trong vùng trục giá bên phải: từ mép trái của priceScale tới mép phải của chart. */
export function isInPriceAxis(x: number, chartWidth: number, scaleWidth: number): boolean {
  if (![x, chartWidth, scaleWidth].every(Number.isFinite)) return false;
  return x >= chartWidth - scaleWidth;
}

/** Giá đích từ một mức giá đọc được trên chart, làm tròn theo số lẻ của mã. Null nếu không hợp lệ. */
export function priceToTargetText(price: number, digits: number): string | null {
  if (!Number.isFinite(price) || price <= 0) return null;
  const places = Math.max(0, Math.min(8, Math.trunc(digits)));
  return normalizeTargetPrice(price.toFixed(places));
}

/** Cảnh báo đang chạy của đúng mã và đúng nguồn đang hiển thị. Cảnh báo Binance không vẽ khi xem mô phỏng. */
export function alertsForChart(
  alerts: readonly PriceAlert[],
  instrumentId: number | null,
  source: string | null,
): PriceAlert[] {
  if (instrumentId === null || source === null) return [];
  return alerts.filter(
    (alert) => alert.status === "active" && alert.instrument_id === instrumentId && alert.source === source,
  );
}

function two(value: number): string {
  return String(value).padStart(2, "0");
}

/** Thời gian UTC: "12/12/2026 13:30:05 UTC". Chuỗi không đọc được thì trả "—". */
export function formatUtcTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return `${two(date.getUTCDate())}/${two(date.getUTCMonth() + 1)}/${date.getUTCFullYear()} `
    + `${two(date.getUTCHours())}:${two(date.getUTCMinutes())}:${two(date.getUTCSeconds())} UTC`;
}

export interface TriggerTracker {
  /** Nhận danh sách đã kích hoạt từ một lần tải thành công; trả các cảnh báo mới cần báo. */
  observe(triggered: readonly PriceAlert[]): PriceAlert[];
}

/**
 * Theo dõi cảnh báo đã kích hoạt theo id. Lần quan sát đầu (lịch sử) chỉ ghi nhận, không báo.
 * Mỗi id mới chỉ được báo một lần, dù tải lại nhiều lần hay đổi trạng thái email.
 */
export function createTriggerTracker(): TriggerTracker {
  let primed = false;
  const announced = new Set<number>();
  return {
    observe(triggered) {
      const fresh = triggered.filter((alert) => !announced.has(alert.id));
      for (const alert of triggered) announced.add(alert.id);
      if (!primed) {
        primed = true;
        return [];
      }
      return fresh;
    },
  };
}

/** Thông báo lỗi cho người dùng khi đặt, sửa hoặc hủy cảnh báo. Mã lạ dùng thông điệp của máy chủ. */
export function alertErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case "price_unavailable":
        return "Chưa có giá hợp lệ cho mã này, nên chưa đặt được cảnh báo. Thử lại khi giá trực tiếp về.";
      case "target_equals_price":
        return "Giá đích trùng giá hiện tại. Chọn mức khác.";
      case "alert_limit":
        return "Bạn đã có tối đa 50 cảnh báo đang chạy. Hủy bớt trước khi tạo thêm.";
      case "not_active":
        return "Cảnh báo này không còn đang chạy.";
      case "not_found":
        return "Không tìm thấy cảnh báo này.";
    }
  }
  return messageWithRequestId(error, "Không thực hiện được. Thử lại sau.");
}
