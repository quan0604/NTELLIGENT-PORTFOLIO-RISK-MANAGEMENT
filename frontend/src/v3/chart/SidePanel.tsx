import { useEffect, useState } from "react";
import type { EconomicEvent } from "../../api/market";
import type { InstrumentRow, PriceAlert } from "../../api/workspace";
import type { WatchTab } from "../../v2/workspace/workspace-model";
import { Icon } from "../design/icons";
import { AlertsPanel } from "./AlertsPanel";
import { CalendarPanel } from "./CalendarPanel";
import { WatchlistPanel } from "./WatchlistPanel";

type SectionKey = "wl" | "al" | "ev";
type OpenState = Record<SectionKey, boolean>;

const STORAGE_KEY = "v3-ws-side-open";
const DEFAULT_OPEN: OpenState = { wl: true, al: true, ev: true };

function loadOpenState(): OpenState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<OpenState>;
      return {
        wl: parsed.wl !== false,
        al: parsed.al !== false,
        ev: parsed.ev !== false,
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
  onRetryEvents: () => void;
  onSelectSymbol: (symbol: string) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
  onPlannedFeature: (label: string) => void;
}

export function SidePanel({
  instruments,
  selectedSymbol,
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

  return (
    <aside className="ws-side" aria-label="Bảng bên">
      <section
        className="sec"
        data-open={open.wl}
        style={{ flex: open.wl ? 1.4 : "none" }}
      >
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
          <div>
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

      <section
        className="sec"
        data-open={open.al}
        style={{ flex: open.al ? 0.9 : "none" }}
      >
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

      <section
        className="sec"
        data-open={open.ev}
        style={{ flex: open.ev ? 1 : "none" }}
      >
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
              onRetry={onRetryEvents}
            />
          </div>
        </div>
      </section>
    </aside>
  );
}
