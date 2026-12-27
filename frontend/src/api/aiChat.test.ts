import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  auditAiScriptApply,
  checkAiHealth,
  clearAiHistory,
  createAiSession,
  deleteAiSession,
  extractPineCodeBlock,
  getAiHistory,
  getAiSession,
  listAiSessions,
  renameAiSession,
  streamAiChat,
} from "./aiChat";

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

describe("aiChat source guard", () => {
  it("contains no client-side AI secrets or direct upstream references", () => {
    const source = readFileSync(new URL("./aiChat.ts", import.meta.url), "utf8");
    const forbiddenEnvApiKey = ["VITE", "AI_CHAT_API_KEY"].join("_");
    const forbiddenEnvUrl = ["VITE", "AI_CHAT_URL"].join("_");
    expect(source).not.toContain(forbiddenEnvApiKey);
    expect(source).not.toContain(forbiddenEnvUrl);
    expect(source).not.toContain(["X", "API", "Key"].join("-"));
  });
});

describe("checkAiHealth", () => {
  it("calls backend proxy health with credentials and never sends an API key", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({ status: "connected", host: "ai.internal:443", latency_ms: 12, model: "model-m1" }),
      ),
    );

    const health = await checkAiHealth();
    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];

    expect(url).toBe("/api/v1/ai-chat/health");
    expect(options.credentials).toBe("include");
    expect(new Headers(options.headers).has("X-API-Key")).toBe(false);
    expect(health.status).toBe("connected");
    expect(health.host).toBe("ai.internal:443");
    expect(health.models).toEqual(["model-m1"]);
    expect(health.latencyMs).toBe(12);
  });

  it("passes through unconfigured and degraded states from the backend", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(Response.json({ status: "unconfigured", host: null, latency_ms: null, model: null }))
        .mockResolvedValueOnce(Response.json({ status: "degraded", host: "ai.internal", latency_ms: 30, model: null })),
    );

    expect((await checkAiHealth()).status).toBe("unconfigured");
    const degraded = await checkAiHealth();
    expect(degraded.status).toBe("degraded");
    expect(degraded.host).toBe("ai.internal");
  });

  it("maps network failure and non-200 HTTP to offline", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockResolvedValueOnce(new Response("bad gateway", { status: 503 })),
    );

    const netErr = await checkAiHealth();
    expect(netErr.status).toBe("offline");
    expect(netErr.detail).toBeTruthy();

    const httpErr = await checkAiHealth();
    expect(httpErr.status).toBe("offline");
    expect(httpErr.detail).toContain("503");
  });
});

describe("streamAiChat", () => {
  it("posts channel (no session_id) with CSRF via backend proxy and parses SSE incl. script_propose meta", async () => {
    const stream = makeSseStream([
      "event: delta\r\ndata: {\"text\":\"Xin ",
      "chào\"}\r\n\r\nevent: meta\r\ndata: {\"session_id\":\"u-1-script\",\"sources\":[],\"suggested_action\":{\"type\":\"script_propose\",\"label\":\"RSI\",\"params\":{\"kind\":\"indicator\",\"name\":\"RSI\",\"code\":\"indicator(\\\"R\\\")\"},\"confirm_required\":true},\"disclaimer\":null,\"guard_blocked\":false}\r\n\r\n",
      "event: done\r\ndata: {\"ok\":true}",
    ]);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(stream, { status: 200 })));

    const deltas: string[] = [];
    const metas: unknown[] = [];
    const errors: string[] = [];
    let doneCount = 0;

    await streamAiChat(
      {
        channel: "script",
        message: "Tạo RSI",
        user_context: { script_context: { mode: "create", code: "indicator(\"X\")" } },
      },
      {
        onDelta: (t) => deltas.push(t),
        onReplace: vi.fn(),
        onMeta: (m) => metas.push(m),
        onError: (e) => errors.push(e),
        onDone: () => { doneCount += 1; },
      },
      { csrfToken: "csrf-123" },
    );

    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/ai-chat/stream");
    expect(options.method).toBe("POST");
    expect(options.credentials).toBe("include");
    const headers = new Headers(options.headers);
    expect(headers.get("X-CSRF-Token")).toBe("csrf-123");
    expect(headers.has("X-API-Key")).toBe(false);

    const sentBody = JSON.parse(String(options.body)) as Record<string, unknown>;
    expect(sentBody.channel).toBe("script");
    expect(sentBody.session_id).toBeUndefined();
    expect(deltas).toEqual(["Xin chào"]);
    expect(metas).toEqual([
      expect.objectContaining({
        suggested_action: expect.objectContaining({
          type: "script_propose",
          params: expect.objectContaining({ kind: "indicator", code: 'indicator("R")' }),
          confirm_required: true,
        }),
      }),
    ]);
    expect(errors).toEqual([]);
    expect(doneCount).toBe(1);
  });

  it("surfaces assistant_disabled with profile guidance, 429, and other HTTP errors via onError", async () => {
    const errors: string[] = [];
    const handlers = {
      onDelta: vi.fn(),
      onReplace: vi.fn(),
      onMeta: vi.fn(),
      onError: (msg: string) => errors.push(msg),
      onDone: vi.fn(),
    };
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(Response.json(
          { error: { code: "assistant_disabled", message: "Bạn chưa bật trợ lý AI trong hồ sơ.", details: [], request_id: "r1" } },
          { status: 403 },
        ))
        .mockResolvedValueOnce(new Response("", { status: 429 }))
        .mockResolvedValueOnce(new Response("", { status: 503 })),
    );

    await streamAiChat({ channel: "drawer", message: "hi" }, handlers, { csrfToken: "csrf-123" });
    await streamAiChat({ channel: "drawer", message: "hi" }, handlers, { csrfToken: "csrf-123" });
    await streamAiChat({ channel: "drawer", message: "hi" }, handlers, { csrfToken: "csrf-123" });

    expect(errors[0]).toMatch(/chưa bật trợ lý AI/i);
    expect(errors[0]).toContain("Hồ sơ");
    expect(errors[1]).toContain("quá nhanh");
    expect(errors[2]).toContain("503");
  });

  it("ignores AbortError without calling onError", async () => {
    const errors: string[] = [];
    const ac = new AbortController();
    const abortErr = new DOMException("Aborted", "AbortError");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(abortErr));
    ac.abort();

    await streamAiChat(
      { channel: "drawer", message: "hi" },
      {
        onDelta: vi.fn(),
        onReplace: vi.fn(),
        onMeta: vi.fn(),
        onError: (msg: string) => errors.push(msg),
        onDone: vi.fn(),
      },
      { csrfToken: "csrf-123", signal: ac.signal },
    );
    expect(errors).toEqual([]);
  });
});

describe("history and audit endpoints", () => {
  it("getAiHistory and clearAiHistory use channel query with credentials and CSRF, never a client session_id", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(Response.json({ messages: [{ role: "user", content: "TWR là gì?" }] }))
        .mockResolvedValueOnce(new Response(null, { status: 204 })),
    );

    const history = await getAiHistory("drawer");
    await clearAiHistory("drawer", "csrf-123");

    const calls = vi.mocked(fetch).mock.calls as [string, RequestInit][];
    expect(calls[0][0]).toBe("/api/v1/ai-chat/history?channel=drawer");
    expect(calls[0][1].credentials).toBe("include");
    expect(history).toEqual([{ role: "user", content: "TWR là gì?" }]);

    expect(calls[1][0]).toBe("/api/v1/ai-chat/history?channel=drawer");
    expect(calls[1][1].method).toBe("DELETE");
    expect(calls[1][1].credentials).toBe("include");
    expect(new Headers(calls[1][1].headers).get("X-CSRF-Token")).toBe("csrf-123");
  });

  it("auditAiScriptApply posts kind and auto_fix_rounds with CSRF to the backend proxy", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));

    await auditAiScriptApply({ kind: "strategy", auto_fix_rounds: 1 }, "csrf-123");

    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/ai-chat/audit-script-apply");
    expect(options.method).toBe("POST");
    expect(options.credentials).toBe("include");
    expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("csrf-123");
    expect(JSON.parse(String(options.body))).toEqual({ kind: "strategy", auto_fix_rounds: 1 });
  });
});

describe("extractPineCodeBlock", () => {
  it("extracts pine and pinescript fenced blocks", () => {
    expect(extractPineCodeBlock("Chạy thử:\n```pine\nindicator(\"RSI\")\n```\nXong")).toBe('indicator("RSI")');
    expect(extractPineCodeBlock("```pinescript\n// hi\nstrategy(\"S\")\n```")).toBe('// hi\nstrategy("S")');
  });

  it("returns null when no pine block exists and first block when several exist", () => {
    expect(extractPineCodeBlock("không có code")).toBeNull();
    expect(extractPineCodeBlock("```js\nvar a = 1;\n```")).toBeNull();
    expect(extractPineCodeBlock("```pine\na()\n```\n```pine\nb()\n```")).toBe("a()");
  });
});

describe("persistent chat sessions API", () => {
  it("listAiSessions queries /api/v1/ai-chat/sessions with channel and optional search q", async () => {
    const sample = {
      id: "11111111-2222-3333-4444-555555555555",
      channel: "drawer",
      title: "Phân tích BTC",
      message_count: 2,
      preview: "BTC đang tăng",
      match_snippet: "…BTC đang tăng…",
      created_at: "2026-12-27T10:00:00Z",
      updated_at: "2026-12-27T10:05:00Z",
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(Response.json({ items: [sample] })));

    const items = await listAiSessions("drawer", "BTC");
    const [url, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/ai-chat/sessions?channel=drawer&q=BTC");
    expect(options.credentials).toBe("include");
    expect(items).toEqual([sample]);
  });

  it("createAiSession, getAiSession, renameAiSession, and deleteAiSession use proper verbs and CSRF", async () => {
    const sid = "11111111-2222-3333-4444-555555555555";
    const summary = {
      id: sid,
      channel: "drawer",
      title: "Phiên mới",
      message_count: 0,
      preview: null,
      match_snippet: null,
      created_at: "2026-12-27T10:00:00Z",
      updated_at: "2026-12-27T10:00:00Z",
    };
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(Response.json(summary, { status: 201 }))
        .mockResolvedValueOnce(Response.json({ session: summary, messages: [{ id: 1, role: "user", content: "Hi", created_at: "2026-12-27T10:00:00Z" }] }))
        .mockResolvedValueOnce(Response.json({ ...summary, title: "Tên mới" }))
        .mockResolvedValueOnce(new Response(null, { status: 204 })),
    );

    const created = await createAiSession("drawer", "Phiên mới", "csrf-1");
    const detail = await getAiSession(sid);
    const renamed = await renameAiSession(sid, "Tên mới", "csrf-1");
    await deleteAiSession(sid, "csrf-1");

    const calls = vi.mocked(fetch).mock.calls as [string, RequestInit][];
    expect(calls[0][0]).toBe("/api/v1/ai-chat/sessions");
    expect(calls[0][1].method).toBe("POST");
    expect(new Headers(calls[0][1].headers).get("X-CSRF-Token")).toBe("csrf-1");
    expect(created.id).toBe(sid);

    expect(calls[1][0]).toBe(`/api/v1/ai-chat/sessions/${sid}`);
    expect(detail.messages).toHaveLength(1);

    expect(calls[2][0]).toBe(`/api/v1/ai-chat/sessions/${sid}`);
    expect(calls[2][1].method).toBe("PATCH");
    expect(new Headers(calls[2][1].headers).get("X-CSRF-Token")).toBe("csrf-1");
    expect(renamed.title).toBe("Tên mới");

    expect(calls[3][0]).toBe(`/api/v1/ai-chat/sessions/${sid}`);
    expect(calls[3][1].method).toBe("DELETE");
    expect(new Headers(calls[3][1].headers).get("X-CSRF-Token")).toBe("csrf-1");
  });

  it("streamAiChat sends optional session_id and dispatches event: session to onSession", async () => {
    const sid = "11111111-2222-3333-4444-555555555555";
    const stream = makeSseStream([
      `event: session\ndata: {"id":"${sid}","title":"Phân tích BTC"}\n\n`,
      `event: delta\ndata: {"text":"OK"}\n\n`,
      `event: done\ndata: {}\n\n`,
    ]);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response(stream, { status: 200 })));

    const sessions: Array<{ id: string; title: string }> = [];
    const deltas: string[] = [];
    await streamAiChat(
      { channel: "drawer", session_id: sid, message: "Tiếp tục" },
      {
        onSession: (info) => sessions.push(info),
        onDelta: (t) => deltas.push(t),
        onReplace: vi.fn(),
        onMeta: vi.fn(),
        onError: vi.fn(),
        onDone: vi.fn(),
      },
      { csrfToken: "csrf-9" },
    );

    const [, options] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(JSON.parse(String(options.body))).toMatchObject({ channel: "drawer", session_id: sid, message: "Tiếp tục" });
    expect(sessions).toEqual([{ id: sid, title: "Phân tích BTC" }]);
    expect(deltas).toEqual(["OK"]);
  });

  it("streamAiChat drops buffered SSE events after signal is aborted", async () => {
    const sid = "11111111-2222-3333-4444-555555555555";
    const ac = new AbortController();
    const encoder = new TextEncoder();
    const stream = new ReadableStream<Uint8Array>({
      pull(controller) {
        ac.abort();
        controller.enqueue(
          encoder.encode(
            `event: session\ndata: {"id":"${sid}","title":"Stale"}\n\nevent: delta\ndata: {"text":"Stale"}\n\n`,
          ),
        );
        controller.close();
      },
    });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response(stream, { status: 200 })));

    const onSession = vi.fn();
    const onDelta = vi.fn();
    await streamAiChat(
      { channel: "drawer", message: "Test" },
      {
        onSession,
        onDelta,
        onReplace: vi.fn(),
        onMeta: vi.fn(),
        onError: vi.fn(),
        onDone: vi.fn(),
      },
      { csrfToken: "csrf-9", signal: ac.signal },
    );
    expect(onSession).not.toHaveBeenCalled();
    expect(onDelta).not.toHaveBeenCalled();
  });
});
