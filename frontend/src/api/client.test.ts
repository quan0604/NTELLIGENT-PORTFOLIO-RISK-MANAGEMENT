import { afterEach, describe, expect, it, vi } from "vitest";
import { apiRequest, apiRequestWithMetadata, apiDownloadBlob, ApiError, fieldErrorsFrom, SESSION_EXPIRED_EVENT } from "./client";

afterEach(() => vi.unstubAllGlobals());

describe("apiRequest", () => {
  it("sends cookies and the CSRF header with a write request", async () => {
    const request = vi.fn().mockResolvedValue(Response.json({ id: "portfolio-1" }, { status: 201 }));
    vi.stubGlobal("fetch", request);

    await apiRequest("/portfolios", {
      method: "POST",
      body: { name: "Long term" },
      csrfToken: "csrf-session-a",
    });

    const options = request.mock.calls[0][1] as RequestInit;
    const headers = new Headers(options.headers);
    expect(request).toHaveBeenCalledWith("/api/v1/portfolios", expect.any(Object));
    expect(options.credentials).toBe("include");
    expect(headers.get("X-CSRF-Token")).toBe("csrf-session-a");
    expect(headers.get("Content-Type")).toBe("application/json; charset=utf-8");
    expect(options.body).toBe(JSON.stringify({ name: "Long term" }));
  });

  it("returns undefined for a successful 204 response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(apiRequest<void>("/auth/logout", { method: "POST", csrfToken: "csrf" })).resolves.toBeUndefined();
  });

  it("sends an idempotency key and exposes response headers for replay detection", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ id: "txn-1" }, {
      status: 201,
      headers: { "Idempotent-Replayed": "true" },
    })));

    const result = await apiRequestWithMetadata<{ id: string }>("/portfolios/p1/transactions", {
      method: "POST",
      body: { amount: "5.00" },
      csrfToken: "csrf",
      idempotencyKey: "retry-key-0001",
    });

    const [, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(new Headers(options.headers).get("Idempotency-Key")).toBe("retry-key-0001");
    expect(result.data).toEqual({ id: "txn-1" });
    expect(result.headers.get("Idempotent-Replayed")).toBe("true");
  });

  it("preserves API field errors and request IDs", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          {
            error: {
              code: "validation_error",
              message: "Dữ liệu không hợp lệ.",
              details: [{ field: "name", code: "required", message: "Tên danh mục là bắt buộc." }],
              request_id: "req_abc123",
            },
          },
          { status: 422 },
        ),
      ),
    );

    let caught: unknown;
    try {
      await apiRequest("/portfolios", { method: "POST", body: {} });
    } catch (error) {
      caught = error;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect(fieldErrorsFrom(caught)).toEqual({ name: "Tên danh mục là bắt buộc." });
    expect((caught as ApiError).requestId).toBe("req_abc123");
  });

  it("signals a protected session expiration to the app", async () => {
    const browser = new EventTarget();
    vi.stubGlobal("window", browser);
    const onExpired = vi.fn();
    browser.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          { error: { code: "session_expired", message: "Phiên đã hết hạn.", details: [] } },
          { status: 401 },
        ),
      ),
    );

    await expect(apiRequest("/portfolios")).rejects.toMatchObject({ code: "session_expired" });
    expect(onExpired).toHaveBeenCalledTimes(1);
  });
});

describe("apiDownloadBlob", () => {

  it("downloads private report files with the session cookie", async () => {
    const request = vi.fn().mockResolvedValue(new Response("report-bytes", {
      status: 200,
      headers: { "Content-Type": "application/pdf" },
    }));
    vi.stubGlobal("fetch", request);

    const blob = await apiDownloadBlob("/portfolios/p1/reports/j1/file");
    const options = request.mock.calls[0][1] as RequestInit;

    expect(request).toHaveBeenCalledWith("/api/v1/portfolios/p1/reports/j1/file", expect.any(Object));
    expect(options.credentials).toBe("include");
    await expect(blob.text()).resolves.toBe("report-bytes");
  });

});

describe("hạn mức tạo báo cáo", () => {
  it("giữ thời gian chờ từ Retry-After khi thân lỗi không có số giây", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      Response.json({ error: { code: "rate_limited" } }, {
        status: 429, headers: { "Retry-After": "60" },
      }),
    ));
    await expect(apiRequest("/portfolios/p1/reports", { method: "POST" }))
      .rejects.toMatchObject({ status: 429, code: "rate_limited", retryAfterSeconds: 60 });
  });
});
