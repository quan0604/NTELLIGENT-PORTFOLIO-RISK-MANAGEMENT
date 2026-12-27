import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import {
  clearAiHistory,
  getAiHistory,
  streamAiChat,
  type AiHealthState,
  type AiUserContext,
  type SuggestedAction,
} from "../../api/aiChat";
import { Icon } from "../design/icons";
import type { RouteId } from "../router";
import {
  aiHealthDisplayMeta,
  applyStreamDelta,
  applyStreamError,
  applyStreamMeta,
  applyStreamReplace,
  canStartActionExecution,
  finishStreamMessage,
  getSuggestedPrompts,
  isAutoExecutableAction,
  parseSafeBlocks,
  updateMessageActionState,
} from "./assistant-model";
import { formatActionParamsPreview } from "./skills";
import type { ChatMessageItem, SkillExecutionResult } from "./types";

export interface AssistantDrawerProps {
  open: boolean;
  csrfToken: string | null;
  routeId: RouteId;
  instrumentSymbol?: string | null;
  contextLabel: string;
  userContext: AiUserContext;
  draftPrompt: string | null;
  onConsumeDraftPrompt: () => void;
  health: AiHealthState;
  onRecheckHealth: () => void;
  onExecuteAction: (action: SuggestedAction) => Promise<SkillExecutionResult>;
  resolveReferencePrice?: (symbol: string) => number | null;
  onNavigateProfile: () => void;
  onClose: () => void;
  initialMessages?: ChatMessageItem[];
}

function renderInlineBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function SafeMessageBody({ text }: { text: string }) {
  const blocks = useMemo(() => parseSafeBlocks(text), [text]);
  if (blocks.length === 0) return null;
  return (
    <>
      {blocks.map((block, idx) => {
        if (block.kind === "ul") {
          return (
            <ul key={idx}>
              {block.items.map((item, itemIdx) => (
                <li key={itemIdx}>{renderInlineBold(item)}</li>
              ))}
            </ul>
          );
        }
        return (
          <p key={idx} className="ai-msg-content-text">
            {renderInlineBold(block.text)}
          </p>
        );
      })}
    </>
  );
}

function createMessageId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function AssistantDrawer({
  open,
  csrfToken,
  routeId,
  instrumentSymbol,
  contextLabel,
  userContext,
  draftPrompt,
  onConsumeDraftPrompt,
  health,
  onRecheckHealth,
  onExecuteAction,
  resolveReferencePrice,
  onNavigateProfile,
  onClose,
  initialMessages,
}: AssistantDrawerProps) {
  const [messages, setMessages] = useState<ChatMessageItem[]>(() => initialMessages ?? []);
  const [input, setInput] = useState("");
  const [attachContext, setAttachContext] = useState(true);
  const [sending, setSending] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const historyLoadedRef = useRef(Boolean(initialMessages));
  const abortRef = useRef<AbortController | null>(null);
  const inFlightActionsRef = useRef(new Set<string>());
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  const messagesRef = useRef<ChatMessageItem[]>(messages);
  messagesRef.current = messages;

  const healthMeta = useMemo(() => aiHealthDisplayMeta(health), [health]);
  const suggestions = useMemo(
    () => getSuggestedPrompts(routeId, instrumentSymbol),
    [routeId, instrumentSymbol],
  );

  useEffect(() => {
    if (!open) return;
    if (!historyLoadedRef.current && health.status !== "unconfigured") {
      historyLoadedRef.current = true;
      const controller = new AbortController();
      getAiHistory("drawer", controller.signal).then((history) => {
        if (controller.signal.aborted || history.length === 0) return;
        setMessages((prev) => {
          if (prev.length > 0) return prev;
          return history.map((m, idx) => ({
            id: `hist-${idx}`,
            role: m.role === "user" ? "user" : "assistant",
            content: m.content,
          }));
        });
      });
      return () => controller.abort();
    }
    return undefined;
  }, [open, health.status]);

  useEffect(() => {
    if (!open || !draftPrompt) return;
    setInput(draftPrompt);
    onConsumeDraftPrompt();
    const timer = window.setTimeout(() => {
      textareaRef.current?.focus();
    }, 60);
    return () => window.clearTimeout(timer);
  }, [open, draftPrompt, onConsumeDraftPrompt]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (!bodyRef.current) return;
    bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [messages.length, sending]);

  useEffect(() => () => {
    abortRef.current?.abort();
  }, []);

  const runActionForMessage = useCallback(
    async (messageId: string, action: SuggestedAction, forceImmediate = false) => {
      if (inFlightActionsRef.current.has(messageId)) return;
      const target = messagesRef.current.find((m) => m.id === messageId);
      if (!forceImmediate && !canStartActionExecution(target?.actionStatus)) return;
      inFlightActionsRef.current.add(messageId);
      setMessages((prev) => updateMessageActionState(prev, messageId, "running"));
      try {
        const result = await onExecuteAction(action);
        setMessages((prev) =>
          updateMessageActionState(prev, messageId, result.ok ? "done" : "error", result),
        );
      } catch (err) {
        const message = err instanceof Error && err.message.trim() ? err.message : "Lỗi không xác định khi thực thi thao tác.";
        setMessages((prev) =>
          updateMessageActionState(prev, messageId, "error", { ok: false, message }),
        );
      } finally {
        inFlightActionsRef.current.delete(messageId);
      }
    },
    [onExecuteAction],
  );

  const sendMessage = useCallback(
    async (rawText: string) => {
      const text = rawText.trim();
      if (!text || sending) return;

      const userMsgId = createMessageId("usr");
      const botMsgId = createMessageId("bot");
      setInput("");
      setSending(true);
      setMessages((prev) => [
        ...prev,
        { id: userMsgId, role: "user", content: text },
        { id: botMsgId, role: "assistant", content: "", streaming: true },
      ]);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await streamAiChat(
          {
            channel: "drawer",
            message: text,
            user_context: attachContext ? userContext : undefined,
          },
          {
            onDelta: (chunk) => {
              setMessages((prev) => applyStreamDelta(prev, botMsgId, chunk));
            },
            onReplace: (fullText) => {
              setMessages((prev) => applyStreamReplace(prev, botMsgId, fullText));
            },
            onMeta: (meta) => {
              setMessages((prev) => applyStreamMeta(prev, botMsgId, meta));
              if (meta.suggested_action && isAutoExecutableAction(meta.suggested_action)) {
                void runActionForMessage(botMsgId, meta.suggested_action, true);
              }
            },
            onError: (errMsg) => {
              setMessages((prev) => applyStreamError(prev, botMsgId, errMsg));
            },
            onDone: () => {
              setMessages((prev) => finishStreamMessage(prev, botMsgId));
            },
          },
          { csrfToken: csrfToken ?? "", signal: controller.signal },
        );
      } finally {
        setMessages((prev) => finishStreamMessage(prev, botMsgId));
        if (abortRef.current === controller) {
          abortRef.current = null;
          setSending(false);
        }
      }
    },
    [attachContext, csrfToken, runActionForMessage, sending, userContext],
  );

  const handleStop = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setSending(false);
  }, []);

  const handleClearHistory = useCallback(async () => {
    if (clearing || sending) return;
    setClearing(true);
    try {
      await clearAiHistory("drawer", csrfToken ?? "");
    } catch {
      // Vẫn xóa lịch sử hiển thị cục bộ để người dùng bắt đầu phiên mới
    } finally {
      setMessages([]);
      setClearing(false);
    }
  }, [clearing, csrfToken, sending]);

  const handleCopy = useCallback(async (messageId: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(messageId);
      window.setTimeout(() => {
        setCopiedId((cur) => (cur === messageId ? null : cur));
      }, 1600);
    } catch {
      /* Clipboard API may be unavailable */
    }
  }, []);

  const handleTextareaKeyDown = useCallback(
    (event: KeyboardEvent<HTMLTextAreaElement>) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        void sendMessage(input);
      }
    },
    [input, sendMessage],
  );

  return (
    <aside
      className={open ? "ai open" : "ai"}
      role="dialog"
      aria-label="Trợ lý AI"
      aria-hidden={!open}
    >
      <div className="ai-h">
        <div className="ai-mark" aria-hidden="true">
          <Icon name="spark" size={16} />
        </div>
        <h2>Trợ lý AI</h2>
        <div className="grow" />
        {messages.length > 0 ? (
          <button
            type="button"
            className="icon-btn"
            aria-label="Xóa hội thoại"
            title="Xóa hội thoại"
            disabled={clearing || sending}
            onClick={() => void handleClearHistory()}
          >
            <Icon name="eraser" size={16} />
          </button>
        ) : null}
        <button
          type="button"
          className="icon-btn"
          aria-label="Đóng trợ lý AI"
          title="Đóng (Esc)"
          onClick={onClose}
        >
          <Icon name="x" size={16} />
        </button>
      </div>

      <div className={`ai-conn-bar is-${health.status}`} role="status" aria-live="polite">
        <i className={`ai-status-dot is-${health.status}`} aria-hidden="true" />
        <div className="ai-conn-info">
          <div className="ai-conn-title">{healthMeta.label}</div>
          <div className="ai-conn-sub" title={healthMeta.subtitle}>
            {healthMeta.subtitle}
          </div>
        </div>
        <button
          type="button"
          className="ai-conn-retry"
          disabled={health.status === "checking"}
          onClick={onRecheckHealth}
        >
          <Icon name="refresh" size={13} />
          <span>Kiểm tra lại</span>
        </button>
      </div>

      <div className="ai-ctx">
        <button
          type="button"
          aria-pressed={attachContext}
          onClick={() => setAttachContext((prev) => !prev)}
          title="Bật/tắt đính kèm số liệu màn hình hiện tại (không gửi email/token)"
        >
          <Icon name="chart" size={13} />
          <span>{contextLabel}</span>
        </button>
      </div>

      <div ref={bodyRef} className="ai-body ai-body-scroll">
        {messages.length === 0 ? (
          <div className="ai-empty">
            <p>
              Hỏi đáp kiến thức tài chính, phân tích dữ liệu đang mở, hoặc yêu cầu thao tác nhanh trên biểu đồ và danh mục IPRM.
            </p>
            <div className="sugs">
              {suggestions.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="sug"
                  onClick={() => void sendMessage(prompt)}
                >
                  <Icon name="spark" size={14} />
                  <span>{prompt}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => {
            if (msg.role === "user") {
              return (
                <div key={msg.id} className="msg user">
                  <div className="bubble">{msg.content}</div>
                </div>
              );
            }

            const action = msg.suggestedAction;
            const previewItems = action ? formatActionParamsPreview(action, resolveReferencePrice) : [];
            const showConfirmCard = Boolean(action && !isAutoExecutableAction(action));
            const showAppliedChip = Boolean(action && isAutoExecutableAction(action));

            return (
              <div key={msg.id} className="msg bot">
                <div className="ai-mark" aria-hidden="true" style={{ width: 24, height: 24 }}>
                  <Icon name="spark" size={13} />
                </div>
                <div className="content">
                  {msg.streaming && !msg.content ? (
                    <div className="typing" aria-label="Đang trả lời">
                      <i />
                      <i />
                      <i />
                    </div>
                  ) : (
                    <>
                      <SafeMessageBody text={msg.content} />
                      {msg.streaming ? <span className="caret" aria-hidden="true" /> : null}
                    </>
                  )}

                  {msg.error ? (
                    <div className="ai-error-box" role="alert">
                      {msg.error}
                      {/chưa bật trợ lý/i.test(msg.error) ? (
                        <button type="button" className="btn sm" onClick={onNavigateProfile}>
                          Mở Hồ sơ để bật trợ lý AI
                        </button>
                      ) : null}
                    </div>
                  ) : null}

                  {msg.guardBlocked ? (
                    <div className="ai-guard-badge">
                      <Icon name="shield" size={12} />
                      <span>Đã áp dụng bộ lọc an toàn</span>
                    </div>
                  ) : null}

                  {showConfirmCard && action ? (
                    <div className="ai-action-card">
                      <div className="ai-action-head">
                        <Icon name="alert" size={14} />
                        <span>{action.label}</span>
                      </div>
                      {previewItems.length > 0 ? (
                        <div className="ai-action-params">
                          {previewItems.map((item) => (
                            <span key={item}>{item}</span>
                          ))}
                        </div>
                      ) : null}

                      {msg.actionStatus === "done" ? (
                        <div className="ai-action-status ok">
                          Đã thực hiện{msg.actionResult?.message ? `: ${msg.actionResult.message}` : "."}
                        </div>
                      ) : msg.actionStatus === "dismissed" ? (
                        <div className="ai-action-status">Đã bỏ qua thao tác này.</div>
                      ) : (
                        <>
                          {msg.actionStatus !== "running" ? <div className="ai-action-status">Chưa thực hiện. Kiểm tra và xác nhận nếu bạn muốn áp dụng.</div> : null}
                          {msg.actionStatus === "error" && msg.actionResult?.message ? (
                            <div className="ai-action-status err">{msg.actionResult.message}</div>
                          ) : null}
                          <div className="ai-action-btns">
                            <button
                              type="button"
                              className="btn sm pri"
                              disabled={msg.actionStatus === "running"}
                              onClick={() => void runActionForMessage(msg.id, action)}
                            >
                              {msg.actionStatus === "running"
                                ? "Đang thực hiện..."
                                : msg.actionStatus === "error"
                                  ? "Thử lại"
                                  : "Xác nhận"}
                            </button>
                            <button
                              type="button"
                              className="btn sm"
                              disabled={msg.actionStatus === "running"}
                              onClick={() =>
                                setMessages((prev) =>
                                  updateMessageActionState(prev, msg.id, "dismissed"),
                                )
                              }
                            >
                              Bỏ qua
                            </button>
                            {msg.actionResult?.openProfileHint ? (
                              <button
                                type="button"
                                className="btn sm"
                                onClick={onNavigateProfile}
                              >
                                Mở Hồ sơ
                              </button>
                            ) : null}
                          </div>
                        </>
                      )}

                      {msg.actionResult?.summary ? (
                        <div className="ai-summary-box">
                          <strong>{msg.actionResult.summary.output.headline}</strong>
                          <ul>
                            {msg.actionResult.summary.output.statements.map((st, idx) => (
                              <li key={idx}>{st.text}</li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                    </div>
                  ) : null}

                  {showAppliedChip && action ? (
                    <div className={`ai-applied-chip${msg.actionStatus === "error" ? " err" : ""}`}>
                      <Icon name={msg.actionStatus === "error" ? "warn" : "check"} size={12} />
                      <span>
                        {msg.actionStatus === "error"
                          ? `Không áp dụng được: ${action.label}`
                          : msg.actionStatus === "running"
                            ? `Đang áp dụng: ${action.label}`
                            : `Đã áp dụng: ${action.label}`}
                      </span>
                    </div>
                  ) : null}

                  {msg.disclaimer ? <div className="ai-disclaimer">{msg.disclaimer}</div> : null}

                  {msg.sources && msg.sources.length > 0 ? (
                    <div className="src">
                      <span>Nguồn:</span>
                      {msg.sources.map((src) => (
                        <span key={src} className="ai-src-chip">
                          {src}
                        </span>
                      ))}
                    </div>
                  ) : null}

                  {!msg.streaming && msg.content ? (
                    <div className="acts">
                      <button
                        type="button"
                        className="ai-msg-action-btn"
                        aria-label="Sao chép câu trả lời"
                        onClick={() => void handleCopy(msg.id, msg.content)}
                      >
                        <Icon name={copiedId === msg.id ? "check" : "copy"} size={13} />
                        <span>{copiedId === msg.id ? "Đã chép" : "Sao chép"}</span>
                      </button>
                    </div>
                  ) : null}
                </div>
              </div>
            );
          })
        )}
      </div>

      <div className="ai-comp">
        <div className="ai-box">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            placeholder="Nhập câu hỏi hoặc lệnh biểu đồ..."
            aria-label="Câu hỏi gửi trợ lý AI"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleTextareaKeyDown}
          />
          {sending ? (
            <button
              type="button"
              className="ai-send ai-stop"
              aria-label="Dừng trả lời"
              title="Dừng trả lời"
              onClick={handleStop}
            >
              <Icon name="stop" size={16} />
            </button>
          ) : (
            <button
              type="button"
              className="ai-send"
              aria-label="Gửi tin nhắn"
              title="Gửi (Enter)"
              disabled={!input.trim()}
              onClick={() => void sendMessage(input)}
            >
              <Icon name="send" size={16} />
            </button>
          )}
        </div>
        <div className="ai-foot">
          <span>Chỉ hỗ trợ phân tích &amp; thao tác trên IPRM, không khuyến nghị đầu tư.</span>
        </div>
      </div>
    </aside>
  );
}
