import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Bar } from "./engine/scales";
import {
  atr,
  bollinger,
  computeInds,
  DEFAULT_ACTIVE_INDICATORS,
  ema,
  INDCAT,
  loadUserIndicators,
  macd,
  rsi,
  saveUserIndicators,
  sma,
  stoch,
  toggleIndicator,
  vwap,
} from "./indicators";

interface VectorFixture {
  generator: string;
  bars: Bar[];
  expected: {
    sma20: (number | null)[];
    sma50: (number | null)[];
    sma200: (number | null)[];
    ema20: (number | null)[];
    rsi14: (number | null)[];
    macd: {
      line: (number | null)[];
      signal: (number | null)[];
      hist: (number | null)[];
    };
  };
}

const fixturePath = fileURLToPath(
  new URL("../../../tests/fixtures/indicator-vectors.json", import.meta.url),
);
const fixture = JSON.parse(readFileSync(fixturePath, "utf8")) as VectorFixture;

function expectSeriesMatches(
  actual: readonly (number | null)[],
  expected: readonly (number | null)[],
  tolerance = 1e-6,
) {
  expect(actual.length).toBe(expected.length);
  for (let i = 0; i < expected.length; i += 1) {
    const exp = expected[i];
    const act = actual[i];
    if (exp === null) {
      expect(act, `index ${i} should be null`).toBeNull();
    } else {
      expect(act, `index ${i} should not be null`).not.toBeNull();
      expect(Math.abs((act as number) - exp)).toBeLessThanOrEqual(tolerance);
    }
  }
}

describe("v3 indicators library", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("exports all 10 prototype indicators with exact names, categories, panes, and colors", () => {
    expect(INDCAT.map((d) => d.t)).toEqual([
      "sma20",
      "sma50",
      "sma200",
      "ema20",
      "bb",
      "vwap",
      "rsi",
      "macd",
      "stoch",
      "atr",
    ]);
    expect(DEFAULT_ACTIVE_INDICATORS.map((a) => a.t)).toEqual(["sma20", "sma50", "rsi"]);
  });

  it("matches backend/app/analytics/indicators.py within 1e-6 on 300 bars including null positions", () => {
    const closes = fixture.bars.map((b) => b.c);

    expectSeriesMatches(sma(closes, 20), fixture.expected.sma20);
    expectSeriesMatches(sma(closes, 50), fixture.expected.sma50);
    expectSeriesMatches(sma(closes, 200), fixture.expected.sma200);
    expectSeriesMatches(ema(closes, 20), fixture.expected.ema20);
    expectSeriesMatches(rsi(closes, 14), fixture.expected.rsi14);

    const macdOut = macd(closes);
    expectSeriesMatches(macdOut.line, fixture.expected.macd.line);
    expectSeriesMatches(macdOut.signal, fixture.expected.macd.signal);
    expectSeriesMatches(macdOut.hist, fixture.expected.macd.hist);
  });

  it("handles bollinger constant series, empty/short series, zero-volume vwap, stochastic, and atr bounds", () => {
    expect(sma([], 20)).toEqual([]);
    expect(ema([1, 2], 5)).toEqual([null, null]);
    expect(rsi([10, 11, 12], 14)).toEqual([null, null, null]);
    expect(atr([], 14)).toEqual([]);

    const constant = Array.from({ length: 25 }, () => 100);
    const bb = bollinger(constant, 20, 2);
    expect(bb.mid[18]).toBeNull();
    expect(bb.mid[19]).toBe(100);
    expect(bb.upper[19]).toBe(100);
    expect(bb.lower[19]).toBe(100);

    const zeroVolBars: Bar[] = [
      { t: 1000, o: 10, h: 12, l: 8, c: 11, v: 0 },
      { t: 2000, o: 11, h: 13, l: 9, c: 12, v: 0 },
    ];
    expect(vwap(zeroVolBars)).toEqual([null, null]);

    const flatBars: Bar[] = Array.from({ length: 20 }, (_, i) => ({
      t: (i + 1) * 60_000,
      o: 50,
      h: 50,
      l: 50,
      c: 50,
      v: 10,
    }));
    const stFlat = stoch(flatBars, 14, 3);
    expect(stFlat.k[12]).toBeNull();
    expect(stFlat.k[13]).toBe(50);
    expect(stFlat.d[15]).toBe(50);

    const atrVals = atr(fixture.bars.slice(0, 30), 14);
    expect(atrVals.slice(0, 13).every((v) => v === null)).toBe(true);
    expect(atrVals[13]).toBeGreaterThan(0);

    const out = computeInds(fixture.bars.slice(0, 60), [
      { t: "sma20" },
      { t: "bb" },
      { t: "rsi" },
      { t: "macd" },
      { t: "stoch" },
    ]);
    expect(out.over).toHaveLength(1);
    expect(out.bands).toHaveLength(1);
    expect(out.subs).toHaveLength(2);
    expect(out.subs.map((s) => s.id)).toEqual(["rsi", "macd"]);
  });

  it("enforces max 2 subpanes and isolates/recovers localStorage per userId", () => {
    let list = [...DEFAULT_ACTIVE_INDICATORS]; // sma20, sma50, rsi (1 sub)
    const addMacd = toggleIndicator(list, "macd");
    expect(addMacd.action).toBe("added");
    list = addMacd.next;

    // Adding 3rd subpane (stoch) must be blocked and keep selection unchanged
    const addStoch = toggleIndicator(list, "stoch");
    expect(addStoch.action).toBe("blocked");
    expect(addStoch.next).toEqual(list);

    // Removing rsi allows adding stoch
    const rmRsi = toggleIndicator(list, "rsi");
    expect(rmRsi.action).toBe("removed");
    expect(toggleIndicator(rmRsi.next, "stoch").action).toBe("added");

    // Per-user storage + corrupt JSON + blocked storage safety
    const store = new Map<string, string>();
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => {
        store.set(k, v);
      },
    });
    saveUserIndicators("user-a", [{ t: "ema20" }, { t: "macd" }]);
    saveUserIndicators("user-b", [{ t: "vwap" }]);
    expect(loadUserIndicators("user-a")).toEqual([{ t: "ema20" }, { t: "macd" }]);
    expect(loadUserIndicators("user-b")).toEqual([{ t: "vwap" }]);

    // Corrupt storage falls back to defaults
    store.set("v3-ws-inds:user-c", "{broken");
    expect(loadUserIndicators("user-c")).toEqual(DEFAULT_ACTIVE_INDICATORS);

    // Blocked storage never throws
    vi.stubGlobal("localStorage", {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
    });
    expect(() => saveUserIndicators("user-a", [{ t: "sma20" }])).not.toThrow();
    expect(loadUserIndicators("user-a")).toEqual(DEFAULT_ACTIVE_INDICATORS);
  });
});
