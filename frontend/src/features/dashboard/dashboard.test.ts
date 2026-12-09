import { afterEach, describe, expect, it, vi } from "vitest";
import { getDashboard } from "./dashboard-data";
import { getDashboardSample } from "./dashboard-samples";
import { formatDecimal, getPerformanceView } from "./dashboard-view";

describe("Dashboard T10", () => {
  it("shows zero return when a deposit raises NAV with a positive baseline", () => {
    const { valuation, performance } = getDashboardSample("flat", "1D", "symbol");
    const day = getPerformanceView(performance, "1D");
    expect(performance.series.at(-2)?.nav).toBe("1000.00");
    expect(valuation.nav).toBe("1200.00");
    expect(day.flow).toBe("200.00");
    expect(day.reason).toBeNull();
    expect(day.hasChart).toBe(true);
    expect(formatDecimal(day.value, "%")).toBe("0,00%");
    expect(getPerformanceView(performance, "1M").value).toBe("0.00");
  });

  it.each(["1D", "ALL"] as const)("keeps cash and NAV when the first funding session has no return (%s)", period => {
    const { valuation, performance } = getDashboardSample("first", period, "symbol");
    const view = getPerformanceView(performance, period);
    expect(view.points).toHaveLength(1);
    expect(performance.twr.observations).toBe(0);
    expect(formatDecimal(view.value, "%")).toBe("—");
    expect(view.reason).toContain("NAV đầu kỳ");
    expect(view.hasChart).toBe(false);
    expect(valuation).toMatchObject({ nav: "1000.00", cash: "1000.00" });
    expect(view.flow).toBe("1000.00");
  });

  it("keeps the missing-price gap and known cash separate from unavailable amounts", () => {
    const { valuation, performance, allocation } = getDashboardSample("missing", "ALL", "sector");
    const view = getPerformanceView(performance, "ALL");
    expect(valuation.missing_prices).toEqual([{ symbol: "DEMO", date: "2026-10-15" }]);
    expect(formatDecimal(valuation.cash, "USD")).toBe("700,00 USD");
    expect(valuation.nav).toBeNull();
    expect(view.value).toBeNull();
    expect(view.hasChart).toBe(true);
    expect(view.points.at(-1)?.daily_return).toBeNull();
    expect(allocation.items[0]).toMatchObject({ key: "unclassified", value: null, weight: { value: null } });
    expect(allocation.cash).toMatchObject({ value: "700.00", weight: { value: null } });

    const day = getPerformanceView(performance, "1D");
    expect(day.hasChart).toBe(false);
    expect(day.reason).toContain("Thiếu giá");
  });

  it("shows an empty history before the first transaction and preserves a real zero cash flow", () => {
    const { performance } = getDashboardSample("empty", "1D", "symbol");
    const day = getPerformanceView(performance, "1D");
    expect(day.reason).toContain("Chưa có giao dịch");
    expect(day.start).toBe(day.end);
    expect(day.flow).toBe("0.00");
    expect(day.hasChart).toBe(false);
  });

  it("formats USD and percentage strings without re-rounding their digits", () => {
    expect(formatDecimal("9999999999999999.99", "USD")).toBe("9.999.999.999.999.999,99 USD");
    expect(formatDecimal("-12.30", "%", true)).toBe("-12,30%");
    expect(formatDecimal("0.00", "%", true)).toBe("0,00%");
  });
});

describe("T11 API adapter", () => {
  afterEach(() => vi.unstubAllGlobals());

  const sample = getDashboardSample("flat", "1M", "sector");
  const { portfolio_id: id, as_of: asOf } = sample.valuation;
  const mockApi = (mismatch = false, primary = false) => {
    const calendar = primary ? { calendar: "primary", primary_exchange: "XSTC" } : {};
    const fetch = vi.fn(async (url: string) => {
      const pathname = new URL(url, "http://localhost").pathname;
      if (pathname.endsWith("/valuation")) return Response.json({ ...sample.valuation, ...calendar });
      if (pathname.endsWith("/performance")) return Response.json({ ...sample.performance, ...calendar });
      if (pathname.endsWith("/allocation")) {
        return Response.json(mismatch ? { ...sample.allocation, as_of: "2026-10-14" } : sample.allocation);
      }
      if (pathname.endsWith("/prices/status")) return Response.json(sample.priceStatus);
      throw new Error(`Unexpected request: ${url}`);
    });
    vi.stubGlobal("fetch", fetch);
    return fetch;
  };

  it("uses the shared authenticated client and pins the analysis calls to valuation's as_of", async () => {
    const fetch = mockApi();
    const signal = new AbortController().signal;
    const result = await getDashboard(id, "1D", "sector", signal);
    expect(fetch.mock.calls.map(call => call[0])).toEqual([
      `/api/v1/portfolios/${id}/valuation`,
      `/api/v1/portfolios/${id}/performance?period=1M&as_of=${asOf}`,
      `/api/v1/portfolios/${id}/allocation?dimension=sector&as_of=${asOf}`,
      "/api/v1/prices/status",
    ]);
    expect(fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({ signal, credentials: "include" }));
    expect(result).toEqual(sample);
  });

  it("sends the primary MIC only to endpoints supporting the primary calendar", async () => {
    const fetch = mockApi(false, true);
    const result = await getDashboard(id, "1M", "sector", new AbortController().signal, {
      calendar: "primary", primaryExchange: "XSTC", asOf: "2026-10-25",
    });
    const queries = fetch.mock.calls.map(([url]) => new URL(url, "http://localhost").searchParams);
    expect(Object.fromEntries(queries[0])).toEqual({
      as_of: "2026-10-25", calendar: "primary", primary_exchange: "XSTC",
    });
    expect(Object.fromEntries(queries[1])).toEqual({
      period: "1M", as_of: asOf, calendar: "primary", primary_exchange: "XSTC",
    });
    expect(Object.fromEntries(queries[2])).toEqual({ dimension: "sector", as_of: asOf });
    expect(result.performance.primary_exchange).toBe("XSTC");
  });

  it("rejects mismatched snapshot dates instead of displaying mixed balances and weights", async () => {
    mockApi(true);
    await expect(getDashboard(id, "1M", "sector", new AbortController().signal)).rejects.toThrow("không khớp");
  });

  it.each([
    ["exchange", "valuation", "Thông báo thử cho yêu cầu định giá"],
    ["currency", "allocation", "Cách nhóm phân bổ không hợp lệ."],
  ] as const)("localizes only the allocation 422 (%s, %s)", async (dimension, endpoint, message) => {
    vi.stubGlobal("fetch", async (url: string) => {
      const path = new URL(url, "http://localhost").pathname;
      if (path.endsWith(`/${endpoint}`)) {
        return Response.json(
          { error: { code: "validation_error", message: `Thông báo thử cho yêu cầu ${endpoint === "allocation" ? "phân bổ" : "định giá"}` } },
          { status: 422 },
        );
      }
      if (path.endsWith("/valuation")) return Response.json(sample.valuation);
      if (path.endsWith("/performance")) return Response.json(sample.performance);
      if (path.endsWith("/prices/status")) return Response.json(sample.priceStatus);
      throw new Error(`Unexpected request: ${url}`);
    });
    await expect(getDashboard(id, "1M", dimension, new AbortController().signal)).rejects.toMatchObject({
      status: 422, code: "validation_error", message,
    });
  });

  it.each([
    ["in_future date", "as_of", "in_future", "Ngày chốt không được sau hôm nay theo giờ New York."],
    ["malformed date", "as_of", "invalid_format", "Ngày chốt không hợp lệ."],
    ["unknown dimension", "dimension", "invalid_choice", "Cách nhóm phân bổ không hợp lệ."],
  ] as const)("maps the allocation 422 by detail code, not the server text (%s)", async (_label, field, code, uiMessage) => {
    vi.stubGlobal("fetch", async (url: string) => {
      const path = new URL(url, "http://localhost").pathname;
      if (path.endsWith("/allocation")) {
        return Response.json(
          {
            error: {
              code: "validation_error",
              message: "Dữ liệu không hợp lệ.",
              details: [{ field, code, message: "Thông điệp thô của máy chủ." }],
            },
          },
          { status: 422 },
        );
      }
      if (path.endsWith("/valuation")) return Response.json(sample.valuation);
      if (path.endsWith("/performance")) return Response.json(sample.performance);
      if (path.endsWith("/prices/status")) return Response.json(sample.priceStatus);
      throw new Error(`Unexpected request: ${url}`);
    });
    await expect(getDashboard(id, "1M", "currency", new AbortController().signal)).rejects.toMatchObject({
      status: 422, code: "validation_error", message: uiMessage,
    });
  });
});
