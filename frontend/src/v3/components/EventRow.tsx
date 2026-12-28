import type { EconomicEvent } from "../../api/market";
import { useTimeZone } from "../design/timezone";
import { economicSourceLabel, economicStatusLabel, formatCountdown, safeExternalUrl } from "./economic-model";

function formatEventTime(iso: string, timeZone: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "--:--";
  return new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone,
  }).format(parsed);
}

export function EventRow({ event, nowMs }: { event: EconomicEvent; nowMs?: number }) {
  const { timeZone } = useTimeZone();
  const imp = Math.max(1, Math.min(3, Math.round(event.importance || 1)));
  const surpriseClass =
    event.surprise === "above" ? "up" : event.surprise === "below" ? "dn" : "";
  const statusLabel = economicStatusLabel(event);
  const countdown =
    event.status === "scheduled" && !event.release_time_estimated && typeof nowMs === "number"
      ? formatCountdown(event.release_at, nowMs)
      : null;
  const sourceUrl = safeExternalUrl(event.source_url);
  const sourceLabel = economicSourceLabel(sourceUrl);
  const displayActual = event.released || event.status === "released" ? (event.actual ?? "—") : "—";

  return (
    <div className="ev">
      <span className="t">
        {event.release_time_estimated ? "Dự kiến " : ""}{formatEventTime(event.release_at, timeZone)}
      </span>
      <span>
        <b style={{ fontWeight: 500 }}>{event.title}</b>{" "}
        <span className="imp" aria-label={`Mức quan trọng ${imp} trên 3`}>
          {"●".repeat(imp)}
          <span style={{ opacity: 0.25 }}>{"●".repeat(3 - imp)}</span>
        </span>
        {statusLabel || countdown || sourceUrl ? (
          <div className="mut" style={{ fontSize: 11.5, display: "flex", gap: 6, flexWrap: "wrap", marginTop: 2 }}>
            {statusLabel ? <span>{statusLabel}</span> : null}
            {countdown ? <span className="num">{countdown}</span> : null}
            {sourceUrl && sourceLabel ? (
              <a href={sourceUrl} target="_blank" rel="noopener noreferrer">
                {sourceLabel}
              </a>
            ) : null}
          </div>
        ) : null}
        {event.summary_vi ? (
          <div className="mut" style={{ fontSize: 11.5, marginTop: 2 }}>
            {event.summary_vi}
          </div>
        ) : null}
      </span>
      <div className="vals">
        <div>
          <span>Thực tế</span>
          <b className={`num ${surpriseClass}`}>{displayActual}</b>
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
