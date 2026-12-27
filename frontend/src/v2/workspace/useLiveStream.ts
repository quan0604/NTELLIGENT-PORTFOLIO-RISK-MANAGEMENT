import { useEffect, useRef, useState } from "react";
import { ApiError, SESSION_EXPIRED_EVENT } from "../../api/client";
import {
  LiveStreamLifecycle,
  buildStreamUrl,
  probeStream,
  type BarEvent,
  type ConnectionState,
  type QuoteEvent,
  type StreamKey,
  type StreamStatus,
  type TriggeredAlertEvent,
} from "./live-model";

export interface LiveStreamHandlers {
  onStatus: (status: StreamStatus) => void;
  onQuote: (quote: QuoteEvent) => void;
  onBar: (bar: BarEvent) => void;
  onAlert?: (alert: TriggeredAlertEvent) => void;
  /** Luồng mở lại sau lỗi: trang tải lại lịch sử cho đúng khóa đang xem. */
  onReopened: () => void;
}

const SESSION_EXPIRED_MESSAGE = "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.";

/**
 * Luồng SSE của Bàn biểu đồ. `key` là mã và khung đang xem (null thì không mở luồng).
 * Đổi `key` hoặc danh sách theo dõi: vòng đời cũ dừng hẳn và vòng đời mới mở. Lỗi tạm thời (502, mất mạng,
 * backend khởi động lại) thì nối lại và đồng bộ lịch sử. Phiên hết hiệu lực (401) thì dừng hẳn và thông báo một lần,
 * rồi ứng dụng đưa người dùng về đăng nhập. Trả trạng thái kết nối để hiển thị.
 * Logic vòng đời nằm trong `LiveStreamLifecycle` (live-model.ts) để kiểm thử không cần DOM.
 */
export function useLiveStream(
  key: StreamKey | null,
  watchIds: readonly string[],
  handlers: LiveStreamHandlers,
): ConnectionState {
  const [connection, setConnection] = useState<ConnectionState>("idle");
  const latest = useRef(handlers);

  // URL là chuỗi nên chỉ đổi khi mã, khung hoặc danh sách theo dõi đổi thật, không đổi theo giá.
  const url = key === null ? null : buildStreamUrl(key, watchIds);

  useEffect(() => {
    latest.current = handlers;
  });

  useEffect(() => {
    if (url === null || typeof EventSource === "undefined") {
      setConnection("idle");
      return;
    }

    const lifecycle = new LiveStreamLifecycle({
      url,
      getHandlers: () => latest.current,
      setConnection,
      createSource: (target) => new EventSource(target),
      probe: probeStream,
      notifyExpired: () => {
        const error = new ApiError(401, { code: "session_expired", message: SESSION_EXPIRED_MESSAGE });
        window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT, { detail: error }));
      },
    });
    const onExpired = () => lifecycle.expire();
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    lifecycle.start();

    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
      lifecycle.dispose();
    };
  }, [url]);

  return connection;
}
