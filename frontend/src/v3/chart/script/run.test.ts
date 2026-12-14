import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { StrategyTester } from "../StrategyTester";
import { rsi } from "../indicators";
import type { Bar } from "../engine/scales";
import { compileScript } from "./compile";
import { rsiNullable, runScript } from "./run";

function makeBars(closes: readonly number[]): Bar[] {
  return closes.map((c, i) => ({
    t: (i + 1) * 60_000,
    o: c,
    h: c + 1,
    l: c - 1,
    c,
    v: 100,
  }));
}

describe("v3 script runner", () => {
  it("executes a hand-crafted crossover -> crossunder pair into 1 closed trade matching hand calculations", () => {
    const code = [
      'strategy("MA 2/4", overlay=true)',
      "nhanh = ta.sma(close, 2)",
      "cham = ta.sma(close, 4)",
      "plot(nhanh, color=color.yellow)",
      "plot(cham, color=color.blue)",
      "if ta.crossover(nhanh, cham)",
      '    strategy.entry("Mua", strategy.long)',
      "if ta.crossunder(nhanh, cham)",
      '    strategy.close("Mua")',
    ].join("\n");
    const compiled = compileScript(code);
    expect(compiled.ok).toBe(true);
    if (!compiled.ok) return;

    // Hand-crafted prices:
    // idx 0..3: 10, 10, 10, 10 -> sma2=10, sma4=10 (no cross)
    // idx 4: 20 -> sma2=15, sma4=12.5 -> crossover! Enter at close=20
    // idx 5..7: 20, 20, 20 -> sma2=20, sma4=20 (at idx 7: sma2=20, sma4=20)
    // idx 8: 10 -> sma2=15, sma4=17.5 -> crossunder! Close at close=10 (pnl = -50%)
    const bars = makeBars([10, 10, 10, 10, 20, 20, 20, 20, 10]);
    const res = runScript(bars, compiled.program);

    expect(res.pane).toBe("price");
    expect(res.lines).toHaveLength(2);
    expect(res.trades).toHaveLength(1);
    expect(res.trades[0]).toMatchObject({
      ei: 4,
      ep: 20,
      xi: 8,
      xp: 10,
      pnl: -0.5,
    });
    expect(res.trades[0].open).toBeFalsy();
    expect(res.stats).not.toBeNull();
    expect(res.stats!.closedTrades).toBe(1);
    expect(res.stats!.netPct).toBeCloseTo(-50, 6);
    expect(res.stats!.winRatePct).toBe(0);
    expect(res.stats!.profitFactor).toBe(0);
    expect(res.stats!.open).toBe(false);
  });

  it("handles zero crossovers (0 trades, profitFactor=null), open position, and empty/short bars", () => {
    const code = [
      'strategy("MA 2/4", overlay=true)',
      "nhanh = ta.sma(close, 2)",
      "cham = ta.sma(close, 4)",
      "plot(nhanh)",
      "if ta.crossover(nhanh, cham)",
      '    strategy.entry("Mua", strategy.long)',
      "if ta.crossunder(nhanh, cham)",
      '    strategy.close("Mua")',
    ].join("\n");
    const compiled = compileScript(code);
    expect(compiled.ok).toBe(true);
    if (!compiled.ok) return;

    // Empty & short bars
    const emptyRes = runScript([], compiled.program);
    expect(emptyRes.trades).toEqual([]);
    expect(emptyRes.stats?.closedTrades).toBe(0);
    expect(emptyRes.stats?.profitFactor).toBeNull();

    // Monotonic flat -> no crossover
    const flatRes = runScript(makeBars([100, 100, 100, 100, 100]), compiled.program);
    expect(flatRes.trades).toEqual([]);
    expect(flatRes.stats?.profitFactor).toBeNull();

    // Crossover without crossunder -> 1 open trade, profitFactor=null
    const openRes = runScript(makeBars([10, 10, 10, 10, 20, 30]), compiled.program);
    expect(openRes.trades).toHaveLength(1);
    expect(openRes.trades[0].open).toBe(true);
    expect(openRes.trades[0].xi).toBeNull();
    expect(openRes.trades[0].xp).toBe(30);
    expect(openRes.stats?.closedTrades).toBe(0);
    expect(openRes.stats?.open).toBe(true);
    expect(openRes.stats?.profitFactor).toBeNull();

    // Winning closed trade with 0 losing trades -> profitFactor is null
    const winOnlyRes = runScript(makeBars([10, 10, 10, 10, 20, 25, 30, 30, 24]), compiled.program);
    expect(winOnlyRes.trades.some((t) => !t.open && t.pnl > 0)).toBe(true);
    expect(winOnlyRes.stats?.profitFactor).toBeNull();
  });

  it("runs strategy on 1500 bars in under 50 ms across 10 consecutive runs", () => {
    const code = [
      'strategy("Cắt MA 20/50", overlay=true)',
      "nhanh = ta.sma(close, 20)",
      "cham = ta.sma(close, 50)",
      "plot(nhanh, color=color.yellow)",
      "plot(cham, color=color.blue)",
      "if ta.crossover(nhanh, cham)",
      '    strategy.entry("Mua", strategy.long)',
      "if ta.crossunder(nhanh, cham)",
      '    strategy.close("Mua")',
    ].join("\n");
    const compiled = compileScript(code);
    expect(compiled.ok).toBe(true);
    if (!compiled.ok) return;

    const bars = makeBars(
      Array.from({ length: 1500 }, (_, i) => 3000 + Math.sin(i * 0.08) * 50 + i * 0.1),
    );
    const timings: number[] = [];
    for (let r = 0; r < 10; r += 1) {
      const t0 = performance.now();
      const res = runScript(bars, compiled.program);
      const elapsedMs = performance.now() - t0;
      timings.push(Number(elapsedMs.toFixed(3)));
      expect(res.equity.length).toBe(1500);
    }
    console.info("runScript 1500-bar timings (ms):", JSON.stringify(timings));
    expect(Math.max(...timings)).toBeLessThan(50);
  });

  it("computes ta.rsi over series with leading warm-up nulls (e.g. ta.sma) matching backend Wilder RSI", () => {
    const code = [
      'indicator("Test", overlay=false)',
      "a = ta.sma(close, 2)",
      "b = ta.rsi(a, 2)",
      "plot(b)",
    ].join("\n");
    const compiled = compileScript(code);
    expect(compiled.ok).toBe(true);
    if (!compiled.ok) return;

    // close = [1..8] -> a = [null, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5] -> b = [null, null, null, 100, 100, 100, 100, 100]
    const rising = runScript(makeBars([1, 2, 3, 4, 5, 6, 7, 8]), compiled.program);
    expect(rising.lines[0].values).toEqual([null, null, null, 100, 100, 100, 100, 100]);

    // Mixed series: compare ta.rsi(ta.sma(close, 2), 2) against rsi() on valid SMA slice
    const mixedCloses = [10, 12, 11, 15, 13, 18, 14, 16];
    const mixedRes = runScript(makeBars(mixedCloses), compiled.program);
    const expectedSma = [11, 11.5, 13, 14, 15.5, 16, 15];
    const expectedRsi = [null, ...rsi(expectedSma, 2)];
    expect(mixedRes.lines[0].values).toHaveLength(mixedCloses.length);
    for (let i = 0; i < mixedCloses.length; i += 1) {
      if (expectedRsi[i] === null) {
        expect(mixedRes.lines[0].values[i]).toBeNull();
      } else {
        expect(mixedRes.lines[0].values[i]).toBeCloseTo(expectedRsi[i]!, 9);
      }
    }

    // Flat & falling SMA series
    const flatRes = runScript(makeBars([5, 5, 5, 5, 5]), compiled.program);
    expect(flatRes.lines[0].values).toEqual([null, null, null, 50, 50]);

    const fallRes = runScript(makeBars([8, 7, 6, 5, 4, 3]), compiled.program);
    expect(fallRes.lines[0].values).toEqual([null, null, null, 0, 0, 0]);
  });

  it("handles mid-series null gaps, short data, and all-null inputs in rsiNullable without replacing null with 0", () => {
    expect(rsiNullable([], 2)).toEqual([]);
    expect(rsiNullable([null, null, null], 2)).toEqual([null, null, null]);
    expect(rsiNullable([null, 10, 12], 2)).toEqual([null, null, null]);

    // Mid-series null resets Wilder state; needs n+1=3 consecutive valid values after gap
    const gapped = [10, 12, 14, 16, null, 20, 22, 24];
    expect(rsiNullable(gapped, 2)).toEqual([null, null, 100, 100, null, null, null, 100]);

    // If gap is followed by only 2 valid values (1 diff < 2), never emits false RSI
    expect(rsiNullable([10, 12, 14, null, 20, 22], 2)).toEqual([null, null, 100, null, null, null]);
  });

  it("computes profitFactor from monetary profit/loss with compounding capital, excludes open and breakeven trades, and renders StrategyTester", () => {
    const code = [
      'strategy("PF Test", overlay=true)',
      "nhanh = ta.sma(close, 2)",
      "cham = ta.sma(close, 4)",
      "plot(nhanh)",
      "if ta.crossover(nhanh, cham)",
      '    strategy.entry("Mua", strategy.long)',
      "if ta.crossunder(nhanh, cham)",
      '    strategy.close("Mua")',
    ].join("\n");
    const compiled = compileScript(code);
    expect(compiled.ok).toBe(true);
    if (!compiled.ok) return;

    // Craft closes with SMA(2) vs SMA(4):
    // 0..3: 100, 100, 100, 100 (sma2=100, sma4=100)
    // 4: 100 (still 100) -> Wait: at 4 let's trigger crossover at close=100?
    // Easier: drop slightly before 100 so 100 triggers crossover!
    // 0..3: 100, 100, 90, 90 -> sma2=90, sma4=95
    // 4: 100 -> sma2=95, sma4=95 (<=)
    // 5: 100 -> sma2=100, sma4=95 -> CROSSOVER entry #1 at ep=100 (eq=10000)
    // 6..8: 120, 120, 120 -> sma2=120, sma4=115
    // 9: 120 -> sma2=120, sma4=120 (at 9 sma2<=sma4; wait at 8: 110.. let's test exact bar exits!)
    // Use 120 then sharp drop to 30 so crossunder happens at close=120? No, crossunder happens on the bar AFTER!
    // Look: if at exit bar close MUST be 120, we need sma2 <= sma4 at close=120 while previous bar had sma2 > sma4!
    // Suppose 6..9: 150, 150, 150, 150 (sma2=150, sma4=150) -> wait: if 10 is 120, sma2=(150+120)/2=135, sma4=(150*3+120)/4=142.5 -> CROSSUNDER at close=120!
    // Verify Trade 1:
    //   0..3: 100, 100, 90, 90 (sma2=90, sma4=95)
    //   4: 100 (sma2=95, sma4=95)
    //   5: 100 (sma2=100, sma4=95 -> crossover! enter ep=100, eq=10000)
    //   6..9: 150, 150, 150, 150 (at 6: sma2=125>110; at 9: sma2=150, sma4=150 — wait at 9 sma2==sma4, NOT <, so at 10 close=120: prev sma2=150 >= prev sma4=150, cur sma2=135 < cur sma4=142.5 -> CROSSUNDER at close=120!)
    //   Trade 1 closed: ep=100, xp=120 -> +20% = +2000, new eq=12000!
    //
    // Now Trade 2: enter at ep=100 (eq=12000), exit at xp=30 (-70% = -8400):
    //   After bar 10 (close=120), 11..13: 120, 120, 120 (at 13: sma2=120, sma4=120)
    //   14: 80 (sma2=100, sma4=110)
    //   15: 80 (sma2=80, sma4=100)
    //   16: 100 (sma2=90, sma4=95)
    //   17: 100 (sma2=100, sma4=90 -> CROSSOVER! enter ep=100, eq=12000!)
    //   18..21: 110, 110, 110, 110 (at 18: sma2=105>95; at 21: sma2=110, sma4=110)
    //   22: 30 (sma2=70, sma4=90 -> prev sma2=110>=110, cur sma2=70<90 -> CROSSUNDER! exit xp=30!)
    //   Trade 2 closed: ep=100, xp=30 -> -70% of 12000 = -8400, new eq=3600!
    //
    // Add Trade 3 (open): 23..25: 30, 30, 30 (at 25: sma2=30, sma4=30); 26: 50 -> sma2=40 > sma4=35 -> CROSSOVER open trade at ep=50, then 27: 80 (unrealized +60% excluded!)
    const closes = [
      100, 100, 90, 90, 100, 100, 150, 150, 150, 150, 120,
      120, 120, 120, 80, 80, 100, 100, 110, 110, 110, 110, 30,
      30, 30, 30, 50, 80,
    ];
    const res = runScript(makeBars(closes), compiled.program);
    expect(res.trades).toHaveLength(3);
    expect(res.trades[0]).toMatchObject({ ep: 100, xp: 120, eq: 10_000 });
    expect(res.trades[0].pnl).toBeCloseTo(0.2, 10);
    expect(res.trades[1]).toMatchObject({ ep: 100, xp: 30, eq: 12_000 });
    expect(res.trades[1].pnl).toBeCloseTo(-0.7, 10);
    expect(res.trades[2].open).toBe(true);
    expect(res.stats?.closedTrades).toBe(2);
    expect(res.stats?.profitFactor).toBeCloseTo(2000 / 8400, 6);

    // StrategyTester shows "0,24" (rounded to 2 decimals in vi-VN)
    const html = renderToStaticMarkup(
      createElement(StrategyTester, {
        result: res,
        isStrategyActive: true,
        priceDigits: 2,
        onOpenTemplateMa: () => {},
      }),
    );
    expect(html).toContain("0,24");

    // Breakeven trade (ep=100, xp=100 -> pnl=0) adds 0 to both numerator and denominator -> profitFactor stays null when alone
    const breakevenCloses = [100, 100, 90, 90, 100, 100, 120, 120, 120, 120, 100];
    const beRes = runScript(makeBars(breakevenCloses), compiled.program);
    expect(beRes.trades).toHaveLength(1);
    expect(beRes.trades[0].pnl).toBe(0);
    expect(beRes.stats?.profitFactor).toBeNull();
    const beHtml = renderToStaticMarkup(
      createElement(StrategyTester, {
        result: beRes,
        isStrategyActive: true,
        priceDigits: 2,
        onOpenTemplateMa: () => {},
      }),
    );
    expect(beHtml).toContain("—");
  });
});
