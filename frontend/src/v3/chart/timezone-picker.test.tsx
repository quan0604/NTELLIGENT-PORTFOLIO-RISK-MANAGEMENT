import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TimeZoneClockButton } from "./TimeZoneClockButton";
import { TIMEZONE_STORAGE_KEY, getTimeZonePreference, setTimeZonePreference } from "../design/timezone";

function installMockStorage() {
  const data = new Map<string, string>();
  const mockStorage = {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => { data.set(key, String(value)); },
    removeItem: (key: string) => { data.delete(key); },
    clear: () => { data.clear(); },
    get length() { return data.size; },
    key: (index: number) => Array.from(data.keys())[index] ?? null,
  };
  vi.stubGlobal("window", { localStorage: mockStorage });
  return mockStorage;
}

describe("TimeZoneClockButton", () => {
  let storage: ReturnType<typeof installMockStorage>;

  beforeEach(() => {
    storage = installMockStorage();
    setTimeZonePreference("Asia/Ho_Chi_Minh");
  });

  afterEach(() => {
    storage.clear();
    setTimeZonePreference("auto");
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("renders #clock button with formatted active offset and opens preset menu with all 6 choices", () => {
    const dt = new Date(Date.UTC(2026, 11, 27, 14, 59, 28));
    const closedHtml = renderToStaticMarkup(<TimeZoneClockButton now={dt} />);
    expect(closedHtml).toContain('id="clock"');
    expect(closedHtml).toContain("21:59:28 UTC+7");
    expect(closedHtml).toContain('aria-expanded="false"');
    expect(closedHtml).not.toContain('role="menu"');

    const openHtml = renderToStaticMarkup(<TimeZoneClockButton now={dt} initialOpen />);
    expect(openHtml).toContain('aria-expanded="true"');
    expect(openHtml).toContain('role="menu"');
    expect(openHtml).toContain("Tự động theo máy");
    expect(openHtml).toContain("TP. Hồ Chí Minh");
    expect(openHtml).toContain("Tokyo");
    expect(openHtml).toContain("London");
    expect(openHtml).toContain("New York");
    expect((openHtml.match(/role="menuitemradio"/g) ?? []).length).toBe(6);
    expect(openHtml).toContain("UTC+9");
  });

  it("persists timezone preference when switching to Tokyo", () => {
    setTimeZonePreference("Asia/Tokyo");
    expect(getTimeZonePreference()).toBe("Asia/Tokyo");
    expect(storage.getItem(TIMEZONE_STORAGE_KEY)).toBe("Asia/Tokyo");
    const dt = new Date(Date.UTC(2026, 11, 27, 14, 59, 28));
    const html = renderToStaticMarkup(<TimeZoneClockButton now={dt} />);
    expect(html).toContain("23:59:28 UTC+9");
  });
});
