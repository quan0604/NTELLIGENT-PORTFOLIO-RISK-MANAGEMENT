import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { InstrumentBar } from "../../api/workspace";
import { planRender } from "../../v2/workspace/live-model";
import { AlertsPanel } from "./AlertsPanel";
import { syncEngineBars } from "./ChartCanvas";
import { ContextMenu } from "./ContextMenu";
import { IndicatorLegend } from "./IndicatorLegend";
import { IndicatorMenu } from "./IndicatorMenu";
import { ChartEngine } from "./engine/ChartEngine";

function bar(openTime: number, close: string, high = close): InstrumentBar {
  return {
    open_time: openTime,
    open: close,
    high,
    low: close,
    close,
    volume: "100",
    source: "simulated",
  };
}

function mockEngineCanvas() {
  const ctx = {
    setTransform: vi.fn(), clearRect: vi.fn(), beginPath: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(),
    arc: vi.fn(), arcTo: vi.fn(), closePath: vi.fn(), stroke: vi.fn(), fill: vi.fn(), fillRect: vi.fn(),
    fillText: vi.fn(), setLineDash: vi.fn(), measureText: vi.fn(() => ({ width: 20 })),
  };
  const parent = {
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 400 }),
    addEventListener: vi.fn(), removeEventListener: vi.fn(), setPointerCapture: vi.fn(), style: { cursor: "" },
  };
  return {
    getContext: () => ctx,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 400 }),
    parentElement: parent,
    width: 0, height: 0, style: { width: "", height: "" },
    addEventListener: vi.fn(), removeEventListener: vi.fn(),
  } as unknown as HTMLCanvasElement;
}

describe("planRender & syncEngineBars history sync", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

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

  it("syncs prev=[A,B] -> next=[A,B_new,C] completely into ChartEngine bars", () => {
    vi.stubGlobal("ResizeObserver", class { observe = vi.fn(); disconnect = vi.fn(); });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: vi.fn(() => ({ matches: false })) });

    const engine = new ChartEngine(mockEngineCanvas(), {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
    });

    const rawA = bar(100, "3000");
    const rawB = bar(400, "3005");
    const rawBNew = bar(400, "3020", "3050");
    const rawC = bar(700, "3018");

    const toEngine = (items: InstrumentBar[]) => items.map((b) => ({
      t: b.open_time * 1000, o: Number(b.open), h: Number(b.high), l: Number(b.low), c: Number(b.close), v: Number(b.volume),
    }));

    syncEngineBars(engine, [], [rawA, rawB], toEngine([rawA, rawB]), false);
    syncEngineBars(engine, [rawA, rawB], [rawA, rawBNew, rawC], toEngine([rawA, rawBNew, rawC]), true);

    expect(engine.getBars()).toEqual(toEngine([rawA, rawBNew, rawC]));
    engine.destroy();
  });

  it("updates same-timestamp last bar when high decreases and low increases via syncEngineBars", () => {
    vi.stubGlobal("ResizeObserver", class { observe = vi.fn(); disconnect = vi.fn(); });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.stubGlobal("getComputedStyle", vi.fn(() => ({ getPropertyValue: () => "#ffffff" })));
    vi.stubGlobal("window", { devicePixelRatio: 1, matchMedia: vi.fn(() => ({ matches: true })) });

    const engine = new ChartEngine(mockEngineCanvas(), {
      symbol: "XAUUSD",
      sourceLabel: "Mô phỏng",
      priceDigits: 2,
      intervalMs: 300_000,
    });

    const oldBar: InstrumentBar = {
      open_time: 1000,
      open: "100",
      high: "120",
      low: "80",
      close: "100",
      volume: "50",
      source: "simulated",
    };
    const newBar: InstrumentBar = {
      open_time: 1000,
      open: "100",
      high: "110",
      low: "90",
      close: "105",
      volume: "65",
      source: "simulated",
    };
    const toEngine = (b: InstrumentBar) => ({
      t: b.open_time * 1000,
      o: Number(b.open),
      h: Number(b.high),
      l: Number(b.low),
      c: Number(b.close),
      v: Number(b.volume),
    });

    syncEngineBars(engine, [], [oldBar], [toEngine(oldBar)], false);
    syncEngineBars(engine, [oldBar], [newBar], [toEngine(newBar)], true);

    expect(engine.getBars()).toEqual([toEngine(newBar)]);
    engine.destroy();
  });

  it("renders ContextMenu with 4 items and real price, and AlertsPanel with directionLabel and cancel button", () => {
    const menuHtml = renderToStaticMarkup(
      <ContextMenu
        open
        x={120}
        y={140}
        symbol="XAUUSD"
        price={3045.5}
        priceDigits={2}
        onClose={() => {}}
        onAddAlert={() => {}}
        onAskAssistant={() => {}}
        onDrawHorizontalLine={() => {}}
        onResetView={() => {}}
      />,
    );
    expect(menuHtml).toContain("Thêm cảnh báo tại 3.045,50");
    expect(menuHtml).toContain("Hỏi trợ lý về XAUUSD");
    expect(menuHtml).toContain("Vẽ đường ngang tại 3.045,50");
    expect(menuHtml).toContain("Đưa biểu đồ về mặc định");

    const panelHtml = renderToStaticMarkup(
      <AlertsPanel
        alerts={[
          {
            id: 7,
            instrument_id: 5,
            symbol: "XAUUSD",
            source: "simulated",
            direction: "cross_down",
            status: "active",
            target_price: "3010.00",
            created_at: "2026-12-12T09:00:00Z",
            triggered_at: null,
            triggered_price: null,
            email_status: null,
          },
        ]}
        alertsLoading={false}
        alertsError={false}
        onRetryAlerts={() => {}}
        onCancelAlert={() => {}}
        log={[]}
        logLoading={false}
        logError={false}
        onRetryLog={() => {}}
      />,
    );
    expect(panelHtml).toContain("cắt xuống");
    expect(panelHtml).toContain('aria-label="Hủy cảnh báo XAUUSD tại 3.010,00"');
  });

  it("renders IndicatorMenu and IndicatorLegend with prototype labels and aria-labels", () => {
    const menuHtml = renderToStaticMarkup(
      <IndicatorMenu
        open
        anchorRect={{ left: 300, bottom: 80 }}
        active={[{ t: "sma20" }, { t: "rsi" }]}
        onToggle={() => {}}
        onOpenScriptEditor={() => {}}
        onSelectTemplate={() => {}}
        onClose={() => {}}
      />,
    );
    expect(menuHtml).toContain("Tìm chỉ báo");
    expect(menuHtml).toContain("Tối đa 2 khung riêng");
    expect(menuHtml).toContain("Viết script");
    expect(menuHtml).toContain("VWAP");
    expect(menuHtml).toContain("Đang dùng");

    const legendHtml = renderToStaticMarkup(
      <IndicatorLegend
        active={[{ t: "sma20" }, { t: "rsi", hidden: true }]}
        onToggleHidden={() => {}}
        onRemove={() => {}}
      />,
    );
    expect(legendHtml).toContain('aria-label="Ẩn SMA 20"');
    expect(legendHtml).toContain('aria-label="Gỡ SMA 20"');
    expect(legendHtml).toContain('aria-label="Hiện RSI 14"');
    expect(legendHtml).toContain('aria-label="Gỡ RSI 14"');
  });
});
