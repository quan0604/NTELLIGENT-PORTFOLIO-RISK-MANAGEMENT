import { describe, expect, it } from "vitest";
import type { InstrumentBar } from "../../api/workspace";
import { planRender } from "../../v2/workspace/live-model";

function bar(openTime: number, close: string): InstrumentBar {
  return {
    open_time: openTime,
    open: close,
    high: close,
    low: close,
    close,
    volume: "100",
    source: "simulated",
  };
}

describe("planRender history sync", () => {
  it("returns reset when same length has a middle bar changed", () => {
    const prev = [bar(100, "10"), bar(200, "20"), bar(300, "30")];
    const next = [bar(100, "10"), bar(200, "99"), bar(300, "30")];
    expect(planRender(prev, next)).toEqual({ mode: "reset" });
  });

  it("returns update when only the last bar changes or appends", () => {
    const prev = [bar(100, "10"), bar(200, "20"), bar(300, "30")];
    const updatedLast = [bar(100, "10"), bar(200, "20"), bar(300, "31")];
    const appended = [bar(100, "10"), bar(200, "20"), bar(300, "30"), bar(400, "40")];
    expect(planRender(prev, updatedLast)).toEqual({ mode: "update", from: 2 });
    expect(planRender(prev, appended)).toEqual({ mode: "update", from: 2 });
  });
});
