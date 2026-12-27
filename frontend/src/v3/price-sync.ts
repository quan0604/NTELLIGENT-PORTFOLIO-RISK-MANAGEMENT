import type { InstrumentBar, InstrumentRow } from "../api/workspace";
import type { BarEvent, QuoteEvent, TriggeredAlertEvent } from "../v2/workspace/live-model";
import { nf } from "./design/format";

const DEFAULT_WATCH_LIMIT = 50;

export function buildWatchIds(
  instruments: readonly InstrumentRow[],
  activeInstrumentId: number | null,
  limit = DEFAULT_WATCH_LIMIT,
): string[] {
  const cap = Math.max(0, limit);
  if (cap === 0) return [];
  const seen = new Set<string>();
  const out: string[] = [];

  const pushId = (id: number | null | undefined) => {
    if (id === null || id === undefined || out.length >= cap) return;
    const key = String(id);
    if (seen.has(key)) return;
    seen.add(key);
    out.push(key);
  };

  pushId(activeInstrumentId);

  const flagged = instruments.filter((item) => item.flagged);
  const pool = flagged.length > 0 ? flagged : instruments;
  for (const item of pool) {
    if (out.length >= cap) break;
    pushId(item.id);
  }

  return out;
}

function isAcceptableBarPrice(instrument: InstrumentRow | undefined, close: string, source: string | null | undefined): boolean {
  if (typeof close !== "string" || close.trim() === "") return false;
  const num = Number(close);
  if (!Number.isFinite(num)) return false;
  if (!source) return false;
  if (instrument?.is_live && source === "simulated") return false;
  if (instrument?.is_live && instrument.source && source !== instrument.source) return false;
  return true;
}

export function syncBarIntoInstruments(
  instruments: readonly InstrumentRow[],
  bar: BarEvent,
): readonly InstrumentRow[] {
  let changed = false;
  const next = instruments.map((item) => {
    if (item.id !== bar.id) return item;
    if (!isAcceptableBarPrice(item, bar.close, bar.source)) return item;
    if (item.last === bar.close) return item;
    changed = true;
    return { ...item, last: bar.close };
  });
  return changed ? next : instruments;
}

export function buildQuoteFromBar(
  prev: QuoteEvent | undefined,
  bar: BarEvent,
  instrument: InstrumentRow | undefined,
): QuoteEvent | null {
  if (!instrument) return null;
  if (!isAcceptableBarPrice(instrument, bar.close, bar.source)) return null;
  return {
    id: bar.id,
    symbol: prev?.symbol ?? instrument.symbol,
    price: bar.close,
    ts: bar.open_time > 0 ? bar.open_time : Math.floor(Date.now() / 1000),
    day_change_pct: prev?.day_change_pct ?? instrument.day_change_pct ?? null,
    state: bar.source === "simulated" ? "simulated" : "live",
    source: bar.source,
    market_closed: prev?.market_closed,
  };
}

export function applyLiveQuoteToLastBar(
  bars: readonly InstrumentBar[],
  quote: QuoteEvent | null,
  seriesSource: string | null,
  replayActive: boolean,
): readonly InstrumentBar[] {
  if (replayActive || !quote || bars.length === 0 || !seriesSource) return bars;
  if (quote.source !== seriesSource) return bars;
  if (typeof quote.price !== "string" || quote.price.trim() === "") return bars;
  const price = Number(quote.price);
  if (!Number.isFinite(price)) return bars;

  const last = bars[bars.length - 1];
  if (last.close === quote.price) return bars;

  const prevHigh = Number(last.high);
  const prevLow = Number(last.low);
  const nextHigh = Number.isFinite(prevHigh) && price > prevHigh ? quote.price : last.high;
  const nextLow = Number.isFinite(prevLow) && price < prevLow ? quote.price : last.low;

  const updated: InstrumentBar = {
    ...last,
    close: quote.price,
    high: nextHigh,
    low: nextLow,
  };
  return [...bars.slice(0, -1), updated];
}

export function buildTriggeredAlertToast(
  alert: TriggeredAlertEvent,
  digits = 2,
): { title: string; body?: string } | null {
  if (alert.notify_in_app === false) return null;
  const targetNum = Number(alert.target_price);
  const triggeredNum = alert.triggered_price !== null ? Number(alert.triggered_price) : null;
  const targetText = Number.isFinite(targetNum) ? nf(targetNum, digits) : alert.target_price;
  const priceText = triggeredNum !== null && Number.isFinite(triggeredNum)
    ? nf(triggeredNum, digits)
    : (alert.triggered_price ?? "");
  const emailNote =
    alert.email_status === "sent"
      ? "Đã gửi email thông báo."
      : alert.email_status === "pending"
        ? "Đang gửi email thông báo..."
        : alert.email_status === "skipped"
          ? "Bật gửi email trong Hồ sơ nếu muốn nhận thư."
          : "";
  const detail = [priceText ? `Giá khớp: ${priceText}` : "", emailNote].filter(Boolean).join(" · ");
  return {
    title: `${alert.symbol} đã chạm ${targetText}`,
    body: detail || undefined,
  };
}
