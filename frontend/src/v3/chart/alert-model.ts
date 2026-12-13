import type {
  PriceAlert,
  PriceAlertDirection,
  PriceAlertEmailStatus,
} from "../../api/workspace";
import type { QuoteEvent } from "../../v2/workspace/live-model";

export function directionLabel(dir: PriceAlertDirection | string): string {
  if (dir === "cross_up") return "cắt lên";
  if (dir === "cross_down") return "cắt xuống";
  return dir;
}

export function emailStatusLabel(status: PriceAlertEmailStatus | null | string): string {
  if (status === "sent") return "Đã gửi email";
  if (status === "failed") return "Gửi email lỗi";
  if (status === "skipped") return "Đã bỏ qua";
  if (status === "pending" || status === null) return "Đang gửi";
  return status;
}

export function suggestAlertPrice(params: {
  cursorPrice: number | null | undefined;
  lastPrice: number | null | undefined;
  priceDigits: number;
}): string | null {
  const { cursorPrice, lastPrice, priceDigits } = params;
  if (cursorPrice != null && Number.isFinite(cursorPrice) && cursorPrice > 0) {
    return cursorPrice.toFixed(priceDigits);
  }
  if (lastPrice != null && Number.isFinite(lastPrice) && lastPrice > 0) {
    return (lastPrice * 1.003).toFixed(priceDigits);
  }
  return null;
}

/**
 * Gợi ý giá mở AlertDrawer cho chuỗi đang xem:
 * - Ưu tiên giá tại con trỏ;
 * - Nếu không có con trỏ, chỉ dùng giá cuối của chính chuỗi đang xem (nến cuối cùng hoặc quote/last khớp đúng `seriesSource`);
 * - Khi `seriesSource === null` và không có nến, trả `null` để không suy diễn nguồn hay dùng quote sai nguồn.
 */
export function suggestSeriesAlertPrice(params: {
  cursorPrice: number | null | undefined;
  lastBarClose: number | null | undefined;
  seriesSource: string | null;
  instrumentSource?: string | null;
  instrumentLast?: string | null | undefined;
  quote: QuoteEvent | null | undefined;
  priceDigits: number;
}): string | null {
  const {
    cursorPrice,
    lastBarClose,
    seriesSource,
    quote,
    priceDigits,
  } = params;
  if (cursorPrice != null && Number.isFinite(cursorPrice) && cursorPrice > 0) {
    return cursorPrice.toFixed(priceDigits);
  }
  if (lastBarClose != null && Number.isFinite(lastBarClose) && lastBarClose > 0) {
    return suggestAlertPrice({ cursorPrice: null, lastPrice: lastBarClose, priceDigits });
  }
  if (seriesSource === null) {
    return null;
  }
  if (
    quote
    && quote.source === seriesSource
    && (quote.state === "live" || quote.state === "simulated")
  ) {
    const qPrice = Number(quote.price);
    if (Number.isFinite(qPrice) && qPrice > 0) {
      return suggestAlertPrice({ cursorPrice: null, lastPrice: qPrice, priceDigits });
    }
  }
  return null;
}

/**
 * Lọc cảnh báo vẽ trên biểu đồ: chỉ vẽ khi đã xác định được `seriesSource` thực tế (`!== null`)
 * và khớp đúng `instrument_id`, `source` và trạng thái `active`.
 */
export function filterChartAlerts(
  alerts: readonly PriceAlert[],
  instrumentId: number | null,
  seriesSource: string | null,
): PriceAlert[] {
  if (instrumentId === null || seriesSource === null) return [];
  return alerts.filter(
    (alert) =>
      alert.status === "active"
      && alert.instrument_id === instrumentId
      && alert.source === seriesSource,
  );
}

export function isValidQuoteForAlert(quote: QuoteEvent | null | undefined): quote is QuoteEvent {
  if (!quote || !quote.source) return false;
  if (quote.state !== "live" && quote.state !== "simulated") return false;
  const current = Number(quote.price);
  return Number.isFinite(current) && current > 0;
}

export function shouldRefreshOnQuote(
  alerts: readonly PriceAlert[],
  quote: QuoteEvent,
  prevPrice: number | null,
): boolean {
  if (!isValidQuoteForAlert(quote)) return false;
  const current = Number(quote.price);

  for (const alert of alerts) {
    if (alert.status !== "active") continue;
    if (alert.instrument_id !== quote.id) continue;
    if (alert.source !== quote.source) continue;
    const target = Number(alert.target_price);
    if (!Number.isFinite(target) || target <= 0) continue;

    if (alert.direction === "cross_up") {
      if ((prevPrice === null || prevPrice < target) && current >= target) {
        return true;
      }
    } else if (alert.direction === "cross_down") {
      if ((prevPrice === null || prevPrice > target) && current <= target) {
        return true;
      }
    }
  }
  return false;
}

export function diffTriggeredAlerts(
  prevAlerts: readonly PriceAlert[],
  nextAlerts: readonly PriceAlert[],
  logItems: readonly PriceAlert[],
  seenTriggeredIds: Set<number>,
): PriceAlert[] {
  const nextIds = new Set(nextAlerts.map((item) => item.id));
  const prevIds = new Set(prevAlerts.map((item) => item.id));
  const triggered: PriceAlert[] = [];

  for (const item of logItems) {
    if (item.status !== "triggered") continue;
    if (seenTriggeredIds.has(item.id)) continue;
    if (prevIds.has(item.id) && !nextIds.has(item.id)) {
      seenTriggeredIds.add(item.id);
      triggered.push(item);
    }
  }
  return triggered;
}

export interface RefreshTicket {
  userId: string | null;
  epoch: number;
  seq: number;
}

/**
 * Kiểm soát thế hệ các lượt refresh cảnh báo/nhật ký:
 * - Đổi tài khoản (`reset`) tăng `epoch`, vô hiệu mọi response cũ;
 * - Tạo/hủy (`noteMutation`) tăng `seq` nên response bắt đầu trước đó không thể ghi đè;
 * - Lượt refresh mới hơn (`beginRefresh`) tăng `seq` và thay thế lượt cũ.
 */
export class AlertSyncGate {
  private userId: string | null = null;
  private epoch = 0;
  private seq = 0;
  private appliedSeq = 0;

  reset(nextUserId: string | null): void {
    this.userId = nextUserId;
    this.epoch += 1;
    this.seq = 0;
    this.appliedSeq = 0;
  }

  invalidate(): void {
    this.epoch += 1;
    this.seq = 0;
    this.appliedSeq = 0;
  }

  noteMutation(userId: string | null): void {
    if (userId !== this.userId) return;
    this.seq += 1;
    this.appliedSeq = this.seq;
  }

  beginRefresh(userId: string | null): RefreshTicket {
    if (userId !== this.userId) {
      this.reset(userId);
    }
    this.seq += 1;
    return { userId: this.userId, epoch: this.epoch, seq: this.seq };
  }

  canApply(ticket: RefreshTicket): boolean {
    if (ticket.userId !== this.userId) return false;
    if (ticket.epoch !== this.epoch) return false;
    if (ticket.seq < this.seq) return false;
    if (ticket.seq <= this.appliedSeq) return false;
    return true;
  }

  markApplied(ticket: RefreshTicket): void {
    if (this.canApply(ticket)) {
      this.appliedSeq = ticket.seq;
    }
  }
}

const MIN_PENDING_POLLS = 3;
const PENDING_TTL_MS = 60_000;
const MAX_PENDING_ENTRIES = 200;

interface PendingTriggerEntry {
  firstMissingAt: number;
  pollsSeen: number;
}

/**
 * Theo dõi các cảnh báo active đã biết để không mất toast kích hoạt nếu `/price-alerts/log`
 * tạm lỗi hoặc cập nhật trễ nhịp so với `/price-alerts`.
 *
 * Chính sách giữ/loại:
 * - Một id mất khỏi `active` (không phải do người dùng tự hủy) được giữ trong `pendingTriggerIds`
 *   và chỉ bị loại khi ĐỒNG THỜI thỏa cả hai điều kiện: đã qua ít nhất `MIN_PENDING_POLLS` (3)
 *   lượt `/log` thành công VÀ đã trôi qua ít nhất `PENDING_TTL_MS` (60.000 ms) kể từ lúc mất khỏi `active`.
 * - Như vậy nhiều lượt refresh nhanh liên tiếp (do quote crossing / thử lại) không làm mất sự kiện,
 *   trong khi cảnh báo bị hủy từ nơi khác vẫn được dọn sạch và không vượt quá `MAX_PENDING_ENTRIES` (200).
 */
export class AlertTriggerTracker {
  private knownActiveIds = new Set<number>();
  private pendingTriggerIds = new Map<number, PendingTriggerEntry>();
  private cancelledByUserIds = new Set<number>();
  private seenTriggeredIds = new Set<number>();

  reset(): void {
    this.knownActiveIds.clear();
    this.pendingTriggerIds.clear();
    this.cancelledByUserIds.clear();
    this.seenTriggeredIds.clear();
  }

  pendingCount(): number {
    return this.pendingTriggerIds.size;
  }

  seedActive(items: readonly PriceAlert[]): void {
    for (const item of items) {
      this.knownActiveIds.add(item.id);
    }
  }

  noteLocalCreate(id: number): void {
    this.knownActiveIds.add(id);
    this.cancelledByUserIds.delete(id);
  }

  noteLocalCancel(id: number): void {
    this.cancelledByUserIds.add(id);
    this.knownActiveIds.delete(id);
    this.pendingTriggerIds.delete(id);
  }

  reconcile(
    nextActive: readonly PriceAlert[],
    nextLog: readonly PriceAlert[] | null,
    nowMs = Date.now(),
  ): PriceAlert[] {
    const nextIds = new Set(nextActive.map((item) => item.id));
    for (const prevId of this.knownActiveIds) {
      if (
        !nextIds.has(prevId)
        && !this.cancelledByUserIds.has(prevId)
        && !this.seenTriggeredIds.has(prevId)
        && !this.pendingTriggerIds.has(prevId)
      ) {
        if (this.pendingTriggerIds.size >= MAX_PENDING_ENTRIES) {
          const oldest = this.pendingTriggerIds.keys().next().value;
          if (oldest !== undefined) this.pendingTriggerIds.delete(oldest);
        }
        this.pendingTriggerIds.set(prevId, { firstMissingAt: nowMs, pollsSeen: 0 });
      }
    }
    this.knownActiveIds = nextIds;

    if (nextLog === null) {
      return [];
    }

    const newlyTriggered: PriceAlert[] = [];
    for (const item of nextLog) {
      if (item.status !== "triggered") continue;
      if (this.seenTriggeredIds.has(item.id)) continue;
      if (this.cancelledByUserIds.has(item.id)) continue;
      if (this.pendingTriggerIds.has(item.id)) {
        this.seenTriggeredIds.add(item.id);
        this.pendingTriggerIds.delete(item.id);
        newlyTriggered.push(item);
      }
    }

    for (const [pendingId, entry] of Array.from(this.pendingTriggerIds.entries())) {
      const nextPolls = entry.pollsSeen + 1;
      if (nextPolls >= MIN_PENDING_POLLS && nowMs - entry.firstMissingAt >= PENDING_TTL_MS) {
        this.pendingTriggerIds.delete(pendingId);
      } else {
        this.pendingTriggerIds.set(pendingId, {
          firstMissingAt: entry.firstMissingAt,
          pollsSeen: nextPolls,
        });
      }
    }
    return newlyTriggered;
  }
}

/**
 * Cách ly giá quote trước đó theo `(instrument_id, source)` để quote sai nguồn không làm sai mốc so sánh.
 */
export class QuotePriceTracker {
  private prevPrices = new Map<string, number>();

  private key(instrumentId: number, source: string): string {
    return `${instrumentId}::${source}`;
  }

  clear(): void {
    this.prevPrices.clear();
  }

  getPrevPrice(instrumentId: number, source: string): number | null {
    return this.prevPrices.get(this.key(instrumentId, source)) ?? null;
  }

  checkAndRecord(alerts: readonly PriceAlert[], quote: QuoteEvent): boolean {
    if (!isValidQuoteForAlert(quote)) return false;
    const k = this.key(quote.id, quote.source);
    const prev = this.prevPrices.get(k) ?? null;
    const next = Number(quote.price);
    this.prevPrices.set(k, next);
    return shouldRefreshOnQuote(alerts, quote, prev);
  }
}

export async function submitAlertWithSessionGuard<T, TToken>(params: {
  run: () => Promise<T>;
  captureToken: () => TToken;
  isTokenCurrent: (token: TToken) => boolean;
  onSuccess: (result: T) => void;
  onError: (err: unknown) => void;
  onFinally: () => void;
}): Promise<void> {
  const token = params.captureToken();
  try {
    const result = await params.run();
    if (!params.isTokenCurrent(token)) return;
    params.onSuccess(result);
  } catch (err) {
    if (!params.isTokenCurrent(token)) return;
    params.onError(err);
  } finally {
    if (params.isTokenCurrent(token)) {
      params.onFinally();
    }
  }
}
