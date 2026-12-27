import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  LiveStreamLifecycle,
  classifyProbeStatus,
  probeStream,
  type ConnectionState,
  type ProbeOutcome,
} from "./live-model";

const URL_STREAM = "/api/v1/stream?bar=1:5m&watch=1,2";
const CONNECTING = 0;
const CLOSED = 2;

/** EventSource giả: đủ bề mặt mà vòng đời dùng. */
class FakeSource {
  readyState = CONNECTING;
  onopen: ((event: unknown) => void) | null = null;
  onerror: ((event: unknown) => void) | null = null;
  closed = false;
  private listeners = new Map<string, Array<(event: { data: string }) => void>>();

  addEventListener(type: string, listener: (event: { data: string }) => void): void {
    const list = this.listeners.get(type) ?? [];
    list.push(listener);
    this.listeners.set(type, list);
  }

  close(): void {
    this.closed = true;
    this.readyState = CLOSED;
  }

  open(): void {
    this.readyState = 1;
    this.onopen?.({});
  }

  fail(readyState: number): void {
    this.readyState = readyState;
    this.onerror?.({});
  }

  emit(type: string, payload: unknown): void {
    for (const listener of this.listeners.get(type) ?? []) {
      listener({ data: JSON.stringify(payload) });
    }
  }
}

interface PendingProbe {
  url: string;
  signal: AbortSignal;
  resolve: (outcome: ProbeOutcome) => void;
}

function harness() {
  const sources: FakeSource[] = [];
  const probes: PendingProbe[] = [];
  const connections: ConnectionState[] = [];
  const handlers = {
    onStatus: vi.fn(),
    onQuote: vi.fn(),
    onBar: vi.fn(),
    onReopened: vi.fn(),
  };
  const notifyExpired = vi.fn();
  const probe = vi.fn(
    (url: string, signal: AbortSignal) =>
      new Promise<ProbeOutcome>((resolve) => {
        probes.push({ url, signal, resolve });
      }),
  );
  const lifecycle = new LiveStreamLifecycle({
    url: URL_STREAM,
    getHandlers: () => handlers,
    setConnection: (state) => {
      connections.push(state);
    },
    createSource: () => {
      const source = new FakeSource();
      sources.push(source);
      return source as unknown as EventSource;
    },
    probe,
    notifyExpired,
    delayMs: 3_000,
  });
  return { lifecycle, sources, probes, connections, handlers, notifyExpired, probe };
}

/** Cho các callback promise đã resolve chạy hết. */
async function settle(): Promise<void> {
  for (let step = 0; step < 5; step += 1) {
    await Promise.resolve();
  }
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("LiveStreamLifecycle: phiên hết hạn", () => {
  it("401 đã kiểm: ngừng nối lại, chờ nhiều chu kỳ không mở luồng mới, thông báo đúng một lần", async () => {
    const { lifecycle, sources, probes, notifyExpired } = harness();
    lifecycle.start();
    sources[0].fail(CLOSED);
    expect(probes).toHaveLength(1);

    probes[0].resolve("expired");
    await settle();
    expect(notifyExpired).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(60_000);
    expect(sources).toHaveLength(1);
    expect(probes).toHaveLength(1);
    expect(notifyExpired).toHaveBeenCalledTimes(1);
  });

  it("luồng đang chạy nhận sự kiện hết phiên: đóng luồng và không mở lại", async () => {
    const { lifecycle, sources, notifyExpired } = harness();
    lifecycle.start();
    sources[0].open();

    lifecycle.expire();
    expect(sources[0].closed).toBe(true);

    await vi.advanceTimersByTimeAsync(60_000);
    expect(sources).toHaveLength(1);
    expect(notifyExpired).not.toHaveBeenCalled();
  });

  it("đang chờ nối lại nhận hết phiên: hủy timer, không mở luồng", async () => {
    const { lifecycle, sources, probes, probe } = harness();
    lifecycle.start();
    sources[0].fail(CLOSED);
    probes[0].resolve("retry");
    await settle();

    lifecycle.expire();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(sources).toHaveLength(1);
    expect(probe).toHaveBeenCalledTimes(1);
  });

  it("đang kiểm nhận hết phiên: hủy lượt kiểm, kết quả đến muộn không thông báo hay mở lại", async () => {
    const { lifecycle, sources, probes, notifyExpired } = harness();
    lifecycle.start();
    sources[0].fail(CLOSED);
    expect(probes[0].signal.aborted).toBe(false);

    lifecycle.expire();
    expect(probes[0].signal.aborted).toBe(true);

    // Phản hồi đến muộn sau khi đã hủy: không được thông báo lần thứ hai hay lên lịch retry.
    probes[0].resolve("expired");
    probes[0].resolve("retry");
    await settle();
    await vi.advanceTimersByTimeAsync(60_000);

    expect(notifyExpired).not.toHaveBeenCalled();
    expect(sources).toHaveLength(1);
  });
});

describe("LiveStreamLifecycle: lỗi tạm thời", () => {
  it("502 rồi backend phục hồi: giữ trạng thái nối lại, mở luồng mới, gọi onReopened đúng một lần", async () => {
    const { lifecycle, sources, probes, handlers, connections, notifyExpired } = harness();
    lifecycle.start();
    sources[0].fail(CLOSED);
    expect(connections.at(-1)).toBe("reconnecting");

    probes[0].resolve("retry");
    await settle();
    expect(sources).toHaveLength(1);

    await vi.advanceTimersByTimeAsync(3_000);
    expect(sources).toHaveLength(2);

    sources[1].open();
    expect(connections.at(-1)).toBe("open");
    expect(handlers.onReopened).toHaveBeenCalledTimes(1);

    sources[1].open();
    expect(handlers.onReopened).toHaveBeenCalledTimes(1);
    expect(notifyExpired).not.toHaveBeenCalled();
  });

  it("kiểm trả ok: mở lại luồng sau một nhịp, không thông báo hết phiên", async () => {
    const { lifecycle, sources, probes, notifyExpired } = harness();
    lifecycle.start();
    sources[0].fail(CLOSED);
    probes[0].resolve("ok");
    await settle();

    await vi.advanceTimersByTimeAsync(3_000);
    expect(sources).toHaveLength(2);
    expect(notifyExpired).not.toHaveBeenCalled();
  });

  it("EventSource còn CONNECTING: để trình duyệt tự nối lại, không tạo luồng hay timer song song", async () => {
    const { lifecycle, sources, probes, connections } = harness();
    lifecycle.start();
    sources[0].fail(CONNECTING);
    sources[0].fail(CONNECTING);

    await vi.advanceTimersByTimeAsync(60_000);
    expect(sources).toHaveLength(1);
    expect(probes).toHaveLength(0);
    expect(connections.at(-1)).toBe("reconnecting");
  });

  it("kiểm không tới được (lỗi mạng) thì thử lại theo nhịp, không coi là hết phiên", async () => {
    const { lifecycle, sources, probes, notifyExpired } = harness();
    lifecycle.start();
    sources[0].fail(CLOSED);
    probes[0].resolve("retry");
    await settle();

    await vi.advanceTimersByTimeAsync(3_000);
    expect(sources).toHaveLength(2);
    sources[1].fail(CLOSED);
    probes[1].resolve("retry");
    await settle();
    await vi.advanceTimersByTimeAsync(3_000);
    expect(sources).toHaveLength(3);
    expect(notifyExpired).not.toHaveBeenCalled();
  });
});

describe("LiveStreamLifecycle: đổi khóa và hủy", () => {
  it("đổi khóa khi kiểm chưa trả kết quả: lượt cũ bị hủy, phản hồi muộn không đóng hay thông báo luồng mới", async () => {
    const oldRun = harness();
    oldRun.lifecycle.start();
    oldRun.sources[0].fail(CLOSED);
    const oldConnectionCount = oldRun.connections.length;

    oldRun.lifecycle.dispose();
    expect(oldRun.probes[0].signal.aborted).toBe(true);

    const newRun = harness();
    newRun.lifecycle.start();
    expect(newRun.sources).toHaveLength(1);

    oldRun.probes[0].resolve("expired");
    await settle();
    expect(oldRun.notifyExpired).not.toHaveBeenCalled();
    expect(oldRun.connections).toHaveLength(oldConnectionCount);
    expect(newRun.sources[0].closed).toBe(false);
    expect(newRun.notifyExpired).not.toHaveBeenCalled();
  });

  it("luồng đã hủy không phát sự kiện cho trang nữa", () => {
    const { lifecycle, sources, handlers } = harness();
    lifecycle.start();
    sources[0].emit("bar", { id: 1, interval: "5m", open_time: 1, open: "1", high: "1", low: "1", close: "1", volume: "0", source: "simulated" });
    expect(handlers.onBar).toHaveBeenCalledTimes(1);

    lifecycle.dispose();
    sources[0].emit("bar", { id: 1, interval: "5m", open_time: 2, open: "1", high: "1", low: "1", close: "1", volume: "0", source: "simulated" });
    expect(handlers.onBar).toHaveBeenCalledTimes(1);
  });

  it("phát sự kiện alert tới onAlert khi luồng nhận event alert", () => {
    const { lifecycle, sources, handlers } = harness();
    const onAlert = vi.fn();
    (handlers as { onAlert?: unknown }).onAlert = onAlert;
    lifecycle.start();
    const payload = {
      id: 101,
      instrument_id: 1,
      symbol: "BTCUSDT",
      target_price: "49200",
      triggered_price: "49195.5",
      triggered_at: 1766822402,
      source: "binance_spot",
      email_status: "pending",
      notify_in_app: true,
    };
    sources[0].emit("alert", payload);
    expect(onAlert).toHaveBeenCalledTimes(1);
    expect(onAlert).toHaveBeenCalledWith(payload);
    lifecycle.dispose();
  });

  it("sau khi hết phiên, lượt mở mới (đăng nhập lại) mở luồng bình thường", () => {
    const expired = harness();
    expired.lifecycle.start();
    expired.lifecycle.expire();

    const relogged = harness();
    relogged.lifecycle.start();
    expect(relogged.sources).toHaveLength(1);
    expect(relogged.sources[0].closed).toBe(false);
  });
});

describe("classifyProbeStatus và probeStream", () => {
  it("401 là hết phiên; 2xx là sẵn sàng; 502, 503 và lỗi mạng là thử lại", () => {
    expect(classifyProbeStatus(401)).toBe("expired");
    expect(classifyProbeStatus(200)).toBe("ok");
    expect(classifyProbeStatus(502)).toBe("retry");
    expect(classifyProbeStatus(503)).toBe("retry");
    expect(classifyProbeStatus(null)).toBe("retry");
  });

  it("probeStream đọc status rồi hủy body ngay, và gửi cùng origin với signal", async () => {
    const cancel = vi.fn(() => Promise.resolve());
    const fetcher = vi.fn(async () => ({ status: 401, body: { cancel } }) as unknown as Response);
    const controller = new AbortController();

    const outcome = await probeStream(URL_STREAM, controller.signal, fetcher as unknown as typeof fetch);

    expect(outcome).toBe("expired");
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(fetcher).toHaveBeenCalledWith(
      URL_STREAM,
      expect.objectContaining({ signal: controller.signal, credentials: "same-origin" }),
    );
  });

  it("probeStream khi fetch ném lỗi (mất mạng) trả retry", async () => {
    const fetcher = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });

    const outcome = await probeStream(URL_STREAM, new AbortController().signal, fetcher as unknown as typeof fetch);

    expect(outcome).toBe("retry");
  });
});
