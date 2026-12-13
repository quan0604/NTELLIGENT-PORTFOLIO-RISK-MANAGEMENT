import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getEconomicEvents, type EconomicEvent } from "../../api/market";
import {
  getInstrumentCandles,
  getAlertLog,
  listPriceAlerts,
  type InstrumentBar,
  type InstrumentRow,
  type PriceAlert,
  type WsInterval,
} from "../../api/workspace";
import {
  applyBar,
  GenerationGate,
  keyMatches,
  mergeHistory,
  type BarEvent,
} from "../../v2/workspace/live-model";
import {
  DEFAULT_CANDLE_LIMIT,
  RANGE_PRESETS,
  type RangePreset,
} from "../../v2/workspace/workspace-model";
import { Icon } from "../design/icons";
import { syncPills } from "../design/motion";
import type { RouteId, RouteParams } from "../router";
import { ChartCanvas } from "./ChartCanvas";
import type { ChartType } from "./engine/draw";
import { SidePanel } from "./SidePanel";

const INTERVAL_BUTTONS: readonly { id: WsInterval; label: string }[] = [
  { id: "1m", label: "1m" },
  { id: "5m", label: "5m" },
  { id: "15m", label: "15m" },
  { id: "1h", label: "1h" },
  { id: "4h", label: "4h" },
  { id: "1d", label: "1D" },
];

const RANGE_BUTTONS: readonly { id: RangePreset; label: string }[] = [
  { id: "1D", label: "1D" },
  { id: "7D", label: "7D" },
  { id: "1M", label: "1M" },
  { id: "3M", label: "3M" },
  { id: "6M", label: "6M" },
  { id: "YTD", label: "YTD" },
  { id: "1Y", label: "1Y" },
  { id: "5Y", label: "5Y" },
  { id: "ALL", label: "Tất cả" },
];

const CHART_TYPE_META: Record<ChartType, { label: string; aria: string }> = {
  candle: { label: "Nến", aria: "Kiểu biểu đồ: nến" },
  line: { label: "Đường", aria: "Kiểu biểu đồ: đường" },
  area: { label: "Vùng", aria: "Kiểu biểu đồ: vùng" },
};

const DOCK_STORAGE_KEY = "v3-ws-dock-open";

function formatSourceText(source: string | null): string {
  if (!source || source === "simulated") return "Mô phỏng";
  if (source === "binance_spot") return "Trực tiếp · Binance Spot";
  if (source === "binance_futures") return "Trực tiếp · Binance Futures";
  return `Trực tiếp · ${source}`;
}

function loadDockOpen(): boolean {
  try {
    return localStorage.getItem(DOCK_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export interface WorkspacePageProps {
  userId: string | null;
  instruments: InstrumentRow[];
  instrumentsError: boolean;
  selectedInstrument: InstrumentRow | null;
  interval: WsInterval;
  selectedPortfolioId: string | null;
  latestBarEvent: BarEvent | null;
  onSelectInstrument: (symbol: string, interval: WsInterval) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
  onOpenPalette: () => void;
  onNavigate: (id: RouteId, params?: RouteParams) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  onSeriesSourceChange: (source: string | null) => void;
}

export function WorkspacePage({
  userId,
  instruments,
  instrumentsError,
  selectedInstrument,
  interval,
  selectedPortfolioId,
  latestBarEvent,
  onSelectInstrument,
  onToggleFlag,
  onOpenPalette,
  onNavigate,
  onToast,
  onSeriesSourceChange,
}: WorkspacePageProps) {
  const activeInstrument = selectedInstrument ?? instruments[0] ?? null;

  const [bars, setBars] = useState<InstrumentBar[]>([]);
  const [seriesSource, setSeriesSource] = useState<string | null>(null);
  const [candlesLoading, setCandlesLoading] = useState<boolean>(true);
  const [candlesError, setCandlesError] = useState<boolean>(false);
  const [lastAttemptUtc, setLastAttemptUtc] = useState<string>("");
  const [retryTick, setRetryTick] = useState(0);

  const [chartType, setChartType] = useState<ChartType>("candle");
  const [rangePreset, setRangePreset] = useState<RangePreset>("1D");
  const [candleLimit, setCandleLimit] = useState<number>(DEFAULT_CANDLE_LIMIT);
  const [dockOpen, setDockOpen] = useState<boolean>(loadDockOpen);
  const [dockTab, setDockTab] = useState<"ed" | "bt">("ed");
  const [utcClock, setUtcClock] = useState<string>(() => `${new Date().toISOString().slice(11, 19)} UTC`);

  const [alerts, setAlerts] = useState<PriceAlert[]>([]);
  const [alertLog, setAlertLog] = useState<PriceAlert[]>([]);
  const [events, setEvents] = useState<EconomicEvent[]>([]);

  const rootRef = useRef<HTMLDivElement>(null);
  const gateRef = useRef(new GenerationGate());
  const loadingHistoryRef = useRef(false);
  const liveBufferRef = useRef<InstrumentBar[]>([]);
  const streamKeyRef = useRef<{ id: string; interval: WsInterval } | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(DOCK_STORAGE_KEY, String(dockOpen));
    } catch {
      /* bỏ qua nếu storage bị chặn */
    }
  }, [dockOpen]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setUtcClock(`${new Date().toISOString().slice(11, 19)} UTC`);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (rootRef.current) syncPills(rootRef.current);
  }, [interval, rangePreset, dockTab, dockOpen]);

  // Tải cảnh báo giá và lịch kinh tế cho cột phải
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      listPriceAlerts("active", controller.signal).catch(() => [] as PriceAlert[]),
      getAlertLog(controller.signal).catch(() => [] as PriceAlert[]),
      getEconomicEvents(1, controller.signal).catch(() => ({ items: [] as EconomicEvent[] })),
    ]).then(([activeRes, logRes, evRes]) => {
      if (controller.signal.aborted) return;
      setAlerts(activeRes);
      setAlertLog(logRes);
      setEvents(evRes.items ?? []);
    });
    return () => controller.abort();
  }, [userId]);

  // Tải lịch sử nến theo (activeInstrument.id, interval, candleLimit)
  useEffect(() => {
    if (!activeInstrument) {
      setBars([]);
      setSeriesSource(null);
      onSeriesSourceChange(null);
      setCandlesLoading(false);
      setCandlesError(instrumentsError);
      return;
    }

    const token = gateRef.current.open();
    const key = { id: String(activeInstrument.id), interval };
    streamKeyRef.current = key;
    loadingHistoryRef.current = true;
    liveBufferRef.current = [];

    const controller = new AbortController();
    setCandlesLoading(true);
    setCandlesError(false);

    getInstrumentCandles(key.id, interval, candleLimit, controller.signal)
      .then((res) => {
        if (controller.signal.aborted || !gateRef.current.isCurrent(token)) return;
        loadingHistoryRef.current = false;
        const buffered = liveBufferRef.current;
        liveBufferRef.current = [];
        const rawBars = Array.isArray(res?.bars) ? res.bars : [];
        const merged = buffered.length > 0 ? mergeHistory(rawBars, buffered) : rawBars;
        setBars(merged);
        setSeriesSource(res?.source ?? null);
        onSeriesSourceChange(res?.source ?? null);
        setCandlesLoading(false);
        setCandlesError(false);
      })
      .catch(() => {
        if (controller.signal.aborted || !gateRef.current.isCurrent(token)) return;
        loadingHistoryRef.current = false;
        liveBufferRef.current = [];
        setLastAttemptUtc(`${new Date().toISOString().slice(11, 19)} UTC`);
        setCandlesLoading(false);
        setCandlesError(true);
      });

    return () => {
      controller.abort();
    };
  }, [activeInstrument?.id, interval, candleLimit, retryTick, instrumentsError, onSeriesSourceChange]);

  // Nhận nến SSE từ shell
  useEffect(() => {
    if (!latestBarEvent || !activeInstrument) return;
    const key = { id: String(activeInstrument.id), interval };
    if (!keyMatches(latestBarEvent, key)) return;
    if (seriesSource && latestBarEvent.source !== seriesSource) return;

    const incomingBar: InstrumentBar = {
      open_time: latestBarEvent.open_time,
      open: latestBarEvent.open,
      high: latestBarEvent.high,
      low: latestBarEvent.low,
      close: latestBarEvent.close,
      volume: latestBarEvent.volume,
      source: latestBarEvent.source,
    };

    if (loadingHistoryRef.current) {
      liveBufferRef.current = [...liveBufferRef.current, incomingBar];
      return;
    }
    setBars((prev) => applyBar(prev, latestBarEvent, key));
  }, [latestBarEvent, activeInstrument?.id, interval, seriesSource]);

  const cycleChartType = useCallback(() => {
    setChartType((prev) => (prev === "candle" ? "line" : prev === "line" ? "area" : "candle"));
  }, []);

  const notifyPlanned = useCallback(
    (msg: string) => onToast("Chưa khả dụng ở Task 40", msg),
    [onToast],
  );

  const sym = activeInstrument?.symbol ?? "—";
  const priceDigits = activeInstrument?.price_decimals ?? 2;
  const sourceText = formatSourceText(seriesSource);

  let chartArea: React.ReactNode;
  if (candlesLoading && bars.length === 0) {
    chartArea = (
      <div className="chart-wrap" aria-busy="true">
        <div className="sk" style={{ position: "absolute", inset: "16px 80px 16px 16px" }} />
      </div>
    );
  } else if (candlesError && bars.length === 0) {
    chartArea = (
      <div className="chart-wrap" style={{ cursor: "default" }}>
        <div className="state error" role="alert" style={{ height: "100%" }}>
          <div className="ic">
            <Icon name="alert" size={24} />
          </div>
          <h3>Mất kết nối nguồn giá</h3>
          <p>Nến đã tải vẫn được giữ. Hệ thống đang thử nối lại mỗi 5 giây.</p>
          <button
            type="button"
            className="btn"
            onClick={() => setRetryTick((t) => t + 1)}
          >
            <Icon name="refresh" size={16} />
            Thử lại ngay
          </button>
          {lastAttemptUtc ? <span className="rid">Lần thử cuối {lastAttemptUtc}</span> : null}
        </div>
      </div>
    );
  } else if (bars.length === 0) {
    chartArea = (
      <div className="chart-wrap" style={{ cursor: "default" }}>
        <div className="state" style={{ height: "100%" }}>
          <div className="ic">
            <Icon name="candle" size={24} />
          </div>
          <h3>Chưa có nến cho {sym}</h3>
          <p>Nguồn giá chưa gửi dữ liệu cho khung {interval}. Thử khung lớn hơn hoặc chọn mã khác.</p>
          {activeInstrument ? (
            <button
              type="button"
              className="btn"
              onClick={() => {
                setCandleLimit(DEFAULT_CANDLE_LIMIT);
                onSelectInstrument(activeInstrument.symbol, "1h");
              }}
            >
              Xem khung 1 giờ
            </button>
          ) : null}
        </div>
      </div>
    );
  } else {
    chartArea = (
      <ChartCanvas
        symbol={sym}
        interval={interval}
        sourceLabel={sourceText}
        priceDigits={priceDigits}
        bars={bars}
        chartType={chartType}
        seriesKey={`${activeInstrument?.id ?? "none"}::${interval}`}
      />
    );
  }

  return (
    <div ref={rootRef} className="ws">
      <div className="ws-tools" role="toolbar" aria-label="Công cụ vẽ" aria-orientation="vertical">
        <button type="button" className="tool" aria-pressed="true" aria-label="Con trỏ">
          <Icon name="cursor" />
        </button>
        {(
          [
            ["Đường", "line"],
            ["Fibonacci và Gann", "fib"],
            ["Hình học", "shape"],
          ] as const
        ).map(([label, icon]) => (
          <button
            key={label}
            type="button"
            className="tool"
            aria-haspopup="menu"
            aria-label={label}
            aria-pressed="false"
            onClick={() => notifyPlanned("Công cụ vẽ sẽ hoàn thiện ở Task 45–46.")}
          >
            <Icon name={icon} />
            <span className="corner" />
          </button>
        ))}
        <div className="rail-sep" style={{ width: 22 }} />
        <button
          type="button"
          className="tool"
          aria-label="Lớp price action tự phát hiện"
          onClick={() => notifyPlanned("Lớp price action sẽ hoàn thiện ở Task 46.")}
        >
          <Icon name="pa" />
        </button>
        <button
          type="button"
          className="tool"
          aria-label="Xóa nét vẽ đang chọn"
          onClick={() => notifyPlanned("Công cụ vẽ sẽ hoàn thiện ở Task 45–46.")}
        >
          <Icon name="eraser" />
        </button>
        <button
          type="button"
          className="tool"
          aria-label="Khóa nét vẽ"
          onClick={() => notifyPlanned("Công cụ vẽ sẽ hoàn thiện ở Task 45–46.")}
        >
          <Icon name="lock" />
        </button>
        <button
          type="button"
          className="tool"
          aria-label="Ẩn tất cả nét vẽ"
          onClick={() => notifyPlanned("Công cụ vẽ sẽ hoàn thiện ở Task 45–46.")}
        >
          <Icon name="eye" />
        </button>
      </div>

      <div className="ws-center">
        <div className="ws-bar">
          <button
            type="button"
            className="symbtn"
            id="symBtn"
            aria-label={`Đổi mã, đang xem ${sym}`}
            onClick={onOpenPalette}
          >
            <span
              className="badge-ic"
              style={{ background: "var(--up-bg)", color: "var(--up)", width: 22, height: 22, fontSize: 9 }}
            >
              {sym.slice(0, 2)}
            </span>
            {sym}
            <Icon name="search" size={14} />
          </button>

          <div className="seg" role="group" aria-label="Khung giờ">
            {INTERVAL_BUTTONS.map((btn) => (
              <button
                key={btn.id}
                type="button"
                aria-pressed={interval === btn.id}
                onClick={() => {
                  if (activeInstrument) {
                    setCandleLimit(DEFAULT_CANDLE_LIMIT);
                    onSelectInstrument(activeInstrument.symbol, btn.id);
                  }
                }}
              >
                {btn.label}
              </button>
            ))}
          </div>

          <div className="vsep" />

          <button
            type="button"
            className="btn sm ghost"
            aria-label={CHART_TYPE_META[chartType].aria}
            onClick={cycleChartType}
          >
            <Icon name="candle" size={16} />
            {CHART_TYPE_META[chartType].label}
          </button>

          <button
            type="button"
            className="btn sm ghost"
            aria-haspopup="menu"
            onClick={() => notifyPlanned("Chỉ báo kỹ thuật sẽ hoàn thiện ở Task 42.")}
          >
            <Icon name="ind" size={16} />
            Chỉ báo
            <span className="count-badge num">0</span>
          </button>

          <button
            type="button"
            className="btn sm ghost"
            onClick={() => {
              setDockTab("ed");
              setDockOpen(true);
            }}
          >
            <Icon name="text" size={16} />
            Script
          </button>

          <button
            type="button"
            className="btn sm ghost"
            aria-pressed="false"
            onClick={() => notifyPlanned("Replay sẽ hoàn thiện ở Task 45.")}
          >
            <Icon name="refresh" size={16} />
            Replay
          </button>

          <button
            type="button"
            className="btn sm ghost"
            onClick={() => {
              onNavigate(
                "phan-tich",
                selectedPortfolioId ? { p: selectedPortfolioId } : undefined,
              );
            }}
          >
            <Icon name="file" size={16} />
            Phân tích chi tiết
          </button>

          <div className="grow" />

          <span className="chip">{sourceText}</span>

          <button
            type="button"
            className="btn sm"
            onClick={() => notifyPlanned("Đặt cảnh báo tại biểu đồ sẽ hoàn thiện ở Task 41.")}
          >
            <Icon name="bell" size={15} />
            Đặt cảnh báo
            <kbd style={{ marginLeft: 2 }}>Alt A</kbd>
          </button>
        </div>

        {chartArea}

        <section className="dock" data-open={dockOpen} aria-label="Script và kiểm thử">
          <div className="dock-h">
            <div className="tabs" role="tablist" aria-label="Bảng dưới biểu đồ">
              <button
                type="button"
                role="tab"
                aria-selected={dockTab === "ed"}
                onClick={() => {
                  setDockTab("ed");
                  setDockOpen(true);
                }}
              >
                <Icon name="text" size={14} /> Trình soạn script
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={dockTab === "bt"}
                onClick={() => {
                  setDockTab("bt");
                  setDockOpen(true);
                }}
              >
                <Icon name="ind" size={14} /> Kiểm thử chiến lược
              </button>
              <i className="tab-ind" aria-hidden="true" />
            </div>
            <span className="grow" />
            <button
              type="button"
              className="icon-btn"
              aria-expanded={dockOpen}
              aria-label="Thu gọn hoặc mở bảng dưới"
              onClick={() => setDockOpen((prev) => !prev)}
            >
              <Icon name="chev" size={16} />
            </button>
          </div>
          <div className="dock-b">
            <p className="mut" style={{ padding: 12, margin: 0, fontSize: 13 }}>
              Trình soạn script và kiểm thử chiến lược sẽ hoàn thiện ở Task 43–44.
            </p>
          </div>
        </section>

        <div className="ranges" role="group" aria-label="Khoảng thời gian">
          {RANGE_BUTTONS.map((btn) => (
            <button
              key={btn.id}
              type="button"
              aria-pressed={rangePreset === btn.id}
              onClick={() => {
                setRangePreset(btn.id);
                if (activeInstrument) {
                  const preset = RANGE_PRESETS[btn.id];
                  setCandleLimit(preset.bars(new Date()));
                  onSelectInstrument(activeInstrument.symbol, preset.interval);
                }
              }}
            >
              {btn.label}
            </button>
          ))}
          <div className="grow" />
          <span className="num mut" style={{ fontSize: 12 }} id="clock">
            {utcClock}
          </span>
        </div>
      </div>

      <SidePanel
        instruments={instruments}
        selectedSymbol={activeInstrument?.symbol ?? null}
        alerts={alerts}
        alertLog={alertLog}
        events={events}
        onSelectSymbol={(nextSym) => {
          setCandleLimit(DEFAULT_CANDLE_LIMIT);
          onSelectInstrument(nextSym, interval);
        }}
        onToggleFlag={onToggleFlag}
        onPlannedFeature={notifyPlanned}
      />
    </div>
  );
}
