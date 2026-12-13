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
  canResync,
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
  if (source === null || source === "") return "Chưa rõ nguồn";
  if (source === "simulated") return "Mô phỏng";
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
  subscribeBarEvents: (listener: (bar: BarEvent) => void) => () => void;
  subscribeReopened: (listener: () => void) => () => void;
  onSelectInstrument: (symbol: string, interval: WsInterval) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
  onOpenPalette: () => void;
  onNavigate: (id: RouteId, params?: RouteParams) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  onSeriesSourceChange: (source: string | null) => void;
}

interface SideSectionState<T> {
  userId: string | null;
  loading: boolean;
  error: boolean;
  items: T[];
}

export function WorkspacePage({
  userId,
  instruments,
  instrumentsError,
  selectedInstrument,
  interval,
  selectedPortfolioId,
  subscribeBarEvents,
  subscribeReopened,
  onSelectInstrument,
  onToggleFlag,
  onOpenPalette,
  onNavigate,
  onToast,
  onSeriesSourceChange,
}: WorkspacePageProps) {
  const activeInstrument = selectedInstrument ?? instruments[0] ?? null;
  const selectionKey = activeInstrument
    ? `${userId ?? "anon"}::${activeInstrument.id}::${interval}`
    : null;

  const [chartState, setChartState] = useState<{
    key: string | null;
    bars: InstrumentBar[];
    source: string | null;
  }>({ key: null, bars: [], source: null });
  const [requestStatus, setRequestStatus] = useState<{
    key: string | null;
    loading: boolean;
    error: boolean;
  }>({ key: null, loading: Boolean(activeInstrument), error: false });
  const [lastAttemptUtc, setLastAttemptUtc] = useState<string>("");
  const [retryTick, setRetryTick] = useState(0);

  const [chartType, setChartType] = useState<ChartType>("candle");
  const [rangePreset, setRangePreset] = useState<RangePreset>("1D");
  const [candleLimit, setCandleLimit] = useState<number>(DEFAULT_CANDLE_LIMIT);
  const [dockOpen, setDockOpen] = useState<boolean>(loadDockOpen);
  const [dockTab, setDockTab] = useState<"ed" | "bt">("ed");
  const [utcClock, setUtcClock] = useState<string>(() => `${new Date().toISOString().slice(11, 19)} UTC`);

  const [alertsState, setAlertsState] = useState<SideSectionState<PriceAlert>>({ userId, loading: true, error: false, items: [] });
  const [alertLogState, setAlertLogState] = useState<SideSectionState<PriceAlert>>({ userId, loading: true, error: false, items: [] });
  const [eventsState, setEventsState] = useState<SideSectionState<EconomicEvent>>({ userId, loading: true, error: false, items: [] });
  const [alertsRetry, setAlertsRetry] = useState(0);
  const [alertLogRetry, setAlertLogRetry] = useState(0);
  const [eventsRetry, setEventsRetry] = useState(0);

  const rootRef = useRef<HTMLDivElement>(null);
  const gateRef = useRef(new GenerationGate());
  const loadingHistoryRef = useRef(false);
  const liveBufferRef = useRef<{ key: string; bar: InstrumentBar }[]>([]);
  const lastResyncAtRef = useRef<number | null>(null);
  const activeSelectionRef = useRef<{
    key: string | null;
    id: string;
    interval: WsInterval;
    source: string | null;
  } | null>(null);

  const isCurrentChart = chartState.key === selectionKey;
  const bars = isCurrentChart ? chartState.bars : [];
  const seriesSource = isCurrentChart ? chartState.source : null;
  const candlesLoading = activeInstrument
    ? (requestStatus.key !== selectionKey || requestStatus.loading)
    : false;
  const candlesError = activeInstrument
    ? (requestStatus.key === selectionKey ? requestStatus.error : false)
    : instrumentsError;

  activeSelectionRef.current = activeInstrument && selectionKey
    ? { key: selectionKey, id: String(activeInstrument.id), interval, source: seriesSource }
    : null;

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

  // Tải cảnh báo giá, nhật ký và lịch kinh tế cho cột phải độc lập theo phiên userId
  useEffect(() => {
    const controller = new AbortController();
    setAlertsState((prev) => ({
      userId,
      loading: true,
      error: false,
      items: prev.userId === userId ? prev.items : [],
    }));
    listPriceAlerts("active", controller.signal)
      .then((items) => {
        if (!controller.signal.aborted) setAlertsState({ userId, loading: false, error: false, items });
      })
      .catch(() => {
        if (!controller.signal.aborted) setAlertsState((prev) => ({ userId, loading: false, error: true, items: prev.userId === userId ? prev.items : [] }));
      });
    return () => controller.abort();
  }, [userId, alertsRetry]);

  useEffect(() => {
    const controller = new AbortController();
    setAlertLogState((prev) => ({
      userId,
      loading: true,
      error: false,
      items: prev.userId === userId ? prev.items : [],
    }));
    getAlertLog(controller.signal)
      .then((items) => {
        if (!controller.signal.aborted) setAlertLogState({ userId, loading: false, error: false, items });
      })
      .catch(() => {
        if (!controller.signal.aborted) setAlertLogState((prev) => ({ userId, loading: false, error: true, items: prev.userId === userId ? prev.items : [] }));
      });
    return () => controller.abort();
  }, [userId, alertLogRetry]);

  useEffect(() => {
    const controller = new AbortController();
    setEventsState((prev) => ({
      userId,
      loading: true,
      error: false,
      items: prev.userId === userId ? prev.items : [],
    }));
    getEconomicEvents(1, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setEventsState({ userId, loading: false, error: false, items: res.items ?? [] });
      })
      .catch(() => {
        if (!controller.signal.aborted) setEventsState((prev) => ({ userId, loading: false, error: true, items: prev.userId === userId ? prev.items : [] }));
      });
    return () => controller.abort();
  }, [userId, eventsRetry]);

  // Tải lịch sử nến theo khóa (userId, activeInstrument.id, interval)
  useEffect(() => {
    if (!activeInstrument || !selectionKey) {
      gateRef.current.open();
      loadingHistoryRef.current = false;
      liveBufferRef.current = [];
      setChartState({ key: null, bars: [], source: null });
      setRequestStatus({ key: null, loading: false, error: instrumentsError });
      onSeriesSourceChange(null);
      return;
    }

    const token = gateRef.current.open();
    const key = { id: String(activeInstrument.id), interval };
    loadingHistoryRef.current = true;
    liveBufferRef.current = [];

    const controller = new AbortController();
    setRequestStatus({ key: selectionKey, loading: true, error: false });
    onSeriesSourceChange(null);

    getInstrumentCandles(key.id, interval, candleLimit, controller.signal)
      .then((res) => {
        if (controller.signal.aborted || !gateRef.current.isCurrent(token)) return;
        loadingHistoryRef.current = false;
        const actualSource = res?.source ?? null;
        // Khi source === null từ API, không trộn các nến SSE mang nhãn nguồn khác vào chuỗi không xác định nguồn.
        const buffered = actualSource === null
          ? []
          : liveBufferRef.current
              .filter((item) => item.key === selectionKey && item.bar.source === actualSource)
              .map((item) => item.bar);
        liveBufferRef.current = [];
        const rawBars = Array.isArray(res?.bars) ? res.bars : [];
        const merged = buffered.length > 0 ? mergeHistory(rawBars, buffered) : rawBars;
        setChartState({ key: selectionKey, bars: merged, source: actualSource });
        setRequestStatus({ key: selectionKey, loading: false, error: false });
        onSeriesSourceChange(actualSource);
      })
      .catch(() => {
        if (controller.signal.aborted || !gateRef.current.isCurrent(token)) return;
        loadingHistoryRef.current = false;
        liveBufferRef.current = [];
        setLastAttemptUtc(`${new Date().toISOString().slice(11, 19)} UTC`);
        setChartState((prev) => (prev.key === selectionKey ? prev : { key: selectionKey, bars: [], source: null }));
        setRequestStatus({ key: selectionKey, loading: false, error: true });
      });

    return () => {
      controller.abort();
      loadingHistoryRef.current = false;
      liveBufferRef.current = [];
    };
  }, [userId, activeInstrument?.id, interval, selectionKey, candleLimit, retryTick, instrumentsError, onSeriesSourceChange]);

  // Đăng ký luồng nến SSE trực tiếp qua callback để không mất sự kiện liên tiếp khi React batch state
  useEffect(() => {
    return subscribeBarEvents((incoming) => {
      const sel = activeSelectionRef.current;
      if (!sel || !sel.key) return;
      if (!keyMatches(incoming, { id: sel.id, interval: sel.interval })) return;

      const incomingBar: InstrumentBar = {
        open_time: incoming.open_time,
        open: incoming.open,
        high: incoming.high,
        low: incoming.low,
        close: incoming.close,
        volume: incoming.volume,
        source: incoming.source,
      };

      if (loadingHistoryRef.current) {
        liveBufferRef.current = [...liveBufferRef.current, { key: sel.key, bar: incomingBar }];
        return;
      }

      if (sel.source === null || incoming.source !== sel.source) return;

      setChartState((prev) => {
        if (prev.key !== sel.key) return prev;
        return {
          ...prev,
          bars: applyBar(prev.bars, incoming, { id: sel.id, interval: sel.interval }),
        };
      });
    });
  }, [subscribeBarEvents]);

  // Đồng bộ lại lịch sử khi SSE kết nối lại sau khi mất kết nối
  useEffect(() => {
    return subscribeReopened(() => {
      const sel = activeSelectionRef.current;
      if (!sel) return;
      const now = Date.now();
      if (!canResync(lastResyncAtRef.current, now, 5_000)) return;
      lastResyncAtRef.current = now;
      setRetryTick((t) => t + 1);
    });
  }, [subscribeReopened]);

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
          <p>Không thể tải dữ liệu biểu đồ từ nguồn giá. Bấm thử lại để kết nối lại.</p>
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
      <div style={{ position: "relative", flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}>
        {candlesError ? (
          <div
            role="alert"
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
              padding: "6px 12px",
              background: "var(--s2)",
              borderBottom: "1px solid var(--dn)",
              fontSize: 12.5,
              color: "var(--dn)",
            }}
          >
            <span>Mất kết nối nguồn giá — đang hiển thị nến đã tải gần nhất.</span>
            <button type="button" className="btn sm ghost" onClick={() => setRetryTick((t) => t + 1)}>
              Thử lại ngay
            </button>
          </div>
        ) : null}
        <ChartCanvas
          symbol={sym}
          interval={interval}
          sourceLabel={sourceText}
          priceDigits={priceDigits}
          bars={bars}
          chartType={chartType}
          seriesKey={selectionKey ?? "none"}
        />
      </div>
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
        alerts={alertsState.userId === userId ? alertsState.items : []}
        alertsLoading={alertsState.userId !== userId || alertsState.loading}
        alertsError={alertsState.userId === userId && alertsState.error}
        onRetryAlerts={() => setAlertsRetry((t) => t + 1)}
        alertLog={alertLogState.userId === userId ? alertLogState.items : []}
        alertLogLoading={alertLogState.userId !== userId || alertLogState.loading}
        alertLogError={alertLogState.userId === userId && alertLogState.error}
        onRetryAlertLog={() => setAlertLogRetry((t) => t + 1)}
        events={eventsState.userId === userId ? eventsState.items : []}
        eventsLoading={eventsState.userId !== userId || eventsState.loading}
        eventsError={eventsState.userId === userId && eventsState.error}
        onRetryEvents={() => setEventsRetry((t) => t + 1)}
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
