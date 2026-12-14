import { describe, expect, it } from "vitest";
import {
  ANALYSIS_TABS,
  gaugeAngle,
  gaugeScoreFromCounts,
  nextTabByKey,
  rangePosition,
} from "./analysis-model";

describe("analysis-model", () => {
  it("clamps rangePosition strictly to [0, 100] and handles degenerate ranges", () => {
    expect(rangePosition(100, 200, 150)).toBe(50);
    expect(rangePosition(100, 200, 50)).toBe(0);
    expect(rangePosition(100, 200, 250)).toBe(100);
    expect(rangePosition(100, 100, 100)).toBe(50);
    expect(rangePosition(200, 100, 150)).toBe(50);
    expect(rangePosition(null, 200, 150)).toBe(0);
    expect(rangePosition(100, 200, Number.NaN)).toBe(0);
  });

  it("maps gaugeAngle(-1..1) to -90..90 degrees and clamps out-of-range scores", () => {
    expect(gaugeAngle(1)).toBe(90);
    expect(gaugeAngle(0)).toBe(0);
    expect(gaugeAngle(-1)).toBe(-90);
    expect(gaugeAngle(2.5)).toBe(90);
    expect(gaugeAngle(-3)).toBe(-90);
    expect(gaugeScoreFromCounts(8, 2, 0)).toBeCloseTo(0.8, 6);
    expect(gaugeScoreFromCounts(0, 0, 0)).toBe(0);
  });

  it("exposes 4 prototype tabs and cycles via ArrowRight / ArrowLeft", () => {
    expect(ANALYSIS_TABS.map((t) => t.id)).toEqual(["tq", "kt", "mv", "tt"]);
    expect(nextTabByKey("tq", "ArrowRight")).toBe("kt");
    expect(nextTabByKey("tt", "ArrowRight")).toBe("tq");
    expect(nextTabByKey("tq", "ArrowLeft")).toBe("tt");
    expect(nextTabByKey("mv", "ArrowLeft")).toBe("kt");
    expect(nextTabByKey("tq", "Enter")).toBeNull();
  });
});
