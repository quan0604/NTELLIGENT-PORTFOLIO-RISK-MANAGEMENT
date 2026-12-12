import { useEffect, useRef, useState } from "react";
import {
  GenerationGate,
  RECONNECT_DELAY_MS,
  buildStreamUrl,
  type BarEvent,
  type ConnectionState,
  type QuoteEvent,
  type StreamKey,
  type StreamStatus,
} from "./live-model";

export interface LiveStreamHandlers {
  onStatus: (status: StreamStatus) => void;
  onQuote: (quote: QuoteEvent) => void;
  onBar: (bar: BarEvent) => void;
  /** Luồng mở lại sau lỗi: trang tải lại lịch sử cho đúng khóa đang xem. */
  onReopened: () => void;
}

function parseFrame<T>(event: MessageEvent<string>): T | null {
  try {
    return JSON.parse(event.data) as T;
  } catch {
    return null;
  }
}

/**
 * Luồng SSE của Bàn biểu đồ. `key` là mã và khung đang xem (null thì không mở luồng).
 * Đổi `key` hoặc danh sách theo dõi: luồng cũ đóng trước khi luồng mới mở. Callback của lượt cũ bị bỏ
 * theo thế hệ. Lỗi thì trình duyệt tự nối lại ("Đang nối lại…"); riêng khi readyState là CLOSED thì mở lại sau vài giây.
 * Trả trạng thái kết nối để hiển thị. Handler lấy bản mới nhất nên không làm mở lại luồng.
 */
export function useLiveStream(
  key: StreamKey | null,
  watchIds: readonly string[],
  handlers: LiveStreamHandlers,
): ConnectionState {
  const [connection, setConnection] = useState<ConnectionState>("idle");
  const [gate] = useState(() => new GenerationGate());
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
    setConnection("connecting");

    let source: EventSource | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let hadError = false;

    const connect = () => {
      const token = gate.open();
      const stream = new EventSource(url);
      source = stream;
      const current = () => gate.isCurrent(token);

      stream.addEventListener("status", (event: MessageEvent<string>) => {
        if (!current()) return;
        const payload = parseFrame<StreamStatus>(event);
        if (payload) latest.current.onStatus(payload);
      });
      stream.addEventListener("quote", (event: MessageEvent<string>) => {
        if (!current()) return;
        const payload = parseFrame<QuoteEvent>(event);
        if (payload) latest.current.onQuote(payload);
      });
      stream.addEventListener("bar", (event: MessageEvent<string>) => {
        if (!current()) return;
        const payload = parseFrame<BarEvent>(event);
        if (payload) latest.current.onBar(payload);
      });
      stream.onopen = () => {
        if (!current()) return;
        setConnection("open");
        if (hadError) {
          hadError = false;
          latest.current.onReopened();
        }
      };
      stream.onerror = () => {
        if (!current()) return;
        hadError = true;
        setConnection("reconnecting");
        if (stream.readyState === EventSource.CLOSED) {
          // Trình duyệt bỏ hẳn (ví dụ 502 lúc backend khởi động lại): tự mở lại sau một lúc.
          stream.close();
          source = null;
          retryTimer = setTimeout(() => {
            retryTimer = undefined;
            connect();
          }, RECONNECT_DELAY_MS);
        }
      };
    };

    connect();

    return () => {
      gate.invalidate();
      if (retryTimer !== undefined) clearTimeout(retryTimer);
      source?.close();
      source = null;
    };
  }, [url, gate]);

  return connection;
}
