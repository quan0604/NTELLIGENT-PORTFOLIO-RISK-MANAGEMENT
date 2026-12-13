import type { EconomicEvent } from "../../api/market";

function formatVnTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "--:--";
  return new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Asia/Ho_Chi_Minh",
  }).format(parsed);
}

export function EventRow({ event }: { event: EconomicEvent }) {
  const imp = Math.max(1, Math.min(3, Math.round(event.importance || 1)));
  const surpriseClass =
    event.surprise === "above" ? "up" : event.surprise === "below" ? "dn" : "";

  return (
    <div className="ev">
      <span className="t">{formatVnTime(event.release_at)}</span>
      <span>
        <b style={{ fontWeight: 500 }}>{event.title}</b>{" "}
        <span className="imp" aria-label={`Mức quan trọng ${imp} trên 3`}>
          {"●".repeat(imp)}
          <span style={{ opacity: 0.25 }}>{"●".repeat(3 - imp)}</span>
        </span>
      </span>
      <div className="vals">
        <div>
          <span>Thực tế</span>
          <b className={`num ${surpriseClass}`}>{event.actual ?? "—"}</b>
        </div>
        <div>
          <span>Dự báo</span>
          <b className="num">{event.forecast ?? "—"}</b>
        </div>
        <div>
          <span>Kỳ trước</span>
          <b className="num tx2">{event.previous ?? "—"}</b>
        </div>
      </div>
    </div>
  );
}
