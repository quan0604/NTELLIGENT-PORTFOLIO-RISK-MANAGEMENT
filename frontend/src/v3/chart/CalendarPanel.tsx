import { useEffect, useState } from "react";
import type { EconomicEvent } from "../../api/market";
import { calendarActualText } from "../../v2/workspace/workspace-model";
import { EventRow } from "../components/EventRow";

export interface CalendarPanelProps {
  events: EconomicEvent[];
  loading: boolean;
  error: boolean;
  freshness?: string | null;
  unverified?: boolean;
  onRetry: () => void;
}

export function CalendarPanel({ events, loading, error, freshness, unverified, onRetry }: CalendarPanelProps) {
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [showLevel2, setShowLevel2] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 1_000);
    return () => window.clearInterval(timer);
  }, []);

  const minImp = showLevel2 ? 2 : 3;
  const filtered = events.filter((ev) => ev.importance >= minImp);

  return (
    <div className="scroll" style={{ flex: 1 }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 8,
          padding: "8px 14px",
          borderBottom: "1px solid var(--line)",
        }}
      >
        <span className="mut" style={{ fontSize: 11.5 }}>
          {showLevel2 ? "Mức quan trọng 2–3" : "Mặc định: Mức quan trọng 3"}
        </span>
        <button
          type="button"
          className="btn sm ghost"
          aria-pressed={showLevel2}
          onClick={() => setShowLevel2((prev) => !prev)}
        >
          {showLevel2 ? "Chỉ mức 3" : "Xem mức 2"}
        </button>
      </div>
      {freshness && <p className="mut" style={{ margin: "8px 14px" }}>{freshness}</p>}
      {loading && events.length === 0 && (
        <p className="mut" style={{ padding: 16, margin: 0, fontSize: 13 }}>
          Đang tải lịch kinh tế…
        </p>
      )}
      {error && (
        <div style={{ padding: 16, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <span className="mut" style={{ fontSize: 12.5, color: "var(--dn)" }}>Không tải được lịch kinh tế.</span>
          <button type="button" className="btn sm ghost" aria-label="Thử lại lịch kinh tế" onClick={onRetry}>
            Thử lại
          </button>
        </div>
      )}
      {!error && !loading && !unverified && filtered.length === 0 && (
        <p className="mut" style={{ padding: 16, margin: 0, fontSize: 13 }}>
          {events.length > 0 ? "Không có sự kiện mức 3 hôm nay." : "Không có sự kiện kinh tế hôm nay."}
        </p>
      )}
      {filtered.map((ev) => (
          <EventRow
            key={ev.id}
            nowMs={nowMs}
            event={{
              ...ev,
              actual: ev.status === "released" ? ev.actual : (calendarActualText(ev) === "—" ? null : ev.actual),
            }}
          />
        ))}
    </div>
  );
}
