import { afterEach, describe, expect, it, vi } from "vitest";
import {
  advanceSessionGeneration, apiRequest, apiRequestWithMetadata, apiDownloadBlob, ApiError,
  CSRF_FAILED_EVENT, fieldErrorsFrom, SESSION_EXPIRED_EVENT, StaleSessionError,
} from "./client";

afterEach(() => vi.unstubAllGlobals());

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

function observeSessionEvents() {
  const browser = new EventTarget();
  vi.stubGlobal("window", browser);
  const expired = vi.fn();
  const csrf = vi.fn();
  browser.addEventListener(SESSION_EXPIRED_EVENT, expired);
  browser.addEventListener(CSRF_FAILED_EVENT, csrf);
  return { expired, csrf };
}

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

describe("session isolation", () => {
  it("drains a response from a transport that ignores abort without delivering its data", async () => {
    const pending = deferred<Response>();
    const response = Response.json({ items: ["A"] });
    const readBody = vi.spyOn(response, "json");
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(pending.promise));
    const controller = new AbortController();
    const request = apiRequest("/portfolios", { signal: controller.signal });
    const rejected = expect(request).rejects.toBeInstanceOf(StaleSessionError);
    controller.abort();
    pending.resolve(response);
    await rejected;
    expect(readBody).toHaveBeenCalledTimes(1);
  });

  it.each([200, 401, 403, 500])("ignores an old %i response even when transport ignores abort", async (status) => {
    const events = observeSessionEvents();
    const pending = deferred<Response>();
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(pending.promise));
    const controller = new AbortController();
    const request = apiRequestWithMetadata("/portfolios", { signal: controller.signal });
    const rejected = expect(request).rejects.toBeInstanceOf(StaleSessionError);
    controller.abort();
    advanceSessionGeneration();
    const code = status === 401 ? "session_expired" : status === 403 ? "csrf_failed" : "fixture_error";
    pending.resolve(Response.json(status === 200 ? { items: ["A"] } : { error: { code, message: "Lỗi A" } }, { status }));
    await rejected;
    expect(events.expired).not.toHaveBeenCalled();
    expect(events.csrf).not.toHaveBeenCalled();
  });

  it("distinguishes A/B/A and a fresh login to the same account without an AbortSignal", async () => {
    const events = observeSessionEvents();
    const pending = deferred<Response>();
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(pending.promise));
    const request = apiRequest("/portfolios");
    const rejected = expect(request).rejects.toBeInstanceOf(StaleSessionError);
    advanceSessionGeneration(); // logout
    advanceSessionGeneration(); // B
    advanceSessionGeneration(); // logout
    advanceSessionGeneration(); // A again
    pending.resolve(Response.json({ error: { code: "session_expired", message: "Phiên A cũ" } }, { status: 401 }));
    await rejected;
    expect(events.expired).not.toHaveBeenCalled();
  });

  it("checks the generation again after reading an error body", async () => {
    const events = observeSessionEvents();
    const body = deferred<unknown>();
    const started = deferred<void>();
    const response = new Response(null, { status: 401 });
    vi.spyOn(response, "json").mockImplementation(() => { started.resolve(); return body.promise; });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    const request = apiRequest("/portfolios");
    const rejected = expect(request).rejects.toBeInstanceOf(StaleSessionError);
    await started.promise;
    advanceSessionGeneration();
    body.resolve({ error: { code: "session_expired", message: "Lỗi cũ" } });
    await rejected;
    expect(events.expired).not.toHaveBeenCalled();
  });

  it("does not deliver a success body read after the session changes", async () => {
    observeSessionEvents();
    const body = deferred<unknown>();
    const started = deferred<void>();
    const response = new Response(null, { status: 200 });
    vi.spyOn(response, "json").mockImplementation(() => { started.resolve(); return body.promise; });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    const request = apiRequest("/portfolios");
    const rejected = expect(request).rejects.toBeInstanceOf(StaleSessionError);
    await started.promise;
    advanceSessionGeneration();
    body.resolve({ items: ["A"] });
    await rejected;
  });

  it("does not expire the current session for a late report download", async () => {
    const events = observeSessionEvents();
    const pending = deferred<Response>();
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(pending.promise));
    const request = apiDownloadBlob("/portfolios/p1/reports/r1/file");
    const rejected = expect(request).rejects.toBeInstanceOf(StaleSessionError);
    advanceSessionGeneration();
    pending.resolve(Response.json({ error: { code: "session_expired" } }, { status: 401 }));
    await rejected;
    expect(events.expired).not.toHaveBeenCalled();
  });

  it("discards several old requests completing together, including network errors", async () => {
    const events = observeSessionEvents();
    const pending = Array.from({ length: 4 }, () => deferred<Response>());
    const fetch = vi.fn();
    for (const item of pending) fetch.mockReturnValueOnce(item.promise);
    vi.stubGlobal("fetch", fetch);
    const settled = Promise.allSettled(pending.map(() => apiRequest("/portfolios")));
    advanceSessionGeneration();
    pending[0].resolve(Response.json({ items: ["A"] }));
    pending[1].resolve(Response.json({ error: { code: "session_expired" } }, { status: 401 }));
    pending[2].resolve(Response.json({ error: { code: "csrf_failed" } }, { status: 403 }));
    pending[3].reject(new Error("old network failure"));
    for (const result of await settled) {
      expect(result.status).toBe("rejected");
      if (result.status === "rejected") expect(result.reason).toBeInstanceOf(StaleSessionError);
    }
    expect(events.expired).not.toHaveBeenCalled();
    expect(events.csrf).not.toHaveBeenCalled();
  });

  it("still signals current expiration and CSRF failures, without expiring for 500 or network errors", async () => {
    const events = observeSessionEvents();
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(Response.json({ error: { code: "session_expired" } }, { status: 401 }))
      .mockResolvedValueOnce(Response.json({ error: { code: "csrf_failed" } }, { status: 403 }))
      .mockResolvedValueOnce(Response.json({ error: { code: "server_error" } }, { status: 500 }))
      .mockRejectedValueOnce(new Error("offline")));
    await expect(apiRequest("/portfolios")).rejects.toMatchObject({ status: 401 });
    await expect(apiRequest("/portfolios")).rejects.toMatchObject({ status: 403 });
    await expect(apiRequest("/portfolios")).rejects.toMatchObject({ status: 500 });
    await expect(apiRequest("/portfolios")).rejects.toThrow("offline");
    expect(events.expired).toHaveBeenCalledTimes(1);
    expect(events.csrf).toHaveBeenCalledTimes(1);
  });

  it("keeps unauthenticated /auth/me silent while protected unauthenticated requests expire", async () => {
    const events = observeSessionEvents();
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(
      Response.json({ error: { code: "unauthenticated" } }, { status: 401 }),
    )));
    await expect(apiRequest("/auth/me")).rejects.toMatchObject({ status: 401 });
    expect(events.expired).not.toHaveBeenCalled();
    await expect(apiRequest("/portfolios")).rejects.toMatchObject({ status: 401 });
    expect(events.expired).toHaveBeenCalledTimes(1);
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
