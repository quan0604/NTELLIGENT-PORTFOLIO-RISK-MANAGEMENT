import { afterEach, describe, expect, it, vi } from "vitest";
import { createReport, getReport, getReports } from "./reports";

afterEach(() => vi.unstubAllGlobals());

describe("API báo cáo", () => {
  it("gửi đúng kỳ, định dạng và CSRF; 202 trả job được tiếp nhận", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(
      { id: "job-1", portfolio_id: "p-1", period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", status: "queued", created_at: "2026-12-08T01:00:00Z" },
      { status: 202 },
    )));
    const result = await createReport("p-1", {
      period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", include_ai_summary: false,
    }, "csrf-1");

    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/portfolios/p-1/reports");
    expect(options.method).toBe("POST");
    expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("csrf-1");
    expect(JSON.parse(String(options.body)).period_end).toBe("2026-11-30");
    expect(result.status).toBe("queued");
  });

  it("đọc danh sách và trạng thái của đúng danh mục, có thể hủy", async () => {
    const abort = new AbortController();
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(Response.json({ items: [] }))
      .mockResolvedValueOnce(Response.json({ id: "job-1", status: "running" })));
    await getReports("p-1", abort.signal);
    const result = await getReport("p-1", "job-1", abort.signal);

    const calls = vi.mocked(fetch).mock.calls as unknown as [string, RequestInit][];
    expect(calls.map(([url]) => url)).toEqual([
      "/api/v1/portfolios/p-1/reports",
      "/api/v1/portfolios/p-1/reports/job-1",
    ]);
    expect(calls.every(([, options]) => options.signal === abort.signal)).toBe(true);
    expect(result.status).toBe("running");
  });
});
