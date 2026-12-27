import { formatUtcOffsetLabel, getDateTimeParts } from "../design/timezone";

export type ReplaySpeed = 1 | 3 | 10;

export const REPLAY_SPEEDS: readonly ReplaySpeed[] = [1, 3, 10];
export const MIN_REPLAY_START_INDEX = 60;
export const MIN_REPLAY_BARS = MIN_REPLAY_START_INDEX + 2; // 62 nến để [60, n-2] hợp lệ

/** Tính khoảng thời gian giữa các bước phát replay (ms) theo tốc độ. */
export function intervalMs(speed: ReplaySpeed): number {
  return 700 / speed;
}

/** Kẹp chỉ số nến bắt đầu trong [60, n - 2]; trả null nếu thiếu nến (< 62). */
export function clampReplayStartIndex(index: number, totalBars: number): number | null {
  if (!Number.isFinite(index) || !Number.isFinite(totalBars)) return null;
  const maxIndex = Math.floor(totalBars) - 2;
  if (maxIndex < MIN_REPLAY_START_INDEX) return null;
  return Math.max(MIN_REPLAY_START_INDEX, Math.min(maxIndex, Math.round(index)));
}

/** Cắt lát dữ liệu chỉ gồm các nến đã phát để không lộ dữ liệu tương lai. */
export function replaySlice<T>(saved: readonly T[], visibleCount: number): T[] {
  const safeCount = Math.max(0, Math.min(saved.length, Math.floor(visibleCount)));
  return saved.slice(0, safeCount);
}

function pad2(n: number): string {
  return String(Math.trunc(n)).padStart(2, "0");
}

/** Định dạng thời điểm nến hiện tại trong thanh điều khiển replay. */
export function formatReplayUtc(barTimeMs: number, timeZone = "UTC"): string {
  const parts = getDateTimeParts(barTimeMs, timeZone);
  if (!parts) return "";
  const offset = formatUtcOffsetLabel(timeZone, new Date(barTimeMs));
  return `${parts.year}-${pad2(parts.month)}-${pad2(parts.day)} ${pad2(parts.hour)}:${pad2(parts.minute)} ${offset}`;
}

/** Định dạng nhãn xem trước điểm bắt đầu khi rê chuột chọn nến replay. */
export function formatReplayPickTag(barTimeMs: number, timeZone = "UTC"): string {
  const parts = getDateTimeParts(barTimeMs, timeZone);
  if (!parts) return "";
  return `Bắt đầu: ${pad2(parts.month)}-${pad2(parts.day)} ${pad2(parts.hour)}:${pad2(parts.minute)}`;
}

export interface StepReplayDecision {
  advance: boolean;
  stopTimer: boolean;
  notifyEnded: boolean;
}

/** Chỉ cho phép tăng visibleCount khi engine thực sự bước tới một nến mới. */
export function stepReplayAction(
  engineResult: "stepped" | "ended" | "inactive" | undefined,
): StepReplayDecision {
  if (engineResult === "stepped") {
    return { advance: true, stopTimer: false, notifyEnded: false };
  }
  if (engineResult === "ended") {
    return { advance: false, stopTimer: true, notifyEnded: true };
  }
  return { advance: false, stopTimer: true, notifyEnded: false };
}
