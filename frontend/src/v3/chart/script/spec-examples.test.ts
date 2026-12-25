import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Bar } from "../engine/scales";
import { compileScript } from "./compile";
import { runScript } from "./run";

// Hơn 200 nến để EMA 200 trong ví dụ đảo chiều có giá trị hợp lệ ở cuối chuỗi.
function makeSampleBars(count = 280): Bar[] {
  const bars: Bar[] = [];
  let prevClose = 100;
  for (let i = 0; i < count; i += 1) {
    const close = 100 + i * 0.05 + Math.sin(i * 0.11) * 8 + ((i * 37) % 13) - 6;
    const spread = 0.6 + ((i * 29) % 7) * 0.15;
    bars.push({
      t: (i + 1) * 300_000,
      o: prevClose,
      h: close + spread,
      l: close - spread,
      c: close,
      v: 1000 + ((i * 53) % 900),
    });
    prevClose = close;
  }
  return bars;
}

function extractPineBlocks(markdown: string): string[] {
  const blocks: string[] = [];
  const pattern = /```pine\r?\n([\s\S]*?)```/g;
  for (const match of markdown.matchAll(pattern)) {
    const code = match[1].replace(/\r?\n$/, "");
    if (code.trim()) blocks.push(code);
  }
  return blocks;
}

describe("IPRM Pine v5 RAG spec examples (docs/ai/iprm-pine-v5-spec.md)", () => {
  const specPath = new URL("../../../../../docs/ai/iprm-pine-v5-spec.md", import.meta.url);
  const markdown = readFileSync(specPath, "utf8");
  const blocks = extractPineBlocks(markdown);
  const sampleBars = makeSampleBars();

  it("contains at least 8 pine examples", () => {
    expect(blocks.length).toBeGreaterThanOrEqual(8);
  });

  it.each(blocks.map((code, index) => [index + 1, code] as const))(
    "example %s compiles and runs cleanly without non-finite values",
    (_index, code) => {
      const compiled = compileScript(code);
      expect(compiled.ok).toBe(true);
      if (!compiled.ok) return;

      const result = runScript(sampleBars, compiled.program);
      expect(result.lines.length).toBeGreaterThan(0);
      for (const line of result.lines) {
        expect(line.values).toHaveLength(sampleBars.length);
        for (const value of line.values) {
          if (value !== null) expect(Number.isFinite(value)).toBe(true);
        }
      }
      for (const value of result.equity) {
        expect(Number.isFinite(value)).toBe(true);
      }
      for (const trade of result.trades) {
        expect(Number.isFinite(trade.pnl)).toBe(true);
        expect(Number.isFinite(trade.ep)).toBe(true);
        expect(Number.isFinite(trade.xp)).toBe(true);
      }
      if (compiled.program.isStrategy) {
        expect(result.stats).not.toBeNull();
      }
    },
  );
});
