import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NewsTab } from "../analysis/NewsTab";
import { EventRow } from "../components/EventRow";
import { setTimeZonePreference } from "./timezone";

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

describe("V3 screens active timezone integration", () => {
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

  it("formats NewsTab published_at using active timezone preference", () => {
    const articles = [
      {
        id: "1",
        title: "Tin thử nghiệm múi giờ",
        source: "Reuters",
        published_at: "2026-12-27T14:59:00Z",
        excerpt: "Nội dung tóm tắt",
        is_simulated: false,
      },
    ];

    setTimeZonePreference("Asia/Ho_Chi_Minh");
    const vnHtml = renderToStaticMarkup(
      <NewsTab items={articles} loading={false} error={false} onRetry={vi.fn()} />,
    );
    expect(vnHtml).toContain("21:59");
    expect(vnHtml).toContain("UTC+7");

    setTimeZonePreference("UTC");
    const utcHtml = renderToStaticMarkup(
      <NewsTab items={articles} loading={false} error={false} onRetry={vi.fn()} />,
    );
    expect(utcHtml).toContain("14:59");
    expect(utcHtml).toContain("UTC");
    expect(utcHtml).not.toContain("UTC+7");
  });

  it("formats EventRow release_at using active timezone preference", () => {
    const event = {
      id: "10",
      title: "FOMC Rate Decision",
      country: "US",
      importance: 3,
      release_at: "2026-12-27T14:59:00Z",
      actual: null,
      forecast: "4.25%",
      previous: "4.50%",
      status: "scheduled" as const,
      released: false,
      surprise: null,
      source_url: null,
      summary_vi: null,
      unit: "%",
      is_simulated: false,
    };

    setTimeZonePreference("Asia/Ho_Chi_Minh");
    const vnHtml = renderToStaticMarkup(<EventRow event={event} />);
    expect(vnHtml).toContain("21:59");

    setTimeZonePreference("Asia/Tokyo");
    const jpHtml = renderToStaticMarkup(<EventRow event={event} />);
    expect(jpHtml).toContain("23:59");
  });

  it("rolls across midnight accurately on NewsTab and EventRow", () => {
    const articles = [
      {
        id: "2",
        title: "Tin qua nửa đêm",
        source: "Reuters",
        published_at: "2026-12-27T18:05:00Z",
        excerpt: "Nội dung qua ngày",
        is_simulated: false,
      },
    ];
    const event = {
      id: "11",
      title: "BoJ Update",
      country: "JP",
      importance: 2,
      release_at: "2026-12-27T18:05:00Z",
      actual: null,
      forecast: null,
      previous: null,
      status: "scheduled" as const,
      released: false,
      surprise: null,
      source_url: null,
      summary_vi: null,
      unit: "%",
      is_simulated: false,
    };

    setTimeZonePreference("Asia/Ho_Chi_Minh");
    const vnNews = renderToStaticMarkup(<NewsTab items={articles} loading={false} error={false} onRetry={vi.fn()} />);
    expect(vnNews).toContain("28-12");
    expect(vnNews).toContain("01:05");
    expect(renderToStaticMarkup(<EventRow event={event} />)).toContain("01:05");

    setTimeZonePreference("Asia/Tokyo");
    const jpNews = renderToStaticMarkup(<NewsTab items={articles} loading={false} error={false} onRetry={vi.fn()} />);
    expect(jpNews).toContain("28-12");
    expect(jpNews).toContain("03:05");
    expect(renderToStaticMarkup(<EventRow event={event} />)).toContain("03:05");
  });
});
