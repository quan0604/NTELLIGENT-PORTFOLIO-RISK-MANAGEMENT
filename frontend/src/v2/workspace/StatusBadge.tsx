import { useEffect, useState } from "react";
import {
  QUOTE_STALE_MS,
  badgeLabel,
  pickBadge,
  type ConnectionState,
  type StreamStatus,
  type ViewedQuote,
} from "./live-model";

/** Thời điểm hiện tại, cập nhật mỗi giây để ngưỡng trễ được tính lại khi không có sự kiện mới. */
function useNow(intervalMs: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(timer);
  }, [intervalMs]);
  return now;
}

/**
 * Huy hiệu trạng thái theo mã đang xem. Không dùng trạng thái tổng để gắn "Trực tiếp" cho một mã:
 * mã phải có quote gần đây ở trạng thái live thì mới hiện "Trực tiếp".
 */
export function StatusBadge({
  connection,
  status,
  quote,
  seriesSource,
}: {
  connection: ConnectionState;
  status: StreamStatus | null;
  quote: ViewedQuote | null;
  seriesSource: string | null;
}) {
  const now = useNow(1000);
  const kind = pickBadge({ connection, status, quote, seriesSource, now, staleMs: QUOTE_STALE_MS });
  return (
    <span className={`ws-badge ws-status ws-status-${kind}`} role="status">
      {badgeLabel(kind)}
    </span>
  );
}
