import type { EconomicCalendar, EconomicEvent } from "../../api/market";

export const ECONOMIC_POLL_NORMAL_MS = 60_000;
export const ECONOMIC_POLL_WINDOW_MS = 5_000;

export function nextEconomicPollMs(events: readonly EconomicEvent[], nowMs: number): number {
  for (const ev of events) {
    if (ev.status === "cancelled") continue;
    const releaseMs = Date.parse(ev.release_at);
    if (Number.isNaN(releaseMs)) continue;
    if (nowMs >= releaseMs - 60_000 && nowMs <= releaseMs + 5 * 60_000) {
      return ECONOMIC_POLL_WINDOW_MS;
    }
  }
  return ECONOMIC_POLL_NORMAL_MS;
}

const syncTime = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  dateStyle: "short",
  timeStyle: "short",
});

export function economicFreshnessLabel(calendar: EconomicCalendar | null): string | null {
  if (calendar?.freshness === "unavailable") return "Chưa xác nhận đồng bộ lịch Mỹ";
  const timestamp = Date.parse(calendar?.last_synced_at ?? "");
  if (!Number.isFinite(timestamp)) return null;
  const time = syncTime.format(timestamp);
  return calendar?.freshness === "stale"
    ? `Nguồn chậm cập nhật. Đồng bộ gần nhất ${time} (giờ VN)`
    : `Đồng bộ ${time} (giờ VN)`;
}

export function economicStatusLabel(event: EconomicEvent): string | null {
  switch (event.status) {
    case "scheduled":
      return "Sắp công bố";
    case "awaiting_release":
      return "Đang chờ số liệu";
    case "released":
      return "Đã công bố";
    case "cancelled":
      return "Đã hủy";
    default:
      return null;
  }
}

export function formatCountdown(releaseAtIso: string, nowMs: number): string | null {
  const releaseMs = Date.parse(releaseAtIso);
  if (Number.isNaN(releaseMs)) return null;
  const remainingSec = Math.floor((releaseMs - nowMs) / 1000);
  if (remainingSec <= 0) return null;
  const hours = Math.floor(remainingSec / 3600);
  const mins = Math.floor((remainingSec % 3600) / 60);
  const secs = remainingSec % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return hours > 0 ? `Còn ${pad(hours)}:${pad(mins)}:${pad(secs)}` : `Còn ${pad(mins)}:${pad(secs)}`;
}

export function safeExternalUrl(raw?: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (trimmed.startsWith("https://") || trimmed.startsWith("http://")) return trimmed;
  return null;
}

const OFFICIAL_AGENCY_HOSTS = [
  "bls.gov",
  "bea.gov",
  "federalreserve.gov",
  "census.gov",
  "treasury.gov",
  "dol.gov",
  "sec.gov",
];

export function economicSourceLabel(raw?: string | null): string | null {
  const safe = safeExternalUrl(raw);
  if (!safe) return null;
  try {
    const host = new URL(safe).hostname.toLowerCase();
    if (
      host.endsWith(".gov") ||
      OFFICIAL_AGENCY_HOSTS.some((h) => host === h || host.endsWith(`.${h}`))
    ) {
      return "Nguồn chính thức";
    }
    if (host === "tradingeconomics.com" || host.endsWith(".tradingeconomics.com")) {
      return "Nguồn Trading Economics";
    }
    return "Nguồn dữ liệu";
  } catch {
    return null;
  }
}
