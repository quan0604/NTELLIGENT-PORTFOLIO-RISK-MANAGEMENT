import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import {
  deleteAiSession,
  getAiSession,
  listAiSessions,
  renameAiSession,
  streamAiChat,
  type AiChatSavedMessage,
  type AiChatSessionSummary,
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
import { inferPriceAlertActionFromPrompt } from "./price-alert-normalize";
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
  initialSessions?: AiChatSessionSummary[];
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

function mapSavedMessages(saved: AiChatSavedMessage[]): ChatMessageItem[] {
  return saved.map((m) => ({
    id: `saved-${m.id}`,
    role: m.role === "user" ? "user" : "assistant",
    content: m.content,
  }));
}

function formatSessionUpdatedAt(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  try {
    return new Intl.DateTimeFormat("vi-VN", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    }).format(dt);
  } catch {
    return iso.slice(0, 16).replace("T", " ");
  }
}

function isAbortErr(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === "AbortError") ||
    (err instanceof Error && err.name === "AbortError")
  );
}

export function handleRenameInputKeyDown(
  event: Pick<KeyboardEvent<HTMLInputElement>, "key" | "preventDefault" | "stopPropagation">,
  handlers: { onCommit: () => void; onCancel: () => void },
): void {
  if (event.key === "Enter") {
    event.preventDefault();
    handlers.onCommit();
  } else if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    handlers.onCancel();
  }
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
  initialSessions,
}: AssistantDrawerProps) {
  const [messages, setMessages] = useState<ChatMessageItem[]>(() => initialMessages ?? []);
  const [input, setInput] = useState("");
  const [attachContext, setAttachContext] = useState(true);
  const [sending, setSending] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [sessions, setSessions] = useState<AiChatSessionSummary[]>(() => initialSessions ?? []);
  const [sessionsOpen, setSessionsOpen] = useState<boolean>(() => Boolean(initialSessions));
  const [searchQuery, setSearchQuery] = useState("");
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [loadingSessionId, setLoadingSessionId] = useState<string | null>(null);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [mutatingSessionId, setMutatingSessionId] = useState<string | null>(null);

  const historyLoadedRef = useRef(Boolean(initialMessages) || Boolean(initialSessions));
  const initialLoadAbortRef = useRef<AbortController | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const searchAbortRef = useRef<AbortController | null>(null);
  const sessionLoadAbortRef = useRef<AbortController | null>(null);
  const activeSessionIdRef = useRef<string | null>(activeSessionId);
  activeSessionIdRef.current = activeSessionId;
  const searchQueryRef = useRef(searchQuery);
  searchQueryRef.current = searchQuery;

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

  // Gỡ focus bên trong drawer khi đóng để tránh cảnh báo trình duyệt "Blocked aria-hidden on an element".
  useEffect(() => {
    if (open) return;
    if (typeof document !== "undefined" && document.activeElement instanceof HTMLElement) {
      if (document.activeElement.closest(".ai-drawer")) {
        document.activeElement.blur();
      }
    }
  }, [open]);

  // Tải danh sách phiên đã lưu từ PostgreSQL (độc lập với trạng thái kết nối AI upstream).
  useEffect(() => {
    if (!open || historyLoadedRef.current || sessionsOpen) return;
    initialLoadAbortRef.current?.abort();
    const controller = new AbortController();
    initialLoadAbortRef.current = controller;
    listAiSessions("drawer", undefined, controller.signal)
      .then((items) => {
        if (controller.signal.aborted || initialLoadAbortRef.current !== controller) return;
        setSessions(items);
        if (items.length > 0 && messagesRef.current.length === 0 && !activeSessionIdRef.current) {
          const latestId = items[0].id;
          return getAiSession(latestId, controller.signal).then((detail) => {
            if (controller.signal.aborted || initialLoadAbortRef.current !== controller) return;
            if (messagesRef.current.length > 0 || activeSessionIdRef.current) {
              historyLoadedRef.current = true;
              return;
            }
            historyLoadedRef.current = true;
            setActiveSessionId(detail.session.id);
            activeSessionIdRef.current = detail.session.id;
            setMessages(mapSavedMessages(detail.messages));
          });
        }
        historyLoadedRef.current = true;
        return undefined;
      })
      .catch(() => {
        // Không đánh dấu historyLoadedRef khi lỗi/abort để lần mở lại sau vẫn thử tải lại được.
      });
    return () => {
      controller.abort();
      if (initialLoadAbortRef.current === controller) {
        initialLoadAbortRef.current = null;
      }
    };
  }, [open, sessionsOpen]);

  // Tìm kiếm & làm mới danh sách phiên với debounce 250ms và AbortController chống race.
  useEffect(() => {
    if (!open || !sessionsOpen) return;
    initialLoadAbortRef.current?.abort();
    const delay = searchQuery.trim() ? 250 : 0;
    const timer = window.setTimeout(() => {
      searchAbortRef.current?.abort();
      const controller = new AbortController();
      searchAbortRef.current = controller;
      setSessionsLoading(true);
      setSessionsError(null);
      listAiSessions("drawer", searchQuery, controller.signal)
        .then((items) => {
          if (controller.signal.aborted || searchAbortRef.current !== controller) return;
          setSessions(items);
        })
        .catch((err) => {
          if (controller.signal.aborted || isAbortErr(err)) return;
          setSessionsError(err instanceof Error ? err.message : "Không tải được danh sách phiên chat.");
        })
        .finally(() => {
          if (!controller.signal.aborted && searchAbortRef.current === controller) {
            setSessionsLoading(false);
          }
        });
    }, delay);

    return () => {
      window.clearTimeout(timer);
      searchAbortRef.current?.abort();
    };
  }, [open, sessionsOpen, searchQuery]);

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
        if (sessionsOpen) {
          setSessionsOpen(false);
          setEditingSessionId(null);
        } else {
          onClose();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, sessionsOpen, onClose]);

  useEffect(() => {
    if (!bodyRef.current) return;
    bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [messages.length, sending]);

  useEffect(() => () => {
    initialLoadAbortRef.current?.abort();
    abortRef.current?.abort();
    searchAbortRef.current?.abort();
    sessionLoadAbortRef.current?.abort();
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

      historyLoadedRef.current = true;
      initialLoadAbortRef.current?.abort();
      sessionLoadAbortRef.current?.abort();
      sessionLoadAbortRef.current = null;
      setLoadingSessionId(null);

      const controller = new AbortController();
      abortRef.current = controller;
      const targetSessionId = activeSessionIdRef.current ?? undefined;
      const isCurrentStream = () => !controller.signal.aborted && abortRef.current === controller;

      try {
        await streamAiChat(
          {
            channel: "drawer",
            session_id: targetSessionId,
            message: text,
            user_context: attachContext ? userContext : undefined,
          },
          {
            onSession: ({ id, title }) => {
              if (!isCurrentStream()) return;
              setActiveSessionId(id);
              activeSessionIdRef.current = id;
              setSessions((prev) => {
                const nowIso = new Date().toISOString();
                const existing = prev.find((item) => item.id === id);
                if (existing) {
                  return [
                    { ...existing, title, updated_at: nowIso },
                    ...prev.filter((item) => item.id !== id),
                  ];
                }
                return [
                  {
                    id,
                    channel: "drawer",
                    title,
                    message_count: 1,
                    preview: text.slice(0, 120),
                    match_snippet: null,
                    created_at: nowIso,
                    updated_at: nowIso,
                  },
                  ...prev,
                ];
              });
            },
            onDelta: (chunk) => {
              if (!isCurrentStream()) return;
              setMessages((prev) => applyStreamDelta(prev, botMsgId, chunk));
            },
            onReplace: (fullText) => {
              if (!isCurrentStream()) return;
              setMessages((prev) => applyStreamReplace(prev, botMsgId, fullText));
            },
            onMeta: (meta) => {
              if (!isCurrentStream()) return;
              const effectiveAction =
                meta.suggested_action
                ?? (!meta.guard_blocked ? inferPriceAlertActionFromPrompt(text, instrumentSymbol) : null);
              const effectiveMeta = effectiveAction && !meta.suggested_action
                ? { ...meta, suggested_action: effectiveAction }
                : meta;
              setMessages((prev) => applyStreamMeta(prev, botMsgId, effectiveMeta));
              if (effectiveMeta.suggested_action && isAutoExecutableAction(effectiveMeta.suggested_action)) {
                void runActionForMessage(botMsgId, effectiveMeta.suggested_action, true);
              }
            },
            onError: (errMsg) => {
              if (!isCurrentStream()) return;
              setMessages((prev) => applyStreamError(prev, botMsgId, errMsg));
            },
            onDone: () => {
              if (!isCurrentStream()) return;
              setMessages((prev) => finishStreamMessage(prev, botMsgId));
            },
          },
          { csrfToken: csrfToken ?? "", signal: controller.signal },
        );
      } finally {
        setMessages((prev) => finishStreamMessage(prev, botMsgId));
        const wasCurrent = abortRef.current === controller;
        if (wasCurrent) {
          abortRef.current = null;
          setSending(false);
        }
        if (wasCurrent && !controller.signal.aborted) {
          searchAbortRef.current?.abort();
          const refreshController = new AbortController();
          searchAbortRef.current = refreshController;
          void listAiSessions("drawer", searchQueryRef.current, refreshController.signal)
            .then((items) => {
              if (refreshController.signal.aborted || searchAbortRef.current !== refreshController) return;
              setSessions(items);
            })
            .catch(() => undefined);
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

  const handleNewChat = useCallback(() => {
    historyLoadedRef.current = true;
    initialLoadAbortRef.current?.abort();
    abortRef.current?.abort();
    abortRef.current = null;
    sessionLoadAbortRef.current?.abort();
    sessionLoadAbortRef.current = null;
    setSending(false);
    setLoadingSessionId(null);
    setActiveSessionId(null);
    activeSessionIdRef.current = null;
    setMessages([]);
    setSessionsOpen(false);
    setEditingSessionId(null);
    window.setTimeout(() => {
      textareaRef.current?.focus();
    }, 30);
  }, []);

  const handleSelectSession = useCallback(async (sessionId: string) => {
    historyLoadedRef.current = true;
    initialLoadAbortRef.current?.abort();
    abortRef.current?.abort();
    abortRef.current = null;
    setSending(false);

    sessionLoadAbortRef.current?.abort();
    const controller = new AbortController();
    sessionLoadAbortRef.current = controller;
    setLoadingSessionId(sessionId);
    setSessionsError(null);

    try {
      const detail = await getAiSession(sessionId, controller.signal);
      if (controller.signal.aborted || sessionLoadAbortRef.current !== controller) return;
      setActiveSessionId(detail.session.id);
      activeSessionIdRef.current = detail.session.id;
      setMessages(mapSavedMessages(detail.messages));
      setSessionsOpen(false);
      setEditingSessionId(null);
    } catch (err) {
      if (controller.signal.aborted || isAbortErr(err)) return;
      setSessionsError(err instanceof Error ? err.message : "Không mở được phiên chat.");
    } finally {
      if (!controller.signal.aborted && sessionLoadAbortRef.current === controller) {
        sessionLoadAbortRef.current = null;
        setLoadingSessionId(null);
      }
    }
  }, []);

  const handleStartRename = useCallback((session: AiChatSessionSummary) => {
    setEditingSessionId(session.id);
    setEditingTitle(session.title);
  }, []);

  const handleCommitRename = useCallback(
    async (sessionId: string) => {
      const nextTitle = editingTitle.trim();
      if (!nextTitle) {
        setEditingSessionId(null);
        return;
      }
      setMutatingSessionId(sessionId);
      setSessionsError(null);
      try {
        const updated = await renameAiSession(sessionId, nextTitle, csrfToken ?? "");
        setSessions((prev) => prev.map((item) => (item.id === sessionId ? updated : item)));
        setEditingSessionId(null);
      } catch (err) {
        setSessionsError(err instanceof Error ? err.message : "Không đổi được tên phiên chat.");
      } finally {
        setMutatingSessionId(null);
      }
    },
    [csrfToken, editingTitle],
  );

  const handleDeleteSession = useCallback(
    async (sessionId: string) => {
      if (loadingSessionId === sessionId) {
        sessionLoadAbortRef.current?.abort();
        sessionLoadAbortRef.current = null;
        setLoadingSessionId(null);
      }
      setMutatingSessionId(sessionId);
      setSessionsError(null);
      try {
        await deleteAiSession(sessionId, csrfToken ?? "");
        setSessions((prev) => prev.filter((item) => item.id !== sessionId));
        if (activeSessionIdRef.current === sessionId) {
          abortRef.current?.abort();
          abortRef.current = null;
          setSending(false);
          setActiveSessionId(null);
          activeSessionIdRef.current = null;
          setMessages([]);
        }
        if (editingSessionId === sessionId) {
          setEditingSessionId(null);
        }
      } catch (err) {
        setSessionsError(err instanceof Error ? err.message : "Không xóa được phiên chat.");
      } finally {
        setMutatingSessionId(null);
      }
    },
    [csrfToken, editingSessionId, loadingSessionId],
  );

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
        <button
          type="button"
          className={sessionsOpen ? "ai-hdr-btn is-active" : "ai-hdr-btn"}
          aria-expanded={sessionsOpen}
          title="Xem và tìm kiếm các phiên chat đã lưu"
          onClick={() => setSessionsOpen((prev) => !prev)}
        >
          <Icon name="list" size={14} />
          <span>Phiên chat</span>
          {sessions.length > 0 ? <span className="ai-hdr-badge">{sessions.length}</span> : null}
        </button>
        <button
          type="button"
          className="ai-hdr-btn"
          title="Bắt đầu đoạn chat mới (không xóa phiên cũ)"
          onClick={handleNewChat}
        >
          <span>+ Chat mới</span>
        </button>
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

      {sessionsOpen ? (
        <section className="ai-sessions-panel" aria-label="Danh sách phiên trò chuyện đã lưu">
          <div className="ai-sessions-search">
            <Icon name="search" size={14} />
            <input
              type="search"
              value={searchQuery}
              placeholder="Tìm trong các đoạn chat..."
              aria-label="Tìm trong các đoạn chat"
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery ? (
              <button
                type="button"
                className="ai-sessions-clear"
                aria-label="Xóa từ khóa tìm kiếm"
                onClick={() => setSearchQuery("")}
              >
                <Icon name="x" size={13} />
              </button>
            ) : null}
          </div>

          {sessionsError ? (
            <div className="ai-error-box" role="alert">
              {sessionsError}
            </div>
          ) : null}

          <div className="ai-sessions-list">
            {sessionsLoading && sessions.length === 0 ? (
              <div className="ai-sessions-empty">Đang tải danh sách phiên chat...</div>
            ) : sessions.length === 0 ? (
              <div className="ai-sessions-empty">
                {searchQuery.trim()
                  ? "Không tìm thấy đoạn chat nào khớp từ khóa."
                  : "Chưa có phiên trò chuyện nào được lưu."}
              </div>
            ) : (
              sessions.map((item) => {
                const isActive = item.id === activeSessionId;
                const isEditing = item.id === editingSessionId;
                const isBusy = mutatingSessionId === item.id || loadingSessionId === item.id;
                const timeLabel = formatSessionUpdatedAt(item.updated_at);

                return (
                  <div
                    key={item.id}
                    className={`ai-session-item${isActive ? " is-active" : ""}`}
                  >
                    {isEditing ? (
                      <div className="ai-session-rename-row">
                        <input
                          type="text"
                          value={editingTitle}
                          maxLength={160}
                          aria-label="Tên mới cho phiên chat"
                          onChange={(e) => setEditingTitle(e.target.value)}
                          onKeyDown={(e) =>
                            handleRenameInputKeyDown(e, {
                              onCommit: () => void handleCommitRename(item.id),
                              onCancel: () => setEditingSessionId(null),
                            })
                          }
                        />
                        <button
                          type="button"
                          className="btn sm pri"
                          disabled={isBusy || !editingTitle.trim()}
                          onClick={() => void handleCommitRename(item.id)}
                        >
                          Lưu
                        </button>
                        <button
                          type="button"
                          className="btn sm"
                          disabled={isBusy}
                          onClick={() => setEditingSessionId(null)}
                        >
                          Hủy
                        </button>
                      </div>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="ai-session-main"
                          disabled={isBusy}
                          onClick={() => void handleSelectSession(item.id)}
                        >
                          <div className="ai-session-title">{item.title}</div>
                          <div className="ai-session-meta">
                            <span>{item.message_count} tin nhắn</span>
                            {timeLabel ? <span>· {timeLabel}</span> : null}
                          </div>
                          {item.match_snippet ? (
                            <div className="ai-session-snippet">{item.match_snippet}</div>
                          ) : item.preview ? (
                            <div className="ai-session-preview">{item.preview}</div>
                          ) : null}
                        </button>
                        <div className="ai-session-actions">
                          <button
                            type="button"
                            className="ai-session-act"
                            title="Đổi tên phiên chat"
                            aria-label={`Đổi tên phiên ${item.title}`}
                            disabled={isBusy}
                            onClick={() => handleStartRename(item)}
                          >
                            <Icon name="text" size={13} />
                          </button>
                          <button
                            type="button"
                            className="ai-session-act is-danger"
                            title="Xóa phiên chat"
                            aria-label={`Xóa phiên ${item.title}`}
                            disabled={isBusy}
                            onClick={() => void handleDeleteSession(item.id)}
                          >
                            <Icon name="x" size={13} />
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </section>
      ) : null}

      <div className={`ai-conn-bar is-${health.status}`} role="status" aria-live="polite">
        <i className={`ai-status-dot is-${health.status}`} aria-hidden="true" />
        <div className="ai-conn-info">
          <div className="ai-conn-title">{healthMeta.label}</div>
          {healthMeta.subtitle ? (
            <div className="ai-conn-sub" title={healthMeta.subtitle}>
              {healthMeta.subtitle}
            </div>
          ) : null}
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
