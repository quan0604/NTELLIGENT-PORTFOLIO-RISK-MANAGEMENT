import { describe, expect, it } from "vitest";
import type { Bar } from "../engine/scales";
import { compileScript } from "./compile";
import { runScript } from "./run";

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
});
