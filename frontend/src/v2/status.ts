/**
 * Trạng thái HTTP dùng chung của v2 (L2): nội dung thông báo cho 401, 403, 404, 409, 413, 422, 429 và 503.
 * Hàm thuần; không gọi mạng. `Retry-After` được đọc theo giây hoặc theo ngày HTTP.
 */

export const SHARED_STATUSES = [401, 403, 404, 409, 413, 422, 429, 503] as const;
export type SharedStatus = (typeof SHARED_STATUSES)[number];

export interface StatusCopy {
  status: SharedStatus;
  title: string;
  body: string;
  /** Có nên hiện nút thử lại không. 401 và 403 không tự hết bằng cách thử lại. */
  retryable: boolean;
  /** Số giây phải chờ, lấy từ Retry-After; null khi không có. */
  retryAfterSeconds: number | null;
}

/** Đọc Retry-After: số giây nguyên không âm, hoặc ngày HTTP (trả về số giây còn lại). Sai thì null. */
export function parseRetryAfter(raw: string | null | undefined, nowMs: number = Date.now()): number | null {
  if (raw === null || raw === undefined) return null;
  const text = raw.trim();
  if (text === "") return null;
  if (/^-?\d+$/.test(text)) return /^\d+$/.test(text) ? Number(text) : null;
  const dateMs = Date.parse(text);
  if (Number.isNaN(dateMs)) return null;
  return Math.max(0, Math.ceil((dateMs - nowMs) / 1000));
}

function waitText(seconds: number | null): string {
  if (seconds === null) return "Thử lại sau ít phút.";
  if (seconds === 0) return "Có thể thử lại ngay.";
  return `Thử lại sau ${seconds} giây.`;
}

export function statusCopy(status: SharedStatus, retryAfter?: string | null, nowMs?: number): StatusCopy {
  const retryAfterSeconds = status === 429 || status === 503 ? parseRetryAfter(retryAfter, nowMs) : null;
  switch (status) {
    case 401:
      return { status, title: "Phiên đăng nhập đã hết hạn", body: "Đăng nhập lại để tiếp tục.", retryable: false, retryAfterSeconds };
    case 403:
      return { status, title: "Bạn không có quyền xem mục này", body: "Liên hệ quản trị viên nếu bạn cần quyền truy cập.", retryable: false, retryAfterSeconds };
    case 404:
      return { status, title: "Không tìm thấy nội dung này", body: "Nội dung có thể đã bị xóa hoặc địa chỉ không đúng.", retryable: false, retryAfterSeconds };
    case 409:
      return { status, title: "Dữ liệu vừa thay đổi ở nơi khác", body: "Tải lại để xem phiên bản mới nhất rồi thử lại.", retryable: true, retryAfterSeconds };
    case 413:
      return { status, title: "Tệp quá lớn", body: "Tệp vượt 2 MB (2.097.152 byte). Chia nhỏ rồi tải lại.", retryable: true, retryAfterSeconds };
    case 422:
      return { status, title: "Dữ liệu chưa hợp lệ", body: "Kiểm tra các ô được đánh dấu rồi gửi lại.", retryable: true, retryAfterSeconds };
    case 429:
      return { status, title: "Quá nhiều yêu cầu", body: waitText(retryAfterSeconds), retryable: true, retryAfterSeconds };
    case 503:
      return {
        status,
        title: "Dịch vụ tạm thời không sẵn sàng",
        body: retryAfterSeconds === null ? "Thử lại sau ít phút." : waitText(retryAfterSeconds),
        retryable: true,
        retryAfterSeconds,
      };
  }
}

export function isSharedStatus(value: number): value is SharedStatus {
  return (SHARED_STATUSES as readonly number[]).includes(value);
}
