import { describe, expect, it } from "vitest";
import { economicSourceLabel } from "./economic-model";

describe("economicSourceLabel", () => {
  it("distinguishes official US agency URLs from Trading Economics and other hosts", () => {
    expect(economicSourceLabel("https://www.bls.gov/cpi/")).toBe("Nguồn chính thức");
    expect(economicSourceLabel("https://www.federalreserve.gov/")).toBe("Nguồn chính thức");
    expect(economicSourceLabel("https://tradingeconomics.com/united-states/inflation-cpi")).toBe(
      "Nguồn Trading Economics",
    );
    expect(economicSourceLabel("https://example.org/data")).toBe("Nguồn dữ liệu");
    expect(economicSourceLabel("javascript:alert(1)")).toBeNull();
  });
});
