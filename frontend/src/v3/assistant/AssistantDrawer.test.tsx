import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { AiHealthState } from "../../api/aiChat";
import { AssistantDrawer, handleRenameInputKeyDown } from "./AssistantDrawer";
import {
  aiHealthDisplayMeta,
  applyStreamDelta,
  applyStreamMeta,
  applyStreamReplace,
  canStartActionExecution,
  getSuggestedPrompts,
  isAutoExecutableAction,
  parseSafeBlocks,
} from "./assistant-model";
import type { ChatMessageItem } from "./types";

const CONNECTED_HEALTH: AiHealthState = {
  status: "connected",
  host: "demo.trycloudflare.com",
  ragChunks: 20,
  lmConnected: true,
  chatModelLoaded: true,
  embedModelLoaded: true,
  models: ["qwen2.5-3b-instruct"],
  latencyMs: 120,
  checkedAt: 1700000000000,
  detail: null,
};

describe("assistant-model", () => {
  it("does not offer an action when the safety guard blocks the response", () => {
    const messages: ChatMessageItem[] = [{ id: "bot", role: "assistant", content: "", streaming: true }];
    const result = applyStreamMeta(messages, "bot", {
      session_id: "test", sources: [], disclaimer: null, guard_blocked: true,
      suggested_action: { type: "navigate_page", label: "Mở biểu đồ", params: { route: "bieu-do" }, confirm_required: false },
    });
    expect(result[0].suggestedAction).toBeNull();
  });
  it("overwrites accumulated delta text completely on replace event", () => {
    const start: ChatMessageItem[] = [{ id: "b1", role: "assistant", content: "", streaming: true }];
    const streamed = applyStreamDelta(start, "b1", "Bạn nên mua VNM ngay");
    expect(streamed[0].content).toBe("Bạn nên mua VNM ngay");

    const replaced = applyStreamReplace(streamed, "b1", "Tôi không đưa ra khuyến nghị đầu tư.");
    expect(replaced[0].content).toBe("Tôi không đưa ra khuyến nghị đầu tư.");
    expect(replaced[0].guardBlocked).toBe(true);
    const withAction: ChatMessageItem[] = [{ id: "b1", role: "assistant", content: "", suggestedAction: { type: "navigate_page", label: "Mở", params: { route: "bieu-do" }, confirm_required: false } }];
    expect(applyStreamReplace(withAction, "b1", "Không thể thực hiện.")[0].suggestedAction).toBeNull();
  });

  it("blocks duplicate execution while running or after done/dismissed", () => {
    expect(canStartActionExecution(undefined)).toBe(true);
    expect(canStartActionExecution("idle")).toBe(true);
    expect(canStartActionExecution("error")).toBe(true);
    expect(canStartActionExecution("running")).toBe(false);
    expect(canStartActionExecution("done")).toBe(false);
    expect(canStartActionExecution("dismissed")).toBe(false);
  });

  it("maps every health status cleanly without leaking tunnel host or LM Studio details", () => {
    const connected = aiHealthDisplayMeta({
      ...CONNECTED_HEALTH,
      latencyMs: 1584.122505999403,
    });
    expect(connected.label).toBe("Đã kết nối · 1.584 ms");
    expect(connected.subtitle).toBe("");
    expect(connected.topbarTitle).not.toContain("trycloudflare.com");
    expect(connected.label).not.toContain("LM Studio");
    expect(connected.subtitle).not.toContain("LM Studio");
    expect(connected.subtitle).not.toContain("trycloudflare.com");

    const degraded = aiHealthDisplayMeta({
      ...CONNECTED_HEALTH,
      status: "degraded",
      lmConnected: false,
      detail: "LM Studio offline",
    });
    expect(degraded.tone).toBe("warn");
    expect(degraded.label).not.toContain("LM Studio");
    expect(degraded.subtitle).not.toContain("trycloudflare.com");
    expect(degraded.subtitle).not.toContain("LM Studio");

    const offline = aiHealthDisplayMeta({
      ...CONNECTED_HEALTH,
      status: "offline",
      lmConnected: false,
      detail: "Mất mạng",
    });
    expect(offline.tone).toBe("err");
    expect(offline.subtitle).not.toContain("trycloudflare.com");

    expect(aiHealthDisplayMeta({ ...CONNECTED_HEALTH, status: "unconfigured", host: null, detail: "Thiếu env" }).label).toContain("Chưa cấu hình");
    const checking = aiHealthDisplayMeta({ ...CONNECTED_HEALTH, status: "checking" });
    expect(checking.tone).toBe("muted");
    expect(checking.subtitle).not.toContain("trycloudflare.com");
  });

  it("uses BTCUSDT / AAPL instead of hardcoded VNM in suggested prompts", () => {
    const routes = ["bieu-do", "phan-tich", "bao-cao", "tong-quan", "rui-ro", "danh-muc", "canh-bao"] as const;
    for (const routeId of routes) {
      const prompts = getSuggestedPrompts(routeId, null);
      expect(prompts.join(" | ")).not.toContain("VNM");
    }
    expect(getSuggestedPrompts("bieu-do", null).join(" | ")).toContain("BTCUSDT");
    expect(getSuggestedPrompts("tong-quan", null).join(" | ")).toContain("AAPL");
    expect(getSuggestedPrompts("canh-bao", null).join(" | ")).toContain("BTCUSDT");
  });

  it("enforces client-side allowlist so write skills never auto-execute even if confirm_required is false", () => {
    expect(
      isAutoExecutableAction({
        type: "price_alert",
        label: "Alert",
        params: { symbol: "VNM", target_price: 65000 },
        confirm_required: false as unknown as true,
      }),
    ).toBe(false);
    expect(
      isAutoExecutableAction({
        type: "watchlist_add",
        label: "Flag",
        params: { symbol: "VNM" },
        confirm_required: false as unknown as true,
      }),
    ).toBe(false);
    expect(
      isAutoExecutableAction({
        type: "chart_indicator",
        label: "RSI",
        params: { action: "enable", indicators: ["rsi"] },
        confirm_required: false,
      }),
    ).toBe(false);
  });

  it("parses safe text blocks into paragraphs and bullet lists", () => {
    const blocks = parseSafeBlocks("Đoạn **đầu**\n\n- Mục 1\n- Mục 2");
    expect(blocks.length).toBe(2);
    expect(blocks[0].kind).toBe("p");
    expect(blocks[1].kind).toBe("ul");
  });
});

describe("AssistantDrawer SSR", () => {
  const baseProps = {
    csrfToken: "csrf-test",
    routeId: "bieu-do" as const,
    instrumentSymbol: "VNM",
    contextLabel: "Bàn biểu đồ · VNM (1h)",
    userContext: { current_page: "bieu-do" as const },
    draftPrompt: null,
    onConsumeDraftPrompt: vi.fn(),
    health: CONNECTED_HEALTH,
    onRecheckHealth: vi.fn(),
    onExecuteAction: vi.fn(),
    onNavigateProfile: vi.fn(),
    onClose: vi.fn(),
  };

  it("renders closed and open dialog states with connection bar and empty suggestions", () => {
    const closed = renderToStaticMarkup(<AssistantDrawer {...baseProps} open={false} initialMessages={[]} />);
    expect(closed).toContain('class="ai"');

    const open = renderToStaticMarkup(<AssistantDrawer {...baseProps} open={true} initialMessages={[]} />);
    expect(open).toContain('class="ai open"');
    expect(open).toContain('role="dialog"');
    expect(open).toContain('aria-label="Trợ lý AI"');
    expect(open).toContain("Đã kết nối · 120 ms");
    expect(open).not.toContain("demo.trycloudflare.com");
    expect(open).not.toContain("LM Studio");
    expect(open).toContain("Kiểm tra lại");
    expect(open).toContain('class="sugs"');
  });

  it("renders confirmation card, applied chip, sources, disclaimer, guard badge, and escapes raw HTML", () => {
    const messages: ChatMessageItem[] = [
      {
        id: "m1",
        role: "assistant",
        content: "<script>alert(1)</script> nội dung an toàn",
        sources: ["twr.md"],
        disclaimer: "Không phải khuyến nghị đầu tư.",
        guardBlocked: true,
        suggestedAction: {
          type: "price_alert",
          label: "Tạo cảnh báo giá VNM dưới 65000",
          params: { symbol: "VNM", target_price: 65000, condition: "below" },
          confirm_required: true,
        },
        actionStatus: "idle",
      },
      {
        id: "m2",
        role: "assistant",
        content: "Đã bật chỉ báo.",
        suggestedAction: {
          type: "chart_indicator",
          label: "Bật RSI",
          params: { action: "enable", indicators: ["rsi"] },
          confirm_required: false,
        },
        actionStatus: "done",
      },
    ];

    const html = renderToStaticMarkup(<AssistantDrawer {...baseProps} open={true} initialMessages={messages} />);
    expect(html).not.toContain("<script>alert(1)</script>");
    expect(html).toContain("&lt;script&gt;alert(1)&lt;/script&gt;");
    expect(html).toContain("twr.md");
    expect(html).toContain("Không phải khuyến nghị đầu tư.");
    expect(html).toContain("Đã áp dụng bộ lọc an toàn");
    expect(html).toContain("Xác nhận");
    expect(html).toContain("Chưa thực hiện");
    expect(html).toContain("Bỏ qua");
    expect(html).toContain("Đã thực hiện");
    expect(html).toContain("Bật RSI");

    const spoofed: ChatMessageItem[] = [
      {
        id: "m-spoof",
        role: "assistant",
        content: "Thao tác bị giả mạo.",
        suggestedAction: {
          type: "price_alert",
          label: "Tạo cảnh báo spoof",
          params: { symbol: "VNM", target_price: 65000 },
          confirm_required: false as unknown as true,
        },
        actionStatus: "idle",
      },
    ];
    const spoofHtml = renderToStaticMarkup(<AssistantDrawer {...baseProps} open={true} initialMessages={spoofed} />);
    expect(spoofHtml).toContain("Xác nhận");
    expect(spoofHtml).not.toContain("Đã áp dụng:");
  });

  it("shows a profile CTA when the assistant is disabled (403 assistant_disabled)", () => {
    const messages: ChatMessageItem[] = [
      {
        id: "m-disabled",
        role: "assistant",
        content: "",
        error: "Bạn chưa bật trợ lý AI. Hãy mở trang Hồ sơ để bật trợ lý AI rồi thử lại.",
      },
    ];
    const html = renderToStaticMarkup(<AssistantDrawer {...baseProps} open={true} initialMessages={messages} />);
    expect(html).toContain("Mở Hồ sơ để bật trợ lý AI");
  });

  it("renders header controls for saved sessions and new chat, plus searchable sessions panel with snippets", () => {
    const sessions = [
      {
        id: "11111111-2222-3333-4444-555555555555",
        channel: "drawer" as const,
        title: "Phân tích BTCUSDT khung 1h",
        message_count: 6,
        preview: "Vùng hỗ trợ gần nhất ở 85,000",
        match_snippet: "…tỷ lệ VaR 95% của BTCUSDT tăng nhẹ…",
        created_at: "2026-12-27T08:00:00Z",
        updated_at: "2026-12-27T09:30:00Z",
      },
    ];
    const html = renderToStaticMarkup(
      <AssistantDrawer {...baseProps} open={true} initialMessages={[]} initialSessions={sessions} />,
    );
    expect(html).toContain("Phiên chat");
    expect(html).toContain("+ Chat mới");
    expect(html).toContain("Tìm trong các đoạn chat...");
    expect(html).toContain("Phân tích BTCUSDT khung 1h");
    expect(html).toContain("6 tin nhắn");
    expect(html).toContain("…tỷ lệ VaR 95% của BTCUSDT tăng nhẹ…");
  });

  it("stops Escape propagation during inline session rename so the sessions panel stays open", () => {
    const preventDefault = vi.fn();
    const stopPropagation = vi.fn();
    const onCancel = vi.fn();
    const onCommit = vi.fn();

    handleRenameInputKeyDown(
      { key: "Escape", preventDefault, stopPropagation },
      { onCommit, onCancel },
    );

    expect(preventDefault).toHaveBeenCalledTimes(1);
    expect(stopPropagation).toHaveBeenCalledTimes(1);
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onCommit).not.toHaveBeenCalled();
  });
});
