import type { AiChatMeta, AiHealthState, SuggestedAction } from "../../api/aiChat";
import { nf } from "../design/format";
import type { RouteId } from "../router";
import type { ActionCardStatus, ChatMessageItem, SkillExecutionResult } from "./types";

/** AI suggestions never execute without an explicit confirmation. */
export function isAutoExecutableAction(_action: SuggestedAction): boolean {
  return false;
}

export interface AiHealthDisplayMeta {
  tone: "ok" | "warn" | "err" | "muted";
  label: string;
  topbarTitle: string;
  subtitle: string;
}

function formatLatencyMs(latencyMs: number | null | undefined): string | null {
  if (typeof latencyMs !== "number" || !Number.isFinite(latencyMs) || latencyMs < 0) {
    return null;
  }
  return `${nf(Math.round(latencyMs), 0)} ms`;
}

export function aiHealthDisplayMeta(health: AiHealthState): AiHealthDisplayMeta {
  switch (health.status) {
    case "connected": {
      const latencyText = formatLatencyMs(health.latencyMs);
      return {
        tone: "ok",
        label: latencyText ? `Đã kết nối · ${latencyText}` : "Đã kết nối",
        topbarTitle: "Trợ lý AI (Ctrl J) — Đã kết nối",
        subtitle: "",
      };
    }
    case "degraded":
      return {
        tone: "warn",
        label: "Trợ lý AI chưa sẵn sàng",
        topbarTitle: "Trợ lý AI (Ctrl J) — Trợ lý AI chưa sẵn sàng",
        subtitle: "Dịch vụ AI tạm thời chưa sẵn sàng, vui lòng thử lại sau.",
      };
    case "unconfigured":
      return {
        tone: "warn",
        label: "Chưa cấu hình AI ở server",
        topbarTitle: "Trợ lý AI (Ctrl J) — Chưa cấu hình AI ở server",
        subtitle: "Tính năng trợ lý AI chưa được cấu hình trên máy chủ.",
      };
    case "offline":
      return {
        tone: "err",
        label: "Mất kết nối trợ lý AI",
        topbarTitle: "Trợ lý AI (Ctrl J) — Mất kết nối trợ lý AI",
        subtitle: "Không kết nối được dịch vụ AI. Vui lòng thử lại.",
      };
    case "checking":
    default:
      return {
        tone: "muted",
        label: "Đang kiểm tra kết nối...",
        topbarTitle: "Trợ lý AI (Ctrl J) — Đang kiểm tra kết nối",
        subtitle: "Đang kiểm tra trạng thái kết nối.",
      };
  }
}

export function getSuggestedPrompts(routeId: RouteId, symbol?: string | null): string[] {
  const sym = symbol?.trim() || "BTCUSDT";
  if (routeId === "bieu-do") {
    return [
      `Phân tích dữ liệu biểu đồ ${sym}`,
      "Bật RSI và Bollinger Bands",
      "Chuyển sang nến 1h",
      "Hiện FVG và Order Block",
    ];
  }
  if (routeId === "phan-tich") {
    const samplePrice = sym.toLocaleUpperCase("en-US") === "AAPL" ? "200" : "65000";
    return [
      `Giải thích tín hiệu kỹ thuật của ${sym}`,
      `Tạo cảnh báo giá ${sym} dưới ${samplePrice}`,
      "TWR và MDD khác nhau thế nào?",
    ];
  }
  if (routeId === "bao-cao" || routeId === "tong-quan" || routeId === "rui-ro" || routeId === "danh-muc") {
    return [
      "TWR là gì và tính như thế nào?",
      "Tạo tóm tắt danh mục kỳ 1M",
      "Tạo báo cáo danh mục kỳ 1M",
      "Mở Bàn biểu đồ mã AAPL",
    ];
  }
  return [
    "TWR là gì?",
    "Tạo cảnh báo giá BTCUSDT dưới 65000",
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
  return messages.map((msg) => (msg.id === messageId ? { ...msg, content: fullText, guardBlocked: true, suggestedAction: null, actionStatus: undefined } : msg));
}

export function applyStreamMeta(
  messages: readonly ChatMessageItem[],
  messageId: string,
  meta: AiChatMeta,
): ChatMessageItem[] {
  return messages.map((msg) => {
    if (msg.id !== messageId) return msg;
    const action = meta.guard_blocked || msg.guardBlocked ? null : meta.suggested_action;
    const hasAction = Boolean(action);
    const initialStatus: ActionCardStatus | undefined = hasAction
      ? isAutoExecutableAction(action!)
        ? "running"
        : "idle"
      : undefined;
    return {
      ...msg,
      sources: Array.isArray(meta.sources) ? meta.sources : [],
      disclaimer: meta.disclaimer ?? null,
      guardBlocked: Boolean(meta.guard_blocked || msg.guardBlocked),
      suggestedAction: action ?? null,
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
