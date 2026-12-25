import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { drawChart } from "./engine/draw";
import type { Bar } from "./engine/scales";
import { compileScript } from "./script/compile";
import { runScript, type RunResult } from "./script/run";
import { StrategyTester } from "./StrategyTester";

function makeBars(closes: readonly number[]): Bar[] {
  return closes.map((c, i) => ({
    t: 1_765_500_000_000 + i * 300_000,
    o: c,
    h: c + 2,
    l: c - 2,
    c,
    v: 100,
  }));
}

function buildStrategySample(closes: readonly number[]): { bars: Bar[]; result: RunResult; entryLabel: string } {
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
  if (!compiled.ok) throw new Error(compiled.error.message);
  const bars = makeBars(closes);
  return {
    bars,
    result: runScript(bars, compiled.program),
    entryLabel: compiled.program.entryLabel ?? "Mua",
  };
}

describe("StrategyTester and canvas trade markers (Task 45)", () => {
  it("renders empty state with 'Mở mẫu Cắt MA 20/50' when no strategy is active", () => {
    const html = renderToStaticMarkup(
      <StrategyTester
        result={null}
        isStrategyActive={false}
        priceDigits={2}
        onOpenTemplateMa={() => {}}
      />,
    );
    expect(html).toContain("Chưa có chiến lược trên biểu đồ");
    expect(html).toContain("Mở mẫu Cắt MA 20/50");
  });

  it("renders 5 metric cards, disclaimer verbatim, newest-first trades, open chip, and dash when profitFactor is null", () => {
    // Entry at idx 4 (c=20), close at idx 8 (c=10 -> -50%), then another entry at idx 12 (c=30 -> stays open at 35)
    const { result } = buildStrategySample([10, 10, 10, 10, 20, 20, 20, 20, 10, 10, 10, 10, 30, 35]);
    const html = renderToStaticMarkup(
      <StrategyTester
        result={result}
        isStrategyActive={true}
        priceDigits={2}
        onOpenTemplateMa={() => {}}
      />,
    );

    expect(html).toContain("Lợi nhuận ròng");
    expect(html).toContain("Số lệnh đã đóng");
    expect(html).toContain("Tỷ lệ thắng");
    expect(html).toContain("Hệ số lợi nhuận");
    expect(html).toContain("Sụt giảm lớn nhất");
    expect(html).toContain(
      "Vốn giả định 10.000 USD, vào toàn bộ vốn, không tính phí. Kết quả trên dữ liệu quá khứ (mô phỏng) không bảo đảm kết quả tương lai và không phải khuyến nghị đầu tư.",
    );
    expect(html).toContain("Đang mở");
    expect(html).toContain('aria-label="Đường vốn của chiến lược"');

    // Newest trade (#2, open at 30,00) appears before oldest trade (#1, closed 20,00 -> 10,00)
    const posOpen = html.indexOf("Đang mở");
    const posOldClosed = html.indexOf("20,00");
    expect(posOpen).toBeGreaterThan(-1);
    expect(posOldClosed).toBeGreaterThan(-1);
    expect(posOpen).toBeLessThan(posOldClosed);

    // Zero losing closed trades -> profitFactor=null renders em-dash "—"
    const { result: nullPfResult } = buildStrategySample([10, 10, 10, 10, 20, 25]);
    expect(nullPfResult.stats?.profitFactor).toBeNull();
    const nullPfHtml = renderToStaticMarkup(
      <StrategyTester
        result={nullPfResult}
        isStrategyActive={true}
        priceDigits={2}
        onOpenTemplateMa={() => {}}
      />,
    );
    expect(nullPfHtml).toContain("—");
  });

  it("renders side, exit reason, and applied fee/slippage note", () => {
    const code = [
      'strategy("Rev", commission_value=0.1, slippage=10)',
      "nhanh = ta.sma(close, 2)",
      "cham = ta.sma(close, 4)",
      "plot(nhanh)",
      "if ta.crossover(nhanh, cham)",
      '    strategy.entry("Buy", strategy.long)',
      "if ta.crossunder(nhanh, cham)",
      '    strategy.entry("Sell", strategy.short)',
    ].join("\n");
    const compiled = compileScript(code);
    if (!compiled.ok) throw new Error(compiled.error.message);
    const result = runScript(makeBars([10, 10, 10, 10, 20, 20, 20, 20, 10, 10]), compiled.program);
    const html = renderToStaticMarkup(
      <StrategyTester result={result} isStrategyActive={true} priceDigits={2} onOpenTemplateMa={() => {}} />,
    );
    expect(html).toContain("Chiều");
    expect(html).toContain("Lý do thoát");
    expect(html).toContain(">Long<");
    expect(html).toContain(">Short<");
    expect(html).toContain("Đảo chiều");
    expect(html).toContain("Đang mở");
    expect(html).toContain("phí 0,10%/chiều");
    expect(html).toContain("trượt giá 10,00 bps");
  });

  it("handles insufficient data (0 trades) cleanly without NaN paths", () => {
    const { result } = buildStrategySample([100, 100, 100]);
    const html = renderToStaticMarkup(
      <StrategyTester
        result={result}
        isStrategyActive={true}
        priceDigits={2}
        onOpenTemplateMa={() => {}}
      />,
    );
    expect(html).toContain("Chưa có lệnh nào trong vùng dữ liệu này.");
    expect(html).not.toContain("NaN");
  });

  it("draws strategy entry/exit markers on ChartEngine canvas and adjusts coordinates with pan/zoom and subpanes", () => {
    const { bars, result, entryLabel } = buildStrategySample([10, 10, 10, 10, 20, 20, 20, 20, 10]);
    expect(result.trades).toHaveLength(1);

    const makeCtx = () => {
      const texts: { text: string; x: number; y: number }[] = [];
      const ctx = {
        clearRect: vi.fn(),
        beginPath: vi.fn(),
        moveTo: vi.fn(),
        lineTo: vi.fn(),
        arc: vi.fn(),
        arcTo: vi.fn(),
        closePath: vi.fn(),
        stroke: vi.fn(),
        fill: vi.fn(),
        fillRect: vi.fn(),
        fillText: vi.fn((text: string, x: number, y: number) => {
          texts.push({ text, x, y });
        }),
        setLineDash: vi.fn(),
        measureText: vi.fn(() => ({ width: 20 })),
      } as unknown as CanvasRenderingContext2D;
      return { ctx, texts };
    };

    const run1 = makeCtx();
    drawChart(run1.ctx, {
      bars,
      width: 900,
      height: 500,
      barWidth: 12,
      offset: 0,
      chartType: "candle",
      priceDigits: 2,
      intervalMs: 300_000,
      mouse: null,
      scriptResult: result,
      scriptEntryLabel: entryLabel,
    });
    const buy1 = run1.texts.find((t) => t.text === "Mua");
    const sell1 = run1.texts.find((t) => t.text === "Đóng");
    expect(buy1).toBeDefined();
    expect(sell1).toBeDefined();

    // Panning shifts marker X coordinate; adding a subpane shrinks mh and moves marker Y coordinate
    const run2 = makeCtx();
    drawChart(run2.ctx, {
      bars,
      width: 900,
      height: 500,
      barWidth: 16,
      offset: -3,
      chartType: "candle",
      priceDigits: 2,
      intervalMs: 300_000,
      mouse: null,
      indicators: {
        over: [],
        bands: [],
        subs: [{ id: "rsi", name: "RSI 14", min: 0, max: 100, guides: [30, 70], series: [{ vals: bars.map(() => 50), color: "#A78BFA" }] }],
      },
      scriptResult: result,
      scriptEntryLabel: entryLabel,
    });
    const buy2 = run2.texts.find((t) => t.text === "Mua");
    const sell2 = run2.texts.find((t) => t.text === "Đóng");
    expect(buy2).toBeDefined();
    expect(sell2).toBeDefined();
    expect(buy2!.x).not.toBe(buy1!.x);
    expect(buy2!.y).not.toBe(buy1!.y);
  });
});
