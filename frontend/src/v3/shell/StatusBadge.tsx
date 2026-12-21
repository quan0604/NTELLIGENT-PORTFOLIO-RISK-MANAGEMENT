import type { BadgeKind } from "../../v2/workspace/live-model";
import { badgeLabel } from "../../v2/workspace/live-model";

export type FeedBadgeStatus = BadgeKind | "idle";

export function StatusBadge({ status }: { status: FeedBadgeStatus }) {
  const simulated = status === "simulated" || status === "stale" || status === "idle" || status === "market_closed";
  const offline = status === "down" || status === "reconnecting";
  const label = status === "idle" ? "Chọn mã" : badgeLabel(status);
  return <span className={`live${simulated ? " sim" : offline ? " off" : ""}`} role="status"><i aria-hidden="true" />{label}</span>;
}
