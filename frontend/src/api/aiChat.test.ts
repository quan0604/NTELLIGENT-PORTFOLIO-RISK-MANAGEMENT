import { afterEach, describe, expect, it, vi } from "vitest";
import {
  checkAiHealth,
  clearAiHistory,
  getAiHistory,
  getAiHostLabel,
  isAiConfigured,
  streamAiChat,
  type AiClientConfig,
} from "./aiChat";

const CFG: AiClientConfig = {
  baseUrl: "https://demo.trycloudflare.com",
  apiKey: "test-key-123",
};

function makeSseStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("aiChat config helpers", () => {
  it("detects configured vs unconfigured state and extracts hostname", () => {
    expect(isAiConfigured(CFG)).toBe(true);
    expect(isAiConfigured({ baseUrl: "", apiKey: "k" })).toBe(false);
    expect(isAiConfigured({ baseUrl: "https://a.b", apiKey: "   " })).toBe(false);
    expect(getAiHostLabel("https://demo.trycloudflare.com/")).toBe("demo.trycloudflare.com");
    expect(getAiHostLabel("")).toBeNull();
    expect(getAiHostLabel("not-a-url")).toBe("not-a-url");
  });
});

describe("checkAiHealth", () => {
  it("returns unconfigured without calling fetch when env vars are missing", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);

    const noUrl = await checkAiHealth(undefined, { baseUrl: "", apiKey: "abc" });
    expect(noUrl.status).toBe("unconfigured");
    expect(noUrl.detail).toContain("VITE_AI_CHAT_URL");

    const noKey = await checkAiHealth(undefined, { baseUrl: "https://demo.trycloudflare.com", apiKey: "" });
    expect(noKey.status).toBe("unconfigured");
    expect(noKey.detail).toContain("VITE_AI_CHAT_API_KEY");

    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("maps healthy response to connected with ragChunks, host, and lm_studio flags", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({
          status: "ok",
          lm_studio: {
            connected: true,
            models: ["qwen2.5-3b-instruct"],
            chat_model_loaded: true,
            embed_model_loaded: true,
          },
          rag_chunks: 20,
        }),
      ),
    );

    const health = await checkAiHealth(undefined, CFG);
    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];

    expect(url).toBe("https://demo.trycloudflare.com/health");
    expect(new Headers(options.headers).has("X-API-Key")).toBe(false);
    expect(health.status).toBe("connected");
    expect(health.host).toBe("demo.trycloudflare.com");
    expect(health.ragChunks).toBe(20);
    expect(health.lmConnected).toBe(true);
    expect(health.chatModelLoaded).toBe(true);
    expect(health.models).toEqual(["qwen2.5-3b-instruct"]);
    expect(typeof health.latencyMs).toBe("number");
  });

  it("maps degraded server or unloaded chat model to degraded", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(
          Response.json({
            status: "degraded",
            lm_studio: { connected: false, error: "timeout" },
            rag_chunks: 20,
          }),
        )
        .mockResolvedValueOnce(
          Response.json({
            status: "ok",
            lm_studio: {
              connected: true,
              models: ["other-model"],
              chat_model_loaded: false,
              embed_model_loaded: true,
            },
            rag_chunks: 12,
          }),
        ),
    );

    const first = await checkAiHealth(undefined, CFG);
    expect(first.status).toBe("degraded");
    expect(first.lmConnected).toBe(false);
    expect(first.detail).toContain("timeout");

    const second = await checkAiHealth(undefined, CFG);
    expect(second.status).toBe("degraded");
    expect(second.lmConnected).toBe(true);
    expect(second.chatModelLoaded).toBe(false);
  });

  it("maps network failure and non-200 HTTP to offline", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockResolvedValueOnce(new Response("bad gateway", { status: 502 })),
    );

    const netErr = await checkAiHealth(undefined, CFG);
    expect(netErr.status).toBe("offline");
    expect(netErr.detail).toBeTruthy();

    const httpErr = await checkAiHealth(undefined, CFG);
    expect(httpErr.status).toBe("offline");
    expect(httpErr.detail).toContain("502");
  });
});

describe("streamAiChat", () => {
  it("parses chunk-split SSE with CRLF framing and flushes trailing block", async () => {
    const stream = makeSseStream([
      "event: delta\r\ndata: {\"text\":\"Xin ",
      "chào\"}\r\n\r\nevent: replace\r\ndata: {\"text\":\"Đã lọc an toàn\"}\r\n\r\n",
      "event: meta\r\ndata: {\"session_id\":\"iprm-u1\",\"sources\":[\"twr.md\"],\"suggested_action\":null,\"disclaimer\":null,\"guard_blocked\":true}\r\n\r\n",
      "event: done\r\ndata: {\"ok\":true}",
    ]);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(stream, { status: 200 })));

    const deltas: string[] = [];
    const replaces: string[] = [];
    const metas: unknown[] = [];
    const errors: string[] = [];
    let doneCount = 0;

    await streamAiChat(
      { session_id: "iprm-u1", message: "test" },
      {
        onDelta: (t) => deltas.push(t),
        onReplace: (t) => replaces.push(t),
        onMeta: (m) => metas.push(m),
        onError: (e) => errors.push(e),
        onDone: () => { doneCount += 1; },
      },
      undefined,
      CFG,
    );

    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://demo.trycloudflare.com/chat/stream");
    expect(new Headers(options.headers).get("X-API-Key")).toBe("test-key-123");
    expect(deltas).toEqual(["Xin chào"]);
    expect(replaces).toEqual(["Đã lọc an toàn"]);
    expect(metas).toEqual([
      {
        session_id: "iprm-u1",
        sources: ["twr.md"],
        suggested_action: null,
        disclaimer: null,
        guard_blocked: true,
      },
    ]);
    expect(errors).toEqual([]);
    expect(doneCount).toBe(1);
  });

  it("handles CRLF split across chunk boundary without merging or dropping events", async () => {
    const stream = makeSseStream([
      "event: delta\r\ndata: {\"text\":\"A\"}\r",
      "\n\r",
      "\nevent: replace\r\ndata: {\"text\":\"B\"}\r\n\r\n",
      "event: done\r\ndata: {\"ok\":true}\r\n\r\n",
    ]);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(stream, { status: 200 })));

    const deltas: string[] = [];
    const replaces: string[] = [];
    let doneCount = 0;

    await streamAiChat(
      { session_id: "iprm-u1", message: "test" },
      {
        onDelta: (t) => deltas.push(t),
        onReplace: (t) => replaces.push(t),
        onMeta: vi.fn(),
        onError: vi.fn(),
        onDone: () => { doneCount += 1; },
      },
      undefined,
      CFG,
    );

    expect(deltas).toEqual(["A"]);
    expect(replaces).toEqual(["B"]);
    expect(doneCount).toBe(1);
  });

  it("handles missing config, HTTP 401, 429, 503, and ignores AbortError", async () => {
    const errors: string[] = [];
    const handlers = {
      onDelta: vi.fn(),
      onReplace: vi.fn(),
      onMeta: vi.fn(),
      onError: (msg: string) => errors.push(msg),
      onDone: vi.fn(),
    };

    await streamAiChat({ session_id: "s", message: "hi" }, handlers, undefined, { baseUrl: "", apiKey: "" });
    expect(errors[0]).toContain("VITE_AI_CHAT_URL");

    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(new Response("", { status: 401 }))
        .mockResolvedValueOnce(new Response("", { status: 429 }))
        .mockResolvedValueOnce(new Response("", { status: 503 })),
    );

    await streamAiChat({ session_id: "s", message: "hi" }, handlers, undefined, CFG);
    await streamAiChat({ session_id: "s", message: "hi" }, handlers, undefined, CFG);
    await streamAiChat({ session_id: "s", message: "hi" }, handlers, undefined, CFG);

    expect(errors[1]).toContain("X-API-Key");
    expect(errors[2]).toContain("quá nhanh");
    expect(errors[3]).toContain("503");

    const ac = new AbortController();
    const abortErr = new DOMException("Aborted", "AbortError");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(abortErr));
    ac.abort();
    const beforeAbort = errors.length;
    await streamAiChat({ session_id: "s", message: "hi" }, handlers, ac.signal, CFG);
    expect(errors.length).toBe(beforeAbort);
  });
});

describe("session history endpoints", () => {
  it("fetches and clears session history with X-API-Key", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(Response.json({ messages: [{ role: "user", content: "TWR là gì?" }] }))
        .mockResolvedValueOnce(Response.json({ deleted: true })),
    );

    const history = await getAiHistory("iprm-user/1", undefined, CFG);
    await clearAiHistory("iprm-user/1", CFG);

    const calls = vi.mocked(fetch).mock.calls as [string, RequestInit][];
    expect(calls[0][0]).toBe("https://demo.trycloudflare.com/sessions/iprm-user%2F1/history");
    expect(new Headers(calls[0][1].headers).get("X-API-Key")).toBe("test-key-123");
    expect(history).toEqual([{ role: "user", content: "TWR là gì?" }]);
    expect(calls[1][0]).toBe("https://demo.trycloudflare.com/sessions/iprm-user%2F1");
    expect(calls[1][1].method).toBe("DELETE");
  });
});
