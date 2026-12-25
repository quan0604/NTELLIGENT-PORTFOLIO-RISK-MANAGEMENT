import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import type { InstrumentRow } from "../../api/workspace";
import { buildUserContext, computeChartSummary, summarizeContextLabel } from "./context";
import { buildReportCreateInput, executeSkillAction, formatActionParamsPreview, type SkillRuntimeContext } from "./skills";

const mocks = vi.hoisted(() => ({
  createPriceAlert: vi.fn(),
  setFlag: vi.fn(),
  createReport: vi.fn(),
  createAssistantSummary: vi.fn(),
}));

vi.mock("../../api/workspace", async () => {
  const actual = await vi.importActual<typeof import("../../api/workspace")>("../../api/workspace");
  return {
    ...actual,
    createPriceAlert: mocks.createPriceAlert,
    setFlag: mocks.setFlag,
  };
});

vi.mock("../../api/reports", async () => {
  const actual = await vi.importActual<typeof import("../../api/reports")>("../../api/reports");
  return {
    ...actual,
    createReport: mocks.createReport,
  };
});

vi.mock("../../api/assistant", async () => {
  const actual = await vi.importActual<typeof import("../../api/assistant")>("../../api/assistant");
  return {
    ...actual,
    createAssistantSummary: mocks.createAssistantSummary,
  };
});

const VNM: InstrumentRow = {
  id: 7,
  symbol: "VNM",
  name: "Vinamilk",
  kind: "stock",
  source: "simulated",
  quote_currency: "VND",
  price_decimals: 0,
  sort_order: 1,
  asset_id: 7,
  is_live: false,
  last: "67500",
  day_change_pct: "1.25",
  flagged: false,
};

function makeCtx(overrides: Partial<SkillRuntimeContext> = {}): SkillRuntimeContext {
  return {
    csrfToken: "csrf-secret",
    portfolioId: "pf-1",
    routeId: "bieu-do",
    currentSymbol: "BTCUSDT",
    currentInterval: "15m",
    findInstrument: (sym) => (sym.toLocaleUpperCase("en-US") === "VNM" ? VNM : undefined),
    onInstrumentFlagged: vi.fn(),
    onReportCreated: vi.fn(),
    navigate: vi.fn(),
    dispatchChart: vi.fn(),
    toast: vi.fn(),
    now: new Date("2026-12-23T12:00:00Z"),
    ...overrides,
  };
}

afterEach(() => {
  vi.clearAllMocks();
});

describe("context builder", () => {
  it("includes only safe, available economic data and makes chart summary semantics explicit", () => {
    const chart = computeChartSummary("EURUSD", "5m", [
      { close: "1.1", high: "1.2", low: "1.0" },
      { close: "1.15", high: "1.3", low: "1.05" },
    ]);
    expect(chart?.note).toContain("nến đầu tiên");
    expect(chart?.note).toContain("2 nến");
    const event = { id: "fed", title: "Fed Funds Target Rate (Upper)", country: "USD", importance: 3,
      release_at: "2026-12-23T00:00:00Z", actual: "4.25", previous: "4.00", forecast: null,
      unit: "%", released: true, is_simulated: false, period: "2026-12-23", status: "released" as const,
      surprise: null, secret: "do-not-send" };
    const ctx = buildUserContext({ routeId: "bieu-do", chartSummary: chart, economicEvents: [event] });
    const fact = ctx.facts?.find((f) => f.id === "economic_event_1");
    expect(fact?.value).toContain("4.25");
    expect(fact?.value).toContain("4.00");
    expect(fact?.value).toContain("không có");
    expect(fact?.value).toContain("không phải giờ công bố");
    expect(JSON.stringify(ctx)).not.toContain("do-not-send");
    const scheduled = buildUserContext({ routeId: "bieu-do", economicEvents: [{...event, status: "scheduled", released: false, actual: "999"}] });
    expect(JSON.stringify(scheduled)).not.toContain("999");
  });
  it("computes chart summary and returns null for empty bars", () => {
    expect(computeChartSummary("VNM", "1h", [])).toBeNull();
    expect(
      computeChartSummary("VNM", "1h", [
        { close: "65000", high: "66000", low: "64500" },
        { close: "67500", high: "68200", low: "65100" },
      ]),
    ).toEqual({
      id: "price_series",
      title: "Biểu đồ VNM (1h)",
      symbol: "VNM",
      interval: "1h",
      start_value: 65000,
      end_value: 67500,
      high: 68200,
      low: 64500,
      note: expect.stringContaining("2 nến"),
    });
  });

  it("whitelists safe fields and never leaks email or csrf tokens", () => {
    const leakyPortfolio = {
      id: "pf-1",
      name: "Danh mục chính",
      base_currency: "USD",
      email: "user@example.com",
      csrfToken: "super-secret-csrf",
      secret: "token-xyz",
    };

    const ctx = buildUserContext({
      routeId: "bieu-do",
      activePortfolio: leakyPortfolio as unknown as { name: string; base_currency: string },
      portfolioCount: 2,
      instrument: VNM,
      interval: "1h",
      livePrice: 68000,
      dayChangePct: 2.1,
      chartSummary: computeChartSummary("VNM", "1h", [
        { close: "65000", high: "68000", low: "64000" },
      ]),
      now: new Date("2026-12-23T12:00:00Z"),
    });

    const json = JSON.stringify(ctx);
    expect(json).not.toContain("user@example.com");
    expect(json).not.toContain("super-secret-csrf");
    expect(json).not.toContain("token-xyz");
    expect(ctx.current_page).toBe("bieu-do");
    expect(ctx.portfolio_label).toBe("Danh mục chính");
    expect(ctx.base_currency).toBe("USD");
    expect(ctx.as_of).toBe("2026-12-23");
    expect(ctx.facts?.some((f) => f.id === "last_price" && f.value === 68000)).toBe(true);
    expect(ctx.charts?.length).toBe(1);
    expect(summarizeContextLabel({ routeId: "bieu-do", instrumentSymbol: "VNM", interval: "1h" })).toBe("Bàn biểu đồ · VNM (1h)");
  });
});

describe("buildReportCreateInput", () => {
  it("always uses period_kind custom with valid start <= end for every period", () => {
    const now = new Date("2026-12-23T12:00:00Z");
    for (const period of ["1M", "3M", "6M", "YTD", "1Y", "ALL"] as const) {
      const input = buildReportCreateInput(period, now);
      expect(input.period_kind).toBe("custom");
      expect(input.format).toBe("pdf");
      expect(input.include_ai_summary).toBe(false);
      expect(input.period_end).toBe("2026-12-23");
      expect(input.period_start <= input.period_end).toBe(true);
    }
    expect(buildReportCreateInput("YTD", now).period_start).toBe("2026-01-01");
    expect(buildReportCreateInput("1M", now).period_start).toBe("2026-11-23");
    expect(buildReportCreateInput("1Y", now).period_start).toBe("2025-12-23");
  });
});

describe("executeSkillAction (all 9 skills)", () => {
  it("1. price_alert calls createPriceAlert and refreshes alerts, rejects invalid symbol or price", async () => {
    mocks.createPriceAlert.mockResolvedValueOnce({ id: 1 });
    const ctx = makeCtx();
    const ok = await executeSkillAction(
      { type: "price_alert", label: "Cảnh báo VNM", params: { symbol: "vnm", target_price: 65000, condition: "below" }, confirm_required: true },
      ctx,
    );
    expect(ok.ok).toBe(true);
    expect(mocks.createPriceAlert).toHaveBeenCalledWith(7, "65000", "csrf-secret");
    expect(ctx.dispatchChart).toHaveBeenCalledWith({ kind: "refresh_alerts" });

    const badPrice = await executeSkillAction(
      { type: "price_alert", label: "Cảnh báo", params: { symbol: "VNM", target_price: 0 }, confirm_required: true },
      ctx,
    );
    expect(badPrice.ok).toBe(false);

    const missing = await executeSkillAction(
      { type: "price_alert", label: "Cảnh báo", params: { symbol: "NOPE", target_price: 10 }, confirm_required: true },
      ctx,
    );
    expect(missing.ok).toBe(false);
  });

  it("2. watchlist_add calls setFlag and notifies onInstrumentFlagged", async () => {
    mocks.setFlag.mockResolvedValueOnce(undefined);
    const ctx = makeCtx();
    const res = await executeSkillAction(
      { type: "watchlist_add", label: "Theo dõi VNM", params: { symbol: "VNM" }, confirm_required: true },
      ctx,
    );
    expect(res.ok).toBe(true);
    expect(mocks.setFlag).toHaveBeenCalledWith("7", true, "csrf-secret");
    expect(ctx.onInstrumentFlagged).toHaveBeenCalledWith(7);
  });

  it("3. chart_draw_horizontal navigates to target symbol and dispatches draw_horizontal", async () => {
    const ctx = makeCtx({ routeId: "tong-quan", currentSymbol: "BTCUSDT" });
    const res = await executeSkillAction(
      { type: "chart_draw_horizontal", label: "Vẽ đường ngang", params: { symbol: "VNM", price: 65000 }, confirm_required: true },
      ctx,
    );
    expect(res.ok).toBe(true);
    expect(ctx.navigate).toHaveBeenCalledWith("bieu-do", { s: "VNM" });
    expect(ctx.dispatchChart).toHaveBeenCalledWith({ kind: "draw_horizontal", price: 65000, targetSymbol: "VNM" });

    const unknownCtx = makeCtx({ routeId: "tong-quan", currentSymbol: "BTCUSDT" });
    const unknownRes = await executeSkillAction(
      { type: "chart_draw_horizontal", label: "Vẽ mã lạ", params: { symbol: "UNKNOWN", price: 100 }, confirm_required: true },
      unknownCtx,
    );
    expect(unknownRes.ok).toBe(false);
    expect(unknownCtx.dispatchChart).not.toHaveBeenCalled();
  });

  it("4. report_generate creates custom report when portfolio exists, else opens bao-cao with warn", async () => {
    mocks.createReport.mockResolvedValueOnce({ id: "job-1" });
    const ctx = makeCtx();
    const ok = await executeSkillAction(
      { type: "report_generate", label: "Tạo báo cáo 1M", params: { period: "1M" }, confirm_required: true },
      ctx,
    );
    expect(ok.ok).toBe(true);
    expect(mocks.createReport).toHaveBeenCalledWith(
      "pf-1",
      expect.objectContaining({ period_kind: "custom", format: "pdf", include_ai_summary: false }),
      "csrf-secret",
    );
    expect(ctx.onReportCreated).toHaveBeenCalledTimes(1);
    expect(ctx.navigate).toHaveBeenCalledWith("bao-cao", { p: "pf-1" });

    const noPfCtx = makeCtx({ portfolioId: null });
    const noPf = await executeSkillAction(
      { type: "report_generate", label: "Tạo báo cáo", params: { period: "3M" }, confirm_required: true },
      noPfCtx,
    );
    expect(noPf.ok).toBe(false);
    expect(noPfCtx.navigate).toHaveBeenCalledWith("bao-cao");
  });

  it("5. portfolio_summary returns summary and sets openProfileHint on 403", async () => {
    mocks.createAssistantSummary.mockResolvedValueOnce({
      id: "sum-1",
      portfolio_id: "pf-1",
      kind: "portfolio",
      as_of: "2026-12-23",
      output: { headline: "Tổng quan tốt", statements: [{ text: "TWR +5%", fact_ids: ["f1"] }], facts: [], data_gaps: [] },
      guard_status: "ok",
      cached: false,
    });
    const ctx = makeCtx();
    const ok = await executeSkillAction(
      { type: "portfolio_summary", label: "Tóm tắt AI", params: { period: "1M" }, confirm_required: true },
      ctx,
    );
    expect(ok.ok).toBe(true);
    expect(ok.summary?.output.headline).toBe("Tổng quan tốt");

    mocks.createAssistantSummary.mockRejectedValueOnce(new ApiError(403, { code: "assistant_disabled", message: "Disabled" }));
    const blocked = await executeSkillAction(
      { type: "portfolio_summary", label: "Tóm tắt AI", params: { period: "1M" }, confirm_required: true },
      ctx,
    );
    expect(blocked.ok).toBe(false);
    expect(blocked.openProfileHint).toBe(true);
  });

  it("6-9. executes immediate UI skills (chart_view, chart_indicator, chart_price_action, navigate_page)", async () => {
    const ctx = makeCtx({ routeId: "tong-quan" });

    await executeSkillAction(
      {
        type: "chart_view",
        label: "Đổi khung 1h",
        params: { symbol: "VNM", interval: "1h", range: "3M", chart_type: "line", reset_view: true },
        confirm_required: false,
      },
      ctx,
    );
    expect(ctx.navigate).toHaveBeenCalledWith("bieu-do", { s: "VNM", i: "1h" });
    expect(ctx.dispatchChart).toHaveBeenCalledWith({
      kind: "view",
      symbol: "VNM",
      interval: "1h",
      range: "3M",
      chart_type: "line",
      reset_view: true,
    });

    await executeSkillAction(
      {
        type: "chart_indicator",
        label: "Bật RSI và BB",
        params: { action: "enable", indicators: ["rsi", "bb"] },
        confirm_required: false,
      },
      ctx,
    );
    expect(ctx.dispatchChart).toHaveBeenCalledWith({ kind: "indicator", action: "enable", indicators: ["rsi", "bb"] });

    await executeSkillAction(
      {
        type: "chart_price_action",
        label: "Hiện FVG",
        params: { action: "enable", features: ["fvg", "orderBlock"] },
        confirm_required: false,
      },
      ctx,
    );
    expect(ctx.dispatchChart).toHaveBeenCalledWith({
      kind: "price_action",
      action: "enable",
      features: ["fvg", "orderBlock"],
    });

    await executeSkillAction(
      {
        type: "navigate_page",
        label: "Mở script editor",
        params: { route: "bieu-do", symbol: "VNM", dock_tab: "ed", open_replay: true },
        confirm_required: false,
      },
      ctx,
    );
    expect(ctx.dispatchChart).toHaveBeenCalledWith({ kind: "open_dock", tab: "ed" });
    expect(ctx.dispatchChart).toHaveBeenCalledWith({ kind: "open_replay", targetSymbol: "VNM" });

    expect(
      formatActionParamsPreview({
        type: "price_alert",
        label: "Cảnh báo",
        params: { symbol: "VNM", target_price: 65000, condition: "below" },
        confirm_required: true,
      }),
    ).toContain("Mã: VNM");
  });

  it("dispatches a propose_script chart command for script_propose actions without saving", async () => {
    const ctx = makeCtx();
    const code = 'strategy("RSI + EMA")\nplot(close)';
    const result = await executeSkillAction(
      {
        type: "script_propose",
        label: "Áp dụng chiến lược RSI + EMA",
        params: { kind: "strategy", name: "RSI + EMA", code, summary: "Mua khi RSI thấp" },
        confirm_required: true,
      },
      ctx,
    );

    expect(result.ok).toBe(true);
    expect(ctx.dispatchChart).toHaveBeenCalledWith({
      kind: "propose_script",
      proposal: { kind: "strategy", name: "RSI + EMA", code, summary: "Mua khi RSI thấp" },
    });
    expect(formatActionParamsPreview({
      type: "script_propose",
      label: "Áp dụng",
      params: { kind: "strategy", name: "RSI + EMA", code },
      confirm_required: true,
    }).join("\n")).toContain("Chiến lược");
  });
});
