import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const modelPath = fileURLToPath(new URL("./portfolio-model.ts", import.meta.url));

describe("v3 portfolio model", () => {
  it("sorts positions numerically and reverses direction when toggling the same column", async () => {
    expect(existsSync(modelPath), "implement portfolio-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { sortPositions } = await vi.importActual<typeof import("./portfolio-model")>("./portfolio-model");
    const rows = [
      { s: "FPT", q: 3000, cost: 118500, px: 131200, val: 393600000, pnl: 38100000, w: 16.4 },
      { s: "MSA", q: 12000, cost: 41200, px: 45850, val: 550200000, pnl: 55800000, w: 22.9 },
      { s: "VCB", q: 4000, cost: 88600, px: 86100, val: 344400000, pnl: -10000000, w: 14.3 },
    ];
    expect(sortPositions(rows, "val", -1).map((r) => r.s)).toEqual(["MSA", "FPT", "VCB"]);
    expect(sortPositions(rows, "val", 1).map((r) => r.s)).toEqual(["VCB", "FPT", "MSA"]);
    expect(sortPositions(rows, "q", -1).map((r) => r.s)).toEqual(["MSA", "VCB", "FPT"]);
    expect(sortPositions(rows, "s", 1).map((r) => r.s)).toEqual(["FPT", "MSA", "VCB"]);
  });

  it("returns null from concentration when no position exceeds the limit and returns the top breach otherwise", async () => {
    expect(existsSync(modelPath), "implement portfolio-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { concentration } = await vi.importActual<typeof import("./portfolio-model")>("./portfolio-model");
    const rows = [
      { s: "FPT", w: 16.4 },
      { s: "MSA", w: 22.9 },
    ];
    expect(concentration(rows, 25)).toBeNull();
    expect(concentration(rows, 22.9)).toBeNull();
    expect(concentration(rows, 20)?.s).toBe("MSA");
  });

  it("computes orderPreview for 500 x 131.200 at 0.15% fee", async () => {
    expect(existsSync(modelPath), "implement portfolio-model.ts").toBe(true);
    if (!existsSync(modelPath)) return;
    const { orderPreview } = await vi.importActual<typeof import("./portfolio-model")>("./portfolio-model");
    expect(orderPreview(500, 131200, 0.0015, 433180000, "buy")).toEqual({
      gross: 65600000,
      fee: 98400,
      cashAfter: 367481600,
    });
    expect(orderPreview(500, 131200, 0.0015, 100000000, "sell")).toEqual({
      gross: 65600000,
      fee: 98400,
      cashAfter: 165501600,
    });
  });

  it("parses fractional quantities accurately without treating dot as thousands separator", async () => {
    const model = await vi.importActual<typeof import("./portfolio-model")>("./portfolio-model");
    expect(typeof (model as Record<string, unknown>).parseQuantityInput).toBe("function");
    const parseQuantityInput = (model as unknown as {
      parseQuantityInput: (raw: string) => { value: number; text: string } | { error: string };
    }).parseQuantityInput;
    expect(parseQuantityInput("0.125")).toEqual({ value: 0.125, text: "0.125" });
    expect(parseQuantityInput("0,125")).toEqual({ value: 0.125, text: "0.125" });
    expect(parseQuantityInput("500")).toEqual({ value: 500, text: "500" });
    expect("error" in parseQuantityInput("0")).toBe(true);
    expect("error" in parseQuantityInput("0.1234567")).toBe(true);
    expect("error" in parseQuantityInput("1.2.3")).toBe(true);
  });

  it("keeps price/amount parsing intact for Vietnamese thousands separators", async () => {
    const { parseViInputNumber } = await vi.importActual<typeof import("./portfolio-model")>("./portfolio-model");
    expect(parseViInputNumber("131.200")).toBe(131200);
    expect(parseViInputNumber("131.200,50")).toBe(131200.5);
  });
});
