import { useEffect, useState } from "react";
import type { EconomicEvent } from "../../api/market";
import type { InstrumentBar, InstrumentRow, PriceAlert, WsInterval } from "../../api/workspace";
import type { ConnectionState, QuoteEvent, StreamStatus } from "../../v2/workspace/live-model";
import type { WatchTab } from "../../v2/workspace/workspace-model";
import { Icon } from "../design/icons";
import type { RouteId, RouteParams } from "../router";
import { AlertsPanel } from "./AlertsPanel";
import { CalendarPanel } from "./CalendarPanel";
import { SymbolInfoPanel } from "./SymbolInfoPanel";
import { WatchlistPanel } from "./WatchlistPanel";

type SectionKey = "wl" | "sym" | "al" | "ev";
type OpenState = Record<SectionKey, boolean>;

const STORAGE_KEY = "v3-ws-side-open";
const DEFAULT_OPEN: OpenState = { wl: true, sym: true, al: false, ev: false };

function loadOpenState(): OpenState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<OpenState>;
      return {
        wl: parsed.wl !== false,
        sym: parsed.sym !== false,
        al: parsed.al === true,
        ev: parsed.ev === true,
      };
    }
  } catch {
    /* bỏ qua nếu storage bị chặn */
  }
  return DEFAULT_OPEN;
}

export interface SidePanelProps {
  instruments: InstrumentRow[];
  selectedSymbol: string | null;
  activeInstrument?: InstrumentRow | null;
  bars?: readonly InstrumentBar[];
  chartInterval?: WsInterval;
  liveQuote?: QuoteEvent | null;
  quoteAt?: number | null;
  seriesSource?: string | null;
  streamStatus?: StreamStatus | string | null;
  connection?: ConnectionState | string;
  onNavigate?: (id: RouteId, params?: RouteParams) => void;
  alerts: PriceAlert[];
  alertsLoading: boolean;
  alertsError: boolean;
  onRetryAlerts: () => void;
  cancellingAlertId?: number | null;
  onCancelAlert?: (alert: PriceAlert) => void;
  onAddAlert?: () => void;
  alertLog: PriceAlert[];
  alertLogLoading: boolean;
  alertLogError: boolean;
  onRetryAlertLog: () => void;
  events: EconomicEvent[];
  eventsLoading: boolean;
  eventsError: boolean;
  eventsFreshness?: string | null;
  eventsUnverified?: boolean;
  onRetryEvents: () => void;
  onSelectSymbol: (symbol: string) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
  onPlannedFeature: (label: string) => void;
}

export function SidePanel({
  instruments,
  selectedSymbol,
  activeInstrument = null,
  bars = [],
  chartInterval = "1h",
  liveQuote = null,
  quoteAt = null,
  seriesSource = null,
  streamStatus = null,
  connection = "open",
  onNavigate,
  alerts,
  alertsLoading,
  alertsError,
  onRetryAlerts,
  cancellingAlertId,
  onCancelAlert,
  onAddAlert,
  alertLog,
  alertLogLoading,
  alertLogError,
  onRetryAlertLog,
  events,
  eventsLoading,
  eventsError,
  eventsFreshness,
  eventsUnverified,
  onRetryEvents,
  onSelectSymbol,
  onToggleFlag,
  onPlannedFeature,
}: SidePanelProps) {
  const [open, setOpen] = useState<OpenState>(loadOpenState);
  const [wlTab, setWlTab] = useState<WatchTab>("all");

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(open));
    } catch {
      /* bỏ qua nếu storage bị chặn */
    }
  }, [open]);

  const toggle = (key: SectionKey) => {
    setOpen((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const resolvedInstrument = activeInstrument ?? instruments.find((i) => i.symbol === selectedSymbol) ?? instruments[0] ?? null;

  return (
    <aside className="ws-side" aria-label="Bảng bên">
      <section className="sec sec-wl" data-open={open.wl} style={{ flex: "none" }}>
        <div className="sec-h">
          <button
            type="button"
            className="sec-toggle"
            data-sec="wl"
            aria-expanded={open.wl}
            onClick={() => toggle("wl")}
          >
            <Icon name="chev" size={14} />
            <h2>Watchlist</h2>
            <span className="count">{instruments.length}</span>
          </button>
          <div className="seg" style={{ marginLeft: "auto" }} role="tablist" aria-label="Lọc watchlist">
            {(
              [
                ["all", "Tất cả"],
                ["gainers", "Tăng"],
                ["losers", "Giảm"],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                role="tab"
                aria-selected={wlTab === k}
                onClick={() => setWlTab(k)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="sec-body">
          <div className="sec-wl-scroll">
            <WatchlistPanel
              instruments={instruments}
              selectedSymbol={selectedSymbol}
              tab={wlTab}
              onSelectSymbol={onSelectSymbol}
              onToggleFlag={onToggleFlag}
            />
          </div>
        </div>
      </section>

      {resolvedInstrument && (
        <section className="sec sec-sym" data-open={open.sym} style={{ flex: "none" }}>
          <div className="sec-h">
            <button
              type="button"
              className="sec-toggle"
              data-sec="sym"
              aria-expanded={open.sym}
              onClick={() => toggle("sym")}
            >
              <Icon name="chev" size={14} />
              <h2>Thông số mã</h2>
              <span className="count">{resolvedInstrument.symbol}</span>
            </button>
          </div>
          <div className="sec-body">
            <div>
              <SymbolInfoPanel
                instrument={resolvedInstrument}
                bars={bars}
                chartInterval={chartInterval}
                liveQuote={liveQuote}
                quoteAt={quoteAt}
                seriesSource={seriesSource}
                streamStatus={streamStatus}
                connection={connection}
                onNavigate={onNavigate}
              />
            </div>
          </div>
        </section>
      )}

      <section className="sec" data-open={open.al} style={{ flex: "none" }}>
        <div className="sec-h">
          <button
            type="button"
            className="sec-toggle"
            data-sec="al"
            aria-expanded={open.al}
            onClick={() => toggle("al")}
          >
            <Icon name="chev" size={14} />
            <h2>Cảnh báo</h2>
            <span className="count">{alerts.length}</span>
          </button>
          <button
            type="button"
            className="btn sm ghost"
            style={{ marginLeft: "auto" }}
            aria-label="Thêm cảnh báo"
            onClick={() => (onAddAlert ? onAddAlert() : onPlannedFeature("Đặt cảnh báo từ bảng biểu đồ sẽ hoàn thiện ở Task 41"))}
          >
            <Icon name="plus" size={15} />
          </button>
        </div>
        <div className="sec-body">
          <div>
            <AlertsPanel
              alerts={alerts}
              alertsLoading={alertsLoading}
              alertsError={alertsError}
              onRetryAlerts={onRetryAlerts}
              cancellingId={cancellingAlertId}
              onCancelAlert={onCancelAlert}
              log={alertLog}
              logLoading={alertLogLoading}
              logError={alertLogError}
              onRetryLog={onRetryAlertLog}
            />
          </div>
        </div>
      </section>

      <section className="sec" data-open={open.ev} style={{ flex: "none" }}>
        <div className="sec-h">
          <button
            type="button"
            className="sec-toggle"
            data-sec="ev"
            aria-expanded={open.ev}
            onClick={() => toggle("ev")}
          >
            <Icon name="chev" size={14} />
            <h2>Lịch kinh tế</h2>
            <span className="count">{events.length}</span>
          </button>
          <span className="chip" style={{ marginLeft: "auto" }}>
            Hôm nay
          </span>
        </div>
        <div className="sec-body">
          <div>
            <CalendarPanel
              events={events}
              loading={eventsLoading}
              error={eventsError}
              freshness={eventsFreshness}
              unverified={eventsUnverified}
              onRetry={onRetryEvents}
            />
          </div>
        </div>
      </section>
    </aside>
  );
}
