import type { AiChatMeta, AiHealthState, SuggestedAction } from "../../api/aiChat";
import type { RouteId } from "../router";
import type { ActionCardStatus, ChatMessageItem, SkillExecutionResult } from "./types";

const AUTO_EXECUTABLE_TYPES = new Set<SuggestedAction["type"]>([
  "chart_view",
  "chart_indicator",
  "chart_price_action",
  "navigate_page",
]);

/** Chỉ cho phép tự áp dụng nhóm B (điều khiển UI/biểu đồ); mọi skill ghi dữ liệu luôn phải qua xác nhận. */
export function isAutoExecutableAction(action: SuggestedAction): boolean {
  return AUTO_EXECUTABLE_TYPES.has(action.type) && action.confirm_required === false;
}

export interface AiHealthDisplayMeta {
  tone: "ok" | "warn" | "err" | "muted";
  label: string;
  topbarTitle: string;
  subtitle: string;
}

export function aiHealthDisplayMeta(health: AiHealthState): AiHealthDisplayMeta {
  switch (health.status) {
    case "connected": {
      const parts: string[] = [];
      if (health.host) parts.push(health.host);
      if (typeof health.ragChunks === "number") parts.push(`RAG: ${health.ragChunks} chunks`);
      if (typeof health.latencyMs === "number") parts.push(`${health.latencyMs} ms`);
      parts.push("LM Studio: OK");
      return {
        tone: "ok",
        label: "Đã kết nối",
        topbarTitle: `Trợ lý AI (Ctrl J) — Đã kết nối${health.host ? ` · ${health.host}` : ""}`,
        subtitle: parts.join(" · "),
      };
    }
    case "degraded": {
      const parts: string[] = [];
      if (health.host) parts.push(health.host);
      if (typeof health.ragChunks === "number") parts.push(`RAG: ${health.ragChunks} chunks`);
      if (health.detail) parts.push(health.detail);
      return {
        tone: "warn",
        label: "LM Studio chưa sẵn sàng",
        topbarTitle: "Trợ lý AI (Ctrl J) — LM Studio chưa sẵn sàng",
        subtitle: parts.join(" · ") || "AI server chạy nhưng LM Studio chưa sẵn sàng.",
      };
    }
    case "unconfigured":
      return {
        tone: "warn",
        label: "Chưa cấu hình .env.local",
        topbarTitle: "Trợ lý AI (Ctrl J) — Chưa cấu hình .env.local",
        subtitle: health.detail ?? "AI server chưa được cấu hình phía backend (IPRM_AI_CHAT_URL).",
      };
    case "offline": {
      const parts: string[] = [];
      if (health.host) parts.push(health.host);
      parts.push(health.detail ?? "Không kết nối được AI server.");
      return {
        tone: "err",
        label: "Mất kết nối AI server",
        topbarTitle: "Trợ lý AI (Ctrl J) — Mất kết nối AI server",
        subtitle: parts.join(" · "),
      };
    }
    case "checking":
    default:
      return {
        tone: "muted",
        label: "Đang kiểm tra kết nối...",
        topbarTitle: "Trợ lý AI (Ctrl J) — Đang kiểm tra kết nối",
        subtitle: health.host ? `Đang gọi ${health.host}/health` : "Đang kiểm tra trạng thái AI server.",
      };
  }
}

export function getSuggestedPrompts(routeId: RouteId, symbol?: string | null): string[] {
  const sym = symbol?.trim() || "VNM";
  if (routeId === "bieu-do") {
    return [
      `Phân tích dữ liệu biểu đồ ${sym}`,
      "Bật RSI và Bollinger Bands",
      "Chuyển sang nến 1h",
      "Hiện FVG và Order Block",
    ];
  }
  if (routeId === "phan-tich") {
    return [
      `Giải thích tín hiệu kỹ thuật của ${sym}`,
      `Tạo cảnh báo giá ${sym} dưới 65000`,
      "TWR và MDD khác nhau thế nào?",
    ];
  }
  if (routeId === "bao-cao" || routeId === "tong-quan" || routeId === "rui-ro" || routeId === "danh-muc") {
    return [
      "TWR là gì và tính như thế nào?",
      "Tạo tóm tắt danh mục kỳ 1M",
      "Tạo báo cáo danh mục kỳ 1M",
      "Mở Bàn biểu đồ mã VNM",
    ];
  }
  return [
    "TWR là gì?",
    "Tạo cảnh báo giá VNM dưới 65000",
    "Mở Bàn biểu đồ và bật RSI",
  ];
}

export function canStartActionExecution(status?: ActionCardStatus): boolean {
  return status === undefined || status === "idle" || status === "error";
}

export function applyStreamDelta(
  messages: readonly ChatMessageItem[],
  messageId: string,
  chunk: string,
): ChatMessageItem[] {
  return messages.map((msg) => (msg.id === messageId ? { ...msg, content: msg.content + chunk } : msg));
}

export function applyStreamReplace(
  messages: readonly ChatMessageItem[],
  messageId: string,
  fullText: string,
): ChatMessageItem[] {
  return messages.map((msg) => (msg.id === messageId ? { ...msg, content: fullText, guardBlocked: true } : msg));
}

export function applyStreamMeta(
  messages: readonly ChatMessageItem[],
  messageId: string,
  meta: AiChatMeta,
): ChatMessageItem[] {
  return messages.map((msg) => {
    if (msg.id !== messageId) return msg;
    const hasAction = Boolean(meta.suggested_action);
    const initialStatus: ActionCardStatus | undefined = hasAction
      ? isAutoExecutableAction(meta.suggested_action!)
        ? "running"
        : "idle"
      : undefined;
    return {
      ...msg,
      sources: Array.isArray(meta.sources) ? meta.sources : [],
      disclaimer: meta.disclaimer ?? null,
      guardBlocked: Boolean(meta.guard_blocked || msg.guardBlocked),
      suggestedAction: meta.suggested_action ?? null,
      actionStatus: initialStatus,
    };
  });
}

export function applyStreamError(
  messages: readonly ChatMessageItem[],
  messageId: string,
  errorText: string,
): ChatMessageItem[] {
  return messages.map((msg) => (msg.id === messageId ? { ...msg, error: errorText, streaming: false } : msg));
}

export function finishStreamMessage(
  messages: readonly ChatMessageItem[],
  messageId: string,
): ChatMessageItem[] {
  return messages.map((msg) => (msg.id === messageId ? { ...msg, streaming: false } : msg));
}

export function updateMessageActionState(
  messages: readonly ChatMessageItem[],
  messageId: string,
  actionStatus: ActionCardStatus,
  actionResult?: SkillExecutionResult | null,
): ChatMessageItem[] {
  return messages.map((msg) =>
    msg.id === messageId
      ? { ...msg, actionStatus, ...(actionResult !== undefined ? { actionResult } : {}) }
      : msg,
  );
}

export type SafeTextBlock =
  | { kind: "p"; text: string }
  | { kind: "ul"; items: string[] };

export function parseSafeBlocks(text: string): SafeTextBlock[] {
  const normalized = text.replace(/\r\n/g, "\n").trim();
  if (!normalized) return [];
  const rawBlocks = normalized.split(/\n{2,}/);
  const out: SafeTextBlock[] = [];

  for (const raw of rawBlocks) {
    const lines = raw.split("\n").map((l) => l.trimEnd()).filter((l) => l.trim().length > 0);
    if (lines.length === 0) continue;
    const isList = lines.every((l) => /^[-*•]\s+/.test(l.trim()));
    if (isList) {
      out.push({
        kind: "ul",
        items: lines.map((l) => l.trim().replace(/^[-*•]\s+/, "")),
      });
    } else {
      out.push({
        kind: "p",
        text: lines.join("\n"),
      });
    }
  }
  return out;
}
