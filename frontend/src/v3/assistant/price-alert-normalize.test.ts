import { describe, expect, it } from "vitest";
import type { InstrumentRow } from "../../api/workspace";
import { resolveAiAlertTargetPrice, resolveInstrumentBySymbol } from "./price-alert-normalize";

const instruments = [
  { id: 1, symbol: "BTCUSDT", name: "Bitcoin / Tether", last: "49401.13", price_decimals: 2 },
  { id: 2, symbol: "XRPUSDT", name: "XRP / Tether", last: "0.8035", price_decimals: 4 },
  { id: 3, symbol: "XAUUSD", name: "Gold", last: "3644.47", price_decimals: 2 },
] as InstrumentRow[];

describe("AI price alert normalization", () => {
  it("resolves exact symbols, slash/dash variants, and base aliases", () => {
    expect(resolveInstrumentBySymbol(instruments, "BTCUSDT")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "btc/usdt")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "BTC-USDT")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "BTC")?.id).toBe(1);
    expect(resolveInstrumentBySymbol(instruments, "XAU")?.id).toBe(3);
  });

  it("parses Vietnamese thousands, mixed formats, currency prefixes, and 1000x LLM scale mistakes", () => {
    expect(resolveAiAlertTargetPrice("49.200", 49401.13)).toEqual({ normalized: "49200", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("49.200,50", 49401.13)).toEqual({ normalized: "49200.5", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("$49,200.25", 49401.13)).toEqual({ normalized: "49200.25", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice(49.2, 49401.13)).toEqual({ normalized: "49200", adjustedFromScale: true });
  });

  it("never scales small-priced instruments like XRPUSDT or EURUSD by 1000x", () => {
    expect(resolveAiAlertTargetPrice("0.80", 0.8035)).toEqual({ normalized: "0.8", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice(1.08, 1.085)).toEqual({ normalized: "1.08", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("100,500", 101)).toEqual({ normalized: "100.5", adjustedFromScale: false });
    expect(resolveAiAlertTargetPrice("0", 49400)).toBeNull();
  });
});
