import type { InstrumentBar, InstrumentRow, WsInterval } from "../../api/workspace";

/** Đường dẫn luồng SSE. Tiền tố `/api/v1` khớp với `client.ts`, cùng origin nên cookie phiên đi kèm sẵn. */
const STREAM_PATH = "/api/v1/stream";
const SIMULATED = "simulated";

/** Số mã tối đa trong `watch` của một luồng. */
export const STREAM_WATCH_LIMIT = 50;
/** Quá khoảng này không có quote của mã đang xem thì không còn "Trực tiếp". */
export const QUOTE_STALE_MS = 20_000;
/** Khoảng tối thiểu giữa hai lần đồng bộ lại lịch sử, tránh vòng lặp. */
export const RESYNC_MIN_GAP_MS = 5_000;
/** Thời gian chờ trước khi mở lại luồng khi trình duyệt đã bỏ hẳn (readyState CLOSED). */
export const RECONNECT_DELAY_MS = 3_000;

/** Khóa luồng: mã và khung đang xem. `id` là chuỗi như trong URL. */
export interface StreamKey {
  id: string;
  interval: WsInterval;
}

/** Trạng thái hiệu lực của một mã, do server tính (`effective_state`). */
export type StreamState = "live" | "stale" | "down" | "simulated";

/** Sự kiện `quote`: một mã, giá dạng chuỗi thập phân, `ts` epoch giây. */
export interface QuoteEvent {
  id: number;
  symbol: string;
  price: string;
  ts: number;
  state: StreamState;
  source: string;
  day_change_pct: string | null;
  market_closed?: boolean;
}

/** Sự kiện `bar`: một nến của một mã và một khung. */
export interface BarEvent extends InstrumentBar {
  id: number;
  interval: string;
}

/** Sự kiện `alert`: cảnh báo giá vừa kích hoạt của người dùng hiện tại. */
export interface TriggeredAlertEvent {
  id: number;
  instrument_id: number;
  symbol: string;
  target_price: string;
  triggered_price: string | null;
  triggered_at: number;
  source: string;
  email_status: string | null;
  notify_in_app: boolean;
}

/** Sự kiện `status`: trạng thái feed toàn hệ thống. */
export interface StreamStatus {
  mode: "live" | "simulated" | null;
  state: StreamState;
  updated_at: number | null;
}

export type FlashDirection = "up" | "down" | null;

export type ConnectionState = "idle" | "connecting" | "open" | "reconnecting";

/** Quote gần nhất của mã đang xem. `at` là lúc trình duyệt nhận (ms), không phải `ts` của server. */
export interface ViewedQuote {
  state: StreamState;
  source: string;
  at: number;
  market_closed?: boolean;
}

export type BadgeKind = "live" | "stale" | "down" | "simulated" | "reconnecting" | "market_closed";

export interface BadgeInput {
  connection: ConnectionState;
  status: StreamStatus | null;
  quote: ViewedQuote | null;
  seriesSource: string | null;
  now: number;
  staleMs: number;
}

export type RenderPlan = { mode: "none" } | { mode: "update"; from: number } | { mode: "reset" };

export interface CandlePoint {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
}

/** Hai sự kiện khác mã/khung hoặc khác nguồn không được vẽ vào chuỗi đang hiện. */
export function keyMatches(event: { id: number; interval: string }, key: StreamKey): boolean {
  return String(event.id) === key.id && event.interval === key.interval;
}

/** Chỉ giữ các trường của nến, bỏ `id` và `interval` của sự kiện. */
export function toBar(event: InstrumentBar): InstrumentBar {
  return {
    open_time: event.open_time,
    open: event.open,
    high: event.high,
    low: event.low,
    close: event.close,
    volume: event.volume,
    source: event.source,
  };
}

export function sameBar(a: InstrumentBar, b: InstrumentBar): boolean {
  return (
    a.open_time === b.open_time &&
    a.open === b.open &&
    a.high === b.high &&
    a.low === b.low &&
    a.close === b.close &&
    a.volume === b.volume &&
    a.source === b.source
  );
}

/**
 * Áp một nến SSE vào chuỗi. Sai mã hoặc khung thì trả cùng mảng. Cùng `open_time` với nến cuối thì thay nến đó,
 * mới hơn thì thêm vào cuối, cũ hơn thì bỏ. Mọi trường hợp không đổi thì trả cùng mảng để tránh vẽ lại.
 */
export function applyBar(bars: InstrumentBar[], incoming: BarEvent, key: StreamKey): InstrumentBar[] {
  if (!keyMatches(incoming, key)) return bars;
  const next = toBar(incoming);
  const last = bars[bars.length - 1];
  if (last === undefined) return [next];
  if (incoming.open_time === last.open_time) return sameBar(last, next) ? bars : [...bars.slice(0, -1), next];
  if (incoming.open_time > last.open_time) return [...bars, next];
  return bars;
}

function flashBetween(previous: string | null, price: string): FlashDirection {
  if (previous === null) return null;
  const before = Number(previous);
  const after = Number(price);
  if (after > before) return "up";
  if (after < before) return "down";
  return null;
}

/**
 * Áp một quote vào danh mục. Chỉ đổi `last` và `day_change_pct` của đúng mã; cờ yêu thích giữ nguyên.
 * `flash` theo chiều giá so với giá trước; giá bằng nhau hoặc chưa có giá trước thì `null`.
 * Không có mã trong danh mục hoặc không có gì đổi thì trả cùng mảng.
 */
export function applyQuote<T extends InstrumentRow>(
  rows: T[],
  quote: QuoteEvent,
): { rows: T[]; flash: FlashDirection } {
  const index = rows.findIndex((row) => row.id === quote.id);
  if (index === -1) return { rows, flash: null };
  const current = rows[index];
  const changed = current.last !== quote.price || current.day_change_pct !== quote.day_change_pct;
  if (!changed) return { rows, flash: null };
  const flash = flashBetween(current.last, quote.price);
  const updated = rows.map((row, position) =>
    position === index ? { ...row, last: quote.price, day_change_pct: quote.day_change_pct } : row,
  );
  return { rows: updated, flash };
}

/** Dấu nháy của một dòng watchlist. `seq` tăng mỗi lần nháy để React dựng lại phần tử và chạy lại hoạt ảnh. */
export interface FlashMark {
  dir: "up" | "down";
  seq: number;
}

/** Dòng watchlist: dữ liệu danh mục cộng dấu nháy tùy chọn. Cờ yêu thích và các trường khác giữ nguyên. */
export interface WatchRow extends InstrumentRow {
  flash?: FlashMark;
}

/** Gắn dấu nháy cho đúng một mã; các dòng khác không đổi. */
export function withFlash<T extends WatchRow>(rows: T[], id: number, dir: "up" | "down"): T[] {
  return rows.map((row) =>
    row.id === id ? { ...row, flash: { dir, seq: (row.flash?.seq ?? 0) + 1 } } : row,
  );
}

/** `live` khi lần nhận cuối còn trong ngưỡng; quá ngưỡng là `stale`. Đúng bằng ngưỡng thì vẫn `live`. */
export function staleState(lastEventAt: number, now: number, staleMs: number): "live" | "stale" {
  return now - lastEventAt > staleMs ? "stale" : "live";
}

/**
 * Chọn huy hiệu cho mã đang xem, theo thứ tự ưu tiên: mô phỏng, đang nối lại, không có quote, quote down/stale,
 * rồi mới đến quá ngưỡng thời gian. Trạng thái tổng `live` không đủ để gắn "Trực tiếp" cho một mã.
 */
export function pickBadge(input: BadgeInput): BadgeKind {
  const { connection, status, quote, seriesSource, now, staleMs } = input;
  // Lỗi kết nối được báo trước cả chế độ mô phỏng: luồng đứt thì không biết gì về trạng thái hiện tại.
  if (connection === "reconnecting") return "reconnecting";
  if (
    status?.mode === SIMULATED ||
    status?.state === SIMULATED ||
    quote?.state === SIMULATED ||
    quote?.source === SIMULATED ||
    seriesSource === SIMULATED
  ) {
    return "simulated";
  }
  if (quote === null) {
    if (connection !== "open") return "reconnecting";
    return status?.state === "down" ? "down" : "stale";
  }
  if (quote.market_closed === true) return "market_closed";
  if (quote.state === "down") return "down";
  if (quote.state === "stale") return "stale";
  return staleState(quote.at, now, staleMs) === "stale" ? "stale" : "live";
}

const BADGE_LABELS: Record<BadgeKind, string> = {
  live: "Trực tiếp",
  stale: "Trễ",
  down: "Mất kết nối",
  simulated: "Mô phỏng",
  reconnecting: "Đang nối lại…",
  market_closed: "Đóng cửa thị trường",
};

export function badgeLabel(kind: BadgeKind): string {
  return BADGE_LABELS[kind];
}

/**
 * Trộn lịch sử REST với nến SSE nhận sau khi yêu cầu bắt đầu. Nến SSE thắng khi trùng `open_time`, vì phản hồi
 * REST có thể đã cũ hơn; nến REST không có bản SSE tương ứng thì giữ nguyên. Kết quả sắp theo thời gian tăng dần.
 */
export function mergeHistory(fetched: readonly InstrumentBar[], live: readonly InstrumentBar[]): InstrumentBar[] {
  const byTime = new Map<number, InstrumentBar>();
  for (const item of fetched) byTime.set(item.open_time, item);
  for (const item of live) byTime.set(item.open_time, item);
  return [...byTime.values()].sort((a, b) => a.open_time - b.open_time);
}

/**
 * Quyết định cách vẽ lại biểu đồ. Cùng mảng thì không làm gì. Nếu `next` chỉ là `prev` với nến cuối đổi hoặc
 * thêm một nến mới (các nến trước giống hệt) thì `update` từ nến cuối cũ. Mọi trường hợp khác thì `reset` (setData).
 */
export function planRender(prev: readonly InstrumentBar[], next: readonly InstrumentBar[]): RenderPlan {
  if (prev === next) return { mode: "none" };
  if (prev.length === 0 || next.length === 0) return { mode: "reset" };
  if (next.length < prev.length || next.length > prev.length + 1) return { mode: "reset" };
  for (let index = 0; index < prev.length - 1; index += 1) {
    if (!sameBar(prev[index], next[index])) return { mode: "reset" };
  }
  return { mode: "update", from: prev.length - 1 };
}

/** Cho phép đồng bộ lại nếu chưa đồng bộ gần đây (hoặc chưa đồng bộ lần nào). */
export function canResync(lastAt: number | null, now: number, minGapMs: number): boolean {
  return lastAt === null || now - lastAt >= minGapMs;
}

/**
 * Đếm thế hệ cho các lượt mở luồng và tải lịch sử. Callback mang token của lượt cũ bị bỏ, kể cả khi
 * người dùng đổi A→B→A nhanh (lượt A cũ không bằng thế hệ hiện tại).
 */
export class GenerationGate {
  private current = 0;

  open(): number {
    this.current += 1;
    return this.current;
  }

  isCurrent(token: number): boolean {
    return token === this.current;
  }

  invalidate(): void {
    this.current += 1;
  }
}

function byNumber(a: string, b: string): number {
  return Number(a) - Number(b);
}

/**
 * URL luồng `…/stream?bar=<id>:<khung>&watch=<ids>`. Danh sách watch luôn gồm mã đang xem, khử trùng, sắp tăng dần
 * để chuỗi không đổi khi chỉ giá đổi. Quá 50 mã thì giữ mã đang xem và 49 mã đầu theo thứ tự.
 */
export function buildStreamUrl(key: StreamKey, watchIds: readonly string[]): string {
  const unique = [...new Set([...watchIds, key.id])].sort(byNumber);
  let watch = unique;
  if (unique.length > STREAM_WATCH_LIMIT) {
    const others = unique.filter((id) => id !== key.id).slice(0, STREAM_WATCH_LIMIT - 1);
    watch = [...others, key.id].sort(byNumber);
  }
  return `${STREAM_PATH}?bar=${key.id}:${key.interval}&watch=${watch.join(",")}`;
}

/** Điểm nến cho LiveChart. Thời gian là epoch giây UTC. */
export function candlePoint(bar: InstrumentBar): CandlePoint {
  return {
    time: bar.open_time,
    open: Number(bar.open),
    high: Number(bar.high),
    low: Number(bar.low),
    close: Number(bar.close),
  };
}

/** Điểm đường (dùng giá đóng). */
export function linePoint(bar: InstrumentBar): { time: number; value: number } {
  return { time: bar.open_time, value: Number(bar.close) };
}

/** Điểm khối lượng; `up` cho biết nến tăng để tô màu. */
export function volumePoint(bar: InstrumentBar): { time: number; value: number; up: boolean } {
  return { time: bar.open_time, value: Number(bar.volume), up: Number(bar.close) >= Number(bar.open) };
}

/** readyState của EventSource theo chuẩn: đang kết nối (0) và đã đóng (2). Không dùng `EventSource.CLOSED` để module chạy được ngoài trình duyệt. */
const SOURCE_CONNECTING = 0;
const SOURCE_CLOSED = 2;

/**
 * Kết quả kiểm URL luồng bằng fetch: `expired` là 401 (phiên hết hiệu lực), `ok` là 2xx,
 * `retry` là mọi trường hợp khác gồm 502, 503 và lỗi mạng (chưa xác minh được).
 */
export type ProbeOutcome = "ok" | "expired" | "retry";

export function classifyProbeStatus(status: number | null): ProbeOutcome {
  if (status === 401) return "expired";
  if (status !== null && status >= 200 && status < 300) return "ok";
  return "retry";
}

/**
 * Kiểm URL luồng cùng origin: đọc status rồi hủy body ngay để không giữ kết nối SSE. EventSource không cho biết
 * mã HTTP nên đây là cách duy nhất phân biệt 401 với 502. Không dùng `/auth/me` vì route đó chạm `last_seen_at`.
 */
export async function probeStream(
  url: string,
  signal: AbortSignal,
  fetcher: typeof fetch = fetch,
): Promise<ProbeOutcome> {
  let response: Response;
  try {
    response = await fetcher(url, {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "text/event-stream" },
      signal,
    });
  } catch {
    return "retry";
  }
  void response.body?.cancel().catch(() => undefined);
  return classifyProbeStatus(response.status);
}

function parseFrame<T>(event: { data: string }): T | null {
  try {
    return JSON.parse(event.data) as T;
  } catch {
    return null;
  }
}

/** Callback nhận sự kiện của một luồng; hook truyền bản mới nhất qua `getHandlers`. */
export interface LiveLifecycleHandlers {
  onStatus: (status: StreamStatus) => void;
  onQuote: (quote: QuoteEvent) => void;
  onBar: (bar: BarEvent) => void;
  onAlert?: (alert: TriggeredAlertEvent) => void;
  onReopened: () => void;
}

export interface LiveLifecycleOptions {
  url: string;
  getHandlers: () => LiveLifecycleHandlers;
  setConnection: (state: ConnectionState) => void;
  createSource: (url: string) => EventSource;
  probe: (url: string, signal: AbortSignal) => Promise<ProbeOutcome>;
  /** Gọi đúng một lần khi xác nhận 401; ứng dụng đưa người dùng về luồng đăng nhập. */
  notifyExpired: () => void;
  /** Nhịp thử lại khi trình duyệt đã bỏ hẳn luồng. Mặc định `RECONNECT_DELAY_MS`. */
  delayMs?: number;
}

/**
 * Vòng đời luồng SSE của một khóa. Một đối tượng cho một lần mở trang/khóa; đổi khóa hoặc unmount thì `dispose`
 * và tạo đối tượng mới. Mỗi lượt chỉ có tối đa một luồng, một timer thử lại và một lượt kiểm đang chờ.
 * Khi `expire` hoặc `dispose` đã chạy thì mọi callback và timer còn lại bị bỏ, và không thông báo nữa.
 */
export class LiveStreamLifecycle {
  private readonly options: LiveLifecycleOptions;
  private readonly gate = new GenerationGate();
  private source: EventSource | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | undefined;
  private probeAbort: AbortController | null = null;
  private hadError = false;
  private locked = false;

  constructor(options: LiveLifecycleOptions) {
    this.options = options;
  }

  start(): void {
    if (this.locked) return;
    this.emit("connecting");
    this.connect();
  }

  /** Phiên hết hiệu lực (sự kiện chung của ứng dụng): dừng hẳn. */
  expire(): void {
    this.stop();
  }

  /** Đổi khóa hoặc unmount: dừng hẳn, phản hồi của lượt này bị bỏ. */
  dispose(): void {
    this.stop();
  }

  private stop(): void {
    this.locked = true;
    this.gate.invalidate();
    this.clearRetry();
    this.probeAbort?.abort();
    this.probeAbort = null;
    this.source?.close();
    this.source = null;
  }

  private emit(state: ConnectionState): void {
    if (!this.locked) this.options.setConnection(state);
  }

  private connect(): void {
    if (this.locked) return;
    this.source?.close();
    const token = this.gate.open();
    const current = () => !this.locked && this.gate.isCurrent(token);
    const stream = this.options.createSource(this.options.url);
    this.source = stream;

    stream.addEventListener("status", (event: MessageEvent<string>) => {
      if (!current()) return;
      const payload = parseFrame<StreamStatus>(event);
      if (payload) this.options.getHandlers().onStatus(payload);
    });
    stream.addEventListener("quote", (event: MessageEvent<string>) => {
      if (!current()) return;
      const payload = parseFrame<QuoteEvent>(event);
      if (payload) this.options.getHandlers().onQuote(payload);
    });
    stream.addEventListener("bar", (event: MessageEvent<string>) => {
      if (!current()) return;
      const payload = parseFrame<BarEvent>(event);
      if (payload) this.options.getHandlers().onBar(payload);
    });
    stream.addEventListener("alert", (event: MessageEvent<string>) => {
      if (!current()) return;
      const payload = parseFrame<TriggeredAlertEvent>(event);
      if (payload) this.options.getHandlers().onAlert?.(payload);
    });
    stream.onopen = () => {
      if (!current()) return;
      this.emit("open");
      if (this.hadError) {
        this.hadError = false;
        this.options.getHandlers().onReopened();
      }
    };
    stream.onerror = () => {
      if (!current()) return;
      this.hadError = true;
      this.emit("reconnecting");
      // CONNECTING: trình duyệt tự nối lại, không tạo luồng hay timer song song.
      if (stream.readyState !== SOURCE_CLOSED) return;
      // CLOSED: trình duyệt đã bỏ luồng (401, 502…). Kiểm để biết nên dừng hay thử lại.
      stream.close();
      if (this.source === stream) this.source = null;
      this.verify(token);
    };
  }

  private verify(token: number): void {
    const abort = new AbortController();
    this.probeAbort = abort;
    this.options
      .probe(this.options.url, abort.signal)
      .catch((): ProbeOutcome => "retry")
      .then((outcome) => {
        if (this.probeAbort === abort) this.probeAbort = null;
        if (abort.signal.aborted || this.locked || !this.gate.isCurrent(token)) return;
        if (outcome === "expired") {
          this.stop();
          this.options.notifyExpired();
          return;
        }
        this.scheduleRetry();
      });
  }

  private scheduleRetry(): void {
    if (this.locked || this.retryTimer !== undefined) return;
    this.retryTimer = setTimeout(() => {
      this.retryTimer = undefined;
      this.connect();
    }, this.options.delayMs ?? RECONNECT_DELAY_MS);
  }

  private clearRetry(): void {
    if (this.retryTimer !== undefined) clearTimeout(this.retryTimer);
    this.retryTimer = undefined;
  }
}
