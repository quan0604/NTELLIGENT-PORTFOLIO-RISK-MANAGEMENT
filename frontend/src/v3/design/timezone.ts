import { useSyncExternalStore } from "react";

export const TIMEZONE_STORAGE_KEY = "iprm.v3.timezone";

export type TimeZonePreference =
  | "auto"
  | "UTC"
  | "Asia/Ho_Chi_Minh"
  | "Asia/Tokyo"
  | "Europe/London"
  | "America/New_York";

export interface TimeZonePreset {
  id: TimeZonePreference;
  label: string;
  iana?: string;
}

export const TIMEZONE_PRESETS: readonly TimeZonePreset[] = [
  { id: "auto", label: "Tự động theo máy" },
  { id: "UTC", label: "UTC", iana: "UTC" },
  { id: "Asia/Ho_Chi_Minh", label: "TP. Hồ Chí Minh", iana: "Asia/Ho_Chi_Minh" },
  { id: "Asia/Tokyo", label: "Tokyo", iana: "Asia/Tokyo" },
  { id: "Europe/London", label: "London", iana: "Europe/London" },
  { id: "America/New_York", label: "New York", iana: "America/New_York" },
];

export interface DateTimeParts {
  year: number;
  month: number;
  day: number;
  weekday: number;
  hour: number;
  minute: number;
  second: number;
}

const VALID_PREFS = new Set<string>(TIMEZONE_PRESETS.map((p) => p.id));
const WEEKDAY_MAP: Record<string, number> = {
  Sun: 0,
  Mon: 1,
  Tue: 2,
  Wed: 3,
  Thu: 4,
  Fri: 5,
  Sat: 6,
};

const listeners = new Set<() => void>();
let memoryPreference: TimeZonePreference = "auto";
let unsavedMemoryPreference: TimeZonePreference | null = null;
const partsFormatterCache = new Map<string, Intl.DateTimeFormat>();
const validTimeZoneCache = new Map<string, boolean>();

function getPartsFormatter(timeZone: string): Intl.DateTimeFormat {
  let fmt = partsFormatterCache.get(timeZone);
  if (!fmt) {
    fmt = new Intl.DateTimeFormat("en-US", {
      timeZone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    });
    partsFormatterCache.set(timeZone, fmt);
  }
  return fmt;
}

function pad2(n: number): string {
  return String(Math.trunc(n)).padStart(2, "0");
}

function getSafeStorage(): Storage | null {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      return window.localStorage;
    }
    if (typeof globalThis !== "undefined" && "localStorage" in globalThis && globalThis.localStorage) {
      return globalThis.localStorage;
    }
  } catch {
    return null;
  }
  return null;
}

export function isValidTimeZone(tz: string): boolean {
  if (!tz || typeof tz !== "string") return false;
  const cached = validTimeZoneCache.get(tz);
  if (cached !== undefined) return cached;
  try {
    getPartsFormatter(tz);
    validTimeZoneCache.set(tz, true);
    return true;
  } catch {
    validTimeZoneCache.set(tz, false);
    return false;
  }
}

export function getBrowserTimeZone(): string {
  try {
    const detected = Intl.DateTimeFormat().resolvedOptions().timeZone;
    return isValidTimeZone(detected) ? detected : "UTC";
  } catch {
    return "UTC";
  }
}

export function resolveTimeZone(pref?: string): string {
  if (!pref || pref === "auto") return getBrowserTimeZone();
  return isValidTimeZone(pref) ? pref : getBrowserTimeZone();
}

export function getDateTimeParts(timestampMs: number, timeZone: string): DateTimeParts | null {
  if (!Number.isFinite(timestampMs)) return null;
  const tz = isValidTimeZone(timeZone) ? timeZone : "UTC";
  try {
    const parts = getPartsFormatter(tz).formatToParts(new Date(timestampMs));

    const map: Record<string, string> = {};
    for (const part of parts) {
      if (part.type !== "literal") map[part.type] = part.value;
    }

    const year = Number(map.year);
    const month = Number(map.month);
    const day = Number(map.day);
    const rawHour = Number(map.hour);
    const hour = rawHour === 24 ? 0 : rawHour;
    const minute = Number(map.minute);
    const second = Number(map.second);
    const weekday = WEEKDAY_MAP[map.weekday ?? ""] ?? 0;

    if (![year, month, day, hour, minute, second].every(Number.isFinite)) {
      return null;
    }
    return { year, month, day, weekday, hour, minute, second };
  } catch {
    return null;
  }
}

export function formatUtcOffsetLabel(timeZone: string, date: Date = new Date()): string {
  const tz = isValidTimeZone(timeZone) ? timeZone : "UTC";
  const parts = getDateTimeParts(date.getTime(), tz);
  if (!parts) return "UTC";
  const wallUtcMs = Date.UTC(
    parts.year,
    parts.month - 1,
    parts.day,
    parts.hour,
    parts.minute,
    parts.second,
  );
  const offsetMinutes = Math.round((wallUtcMs - date.getTime()) / 60_000);
  if (offsetMinutes === 0) return "UTC";
  const sign = offsetMinutes > 0 ? "+" : "-";
  const abs = Math.abs(offsetMinutes);
  const hours = Math.floor(abs / 60);
  const mins = abs % 60;
  return mins === 0 ? `UTC${sign}${hours}` : `UTC${sign}${hours}:${pad2(mins)}`;
}

export function formatClockWithOffset(date: Date, timeZone: string): string {
  const tz = isValidTimeZone(timeZone) ? timeZone : "UTC";
  const parts = getDateTimeParts(date.getTime(), tz);
  if (!parts) return "--:--:-- UTC";
  const offsetLabel = formatUtcOffsetLabel(tz, date);
  return `${pad2(parts.hour)}:${pad2(parts.minute)}:${pad2(parts.second)} ${offsetLabel}`;
}

export function formatAxisTime(timestampMs: number, isDaily: boolean, timeZone: string): string {
  const tz = isValidTimeZone(timeZone) ? timeZone : "UTC";
  const parts = getDateTimeParts(timestampMs, tz);
  if (!parts) return "";
  if (isDaily) {
    return `${pad2(parts.day)}/${pad2(parts.month)}`;
  }
  return `${pad2(parts.hour)}:${pad2(parts.minute)}`;
}

export function getTimeZonePreference(): TimeZonePreference {
  if (unsavedMemoryPreference !== null) return unsavedMemoryPreference;
  const storage = getSafeStorage();
  if (!storage) return memoryPreference;
  try {
    const raw = storage.getItem(TIMEZONE_STORAGE_KEY);
    if (!raw) return "auto";
    return VALID_PREFS.has(raw) ? (raw as TimeZonePreference) : "auto";
  } catch {
    return "auto";
  }
}

export function getActiveTimeZone(): string {
  return resolveTimeZone(getTimeZonePreference());
}

export function setTimeZonePreference(pref: TimeZonePreference): void {
  const next: TimeZonePreference = VALID_PREFS.has(pref) ? pref : "auto";
  memoryPreference = next;
  const storage = getSafeStorage();
  if (!storage) {
    unsavedMemoryPreference = next;
  } else {
    try {
      storage.setItem(TIMEZONE_STORAGE_KEY, next);
      unsavedMemoryPreference = null;
    } catch {
      unsavedMemoryPreference = next;
    }
  }
  for (const listener of listeners) {
    listener();
  }
}

export function subscribeTimeZone(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useTimeZone(): {
  preference: TimeZonePreference;
  timeZone: string;
  offsetLabel: string;
  setPreference: (pref: TimeZonePreference) => void;
} {
  const preference = useSyncExternalStore(
    subscribeTimeZone,
    getTimeZonePreference,
    getTimeZonePreference,
  );
  const timeZone = resolveTimeZone(preference);
  const offsetLabel = formatUtcOffsetLabel(timeZone);
  return {
    preference,
    timeZone,
    offsetLabel,
    setPreference: setTimeZonePreference,
  };
}
