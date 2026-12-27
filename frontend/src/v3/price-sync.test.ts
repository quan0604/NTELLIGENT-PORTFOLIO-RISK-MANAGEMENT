import { describe, expect, it } from "vitest";
import type { InstrumentBar, InstrumentRow } from "../api/workspace";
import type { BarEvent, QuoteEvent } from "../v2/workspace/live-model";
import {
  applyLiveQuoteToLastBar,
  buildQuoteFromBar,
  buildTriggeredAlertToast,
  buildWatchIds,
  syncBarIntoInstruments,
} from "./price-sync";

const makeRow = (id: number, overrides: Partial<InstrumentRow> = {}): InstrumentRow => ({
  id,
  symbol: `SYM${id}`,
  name: `Symbol ${id}`,
  kind: "crypto",
  price_decimals: 2,
  source: "binance_spot",
  is_live: true,
  flagged: false,
  last: "49407.38",
  day_change_pct: "-0.29",
  spark: [],
  ...overrides,
} as InstrumentRow);

describe("v3 price sync helpers", () => {
  it("always includes activeInstrumentId first in watchIds even when other symbols are flagged", () => {
    const rows = [
      makeRow(1, { flagged: false }),
      ...Array.from({ length: 55 }, (_, i) => makeRow(i + 2, { flagged: true })),
    ];
    const ids = buildWatchIds(rows, 1, 50);
    expect(ids).toHaveLength(50);
    expect(ids[0]).toBe("1");
    expect(new Set(ids).size).toBe(50);
  });

  it("syncs live bar close into instruments and quoteCache while rejecting simulated bars for live instruments", () => {
    const rows = [makeRow(1, { is_live: true, source: "binance_spot", last: "49407.38" })];
    const liveBar: BarEvent = {
      id: 1,
      interval: "15m",
      open_time: 1000,
      open: "49363.49",
      high: "49427.59",
      low: "49363.48",
      close: "49401.13",
      volume: "12",
      source: "binance_spot",
    };
    const updated = syncBarIntoInstruments(rows, liveBar);
    expect(updated[0].last).toBe("49401.13");
    const quote = buildQuoteFromBar(undefined, liveBar, rows[0]);
    expect(quote?.price).toBe("49401.13");
    expect(quote?.state).toBe("live");

    const simBar: BarEvent = { ...liveBar, close: "10000.00", source: "simulated" };
    expect(syncBarIntoInstruments(rows, simBar)[0].last).toBe("49407.38");
    expect(buildQuoteFromBar(undefined, simBar, rows[0])).toBeNull();
  });

  it("updates last bar close/high/low from matching live quote and never mutates during Replay", () => {
    const bars: InstrumentBar[] = [
      {
        open_time: 1000,
        open: "49400",
        high: "49410",
        low: "49390",
        close: "49401.13",
        volume: "10",
        source: "binance_spot",
      },
    ];
    const quote: QuoteEvent = {
      id: 1,
      symbol: "SYM1",
      price: "49415.50",
      ts: 1001,
      day_change_pct: "-0.10",
      state: "live",
      source: "binance_spot",
    };
    const synced = applyLiveQuoteToLastBar(bars, quote, "binance_spot", false);
    expect(synced[0].close).toBe("49415.50");
    expect(synced[0].high).toBe("49415.50");
    expect(synced[0].low).toBe("49390");

    // Replay isolation
    expect(applyLiveQuoteToLastBar(bars, quote, "binance_spot", true)).toBe(bars);
    // Source mismatch guard
    expect(applyLiveQuoteToLastBar(bars, { ...quote, source: "simulated" }, "binance_spot", false)).toBe(bars);
    // Empty/whitespace price guard
    expect(applyLiveQuoteToLastBar(bars, { ...quote, price: "   " }, "binance_spot", false)).toBe(bars);
  });

  it("rejects empty/whitespace bar closes and unknown instruments before instruments load", () => {
    const rows = [makeRow(1, { is_live: true, source: "binance_spot", last: "49407.38" })];
    const emptyBar: BarEvent = {
      id: 1,
      interval: "15m",
      open_time: 1000,
      open: "49400",
      high: "49410",
      low: "49390",
      close: "   ",
      volume: "10",
      source: "binance_spot",
    };
    expect(syncBarIntoInstruments(rows, emptyBar)).toBe(rows);
    expect(buildQuoteFromBar(undefined, emptyBar, rows[0])).toBeNull();
    expect(buildQuoteFromBar(undefined, { ...emptyBar, close: "49401.13" }, undefined)).toBeNull();
  });

  it("suppresses web toast when notify_in_app is false and formats toast when true", () => {
    const base = {
      id: 101,
      instrument_id: 1,
      symbol: "BTCUSDT",
      target_price: "49200",
      triggered_price: "49195.50",
      triggered_at: 1766822402,
      source: "binance_spot",
      email_status: "pending",
      notify_in_app: false,
    };
    expect(buildTriggeredAlertToast(base, 2)).toBeNull();
    const shown = buildTriggeredAlertToast({ ...base, notify_in_app: true }, 2);
    expect(shown?.title).toBe("BTCUSDT đã chạm 49.200,00");
    expect(shown?.body).toContain("Đang gửi email thông báo");
  });
});
