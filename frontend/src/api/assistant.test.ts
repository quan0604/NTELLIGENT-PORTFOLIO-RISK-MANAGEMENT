import { afterEach, describe, expect, it, vi } from "vitest";
import { createAssistantSummary, getAssistantNews, getAssistantSettings, getAssistantUsage, sendAssistantFeedback, updateAssistantSettings } from "./assistant";

afterEach(() => vi.unstubAllGlobals());

describe("API trợ lý AI", () => {
  it("đọc lựa chọn trợ lý đã lưu của tài khoản hiện tại bằng GET", async () => {
    const signal = new AbortController().signal;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ assistant_enabled: true, assistant_enabled_at: "2026-12-08T01:00:00Z" })));
    const result = await getAssistantSettings(signal);
    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];

    expect(url).toBe("/api/v1/profile");
    expect(options.method).toBe("GET");
    expect(new Headers(options.headers).has("X-CSRF-Token")).toBe(false);
    expect(options.signal).toBe(signal);
    expect(result).toEqual({ assistant_enabled: true, assistant_enabled_at: "2026-12-08T01:00:00Z" });
  });

  it("lưu lựa chọn trợ lý bằng PATCH với CSRF và trả trạng thái server", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ assistant_enabled: true, assistant_enabled_at: "2026-12-08T01:00:00Z" })));
    const result = await updateAssistantSettings(true, "csrf-2");
    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];

    expect(url).toBe("/api/v1/profile");
    expect(options.method).toBe("PATCH");
    expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("csrf-2");
    expect(JSON.parse(String(options.body))).toEqual({ assistant_enabled: true });
    expect(result.assistant_enabled).toBe(true);
  });

  it("gọi tóm tắt theo kỳ và ngày chốt hiện tại", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ id: "sum-1", output: { headline: "Tóm tắt" } })));
    await createAssistantSummary("p-1", { period: "1M", as_of: "2026-11-30" }, "csrf-2");
    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/portfolios/p-1/assistant/summary");
    expect(options.method).toBe("POST");
    expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("csrf-2");
    expect(JSON.parse(String(options.body))).toEqual({ period: "1M", as_of: "2026-11-30" });
  });

  it("gửi phản hồi theo summary_id và đọc usage/tin theo query có mã hóa", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(Response.json({ usage_date: "2026-12-08", used: 1, limit: 20, remaining: 19 }))
      .mockResolvedValueOnce(Response.json({ items: [] }))
      .mockResolvedValueOnce(Response.json({ summary_id: "sum-1", rating: "down", accepted: true }, { status: 201 })));
    const usage = await getAssistantUsage();
    await getAssistantNews("p-1", "2026-11-30", 30);
    await sendAssistantFeedback({ summary_id: "sum-1", rating: "down" }, "csrf-2");

    const calls = vi.mocked(fetch).mock.calls as unknown as [string, RequestInit][];
    expect(calls[0][0]).toBe("/api/v1/assistant/usage");
    expect(calls[1][0]).toBe("/api/v1/portfolios/p-1/assistant/news?as_of=2026-11-30&days=30");
    expect(new Headers(calls[2][1].headers).get("X-CSRF-Token")).toBe("csrf-2");
    expect(JSON.parse(String(calls[2][1].body))).toEqual({ summary_id: "sum-1", rating: "down" });
    expect(usage.remaining).toBe(19);
  });
});
