import type { EconomicEvent } from "../../api/market";
import { calendarActualText } from "../../v2/workspace/workspace-model";
import { EventRow } from "../components/EventRow";

export interface CalendarPanelProps {
  events: EconomicEvent[];
  loading: boolean;
  error: boolean;
  onRetry: () => void;
}

export function CalendarPanel({ events, loading, error, onRetry }: CalendarPanelProps) {
  return (
    <div className="scroll" style={{ flex: 1 }}>
      {loading && events.length === 0 ? (
        <p className="mut" style={{ padding: 16, margin: 0, fontSize: 13 }}>
          Đang tải lịch kinh tế…
        </p>
      ) : error ? (
        <div style={{ padding: 16, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <span className="mut" style={{ fontSize: 12.5, color: "var(--dn)" }}>Không tải được lịch kinh tế.</span>
          <button type="button" className="btn sm ghost" aria-label="Thử lại lịch kinh tế" onClick={onRetry}>
            Thử lại
          </button>
        </div>
      ) : events.length === 0 ? (
        <p className="mut" style={{ padding: 16, margin: 0, fontSize: 13 }}>
          Không có sự kiện kinh tế hôm nay.
        </p>
      ) : (
        events.map((ev) => (
          <EventRow
            key={ev.id}
            event={{
              ...ev,
              actual: calendarActualText(ev) === "—" ? null : ev.actual,
            }}
          />
        ))
      )}
    </div>
  );
}
