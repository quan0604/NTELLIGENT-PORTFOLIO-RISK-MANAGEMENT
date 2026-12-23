import type { RangePreset } from "../v2/workspace/workspace-model";
import type { ChartType } from "../v3/chart/engine/draw";
import type { IndicatorId } from "../v3/chart/indicators";
import type { RouteId } from "../v3/router";
import type { WsInterval } from "./workspace";

export interface AiClientConfig {
  baseUrl: string;
  apiKey: string;
}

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

export interface AiUserContext {
  current_page?: RouteId;
  portfolio_label?: string;
  base_currency?: "VND" | "USD";
  as_of?: string;
  period?: string;
  facts?: AiFact[];
  charts?: AiChartSummary[];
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
    };

export interface AiChatMeta {
  session_id: string;
  sources: string[];
  suggested_action: SuggestedAction | null;
  disclaimer: string | null;
  guard_blocked: boolean;
}

export interface StreamHandlers {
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

export function getAiClientConfig(): AiClientConfig {
  const rawUrl = String(import.meta.env.VITE_AI_CHAT_URL ?? "").trim();
  const rawKey = String(import.meta.env.VITE_AI_CHAT_API_KEY ?? "").trim();
  return {
    baseUrl: rawUrl.replace(/\/+$/, ""),
    apiKey: rawKey,
  };
}

export function isAiConfigured(config: AiClientConfig = getAiClientConfig()): boolean {
  return Boolean(config.baseUrl.trim() && config.apiKey.trim());
}

export function getAiHostLabel(baseUrl: string = getAiClientConfig().baseUrl): string | null {
  const trimmed = baseUrl.trim().replace(/\/+$/, "");
  if (!trimmed) return null;
  try {
    return new URL(trimmed).host;
  } catch {
    return trimmed;
  }
}

export function createInitialAiHealth(config: AiClientConfig = getAiClientConfig()): AiHealthState {
  const configured = isAiConfigured(config);
  const missing: string[] = [];
  if (!config.baseUrl.trim()) missing.push("VITE_AI_CHAT_URL");
  if (!config.apiKey.trim()) missing.push("VITE_AI_CHAT_API_KEY");
  return {
    status: configured ? "checking" : "unconfigured",
    host: getAiHostLabel(config.baseUrl),
    ragChunks: null,
    lmConnected: null,
    chatModelLoaded: null,
    embedModelLoaded: null,
    models: [],
    latencyMs: null,
    checkedAt: null,
    detail: configured ? null : `Thiếu ${missing.join(" và ")} trong frontend/.env.local.`,
  };
}

function isAbortError(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === "AbortError") ||
    (err instanceof Error && err.name === "AbortError")
  );
}

interface HealthWire {
  status?: string;
  rag_chunks?: number;
  lm_studio?: {
    connected?: boolean;
    models?: string[];
    chat_model_loaded?: boolean;
    embed_model_loaded?: boolean;
    error?: string;
  };
}

export async function checkAiHealth(
  signal?: AbortSignal,
  config: AiClientConfig = getAiClientConfig(),
): Promise<AiHealthState> {
  const baseUrl = config.baseUrl.trim().replace(/\/+$/, "");
  const apiKey = config.apiKey.trim();
  const host = getAiHostLabel(baseUrl);

  const missing: string[] = [];
  if (!baseUrl) missing.push("VITE_AI_CHAT_URL");
  if (!apiKey) missing.push("VITE_AI_CHAT_API_KEY");
  if (missing.length > 0) {
    return {
      status: "unconfigured",
      host,
      ragChunks: null,
      lmConnected: null,
      chatModelLoaded: null,
      embedModelLoaded: null,
      models: [],
      latencyMs: null,
      checkedAt: Date.now(),
      detail: `Chưa cấu hình ${missing.join(" và ")} trong frontend/.env.local.`,
    };
  }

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
    const res = await fetch(`${baseUrl}/health`, { signal: controller.signal });
    const latencyMs = Math.max(0, Date.now() - startedAt);
    if (!res.ok) {
      return {
        status: "offline",
        host,
        ragChunks: null,
        lmConnected: false,
        chatModelLoaded: null,
        embedModelLoaded: null,
        models: [],
        latencyMs,
        checkedAt: Date.now(),
        detail: `AI server phản hồi HTTP ${res.status}. Kiểm tra tunnel hoặc backend AI.`,
      };
    }

    const data = (await res.json()) as HealthWire;
    const lm = data.lm_studio;
    const lmConnected = lm?.connected === true;
    const chatModelLoaded = typeof lm?.chat_model_loaded === "boolean" ? lm.chat_model_loaded : null;
    const embedModelLoaded = typeof lm?.embed_model_loaded === "boolean" ? lm.embed_model_loaded : null;
    const models = Array.isArray(lm?.models) ? lm.models.filter((m): m is string => typeof m === "string") : [];
    const ragChunks = typeof data.rag_chunks === "number" ? data.rag_chunks : null;

    const isHealthy = data.status === "ok" && lmConnected && chatModelLoaded !== false;
    let detail: string | null = null;
    if (!lmConnected) {
      detail = lm?.error ? `LM Studio chưa kết nối (${lm.error}).` : "LM Studio chưa kết nối.";
    } else if (chatModelLoaded === false) {
      detail = "LM Studio đã kết nối nhưng chưa nạp model chat.";
    } else if (data.status !== "ok") {
      detail = "AI server đang ở trạng thái degraded.";
    }

    return {
      status: isHealthy ? "connected" : "degraded",
      host,
      ragChunks,
      lmConnected,
      chatModelLoaded,
      embedModelLoaded,
      models,
      latencyMs,
      checkedAt: Date.now(),
      detail,
    };
  } catch (err) {
    const latencyMs = Math.max(0, Date.now() - startedAt);
    return {
      status: "offline",
      host,
      ragChunks: null,
      lmConnected: false,
      chatModelLoaded: null,
      embedModelLoaded: null,
      models: [],
      latencyMs,
      checkedAt: Date.now(),
      detail: timedOut
        ? "Hết thời gian chờ kết nối AI server (8s)."
        : isAbortError(err)
          ? "Đã hủy kiểm tra kết nối."
          : "Không kết nối được AI server. Kiểm tra Cloudflare Tunnel và CORS.",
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

  if (event === "delta" && typeof payload.text === "string") {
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
  body: { session_id: string; message: string; user_context?: AiUserContext },
  handlers: StreamHandlers,
  signal?: AbortSignal,
  config: AiClientConfig = getAiClientConfig(),
): Promise<void> {
  const baseUrl = config.baseUrl.trim().replace(/\/+$/, "");
  const apiKey = config.apiKey.trim();

  if (!baseUrl || !apiKey) {
    handlers.onError("Chưa cấu hình VITE_AI_CHAT_URL hoặc VITE_AI_CHAT_API_KEY trong frontend/.env.local.");
    return;
  }

  let res: Response;
  try {
    res = await fetch(`${baseUrl}/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": apiKey,
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (err) {
    if (signal?.aborted || isAbortError(err)) return;
    handlers.onError("Không kết nối được AI server. Kiểm tra Cloudflare Tunnel và CORS.");
    return;
  }

  if (res.status === 401) {
    handlers.onError("Sai hoặc thiếu X-API-Key kết nối AI server.");
    return;
  }
  if (res.status === 429) {
    handlers.onError("Bạn đang gửi tin nhắn quá nhanh. Vui lòng thử lại sau ít giây.");
    return;
  }
  if (!res.ok || !res.body) {
    handlers.onError(`Không kết nối được AI server (HTTP ${res.status}).`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        buffer += decoder.decode();
        break;
      }
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, "\n");
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        dispatchSseBlock(block, handlers);
      }
    }

    const trailing = buffer.replace(/\r\n/g, "\n");
    if (trailing.trim()) {
      for (const block of trailing.split("\n\n")) {
        dispatchSseBlock(block, handlers);
      }
    }
  } catch (err) {
    if (signal?.aborted || isAbortError(err)) return;
    handlers.onError("Kết nối streaming tới AI server bị gián đoạn.");
  }
}

export async function getAiHistory(
  sessionId: string,
  signal?: AbortSignal,
  config: AiClientConfig = getAiClientConfig(),
): Promise<AiHistoryMessage[]> {
  const baseUrl = config.baseUrl.trim().replace(/\/+$/, "");
  const apiKey = config.apiKey.trim();
  if (!baseUrl || !apiKey) return [];
  try {
    const res = await fetch(`${baseUrl}/sessions/${encodeURIComponent(sessionId)}/history`, {
      headers: { "X-API-Key": apiKey },
      signal,
    });
    if (!res.ok) return [];
    const data = (await res.json()) as { messages?: AiHistoryMessage[] };
    return Array.isArray(data.messages) ? data.messages : [];
  } catch {
    return [];
  }
}

export async function clearAiHistory(
  sessionId: string,
  config: AiClientConfig = getAiClientConfig(),
): Promise<void> {
  const baseUrl = config.baseUrl.trim().replace(/\/+$/, "");
  const apiKey = config.apiKey.trim();
  if (!baseUrl || !apiKey) return;
  await fetch(`${baseUrl}/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    headers: { "X-API-Key": apiKey },
  });
}
