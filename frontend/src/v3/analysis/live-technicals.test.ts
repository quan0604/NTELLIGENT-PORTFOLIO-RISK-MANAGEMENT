import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Bar } from "../chart/engine/scales";
import {
  computeTechnicalSummary,
  mapChartIntervalToTechInterval,
  mergeLiveQuoteIntoBars,
} from "./live-technicals";

interface GoldenCase {
  name: string;
  bars: { t: number; o: string; h: string; l: string; c: string; v: string }[];
  expected: {
    indicators: {
      key: string;
      label: string;
      group: "oscillator" | "moving_average";
      value: string | null;
      vote: "up" | "down" | "neutral" | null;
    }[];
    oscillators: { up: number; neutral: number; down: number; label: string | null };
    moving_averages: { up: number; neutral: number; down: number; label: string | null };
    overall: { up: number; neutral: number; down: number; label: string | null };
    up_volume_share: string | null;
  };
}

const GOLDEN_PATH = resolve(__dirname, "../../../../docs/hop-dong/fixtures-v3/technicals_golden.json");

function loadGoldenCases(): GoldenCase[] {
  const raw = JSON.parse(readFileSync(GOLDEN_PATH, "utf-8")) as { cases: GoldenCase[] };
  return raw.cases;
}

describe("live-technicals golden parity with Python", () => {
  it("matches every single one of the 24 indicators, gauges, and up_volume_share in technicals_golden.json", () => {
    const cases = loadGoldenCases();
    expect(cases.length).toBe(2);

    for (const c of cases) {
      const bars: Bar[] = c.bars.map((b) => ({
        t: b.t,
        o: Number(b.o),
        h: Number(b.h),
        l: Number(b.l),
        c: Number(b.c),
        v: Number(b.v),
      }));
      const actual = computeTechnicalSummary(bars);

      expect(actual.indicators.length).toBe(24);
      for (let i = 0; i < 24; i++) {
        const a = actual.indicators[i];
        const e = c.expected.indicators[i];
        expect(a.key, `${c.name}[${i}].key`).toBe(e.key);
        expect(a.label, `${c.name}[${e.key}].label`).toBe(e.label);
        expect(a.group, `${c.name}[${e.key}].group`).toBe(e.group);
        expect(a.vote, `${c.name}[${e.key}].vote`).toBe(e.vote);
        expect(a.value, `${c.name}[${e.key}].value`).toBe(e.value);
      }

      expect(actual.oscillators).toEqual(c.expected.oscillators);
      expect(actual.moving_averages).toEqual(c.expected.moving_averages);
      expect(actual.overall).toEqual(c.expected.overall);
      expect(actual.up_volume_share).toBe(c.expected.up_volume_share);
    }
  });
});

describe("mergeLiveQuoteIntoBars & edge cases", () => {
  it("updates only the last bar close/high/low without mutating the input array", () => {
    const bars: Bar[] = [
      { t: 1, o: 100, h: 102, l: 99, c: 101, v: 500 },
      { t: 2, o: 101, h: 103, l: 100, c: 102, v: 600 },
    ];
    const higher = mergeLiveQuoteIntoBars(bars, 105);
    expect(bars[1].c).toBe(102);
    expect(bars[1].h).toBe(103);
    expect(higher[1].c).toBe(105);
    expect(higher[1].h).toBe(105);
    expect(higher[1].l).toBe(100);

    const lower = mergeLiveQuoteIntoBars(bars, 98);
    expect(lower[1].c).toBe(98);
    expect(lower[1].l).toBe(98);
    expect(lower[1].h).toBe(103);

    const unchanged = mergeLiveQuoteIntoBars(bars, null);
    expect(unchanged).toEqual(bars);
  });

  it("handles short bars (< 3 votes) and flat candles without NaN or Infinity", () => {
    const shortBars: Bar[] = [
      { t: 1, o: 10, h: 11, l: 9, c: 10.5, v: 100 },
      { t: 2, o: 10.5, h: 12, l: 10, c: 11.5, v: 120 },
    ];
    const shortRes = computeTechnicalSummary(shortBars);
    expect(shortRes.indicators.length).toBe(24);
    expect(shortRes.overall.label).toBeNull();

    const flatBars: Bar[] = Array.from({ length: 60 }, (_, i) => ({
      t: i,
      o: 1.1,
      h: 1.1,
      l: 1.1,
      c: 1.1,
      v: 0,
    }));
    const flatRes = computeTechnicalSummary(flatBars);
    const byKey = Object.fromEntries(flatRes.indicators.map((x) => [x.key, x]));
    expect(byKey.cci20.value).toBeNull();
    expect(byKey.vwma20.value).toBeNull();
    expect(byKey.willr14.value).toBe("-50.00");
    expect(byKey.stoch14.value).toBe("50.00");
    expect(byKey.adx14.value).toBe("0.00");
    expect(byKey.adx14.vote).toBe("neutral");
  });

  it("maps chart intervals to backend technicals intervals", () => {
    expect(mapChartIntervalToTechInterval("1m")).toBe("1m");
    expect(mapChartIntervalToTechInterval("5m")).toBe("5m");
    expect(mapChartIntervalToTechInterval("15m")).toBe("15m");
    expect(mapChartIntervalToTechInterval("1h")).toBe("hour");
    expect(mapChartIntervalToTechInterval("4h")).toBe("4hour");
    expect(mapChartIntervalToTechInterval("1d")).toBe("day");
  });

  it("computes 24 indicators on 500 bars well under 5ms (target < 2ms avg)", () => {
    const bars: Bar[] = Array.from({ length: 500 }, (_, i) => {
      const base = 100 + i * 0.2 + Math.sin(i / 4) * 3;
      return { t: i * 60, o: base - 0.3, h: base + 1.2, l: base - 1.1, c: base + Math.cos(i / 3), v: 1000 + (i % 20) * 50 };
    });
    // Warm up JIT
    computeTechnicalSummary(bars);

    const runs = 50;
    const t0 = performance.now();
    for (let i = 0; i < runs; i++) {
      computeTechnicalSummary(bars);
    }
    const avgMs = (performance.now() - t0) / runs;
    console.log(`[benchmark] computeTechnicalSummary(500 bars): avg=${avgMs.toFixed(3)}ms over ${runs} runs`);
    expect(avgMs).toBeLessThan(5);
  });
});
