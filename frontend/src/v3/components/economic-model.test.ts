import { describe, expect, it } from "vitest";
import { economicStatusLabel, economicSourceLabel } from "./economic-model";
import type { EconomicEvent } from "../../api/market";

function baseEvent(status: EconomicEvent["status"]): EconomicEvent {
  return {
    id: "1",
    release_at: "2026-11-16T09:05:00Z",
    country: "US",
    title: "CPI MoM",
    importance: 3,
    unit: "%",
    previous: "0.2",
    forecast: "0.1",
    actual: null,
    released: false,
    surprise: null,
    is_simulated: false,
    status,
  };
}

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

describe("economicStatusLabel", () => {
  it("shows scheduled before release and awaiting only once release is reached", () => {
    expect(economicStatusLabel(baseEvent("scheduled"))).toBe("Sắp công bố");
    expect(economicStatusLabel(baseEvent("awaiting_release"))).toBe("Đang chờ số liệu");
    expect(economicStatusLabel(baseEvent("released"))).toBe("Đã công bố");
    expect(economicStatusLabel(baseEvent("cancelled"))).toBe("Đã hủy");
  });
});
