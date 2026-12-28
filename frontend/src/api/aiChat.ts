import type { RangePreset } from "../v2/workspace/workspace-model";
import type { ChartType } from "../v3/chart/engine/draw";
import type { IndicatorId } from "../v3/chart/indicators";
import type { RouteId } from "../v3/router";
import type { WsInterval } from "./workspace";

/**
 * Client chat AI qua backend proxy (`/api/v1/ai-chat/*`).
 *
 * Toàn bộ lưu lượng AI đi qua FastAPI backend với cookie phiên + CSRF; URL upstream
 * và khóa API chỉ tồn tại phía server nên không có bí mật AI nào trong bundle frontend.
 * Backend tự sinh `session_id` theo tài khoản và `channel`, client không gửi session tự do.
 */

export type AiChatChannel = "drawer" | "script";

export interface AiFact {
  id: string;
  label: string;
  value: string | number | null;
  unit?: string;
}

export interface AiChartSummary {
  id: string;
  title: string;
  symbol?: string;
  period?: string;
  interval?: string;
  start_value?: number | string;
  end_value?: number | string;
  high?: number | string;
  low?: number | string;
  max_drawdown_pct?: number | string;
  note?: string;
}

export interface AiScriptError {
  line: number;
  message: string;
}

export interface AiScriptBacktestStats {
  net_pct: number;
  closed_trades: number;
  win_rate_pct: number;
  profit_factor: number | null;
  max_drawdown_pct: number;
}

export interface AiScriptContext {
  mode: "create" | "fix" | "optimize";
  code?: string;
  compile_error?: AiScriptError | null;
  backtest_stats?: AiScriptBacktestStats | null;
  symbol?: string;
  interval?: string;
}

export interface AiUserContext {
  current_page?: RouteId;
  portfolio_label?: string;
  base_currency?: "VND" | "USD";
  as_of?: string;
  period?: string;
  facts?: AiFact[];
  charts?: AiChartSummary[];
  script_context?: AiScriptContext;
}

export type SuggestedAction =
  | {
      type: "price_alert";
      label: string;
      params: { symbol: string; target_price: number; condition?: "above" | "below" };
      confirm_required: true;
    }
  | {
      type: "watchlist_add";
      label: string;
      params: { symbol: string };
      confirm_required: true;
    }
  | {
      type: "chart_draw_horizontal";
      label: string;
      params: { price: number; symbol?: string };
      confirm_required: true;
    }
  | {
      type: "report_generate";
      label: string;
      params: { period: "1M" | "3M" | "6M" | "YTD" | "1Y" | "ALL" };
      confirm_required: true;
    }
  | {
      type: "portfolio_summary";
      label: string;
      params: { period: "1M" | "3M" | "6M" | "YTD" | "1Y" | "ALL" };
      confirm_required: true;
    }
  | {
      type: "chart_view";
      label: string;
      params: {
        symbol?: string;
        interval?: WsInterval;
        range?: RangePreset;
        chart_type?: ChartType;
        reset_view?: boolean;
      };
      confirm_required: false;
    }
  | {
      type: "chart_indicator";
      label: string;
      params: { action: "enable" | "disable" | "toggle"; indicators: IndicatorId[] };
      confirm_required: false;
    }
  | {
      type: "chart_price_action";
      label: string;
      params: { action: "enable" | "disable" | "toggle"; features: ("fvg" | "orderBlock" | "liquidity")[] };
      confirm_required: false;
    }
  | {
      type: "navigate_page";
      label: string;
      params: {
        route: RouteId;
        symbol?: string;
        dock_tab?: "ed" | "bt";
        open_replay?: boolean;
      };
      confirm_required: false;
    }
  | {
      type: "script_propose";
      label: string;
      params: { kind: "indicator" | "strategy"; name: string; code: string; summary?: string };
      confirm_required: true;
    };

export interface AiChatMeta {
  session_id: string;
  sources: string[];
  suggested_action: SuggestedAction | null;
  disclaimer: string | null;
  guard_blocked: boolean;
}

export interface AiChatSessionEvent {
  id: string;
  title: string;
}

export interface AiChatSessionSummary {
  id: string;
  channel: AiChatChannel;
  title: string;
  message_count: number;
  preview: string | null;
  match_snippet: string | null;
  created_at: string;
  updated_at: string;
}

export interface AiChatSavedMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface AiChatSessionDetail {
  session: AiChatSessionSummary;
  messages: AiChatSavedMessage[];
}

export interface StreamHandlers {
  onSession?: (info: AiChatSessionEvent) => void;
  onDelta: (chunk: string) => void;
  onReplace: (fullText: string) => void;
  onMeta: (meta: AiChatMeta) => void;
  onError: (message: string) => void;
  onDone: () => void;
}

export type AiHealthStatus = "unconfigured" | "checking" | "connected" | "degraded" | "offline";

export interface AiHealthState {
  status: AiHealthStatus;
  host: string | null;
  ragChunks: number | null;
  lmConnected: boolean | null;
  chatModelLoaded: boolean | null;
  embedModelLoaded: boolean | null;
  models: string[];
  latencyMs: number | null;
  checkedAt: number | null;
  detail: string | null;
}

export interface AiHistoryMessage {
  role: string;
  content: string;
}

const HEALTH_TIMEOUT_MS = 8_000;

export function createInitialAiHealth(): AiHealthState {
  return {
    status: "checking",
    host: null,
    ragChunks: null,
    lmConnected: null,
    chatModelLoaded: null,
    embedModelLoaded: null,
    models: [],
    latencyMs: null,
    checkedAt: null,
    detail: null,
  };
}

function isAbortError(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === "AbortError") ||
    (err instanceof Error && err.name === "AbortError")
  );
}

interface AiChatErrorBody {
  error?: { code?: string; message?: string };
}

async function readAiChatError(res: Response): Promise<AiChatErrorBody["error"]> {
  try {
    const data = (await res.json()) as AiChatErrorBody;
    return data.error;
  } catch {
    return undefined;
  }
}

export async function checkAiHealth(signal?: AbortSignal): Promise<AiHealthState> {
  const controller = new AbortController();
  let timedOut = false;
  const timeoutId = globalThis.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, HEALTH_TIMEOUT_MS);

  const onCallerAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      globalThis.clearTimeout(timeoutId);
      controller.abort();
    } else {
      signal.addEventListener("abort", onCallerAbort, { once: true });
    }
  }

  const startedAt = Date.now();
  try {
    const res = await fetch("/api/v1/ai-chat/health", {
      credentials: "include",
      signal: controller.signal,
    });
    const latencyMs = Math.max(0, Date.now() - startedAt);
    if (!res.ok) {
      return {
        status: "offline",
        host: null,
        ragChunks: null,
        lmConnected: null,
        chatModelLoaded: null,
        embedModelLoaded: null,
        models: [],
        latencyMs,
        checkedAt: Date.now(),
        detail: `AI server phản hồi HTTP ${res.status}. Kiểm tra backend AI proxy.`,
      };
    }

    const data = (await res.json()) as {
      status?: string;
      host?: string | null;
      latency_ms?: number | null;
      model?: string | null;
    };
    const status: AiHealthStatus =
      data.status === "unconfigured" ||
      data.status === "checking" ||
      data.status === "connected" ||
      data.status === "degraded" ||
      data.status === "offline"
        ? data.status
        : "degraded";

    return {
      status,
      host: data.host ?? null,
      ragChunks: null,
      lmConnected: status === "connected" ? true : null,
      chatModelLoaded: null,
      embedModelLoaded: null,
      models: typeof data.model === "string" && data.model ? [data.model] : [],
      latencyMs: typeof data.latency_ms === "number" ? data.latency_ms : latencyMs,
      checkedAt: Date.now(),
      detail: null,
    };
  } catch (err) {
    const latencyMs = Math.max(0, Date.now() - startedAt);
    return {
      status: "offline",
      host: null,
      ragChunks: null,
      lmConnected: null,
      chatModelLoaded: null,
      embedModelLoaded: null,
      models: [],
      latencyMs,
      checkedAt: Date.now(),
      detail: timedOut
        ? "Hết thời gian chờ kết nối AI server (8s)."
        : isAbortError(err)
          ? "Đã hủy kiểm tra kết nối."
          : "Không kết nối được AI server qua backend proxy.",
    };
  } finally {
    globalThis.clearTimeout(timeoutId);
    signal?.removeEventListener("abort", onCallerAbort);
  }
}

function dispatchSseBlock(block: string, handlers: StreamHandlers): void {
  const trimmed = block.trim();
  if (!trimmed) return;
  const lines = trimmed.split("\n");
  let event = "";
  const dataLines: string[] = [];

  for (const line of lines) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (!event || dataLines.length === 0) return;
  const rawData = dataLines.join("\n");
  let payload: Record<string, unknown>;
  try {
    payload = JSON.parse(rawData) as Record<string, unknown>;
  } catch {
    return;
  }

  if (event === "session" && typeof payload.id === "string" && typeof payload.title === "string") {
    handlers.onSession?.({ id: payload.id, title: payload.title });
  } else if (event === "delta" && typeof payload.text === "string") {
    handlers.onDelta(payload.text);
  } else if (event === "replace" && typeof payload.text === "string") {
    handlers.onReplace(payload.text);
  } else if (event === "meta") {
    handlers.onMeta(payload as unknown as AiChatMeta);
  } else if (event === "error") {
    handlers.onError(typeof payload.detail === "string" ? payload.detail : "Lỗi từ AI server.");
  } else if (event === "done") {
    handlers.onDone();
  }
}

export async function streamAiChat(
  body: { channel: AiChatChannel; session_id?: string; message: string; user_context?: AiUserContext },
  handlers: StreamHandlers,
  options: { csrfToken: string; signal?: AbortSignal },
): Promise<void> {
  const signal = options.signal;
  let res: Response;
  try {
    res = await fetch("/api/v1/ai-chat/stream", {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": options.csrfToken,
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (err) {
    if (signal?.aborted || isAbortError(err)) return;
    handlers.onError("Không kết nối được AI server qua backend proxy.");
    return;
  }

  if (!res.ok || !res.body) {
    const error = await readAiChatError(res);
    if (res.status === 403 && error?.code === "assistant_disabled") {
      handlers.onError(
        "Bạn chưa bật trợ lý AI. Hãy mở trang Hồ sơ để bật trợ lý AI rồi thử lại.",
      );
    } else if (res.status === 401) {
      handlers.onError("Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục chat với AI.");
    } else if (res.status === 429) {
      handlers.onError("Bạn đang gửi tin nhắn quá nhanh. Vui lòng thử lại sau ít giây.");
    } else {
      handlers.onError(`Không kết nối được AI server (HTTP ${res.status}).`);
    }
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      if (signal?.aborted) return;
      const { value, done } = await reader.read();
      if (signal?.aborted) return;
      if (done) {
        buffer += decoder.decode();
        break;
      }
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, "\n");
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        if (signal?.aborted) return;
        dispatchSseBlock(block, handlers);
      }
    }

    if (signal?.aborted) return;
    const trailing = buffer.replace(/\r\n/g, "\n");
    if (trailing.trim()) {
      for (const block of trailing.split("\n\n")) {
        if (signal?.aborted) return;
        dispatchSseBlock(block, handlers);
      }
    }
  } catch (err) {
    if (signal?.aborted || isAbortError(err)) return;
    handlers.onError("Kết nối streaming tới AI server bị gián đoạn.");
  }
}

export async function getAiHistory(
  channel: AiChatChannel,
  signal?: AbortSignal,
): Promise<AiHistoryMessage[]> {
  try {
    const res = await fetch(`/api/v1/ai-chat/history?channel=${encodeURIComponent(channel)}`, {
      credentials: "include",
      signal,
    });
    if (!res.ok) return [];
    const data = (await res.json()) as { messages?: AiHistoryMessage[] };
    return Array.isArray(data.messages) ? data.messages : [];
  } catch {
    return [];
  }
}

export async function clearAiHistory(channel: AiChatChannel, csrfToken: string): Promise<void> {
  await fetch(`/api/v1/ai-chat/history?channel=${encodeURIComponent(channel)}`, {
    method: "DELETE",
    credentials: "include",
    headers: { "X-CSRF-Token": csrfToken },
  });
}

export async function listAiSessions(
  channel: AiChatChannel,
  query?: string,
  signal?: AbortSignal,
): Promise<AiChatSessionSummary[]> {
  const params = new URLSearchParams({ channel });
  const trimmed = query?.trim();
  if (trimmed) {
    params.set("q", trimmed);
  }
  const res = await fetch(`/api/v1/ai-chat/sessions?${params.toString()}`, {
    credentials: "include",
    signal,
  });
  if (!res.ok) {
    throw new Error(`Không tải được danh sách phiên chat (HTTP ${res.status}).`);
  }
  const data = (await res.json()) as { items?: AiChatSessionSummary[] };
  return Array.isArray(data.items) ? data.items : [];
}

export async function createAiSession(
  channel: AiChatChannel,
  title: string | undefined,
  csrfToken: string,
): Promise<AiChatSessionSummary> {
  const payload: { channel: AiChatChannel; title?: string } = { channel };
  if (title && title.trim()) {
    payload.title = title.trim();
  }
  const res = await fetch("/api/v1/ai-chat/sessions", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Không tạo được phiên chat mới (HTTP ${res.status}).`);
  }
  return (await res.json()) as AiChatSessionSummary;
}

export async function getAiSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<AiChatSessionDetail> {
  const res = await fetch(`/api/v1/ai-chat/sessions/${encodeURIComponent(sessionId)}`, {
    credentials: "include",
    signal,
  });
  if (!res.ok) {
    throw new Error(`Không tải được nội dung phiên chat (HTTP ${res.status}).`);
  }
  return (await res.json()) as AiChatSessionDetail;
}

export async function renameAiSession(
  sessionId: string,
  title: string,
  csrfToken: string,
): Promise<AiChatSessionSummary> {
  const res = await fetch(`/api/v1/ai-chat/sessions/${encodeURIComponent(sessionId)}`, {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken,
    },
    body: JSON.stringify({ title }),
  });
  if (!res.ok) {
    throw new Error(`Không đổi được tên phiên chat (HTTP ${res.status}).`);
  }
  return (await res.json()) as AiChatSessionSummary;
}

export async function deleteAiSession(sessionId: string, csrfToken: string): Promise<void> {
  const res = await fetch(`/api/v1/ai-chat/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    credentials: "include",
    headers: { "X-CSRF-Token": csrfToken },
  });
  if (!res.ok) {
    throw new Error(`Không xóa được phiên chat (HTTP ${res.status}).`);
  }
}

export async function auditAiScriptApply(
  input: { kind: "indicator" | "strategy"; auto_fix_rounds: number },
  csrfToken: string,
): Promise<void> {
  const res = await fetch("/api/v1/ai-chat/audit-script-apply", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken,
    },
    body: JSON.stringify(input),
  });
  if (!res.ok) {
    throw new Error(`Không ghi được nhật ký áp dụng script AI (HTTP ${res.status}).`);
  }
}

/**
 * Trích khối mã Pine đầu tiên trong văn bản AI trả lời (dự phòng khi upstream không
 * trả `suggested_action` loại `script_propose`). Hỗ trợ cả ```pine, ``` chung có cú pháp
 * Pine, và mã Pine trần bắt đầu bằng //@version=5 / indicator( / strategy(.
 */
export function extractPineCodeBlock(text: string): string | null {
  const pineFence = /```(?:pine|pinescript)[^\S\r\n]*\r?\n([\s\S]*?)```/gi;
  for (const match of text.matchAll(pineFence)) {
    const code = match[1].replace(/\r?\n$/, "");
    if (code.trim()) return code;
  }

  const pineSignature = /\b(?:indicator|strategy)\s*\(|\/\/\s*@version\s*=\s*5|\bplot\s*\(/i;
  const genericFence = /```[a-zA-Z0-9_+-]*[^\S\r\n]*\r?\n([\s\S]*?)```/g;
  for (const match of text.matchAll(genericFence)) {
    const code = match[1].replace(/\r?\n$/, "");
    if (code.trim() && pineSignature.test(code)) return code;
  }

  const lines = text.split(/\r?\n/);
  const startIdx = lines.findIndex((line) => /^\s*(?:\/\/\s*@version\s*=\s*5|(?:indicator|strategy)\s*\()/i.test(line));
  if (startIdx >= 0) {
    const collected: string[] = [];
    for (let i = startIdx; i < lines.length; i += 1) {
      const line = lines[i];
      if (/^\s*```/.test(line)) break;
      if (collected.length > 0 && /^\s*(?:Lưu ý|Giải thích|Note:|Explanation:)/i.test(line)) break;
      collected.push(line);
    }
    const bare = collected.join("\n").trim();
    if (bare && /\bplot\s*\(|\bstrategy\.(?:entry|close)\s*\(/i.test(bare)) {
      return bare;
    }
  }
  return null;
}
