import type { EconomicEvent } from "../../api/market";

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
