import type { EconomicEvent } from "../../api/market";
import { calendarActualText } from "../../v2/workspace/workspace-model";
import { EventRow } from "../components/EventRow";

export interface CalendarPanelProps {
  events: EconomicEvent[];
}

export function CalendarPanel({ events }: CalendarPanelProps) {
  return (
    <div className="scroll" style={{ flex: 1 }}>
      {events.length === 0 ? (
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
