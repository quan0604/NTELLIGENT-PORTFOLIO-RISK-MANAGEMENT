import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  TIMEZONE_PRESETS,
  TIMEZONE_STORAGE_KEY,
  formatAxisTime,
  formatClockWithOffset,
  formatUtcOffsetLabel,
  getActiveTimeZone,
  getDateTimeParts,
  getTimeZonePreference,
  isValidTimeZone,
  resolveTimeZone,
  setTimeZonePreference,
  subscribeTimeZone,
} from "./timezone";

function installMockStorage() {
  const data = new Map<string, string>();
  const mockStorage = {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => {
      data.set(key, String(value));
    },
    removeItem: (key: string) => {
      data.delete(key);
    },
    clear: () => {
      data.clear();
    },
    get length() {
      return data.size;
    },
    key: (index: number) => Array.from(data.keys())[index] ?? null,
  };
  vi.stubGlobal("window", { localStorage: mockStorage });
  return mockStorage;
}

describe("timezone", () => {
  let storage: ReturnType<typeof installMockStorage>;

  beforeEach(() => {
    storage = installMockStorage();
    setTimeZonePreference("auto");
  });

  afterEach(() => {
    storage.clear();
    setTimeZonePreference("auto");
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("validates IANA timezones and falls back to UTC on invalid inputs", () => {
    expect(isValidTimeZone("Asia/Ho_Chi_Minh")).toBe(true);
    expect(isValidTimeZone("UTC")).toBe(true);
    expect(isValidTimeZone("Mars/Olympus")).toBe(false);
    expect(resolveTimeZone("Mars/Olympus")).toBe(resolveTimeZone("auto"));
  });

  it("formats UTC offset labels including zero, positive, negative, DST, and half-hour offsets", () => {
    const winter = new Date(Date.UTC(2026, 0, 15, 12, 0, 0));
    const summer = new Date(Date.UTC(2026, 6, 15, 12, 0, 0));
    expect(formatUtcOffsetLabel("UTC", winter)).toBe("UTC");
    expect(formatUtcOffsetLabel("Asia/Ho_Chi_Minh", winter)).toBe("UTC+7");
    expect(formatUtcOffsetLabel("Asia/Tokyo", winter)).toBe("UTC+9");
    expect(formatUtcOffsetLabel("Asia/Kolkata", winter)).toBe("UTC+5:30");
    expect(formatUtcOffsetLabel("America/New_York", winter)).toBe("UTC-5");
    expect(formatUtcOffsetLabel("America/New_York", summer)).toBe("UTC-4");
  });

  it("formats clock and axis times in the requested timezone", () => {
    const dt = new Date(Date.UTC(2026, 11, 27, 14, 59, 28));
    expect(formatClockWithOffset(dt, "Asia/Ho_Chi_Minh")).toBe("21:59:28 UTC+7");
    expect(formatClockWithOffset(dt, "UTC")).toBe("14:59:28 UTC");
    expect(formatAxisTime(dt.getTime(), false, "Asia/Ho_Chi_Minh")).toBe("21:59");
    expect(formatAxisTime(dt.getTime(), false, "UTC")).toBe("14:59");
    expect(formatAxisTime(Date.UTC(2026, 11, 27, 18, 0, 0), true, "Asia/Ho_Chi_Minh")).toBe("28/12");
  });

  it("extracts calendar parts accurately across midnight boundary", () => {
    const parts = getDateTimeParts(Date.UTC(2026, 11, 27, 18, 5, 9), "Asia/Ho_Chi_Minh");
    expect(parts).toEqual({
      year: 2026,
      month: 12,
      day: 28,
      weekday: 1,
      hour: 1,
      minute: 5,
      second: 9,
    });
  });

  it("persists preference in localStorage, recovers from corrupted/throwing storage, and notifies subscribers", () => {
    const spy = vi.fn();
    const unsub = subscribeTimeZone(spy);
    setTimeZonePreference("Asia/Tokyo");
    expect(getTimeZonePreference()).toBe("Asia/Tokyo");
    expect(storage.getItem(TIMEZONE_STORAGE_KEY)).toBe("Asia/Tokyo");
    expect(spy).toHaveBeenCalledTimes(1);
    unsub();

    storage.setItem(TIMEZONE_STORAGE_KEY, "Invalid/Zone");
    expect(getTimeZonePreference()).toBe("auto");

    vi.spyOn(storage, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(getTimeZonePreference()).toBe("auto");
    expect(TIMEZONE_PRESETS).toHaveLength(6);
  });

  it("keeps selected timezone in memory when setItem throws (empty and pre-populated storage) and clears fallback after recovery", () => {
    const spy = vi.fn();
    const unsub = subscribeTimeZone(spy);

    const setItemSpy = vi.spyOn(storage, "setItem").mockImplementation(() => {
      throw new DOMException("quota exceeded", "QuotaExceededError");
    });

    // Empty storage + setItem failure
    setTimeZonePreference("Asia/Tokyo");
    expect(getTimeZonePreference()).toBe("Asia/Tokyo");
    expect(getActiveTimeZone()).toBe("Asia/Tokyo");
    expect(spy).toHaveBeenCalledTimes(1);

    // Pre-populated storage with older value + setItem failure
    setItemSpy.mockRestore();
    storage.setItem(TIMEZONE_STORAGE_KEY, "UTC");
    const setItemSpy2 = vi.spyOn(storage, "setItem").mockImplementation(() => {
      throw new DOMException("quota exceeded", "QuotaExceededError");
    });
    setTimeZonePreference("Asia/Tokyo");
    expect(getTimeZonePreference()).toBe("Asia/Tokyo");
    expect(getActiveTimeZone()).toBe("Asia/Tokyo");
    expect(spy).toHaveBeenCalledTimes(2);

    // Storage recovers: write succeeds, clears unsaved fallback, external invalid value reverts to "auto"
    setItemSpy2.mockRestore();
    setTimeZonePreference("Europe/London");
    expect(getTimeZonePreference()).toBe("Europe/London");
    expect(storage.getItem(TIMEZONE_STORAGE_KEY)).toBe("Europe/London");
    storage.setItem(TIMEZONE_STORAGE_KEY, "Invalid/Zone");
    expect(getTimeZonePreference()).toBe("auto");

    unsub();
  });
});
