import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getInstrumentDrawings, putInstrumentDrawings } from "../../api/drawings";
import { DrawingsSyncManager } from "./drawing/drawings-sync";
import { getEconomicEvents, type EconomicEvent } from "../../api/market";
import {
  createScript,
  deleteScript,
  listScripts,
  updateScript,
  type ScriptKind,
  type UserScript,
} from "../../api/scripts";
import {
  cancelPriceAlert,
  getInstrumentCandles,
  getAlertLog,
  listPriceAlerts,
  type InstrumentBar,
  type InstrumentRow,
  type PriceAlert,
  type WsInterval,
} from "../../api/workspace";
import {
  applyBar,
  canResync,
  GenerationGate,
  keyMatches,
  mergeHistory,
  type BarEvent,
  type ConnectionState,
  type QuoteEvent,
  type StreamStatus,
} from "../../v2/workspace/live-model";
import {
  DEFAULT_CANDLE_LIMIT,
  RANGE_PRESETS,
  type RangePreset,
} from "../../v2/workspace/workspace-model";
import { nf } from "../design/format";
import { Icon } from "../design/icons";
import { syncPills } from "../design/motion";
import { AlertDrawer } from "../pages/AlertDrawer";
import type { RouteId, RouteParams } from "../router";

/** Tạo tham số điều hướng từ Bàn biểu đồ sang Phân tích mã, giữ lại mã đang xem và danh mục nếu có. */
export function buildAnalysisNavigationParams(
  symbol: string | null | undefined,
  portfolioId: string | null | undefined,
): Record<string, string> | undefined {
  const params: Record<string, string> = {};
  if (symbol) params.s = symbol;
  if (portfolioId) params.p = portfolioId;
  return Object.keys(params).length > 0 ? params : undefined;
}
import {
  AlertSyncGate,
  AlertTriggerTracker,
  QuotePriceTracker,
  filterChartAlerts,
  suggestSeriesAlertPrice,
} from "./alert-model";
import { ChartCanvas, type ChartCanvasHandle } from "./ChartCanvas";
import { ChartDrawingQuickBar } from "./ChartDrawingQuickBar";
import { ChartFloatingControls } from "./ChartFloatingControls";
import { ContextMenu } from "./ContextMenu";
import { Dock, type DockTab } from "./Dock";
import { Toolbar } from "./drawing/Toolbar";
import { ToolFlyout } from "./drawing/ToolFlyout";
import { PriceActionMenu } from "./drawing/PriceActionMenu";
import type { PriceActionConfig } from "./drawing/price-action";
import type { ToolGroup } from "./drawing/tools";
import type { Drawing, ToolId } from "./drawing/types";
import type { ChartEngine } from "./engine/ChartEngine";
import type { ChartType } from "./engine/draw";
import { IndicatorMenu } from "./IndicatorMenu";
import {
  clampReplayStartIndex,
  formatReplayUtc,
  intervalMs,
  MIN_REPLAY_BARS,
  replaySlice,
  stepReplayAction,
  type ReplaySpeed,
} from "./replay-model";
import { ScriptDiffModal } from "./ScriptDiffModal";
import { ScriptEditor } from "./ScriptEditor";
import { StrategyTester } from "./StrategyTester";
import { compileScript, type CompileError, type CompiledProgram } from "./script/compile";
import { runScriptCopilot, type CopilotPhaseInfo, type CopilotProposal } from "./script/copilot";
import { runScript } from "./script/run";
import { SCRIPT_TEMPLATES } from "./script/templates";
import {
  loadUserIndicators,
  saveUserIndicators,
  toggleIndicator,
  type ActiveIndicator,
  type IndicatorId,
} from "./indicators";
import { auditAiScriptApply, type AiChartSummary } from "../../api/aiChat";
import { applyIndicatorAction, applyPriceActionCommand, resolvePendingChartCommand } from "../assistant/chart-bridge";
import { computeChartSummary } from "../assistant/context";
import type { ChartCommandItem } from "../assistant/types";
import { SidePanel } from "./SidePanel";
import { applyLiveQuoteToLastBar } from "../price-sync";
import {
  DEFAULT_DOCK_HEIGHT,
  DEFAULT_SIDE_WIDTH,
  clampDockHeight,
  clampSideWidth,
  loadDockHeight,
  loadSideWidth,
  saveDockHeight,
  saveSideWidth,
} from "./layout-resize";

const INTERVAL_BUTTONS: readonly { id: WsInterval; label: string }[] = [
  { id: "1m", label: "1m" },
  { id: "5m", label: "5m" },
  { id: "15m", label: "15m" },
  { id: "1h", label: "1h" },
  { id: "4h", label: "4h" },
  { id: "1d", label: "1D" },
];

const RANGE_BUTTONS: readonly { id: RangePreset; label: string }[] = [
  { id: "1D", label: "1D" },
  { id: "7D", label: "7D" },
  { id: "1M", label: "1M" },
  { id: "3M", label: "3M" },
  { id: "6M", label: "6M" },
  { id: "YTD", label: "YTD" },
  { id: "1Y", label: "1Y" },
  { id: "5Y", label: "5Y" },
  { id: "ALL", label: "Tất cả" },
];

const CHART_TYPE_META: Record<ChartType, { label: string; aria: string }> = {
  candle: { label: "Nến", aria: "Kiểu biểu đồ: nến" },
  line: { label: "Đường", aria: "Kiểu biểu đồ: đường" },
  area: { label: "Vùng", aria: "Kiểu biểu đồ: vùng" },
};

const DOCK_STORAGE_KEY = "v3-ws-dock-open";

function formatSourceText(source: string | null): string {
  if (source === null || source === "") return "Chưa rõ nguồn";
  if (source === "simulated") return "Mô phỏng";
  if (source === "binance_spot") return "Trực tiếp · Binance Spot";
  if (source === "binance_futures") return "Trực tiếp · Binance Futures";
  if (source === "twelvedata") return "Twelve Data";
  return `Trực tiếp · ${source}`;
}

function loadDockOpen(): boolean {
  try {
    return localStorage.getItem(DOCK_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export class ScriptMutationTracker {
  private seq = 0;
  private readonly savingIds = new Map<string, number>();
  private readonly savingUnsavedSessions = new Map<number, number>();
  private readonly deletingIds = new Map<string, number>();
  private readonly confirmedDeletedIds = new Set<string>();
  private readonly confirmedPutSeq = new Map<string, number>();

  reset(): void {
    this.seq = 0;
    this.savingIds.clear();
    this.savingUnsavedSessions.clear();
    this.deletingIds.clear();
    this.confirmedDeletedIds.clear();
    this.confirmedPutSeq.clear();
  }

  isDeleting(scriptId: string | null): boolean {
    return scriptId !== null && this.deletingIds.has(scriptId);
  }

  deletingIdSet(): Set<string> {
    return new Set(this.deletingIds.keys());
  }

  savingIdSet(): Set<string> {
    return new Set(this.savingIds.keys());
  }

  savingUnsavedSessionSet(): Set<number> {
    return new Set(this.savingUnsavedSessions.keys());
  }

  tryBeginSave(targetSavedId: string | null, editorSession: number): number | null {
    if (targetSavedId !== null) {
      if (
        this.deletingIds.has(targetSavedId)
        || this.savingIds.has(targetSavedId)
        || this.confirmedDeletedIds.has(targetSavedId)
      ) {
        return null;
      }
      const opSeq = ++this.seq;
      this.savingIds.set(targetSavedId, opSeq);
      return opSeq;
    }
    if (this.savingUnsavedSessions.has(editorSession)) {
      return null;
    }
    const opSeq = ++this.seq;
    this.savingUnsavedSessions.set(editorSession, opSeq);
    return opSeq;
  }

  endSave(targetSavedId: string | null, editorSession: number, opSeq: number): void {
    if (targetSavedId !== null) {
      if (this.savingIds.get(targetSavedId) === opSeq) {
        this.savingIds.delete(targetSavedId);
      }
      return;
    }
    if (this.savingUnsavedSessions.get(editorSession) === opSeq) {
      this.savingUnsavedSessions.delete(editorSession);
    }
  }

  confirmSaveSuccess(scriptId: string, opSeq: number): boolean {
    // Sau khi DELETE thành công trên server, UUID đã bị xóa không bao giờ được phép hồi sinh trong UI.
    if (this.confirmedDeletedIds.has(scriptId)) {
      return false;
    }
    const prevConfirmed = this.confirmedPutSeq.get(scriptId) ?? 0;
    if (opSeq <= prevConfirmed) {
      return false;
    }
    this.confirmedPutSeq.set(scriptId, opSeq);
    return true;
  }

  tryBeginDelete(scriptId: string): number | null {
    if (this.deletingIds.has(scriptId) || this.confirmedDeletedIds.has(scriptId)) {
      return null;
    }
    const opSeq = ++this.seq;
    this.deletingIds.set(scriptId, opSeq);
    return opSeq;
  }

  endDelete(scriptId: string, opSeq: number): void {
    if (this.deletingIds.get(scriptId) === opSeq) {
      this.deletingIds.delete(scriptId);
    }
  }

  confirmDeleteSuccess(scriptId: string): boolean {
    if (this.confirmedDeletedIds.has(scriptId)) {
      return false;
    }
    this.confirmedDeletedIds.add(scriptId);
    return true;
  }

  isConfirmedDeleted(scriptId: string): boolean {
    return this.confirmedDeletedIds.has(scriptId);
  }
}

export interface ExecuteScriptSaveParams {
  targetSaved: UserScript | null;
  name: string;
  code: string;
  kind: ScriptKind;
  csrfToken: string;
  signal: AbortSignal;
  createFn: typeof createScript;
  updateFn: typeof updateScript;
  isCurrentUser: () => boolean;
  isCurrentSession: () => boolean;
  canApplyToScript?: (scriptId: string) => boolean;
  onUpsertScript: (saved: UserScript) => void;
  onSelectSavedId: (id: string) => void;
  onToastSaved: () => void;
  onSaveError: (message: string, conflict: boolean) => void;
  onSettledForSession?: () => void;
  onSettledForUser?: () => void;
}

export async function executeScriptSave(params: ExecuteScriptSaveParams): Promise<void> {
  try {
    const saved = params.targetSaved
      ? await params.updateFn(
          params.targetSaved.id,
          {
            name: params.name,
            code: params.code,
            kind: params.kind,
            base_updated_at: params.targetSaved.updated_at,
          },
          params.csrfToken,
          params.signal,
        )
      : await params.createFn(
          { name: params.name, code: params.code, kind: params.kind },
          params.csrfToken,
          params.signal,
        );

    if (!params.isCurrentUser()) return;
    if (params.canApplyToScript && !params.canApplyToScript(saved.id)) return;
    // Luôn cập nhật danh sách (gồm updated_at mới của A) ngay cả khi người dùng đã chuyển sang script khác
    // hoặc khi DELETE khởi tạo sau bị lỗi; chỉ bỏ qua khi server đã xác nhận xóa ID này.
    params.onUpsertScript(saved);
    if (!params.isCurrentSession()) return;
    params.onSelectSavedId(saved.id);
    params.onToastSaved();
  } catch (err) {
    if (!params.isCurrentUser() || !params.isCurrentSession()) return;
    if (err instanceof ApiError && err.code === "script_conflict") {
      params.onSaveError(err.message, true);
    } else {
      params.onSaveError(messageWithRequestId(err, "Không thể lưu script. Vui lòng thử lại."), false);
    }
  } finally {
    if (params.isCurrentUser()) {
      params.onSettledForUser?.();
      if (params.isCurrentSession()) {
        params.onSettledForSession?.();
      }
    }
  }
}

export interface ExecuteScriptDeleteParams {
  script: UserScript;
  csrfToken: string;
  signal: AbortSignal;
  deleteFn: typeof deleteScript;
  isCurrentUser: () => boolean;
  canApplyToScript?: (scriptId: string) => boolean;
  isSelectedScript: (scriptId: string) => boolean;
  onRemoveScript: (scriptId: string) => void;
  onClearSelection: () => void;
  onToastDeleted: (script: UserScript) => void;
  onDeleteError: (err: unknown) => void;
  onSettledForUser?: () => void;
}

export async function executeScriptDelete(params: ExecuteScriptDeleteParams): Promise<void> {
  try {
    await params.deleteFn(params.script.id, params.csrfToken, params.signal);
    if (!params.isCurrentUser()) return;
    if (params.canApplyToScript && !params.canApplyToScript(params.script.id)) return;
    params.onRemoveScript(params.script.id);
    if (params.isSelectedScript(params.script.id)) {
      params.onClearSelection();
    }
    params.onToastDeleted(params.script);
  } catch (err) {
    if (!params.isCurrentUser()) return;
    params.onDeleteError(err);
  } finally {
    if (params.isCurrentUser()) {
      params.onSettledForUser?.();
    }
  }
}

export interface WorkspacePageProps {
  userId: string | null;
  csrfToken?: string | null;
  userEmail?: string | null;
  liveQuotes?: Record<number, QuoteEvent>;
  instruments: InstrumentRow[];
  instrumentsError: boolean;
  selectedInstrument: InstrumentRow | null;
  interval: WsInterval;
  selectedPortfolioId: string | null;
  subscribeBarEvents: (listener: (bar: BarEvent) => void) => () => void;
  subscribeReopened: (listener: () => void) => () => void;
  onSelectInstrument: (symbol: string, interval: WsInterval) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
  onOpenPalette: () => void;
  onNavigate: (id: RouteId, params?: RouteParams) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  onSeriesSourceChange: (source: string | null) => void;
  onInitialBarPrice?: (instrumentId: number, close: string, source: string | null) => void;
  scriptEditorRequest?: number;
  onScriptEditorRequestHandled?: (requestId: number) => void;
  onAskAssistant?: (prompt?: string) => void;
  chartCommands?: readonly ChartCommandItem[];
  onConsumeChartCommand?: (id: number) => void;
  onChartSummaryChange?: (summary: AiChartSummary | null) => void;
  onEconomicEventsChange?: (events: readonly EconomicEvent[] | null) => void;
  streamStatus?: StreamStatus | string | null;
  connection?: ConnectionState | string;
}

interface SideSectionState<T> {
  userId: string | null;
  loading: boolean;
  error: boolean;
  items: T[];
}

export function WorkspacePage({
  userId,
  csrfToken = null,
  userEmail = null,
  liveQuotes = {},
  instruments,
  instrumentsError,
  selectedInstrument,
  interval,
  selectedPortfolioId,
  subscribeBarEvents,
  subscribeReopened,
  onSelectInstrument,
  onToggleFlag,
  onOpenPalette,
  onNavigate,
  onToast,
  onSeriesSourceChange,
  onInitialBarPrice,
  scriptEditorRequest = 0,
  onScriptEditorRequestHandled,
  onAskAssistant,
  chartCommands,
  onConsumeChartCommand,
  onChartSummaryChange,
  onEconomicEventsChange,
  streamStatus = null,
  connection = "open",
}: WorkspacePageProps) {
  const activeInstrument = selectedInstrument ?? instruments[0] ?? null;
  const selectionKey = activeInstrument
    ? `${userId ?? "anon"}::${activeInstrument.id}::${interval}`
    : null;

  const [chartState, setChartState] = useState<{
    key: string | null;
    bars: InstrumentBar[];
    source: string | null;
  }>({ key: null, bars: [], source: null });
  const [requestStatus, setRequestStatus] = useState<{
    key: string | null;
    loading: boolean;
    error: boolean;
  }>({ key: null, loading: Boolean(activeInstrument), error: false });
  const [lastAttemptUtc, setLastAttemptUtc] = useState<string>("");
  const [retryTick, setRetryTick] = useState(0);

  const [chartType, setChartType] = useState<ChartType>("candle");
  const [rangePreset, setRangePreset] = useState<RangePreset>("1D");
  const [candleLimit, setCandleLimit] = useState<number>(DEFAULT_CANDLE_LIMIT);
  const [dockOpen, setDockOpen] = useState<boolean>(loadDockOpen);
  const [dockTab, setDockTab] = useState<DockTab>("ed");
  const [dockHeight, setDockHeight] = useState<number>(() => loadDockHeight(DEFAULT_DOCK_HEIGHT));
  const [dockMaximized, setDockMaximized] = useState<boolean>(false);
  const [dockResizing, setDockResizing] = useState<boolean>(false);
  const [sideWidth, setSideWidth] = useState<number>(() => loadSideWidth(DEFAULT_SIDE_WIDTH));
  const [sideResizing, setSideResizing] = useState<boolean>(false);
  const [viewportSize, setViewportSize] = useState<{ w: number; h: number }>(() => ({
    w: typeof window !== "undefined" ? window.innerWidth : 1440,
    h: typeof window !== "undefined" ? window.innerHeight : 900,
  }));
  const sideDragRef = useRef<{ pointerId: number; startX: number; startWidth: number } | null>(null);
  const [utcClock, setUtcClock] = useState<string>(() => `${new Date().toISOString().slice(11, 19)} UTC`);
  const [scriptCode, setScriptCode] = useState<string>(() => SCRIPT_TEMPLATES[0].code);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>(() => SCRIPT_TEMPLATES[0].id);
  const [selectedSavedScriptId, setSelectedSavedScriptId] = useState<string | null>(null);
  const [compileError, setCompileError] = useState<CompileError | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveConflict, setSaveConflict] = useState(false);
  const [savingScriptIds, setSavingScriptIds] = useState<ReadonlySet<string>>(() => new Set());
  const [savingUnsavedSessions, setSavingUnsavedSessions] = useState<ReadonlySet<number>>(() => new Set());
  const [deletingScriptIds, setDeletingScriptIds] = useState<ReadonlySet<string>>(() => new Set());
  const [editorSession, setEditorSession] = useState(0);
  const [activeScript, setActiveScript] = useState<CompiledProgram | null>(null);
  const [copilotPhase, setCopilotPhase] = useState<CopilotPhaseInfo | null>(null);
  const [copilotRunning, setCopilotRunning] = useState(false);
  const [copilotProposal, setCopilotProposal] = useState<CopilotProposal | null>(null);
  const [aiUndoSnapshot, setAiUndoSnapshot] = useState<string | null>(null);
  const [assistantDisabled, setAssistantDisabled] = useState(false);
  const copilotAbortRef = useRef<AbortController | null>(null);
  const [replayPicking, setReplayPicking] = useState(false);
  const [replay, setReplay] = useState<{
    seriesKey: string;
    savedBars: InstrumentBar[];
    savedSource: string | null;
    startIndex: number;
    visibleCount: number;
    playing: boolean;
    speed: ReplaySpeed;
  } | null>(null);
  const replayTimerRef = useRef<number | null>(null);
  const stepReplayTickRef = useRef<() => void>(() => {});
  const [drawingsState, setDrawingsState] = useState<{
    key: string | null;
    items: Drawing[];
  }>({ key: null, items: [] });
  const [drawingsLoadState, setDrawingsLoadState] = useState<{
    key: string | null;
    loading: boolean;
    error: boolean;
  }>({ key: null, loading: false, error: false });
  const [drawingTool, setDrawingTool] = useState<ToolId | null>(null);
  const [drawingUiState, setDrawingUiState] = useState<{
    selectedId: string | null;
    selectedLocked: boolean;
    allHidden: boolean;
  }>({ selectedId: null, selectedLocked: false, allHidden: false });
  const [toolFlyout, setToolFlyout] = useState<{
    openGroup: ToolGroup["id"] | null;
    anchorRect: { left: number; right: number; top: number } | null;
  }>({ openGroup: null, anchorRect: null });
  const [priceActionMenu, setPriceActionMenu] = useState<{
    open: boolean;
    anchorRect: { left: number; right: number; top: number } | null;
  }>({ open: false, anchorRect: null });
  const [priceActionConfig, setPriceActionConfig] = useState<PriceActionConfig>({
    fvg: false,
    orderBlock: false,
    liquidity: false,
  });
  const drawingsSyncRef = useRef<DrawingsSyncManager | null>(null);
  const onToastRef = useRef(onToast);
  onToastRef.current = onToast;
  if (!drawingsSyncRef.current) {
    drawingsSyncRef.current = new DrawingsSyncManager({
      getDrawings: getInstrumentDrawings,
      putDrawings: putInstrumentDrawings,
      onItems: (key, items) => {
        if (!mountedRef.current) return;
        setDrawingsState({ key, items });
      },
      onLoadState: (key, st) => {
        if (!mountedRef.current) return;
        setDrawingsLoadState({ key, loading: st.loading, error: st.error });
      },
      onToast: (title, description, tone) => {
        if (!mountedRef.current) return;
        onToastRef.current(title, description, tone);
      },
    });
  }
  const activeInstrumentIdRef = useRef<number | null>(activeInstrument?.id ?? null);
  activeInstrumentIdRef.current = activeInstrument?.id ?? null;
  const [savedScriptsState, setSavedScriptsState] = useState<SideSectionState<UserScript>>({
    userId,
    loading: Boolean(userId),
    error: false,
    items: [],
  });
  const [scriptsRetry, setScriptsRetry] = useState(0);

  const [alertsState, setAlertsState] = useState<SideSectionState<PriceAlert>>({ userId, loading: true, error: false, items: [] });
  const [alertLogState, setAlertLogState] = useState<SideSectionState<PriceAlert>>({ userId, loading: true, error: false, items: [] });
  const [eventsState, setEventsState] = useState<SideSectionState<EconomicEvent>>({ userId, loading: true, error: false, items: [] });
  const [alertsRetry, setAlertsRetry] = useState(0);
  const [alertLogRetry, setAlertLogRetry] = useState(0);
  const [eventsRetry, setEventsRetry] = useState(0);
  const [cancellingAlertId, setCancellingAlertId] = useState<number | null>(null);
  const [ctxMenu, setCtxMenu] = useState<{ open: boolean; x: number; y: number; price: number | null }>({
    open: false,
    x: 0,
    y: 0,
    price: null,
  });
  const [alertDrawer, setAlertDrawer] = useState<{ open: boolean; price: string | null }>({
    open: false,
    price: null,
  });
  const [indicatorsState, setIndicatorsState] = useState<{
    userId: string | null;
    items: ActiveIndicator[];
  }>(() => ({ userId, items: loadUserIndicators(userId) }));
  const [indMenu, setIndMenu] = useState<{
    open: boolean;
    anchorRect: { left: number; bottom: number } | null;
  }>({ open: false, anchorRect: null });

  const rootRef = useRef<HTMLDivElement>(null);
  const indButtonRef = useRef<HTMLButtonElement>(null);
  const editorTextareaRef = useRef<HTMLTextAreaElement>(null);
  const chartCanvasRef = useRef<ChartCanvasHandle | null>(null);
  const engineRef = useRef<ChartEngine | null>(null);
  const mountedRef = useRef(true);
  const userIdRef = useRef<string | null>(userId);
  userIdRef.current = userId;
  const scriptsSaveControllersRef = useRef<Set<AbortController>>(new Set());
  const scriptsSaveOpRef = useRef(0);
  const editorSessionRef = useRef(0);
  const selectedSavedScriptIdRef = useRef<string | null>(selectedSavedScriptId);
  selectedSavedScriptIdRef.current = selectedSavedScriptId;
  const scriptMutationTrackerRef = useRef(new ScriptMutationTracker());
  const dockFocusTimerRef = useRef<number | null>(null);
  const handledScriptEditorRequestRef = useRef(0);
  const alertsRef = useRef<PriceAlert[]>([]);
  alertsRef.current = alertsState.userId === userId ? alertsState.items : [];
  const syncGateRef = useRef(new AlertSyncGate());
  const triggerTrackerRef = useRef(new AlertTriggerTracker());
  const quoteTrackerRef = useRef(new QuotePriceTracker());
  const liveQuotesRef = useRef(liveQuotes);
  liveQuotesRef.current = liveQuotes;
  const refreshControllerRef = useRef<AbortController | null>(null);
  const gateRef = useRef(new GenerationGate());
  const loadingHistoryRef = useRef(false);
  const liveBufferRef = useRef<{ key: string; bar: InstrumentBar }[]>([]);
  const lastResyncAtRef = useRef<number | null>(null);
  const activeSelectionRef = useRef<{
    key: string | null;
    id: string;
    interval: WsInterval;
    source: string | null;
    isLive: boolean;
    expectedSource: string | null;
  } | null>(null);

  const isCurrentChart = chartState.key === selectionKey;
  const bars = isCurrentChart ? chartState.bars : [];
  const seriesSource = isCurrentChart ? chartState.source : null;
  const candlesLoading = activeInstrument
    ? (requestStatus.key !== selectionKey || requestStatus.loading)
    : false;
  const candlesError = activeInstrument
    ? (requestStatus.key === selectionKey ? requestStatus.error : false)
    : instrumentsError;

  activeSelectionRef.current = activeInstrument && selectionKey
    ? {
        key: selectionKey,
        id: String(activeInstrument.id),
        interval,
        source: seriesSource,
        isLive: activeInstrument.is_live,
        expectedSource: activeInstrument.source,
      }
    : null;

  useEffect(() => {
    try {
      localStorage.setItem(DOCK_STORAGE_KEY, String(dockOpen));
    } catch {
      /* bỏ qua nếu storage bị chặn */
    }
  }, [dockOpen]);

  useEffect(() => {
    saveDockHeight(dockHeight);
  }, [dockHeight]);

  useEffect(() => {
    saveSideWidth(sideWidth);
  }, [sideWidth]);

  useEffect(() => {
    const handleResize = () => {
      const wsEl = rootRef.current;
      const centerEl = wsEl?.querySelector(".ws-center");
      const containerW = wsEl?.getBoundingClientRect().width || window.innerWidth;
      const containerH = centerEl?.getBoundingClientRect().height || window.innerHeight;
      setViewportSize({ w: containerW, h: containerH });
      setDockHeight((prev) => clampDockHeight(prev, containerH));
      setSideWidth((prev) => clampSideWidth(prev, containerW));
    };
    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  const effectiveDockHeight = dockMaximized
    ? clampDockHeight(Math.floor(viewportSize.h * 0.7), viewportSize.h)
    : clampDockHeight(dockHeight, viewportSize.h);

  const finishSideDrag = (pointerId: number, target: HTMLElement | null) => {
    if (sideDragRef.current?.pointerId !== pointerId) return;
    sideDragRef.current = null;
    try {
      if (target?.hasPointerCapture?.(pointerId)) {
        target.releasePointerCapture(pointerId);
      }
    } catch {
      /* bỏ qua */
    }
    setSideResizing(false);
  };

  useEffect(() => {
    const timer = window.setInterval(() => {
      setUtcClock(`${new Date().toISOString().slice(11, 19)} UTC`);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (rootRef.current) syncPills(rootRef.current);
  }, [interval, rangePreset, dockTab, dockOpen]);

  // Hủy toàn bộ refresh đang chờ (kể cả do quote crossing) khi rời #/bieu-do hoặc unmount
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      refreshControllerRef.current?.abort();
      refreshControllerRef.current = null;
      for (const ctrl of scriptsSaveControllersRef.current) ctrl.abort();
      scriptsSaveControllersRef.current.clear();
      scriptMutationTrackerRef.current.reset();
      if (dockFocusTimerRef.current !== null) {
        window.clearTimeout(dockFocusTimerRef.current);
        dockFocusTimerRef.current = null;
      }
      if (replayTimerRef.current !== null) {
        window.clearInterval(replayTimerRef.current);
        replayTimerRef.current = null;
      }
      drawingsSyncRef.current?.dispose();
      syncGateRef.current.invalidate();
      triggerTrackerRef.current.reset();
      quoteTrackerRef.current.clear();
    };
  }, []);

  const syncScriptMutationUi = useCallback(() => {
    const tracker = scriptMutationTrackerRef.current;
    setSavingScriptIds(tracker.savingIdSet());
    setSavingUnsavedSessions(tracker.savingUnsavedSessionSet());
    setDeletingScriptIds(tracker.deletingIdSet());
  }, []);

  const bumpEditorSession = useCallback((): number => {
    const next = editorSessionRef.current + 1;
    editorSessionRef.current = next;
    setEditorSession(next);
    return next;
  }, []);

  // Đặt lại trạng thái cảnh báo cục bộ khi đổi tài khoản (chạy trước effect tải cảnh báo)
  useEffect(() => {
    refreshControllerRef.current?.abort();
    refreshControllerRef.current = null;
    for (const ctrl of scriptsSaveControllersRef.current) ctrl.abort();
    scriptsSaveControllersRef.current.clear();
    scriptsSaveOpRef.current += 1;
    bumpEditorSession();
    selectedSavedScriptIdRef.current = null;
    scriptMutationTrackerRef.current.reset();
    syncScriptMutationUi();
    syncGateRef.current.reset(userId);
    triggerTrackerRef.current.reset();
    quoteTrackerRef.current.clear();
    setCancellingAlertId(null);
    setAlertDrawer({ open: false, price: null });
    setCtxMenu({ open: false, x: 0, y: 0, price: null });
    setIndMenu({ open: false, anchorRect: null });
    setIndicatorsState({ userId, items: loadUserIndicators(userId) });
    setSelectedSavedScriptId(null);
    setSaveError(null);
    setSaveConflict(false);
    setCompileError(null);
    setActiveScript(null);
  }, [userId, bumpEditorSession, syncScriptMutationUi]);

  useEffect(() => {
    if (!userId) {
      setSavedScriptsState({ userId: null, loading: false, error: false, items: [] });
      return;
    }
    const expectedUserId = userId;
    const controller = new AbortController();
    setSavedScriptsState((prev) => ({
      userId: expectedUserId,
      loading: true,
      error: false,
      items: prev.userId === expectedUserId ? prev.items : [],
    }));
    listScripts(controller.signal)
      .then((items) => {
        if (!mountedRef.current || controller.signal.aborted || userIdRef.current !== expectedUserId) return;
        const filtered = items.filter((item) => !scriptMutationTrackerRef.current.isConfirmedDeleted(item.id));
        setSavedScriptsState({ userId: expectedUserId, loading: false, error: false, items: filtered });
      })
      .catch(() => {
        if (!mountedRef.current || controller.signal.aborted || userIdRef.current !== expectedUserId) return;
        setSavedScriptsState((prev) => ({
          userId: expectedUserId,
          loading: false,
          error: true,
          items: prev.userId === expectedUserId ? prev.items : [],
        }));
      });
    return () => controller.abort();
  }, [userId, scriptsRetry]);

  // Dọn mốc quote khi đổi mã hoặc nguồn thực tế của chuỗi
  useEffect(() => {
    quoteTrackerRef.current.clear();
  }, [activeInstrument?.id, seriesSource]);

  const refreshAlertsAndDetectTriggers = useCallback(
    async (externalSignal?: AbortSignal) => {
      refreshControllerRef.current?.abort();
      const controller = new AbortController();
      refreshControllerRef.current = controller;
      const onExternalAbort = () => controller.abort();
      externalSignal?.addEventListener("abort", onExternalAbort, { once: true });

      const ticket = syncGateRef.current.beginRefresh(userId);
      try {
        const [activeOutcome, logOutcome] = await Promise.all([
          listPriceAlerts("active", controller.signal)
            .then((items) => ({ ok: true as const, items }))
            .catch(() => ({ ok: false as const })),
          getAlertLog(controller.signal)
            .then((items) => ({ ok: true as const, items }))
            .catch(() => ({ ok: false as const })),
        ]);

        if (!mountedRef.current || controller.signal.aborted || !syncGateRef.current.canApply(ticket)) return;
        syncGateRef.current.markApplied(ticket);

        if (activeOutcome.ok) {
          setAlertsState({ userId: ticket.userId, loading: false, error: false, items: activeOutcome.items });
        } else {
          setAlertsState((prev) => ({
            userId: ticket.userId,
            loading: false,
            error: true,
            items: prev.userId === ticket.userId ? prev.items : [],
          }));
        }

        if (logOutcome.ok) {
          setAlertLogState({ userId: ticket.userId, loading: false, error: false, items: logOutcome.items });
        } else {
          setAlertLogState((prev) => ({
            userId: ticket.userId,
            loading: false,
            error: true,
            items: prev.userId === ticket.userId ? prev.items : [],
          }));
        }

        if (activeOutcome.ok) {
          const newlyTriggered = triggerTrackerRef.current.reconcile(
            activeOutcome.items,
            logOutcome.ok ? logOutcome.items : null,
          );
          for (const item of newlyTriggered) {
            const num = Number(item.triggered_price ?? item.target_price);
            const digits = Number.isFinite(num) && num >= 100 ? 2 : 4;
            const priceStr = Number.isFinite(num) ? nf(num, digits) : (item.triggered_price ?? item.target_price);
            onToast(`${item.symbol} chạm ${priceStr}`, "Cảnh báo giá đã được kích hoạt.");
          }
        }
      } finally {
        externalSignal?.removeEventListener("abort", onExternalAbort);
        if (refreshControllerRef.current === controller) {
          refreshControllerRef.current = null;
        }
      }
    },
    [userId, onToast],
  );

  // Tải cảnh báo giá và nhật ký cho cột phải độc lập theo phiên userId qua cùng cổng thế hệ
  useEffect(() => {
    const controller = new AbortController();
    setAlertsState((prev) => ({
      userId,
      loading: true,
      error: false,
      items: prev.userId === userId ? prev.items : [],
    }));
    setAlertLogState((prev) => ({
      userId,
      loading: true,
      error: false,
      items: prev.userId === userId ? prev.items : [],
    }));
    void refreshAlertsAndDetectTriggers(controller.signal);
    return () => controller.abort();
  }, [userId, alertsRetry, alertLogRetry, refreshAlertsAndDetectTriggers]);

  useEffect(() => {
    const controller = new AbortController();
    setEventsState((prev) => ({
      userId,
      loading: true,
      error: false,
      items: prev.userId === userId ? prev.items : [],
    }));
    getEconomicEvents(1, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setEventsState({ userId, loading: false, error: false, items: res.items ?? [] });
      })
      .catch(() => {
        if (!controller.signal.aborted) setEventsState((prev) => ({ userId, loading: false, error: true, items: prev.userId === userId ? prev.items : [] }));
      });
    return () => controller.abort();
  }, [userId, eventsRetry]);

  // Làm mới /price-alerts mỗi 10 giây
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setInterval(() => {
      void refreshAlertsAndDetectTriggers(controller.signal);
    }, 10_000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [userId, refreshAlertsAndDetectTriggers]);

  // Làm mới khi quote hợp lệ (đúng mã và nguồn) cắt qua mức cảnh báo
  useEffect(() => {
    const crossed = Object.values(liveQuotes).some((quote) =>
      quoteTrackerRef.current.checkAndRecord(alertsRef.current, quote),
    );
    if (!crossed) return;
    void refreshAlertsAndDetectTriggers();
  }, [liveQuotes, refreshAlertsAndDetectTriggers]);

  // Tải lịch sử nến theo khóa (userId, activeInstrument.id, interval)
  useEffect(() => {
    if (!activeInstrument || !selectionKey) {
      gateRef.current.open();
      loadingHistoryRef.current = false;
      liveBufferRef.current = [];
      setChartState({ key: null, bars: [], source: null });
      setRequestStatus({ key: null, loading: false, error: instrumentsError });
      onSeriesSourceChange(null);
      return;
    }

    const token = gateRef.current.open();
    const key = { id: String(activeInstrument.id), interval };
    loadingHistoryRef.current = true;
    liveBufferRef.current = [];

    const controller = new AbortController();
    setRequestStatus({ key: selectionKey, loading: true, error: false });
    onSeriesSourceChange(null);

    getInstrumentCandles(key.id, interval, candleLimit, controller.signal)
      .then((res) => {
        if (controller.signal.aborted || !gateRef.current.isCurrent(token)) return;
        loadingHistoryRef.current = false;
        const actualSource = res?.source ?? null;
        // Khi source === null từ API, không trộn các nến SSE mang nhãn nguồn khác vào chuỗi không xác định nguồn.
        const buffered = actualSource === null
          ? []
          : liveBufferRef.current
              .filter((item) => item.key === selectionKey && item.bar.source === actualSource)
              .map((item) => item.bar);
        liveBufferRef.current = [];
        const rawBars = Array.isArray(res?.bars) ? res.bars : [];
        const merged = buffered.length > 0 ? mergeHistory(rawBars, buffered) : rawBars;
        setChartState({ key: selectionKey, bars: merged, source: actualSource });
        setRequestStatus({ key: selectionKey, loading: false, error: false });
        onSeriesSourceChange(actualSource);
        if (merged.length > 0 && actualSource && !liveQuotesRef.current[activeInstrument.id]) {
          const lastBar = merged[merged.length - 1];
          onInitialBarPrice?.(activeInstrument.id, lastBar.close, actualSource);
        }
      })
      .catch(() => {
        if (controller.signal.aborted || !gateRef.current.isCurrent(token)) return;
        loadingHistoryRef.current = false;
        liveBufferRef.current = [];
        setLastAttemptUtc(`${new Date().toISOString().slice(11, 19)} UTC`);
        setChartState((prev) => (prev.key === selectionKey ? prev : { key: selectionKey, bars: [], source: null }));
        setRequestStatus({ key: selectionKey, loading: false, error: true });
      });

    return () => {
      controller.abort();
      loadingHistoryRef.current = false;
      liveBufferRef.current = [];
    };
  }, [userId, activeInstrument?.id, interval, selectionKey, candleLimit, retryTick, instrumentsError, onSeriesSourceChange, onInitialBarPrice]);

  // Đồng bộ giá từ luồng quote trực tiếp vào nến cuối của biểu đồ (bỏ qua khi đang Replay)
  const activeLiveQuote = activeInstrument ? (liveQuotes[activeInstrument.id] ?? null) : null;
  useEffect(() => {
    if (!activeLiveQuote || !activeInstrument) return;
    const isReplaying = replay !== null && replay.seriesKey === selectionKey;
    if (isReplaying) return;
    setChartState((prev) => {
      if (prev.key !== selectionKey || prev.bars.length === 0) return prev;
      const synced = applyLiveQuoteToLastBar(prev.bars, activeLiveQuote, prev.source, false);
      if (synced === prev.bars) return prev;
      return { ...prev, bars: synced as InstrumentBar[] };
    });
  }, [activeLiveQuote, activeInstrument, replay, selectionKey]);

  // Đăng ký luồng nến SSE trực tiếp qua callback để không mất sự kiện liên tiếp khi React batch state
  useEffect(() => {
    return subscribeBarEvents((incoming) => {
      const sel = activeSelectionRef.current;
      if (!sel || !sel.key) return;
      if (!keyMatches(incoming, { id: sel.id, interval: sel.interval })) return;

      const incomingBar: InstrumentBar = {
        open_time: incoming.open_time,
        open: incoming.open,
        high: incoming.high,
        low: incoming.low,
        close: incoming.close,
        volume: incoming.volume,
        source: incoming.source,
      };

      if (loadingHistoryRef.current) {
        liveBufferRef.current = [...liveBufferRef.current, { key: sel.key, bar: incomingBar }];
        return;
      }

      if (sel.source === null) {
        if (!sel.isLive || incoming.source !== sel.expectedSource) return;
        if (activeSelectionRef.current?.key === sel.key) {
          activeSelectionRef.current.source = incoming.source;
        }
        setChartState((prev) => {
          if (prev.key !== sel.key) return prev;
          return {
            key: sel.key,
            source: incoming.source,
            bars: applyBar(prev.bars, incoming, { id: sel.id, interval: sel.interval }),
          };
        });
        onSeriesSourceChange(incoming.source);
        return;
      }

      if (incoming.source !== sel.source) return;

      setChartState((prev) => {
        if (prev.key !== sel.key) return prev;
        return {
          ...prev,
          bars: applyBar(prev.bars, incoming, { id: sel.id, interval: sel.interval }),
        };
      });
    });
  }, [subscribeBarEvents, onSeriesSourceChange]);

  // Đồng bộ lại lịch sử khi SSE kết nối lại sau khi mất kết nối
  useEffect(() => {
    return subscribeReopened(() => {
      const sel = activeSelectionRef.current;
      if (!sel) return;
      const now = Date.now();
      if (!canResync(lastResyncAtRef.current, now, 5_000)) return;
      lastResyncAtRef.current = now;
      setRetryTick((t) => t + 1);
    });
  }, [subscribeReopened]);

  const cycleChartType = useCallback(() => {
    setChartType((prev) => (prev === "candle" ? "line" : prev === "line" ? "area" : "candle"));
  }, []);

  const notifyPlanned = useCallback(
    (msg: string) => onToast("Chưa khả dụng ở Task 40", msg),
    [onToast],
  );

  const activeIndicators = useMemo(
    () => (indicatorsState.userId === userId ? indicatorsState.items : loadUserIndicators(userId)),
    [indicatorsState, userId],
  );

  const handleToggleIndicator = useCallback(
    (id: IndicatorId) => {
      const current = indicatorsState.userId === userId ? indicatorsState.items : loadUserIndicators(userId);
      const result = toggleIndicator(current, id);
      if (result.action === "blocked") {
        onToast(
          "Đã đủ 2 khung riêng",
          "Gỡ RSI, MACD, Stochastic hoặc ATR trước khi thêm khung khác.",
          "warn",
        );
        return;
      }
      saveUserIndicators(userId, result.next);
      setIndicatorsState({ userId, items: result.next });
      if (result.action === "removed") {
        onToast(`Đã gỡ ${result.def.name}`, "Mở Chỉ báo để thêm lại.");
      } else {
        onToast(
          `Đã thêm ${result.def.name}`,
          result.def.pane === "sub" ? "Hiện ở khung riêng dưới biểu đồ." : "Vẽ trên biểu đồ giá.",
        );
      }
    },
    [indicatorsState, userId, onToast],
  );

  const handleToggleIndicatorHidden = useCallback(
    (id: IndicatorId) => {
      const current = indicatorsState.userId === userId ? indicatorsState.items : loadUserIndicators(userId);
      const next = current.map((item) =>
        item.t === id ? { ...item, hidden: !item.hidden } : item,
      );
      saveUserIndicators(userId, next);
      setIndicatorsState({ userId, items: next });
    },
    [indicatorsState, userId],
  );

  const handleRemoveIndicator = useCallback(
    (id: IndicatorId) => {
      const current = indicatorsState.userId === userId ? indicatorsState.items : loadUserIndicators(userId);
      const next = current.filter((item) => item.t !== id);
      saveUserIndicators(userId, next);
      setIndicatorsState({ userId, items: next });
    },
    [indicatorsState, userId],
  );

  const savedScripts = savedScriptsState.userId === userId ? savedScriptsState.items : [];
  const selectedSavedScript = useMemo(
    () => (selectedSavedScriptId ? savedScripts.find((s) => s.id === selectedSavedScriptId) ?? null : null),
    [savedScripts, selectedSavedScriptId],
  );

  const openDock = useCallback((tab?: DockTab) => {
    setDockOpen(true);
    if (tab) setDockTab(tab);
    if (tab === "ed") {
      if (dockFocusTimerRef.current !== null) window.clearTimeout(dockFocusTimerRef.current);
      dockFocusTimerRef.current = window.setTimeout(() => {
        editorTextareaRef.current?.focus();
      }, 60);
    }
  }, []);

  useEffect(() => {
    if (!scriptEditorRequest || scriptEditorRequest <= handledScriptEditorRequestRef.current) return;
    handledScriptEditorRequestRef.current = scriptEditorRequest;
    openDock("ed");
    onScriptEditorRequestHandled?.(scriptEditorRequest);
  }, [scriptEditorRequest, openDock, onScriptEditorRequestHandled]);

  const runCodeOnChart = useCallback(
    (codeToRun: string) => {
      const result = compileScript(codeToRun);
      setSaveError(null);
      setSaveConflict(false);
      if (!result.ok) {
        setCompileError(result.error);
        setActiveScript(null);
        return;
      }
      setCompileError(null);
      setActiveScript(result.program);
      onToast(
        `Đã thêm "${result.program.name}"`,
        result.program.isStrategy
          ? "Xem kết quả ở tab Kiểm thử chiến lược."
          : "Script đang vẽ trên biểu đồ.",
      );
    },
    [onToast],
  );

  const handleRunScript = useCallback(() => {
    runCodeOnChart(scriptCode);
  }, [runCodeOnChart, scriptCode]);

  const selectTemplateInEditor = useCallback((templateId: string) => {
    const tpl = SCRIPT_TEMPLATES.find((t) => t.id === templateId);
    if (!tpl) return;
    bumpEditorSession();
    selectedSavedScriptIdRef.current = null;
    setSelectedTemplateId(tpl.id);
    setSelectedSavedScriptId(null);
    setScriptCode(tpl.code);
    setCompileError(null);
    setSaveError(null);
    setSaveConflict(false);
  }, [bumpEditorSession]);

  const selectSavedScriptInEditor = useCallback((script: UserScript) => {
    bumpEditorSession();
    selectedSavedScriptIdRef.current = script.id;
    setSelectedSavedScriptId(script.id);
    setScriptCode(script.code);
    setCompileError(null);
    setSaveError(null);
    setSaveConflict(false);
  }, [bumpEditorSession]);

  const handleSaveScript = useCallback(async () => {
    if (!userId || !csrfToken) return;
    const expectedUserId = userId;
    const expectedSession = editorSessionRef.current;
    const targetIdSnapshot = selectedSavedScriptIdRef.current;
    const targetSavedSnapshot = targetIdSnapshot
      ? savedScripts.find((s) => s.id === targetIdSnapshot) ?? null
      : null;

    if (scriptMutationTrackerRef.current.isDeleting(targetSavedSnapshot?.id ?? null)) return;

    const codeSnapshot = scriptCode;
    const byteLen = new TextEncoder().encode(codeSnapshot).length;
    if (byteLen > 32 * 1024) {
      setSaveConflict(false);
      setSaveError("Mã script vượt quá giới hạn 32.768 byte UTF-8.");
      return;
    }

    const opSeq = scriptMutationTrackerRef.current.tryBeginSave(
      targetSavedSnapshot?.id ?? null,
      expectedSession,
    );
    if (opSeq === null) return;
    syncScriptMutationUi();

    const compiled = compileScript(codeSnapshot);
    let scriptName: string;
    let scriptKind: ScriptKind;
    if (compiled.ok) {
      scriptName = compiled.program.name.trim().slice(0, 80) || "Script của tôi";
      scriptKind = compiled.program.isStrategy ? "strategy" : "indicator";
    } else {
      const headerMatch = /(?:indicator|strategy)\(\s*"([^"\r\n]+)"/.exec(codeSnapshot);
      const fallbackName = targetSavedSnapshot?.name
        ?? SCRIPT_TEMPLATES.find((t) => t.id === selectedTemplateId)?.name
        ?? "Script của tôi";
      scriptName = (headerMatch?.[1]?.trim() || fallbackName).slice(0, 80);
      scriptKind = /(?:^|\r?\n)\s*strategy\s*\(/.test(codeSnapshot) ? "strategy" : "indicator";
    }

    const controller = new AbortController();
    scriptsSaveControllersRef.current.add(controller);
    const opId = ++scriptsSaveOpRef.current;

    setSaveError(null);
    setSaveConflict(false);
    try {
      await executeScriptSave({
        targetSaved: targetSavedSnapshot,
        name: scriptName,
        code: codeSnapshot,
        kind: scriptKind,
        csrfToken,
        signal: controller.signal,
        createFn: createScript,
        updateFn: updateScript,
        isCurrentUser: () =>
          mountedRef.current && !controller.signal.aborted && userIdRef.current === expectedUserId,
        isCurrentSession: () =>
          editorSessionRef.current === expectedSession && scriptsSaveOpRef.current === opId,
        canApplyToScript: (id) => scriptMutationTrackerRef.current.confirmSaveSuccess(id, opSeq),
        onUpsertScript: (saved) => {
          setSavedScriptsState((prev) => {
            if (prev.userId !== expectedUserId) return prev;
            const withoutSaved = prev.items.filter((item) => item.id !== saved.id);
            return { userId: expectedUserId, loading: false, error: false, items: [saved, ...withoutSaved] };
          });
        },
        onSelectSavedId: (id) => {
          selectedSavedScriptIdRef.current = id;
          setSelectedSavedScriptId(id);
        },
        onToastSaved: () =>
          onToast("Đã lưu script", "Script nằm trong mục Script của tôi của menu Chỉ báo."),
        onSaveError: (message, conflict) => {
          setSaveConflict(conflict);
          setSaveError(message);
        },
        onSettledForUser: () => {
          scriptMutationTrackerRef.current.endSave(
            targetSavedSnapshot?.id ?? null,
            expectedSession,
            opSeq,
          );
          syncScriptMutationUi();
        },
      });
    } finally {
      scriptsSaveControllersRef.current.delete(controller);
    }
  }, [
    userId,
    csrfToken,
    scriptCode,
    savedScripts,
    selectedTemplateId,
    onToast,
    syncScriptMutationUi,
  ]);

  const handleDeleteSavedScript = useCallback(
    async (script: UserScript) => {
      if (!userId || !csrfToken) return;
      const expectedUserId = userId;
      const delSeq = scriptMutationTrackerRef.current.tryBeginDelete(script.id);
      if (delSeq === null) return;
      syncScriptMutationUi();

      const controller = new AbortController();
      scriptsSaveControllersRef.current.add(controller);
      try {
        await executeScriptDelete({
          script,
          csrfToken,
          signal: controller.signal,
          deleteFn: deleteScript,
          isCurrentUser: () =>
            mountedRef.current && !controller.signal.aborted && userIdRef.current === expectedUserId,
          canApplyToScript: (id) => scriptMutationTrackerRef.current.confirmDeleteSuccess(id),
          isSelectedScript: (id) => selectedSavedScriptIdRef.current === id,
          onRemoveScript: (id) => {
            setSavedScriptsState((prev) =>
              prev.userId === expectedUserId
                ? { ...prev, items: prev.items.filter((item) => item.id !== id) }
                : prev,
            );
          },
          onClearSelection: () => {
            bumpEditorSession();
            selectedSavedScriptIdRef.current = null;
            setSelectedSavedScriptId(null);
            setSaveError(null);
            setSaveConflict(false);
          },
          onToastDeleted: (removed) =>
            onToast(`Đã xóa "${removed.name}"`, "Script đã được gỡ khỏi danh sách đã lưu."),
          onDeleteError: (err) =>
            onToast("Không xóa được script", messageWithRequestId(err, "Vui lòng thử lại."), "warn"),
          onSettledForUser: () => {
            scriptMutationTrackerRef.current.endDelete(script.id, delSeq);
            syncScriptMutationUi();
          },
        });
      } finally {
        scriptsSaveControllersRef.current.delete(controller);
      }
    },
    [userId, csrfToken, onToast, bumpEditorSession, syncScriptMutationUi],
  );

  const handleCloseCtxMenu = useCallback(() => {
    setCtxMenu((prev) => ({ ...prev, open: false }));
    document.getElementById("cv")?.focus();
  }, []);

  const sym = activeInstrument?.symbol ?? "—";
  const priceDigits = activeInstrument?.price_decimals ?? 2;
  const isReplayActive = replay !== null && replay.seriesKey === selectionKey;
  const displaySource = isReplayActive ? replay.savedSource : seriesSource;
  const sourceText = formatSourceText(displaySource);
  const displayBars = useMemo(
    () => (isReplayActive ? replaySlice(replay.savedBars, replay.visibleCount) : bars),
    [isReplayActive, replay, bars],
  );
  const replayDateUtc = useMemo(() => {
    if (!isReplayActive || displayBars.length === 0) return "";
    return formatReplayUtc(displayBars[displayBars.length - 1].open_time * 1000);
  }, [isReplayActive, displayBars]);

  const clearReplayTimer = useCallback(() => {
    if (replayTimerRef.current !== null) {
      window.clearInterval(replayTimerRef.current);
      replayTimerRef.current = null;
    }
  }, []);

  // Dọn timer và trạng thái replay khi đổi mã, khung thời gian hoặc tài khoản.
  useEffect(() => {
    clearReplayTimer();
    setReplayPicking(false);
    setReplay(null);
    engineRef.current?.cancelPick();
  }, [selectionKey, clearReplayTimer]);

  // Hủy chọn điểm replay nếu nguồn dữ liệu trực tiếp bị rỗng trước khi người dùng chọn điểm.
  useEffect(() => {
    if (replayPicking && bars.length < MIN_REPLAY_BARS) {
      setReplayPicking(false);
      engineRef.current?.cancelPick();
    }
  }, [replayPicking, bars.length]);

  const stepReplayTick = useCallback(() => {
    const decision = stepReplayAction(engineRef.current?.step());
    if (decision.stopTimer) {
      clearReplayTimer();
      setReplay((prev) => (prev ? { ...prev, playing: false } : null));
      if (decision.notifyEnded) {
        onToast("Đã tới nến mới nhất", "Thoát replay để xem giá trực tiếp.");
      }
      return;
    }
    if (!decision.advance) return;
    setReplay((prev) => {
      if (!prev) return null;
      if (prev.visibleCount >= prev.savedBars.length) {
        return { ...prev, playing: false };
      }
      return { ...prev, visibleCount: prev.visibleCount + 1 };
    });
  }, [clearReplayTimer, onToast]);

  stepReplayTickRef.current = stepReplayTick;

  useEffect(() => {
    clearReplayTimer();
    if (!replay?.playing || replay.seriesKey !== selectionKey) return;
    replayTimerRef.current = window.setInterval(() => {
      stepReplayTickRef.current();
    }, intervalMs(replay.speed));
    return clearReplayTimer;
  }, [replay?.playing, replay?.speed, replay?.seriesKey, selectionKey, clearReplayTimer]);

  const exitReplay = useCallback(
    (showToast = true) => {
      clearReplayTimer();
      setReplayPicking(false);
      setReplay(null);
      engineRef.current?.cancelPick();
      if (showToast) {
        onToast("Đã thoát replay", "Biểu đồ quay lại giá trực tiếp.");
      }
    },
    [clearReplayTimer, onToast],
  );

  const handleToggleReplay = useCallback(() => {
    if (isReplayActive) {
      exitReplay(true);
      return;
    }
    if (replayPicking) {
      setReplayPicking(false);
      engineRef.current?.cancelPick();
      return;
    }
    if (bars.length < MIN_REPLAY_BARS) {
      onToast("Chưa đủ dữ liệu nến", `Cần ít nhất ${MIN_REPLAY_BARS} nến để bật chế độ Replay.`, "warn");
      return;
    }
    setReplayPicking(true);
    engineRef.current?.startPick();
  }, [isReplayActive, replayPicking, bars.length, exitReplay, onToast]);

  const handlePickReplay = useCallback(
    (clickedIndex: number) => {
      if (!selectionKey) return;
      const clamped = clampReplayStartIndex(clickedIndex, bars.length);
      if (clamped === null) {
        setReplayPicking(false);
        engineRef.current?.cancelPick();
        onToast("Chưa đủ dữ liệu nến", `Cần ít nhất ${MIN_REPLAY_BARS} nến để bật chế độ Replay.`, "warn");
        return;
      }
      const started = engineRef.current?.startReplay(clamped) ?? true;
      if (!started) return;
      clearReplayTimer();
      setReplayPicking(false);
      setReplay({
        seriesKey: selectionKey,
        savedBars: bars,
        savedSource: seriesSource,
        startIndex: clamped,
        visibleCount: clamped + 1,
        playing: false,
        speed: 3,
      });
      onToast(
        "Đã vào chế độ replay",
        "Bấm Phát hoặc Bước tới để xem từng nến. Giá trực tiếp tạm dừng trên biểu đồ.",
      );
    },
    [selectionKey, bars, seriesSource, clearReplayTimer, onToast],
  );

  const chartAlertLevels = useMemo(() => {
    if (!activeInstrument || seriesSource === null) return [];
    const activeAlerts = alertsState.userId === userId ? alertsState.items : [];
    return filterChartAlerts(activeAlerts, activeInstrument.id, seriesSource)
      .map((a) => Number(a.target_price))
      .filter((n) => Number.isFinite(n));
  }, [activeInstrument, seriesSource, alertsState, userId]);

  const activeScriptResult = useMemo(() => {
    if (!activeScript || !activeScript.isStrategy || displayBars.length === 0) return null;
    const engineBars = displayBars.map((b) => ({
      t: b.open_time * 1000,
      o: Number(b.open),
      h: Number(b.high),
      l: Number(b.low),
      c: Number(b.close),
      v: Number(b.volume),
    }));
    return runScript(engineBars, activeScript);
  }, [activeScript, displayBars]);

  const copilotPhaseLabel = useMemo(() => {
    if (!copilotPhase) return null;
    switch (copilotPhase.phase) {
      case "requesting":
        return "Đang gửi yêu cầu tới AI…";
      case "checking":
        return "Đang kiểm tra cú pháp…";
      case "fixing":
        return `Đang kiểm tra cú pháp… Tự sửa lỗi (${copilotPhase.round}/2)`;
      case "aborted":
        return "Đã dừng yêu cầu AI.";
      case "assistant_disabled":
        return "Chưa bật trợ lý AI.";
      default:
        return null;
    }
  }, [copilotPhase]);

  const runCopilot = useCallback(
    async (mode: "create" | "fix" | "optimize", prompt: string) => {
      if (!csrfToken) {
        onToast("Phiên chưa sẵn sàng", "Thiếu CSRF token để gửi yêu cầu AI.", "warn");
        return;
      }
      if (copilotRunning) return;
      const controller = new AbortController();
      copilotAbortRef.current = controller;
      setCopilotRunning(true);
      setAssistantDisabled(false);
      const outcome = await runScriptCopilot({
        mode,
        prompt,
        currentCode: scriptCode,
        compileError,
        backtestStats: activeScriptResult?.stats ?? null,
        symbol: activeInstrument?.symbol ?? null,
        interval,
        csrfToken,
        signal: controller.signal,
        onPhase: setCopilotPhase,
      });
      setCopilotRunning(false);
      copilotAbortRef.current = null;
      setCopilotPhase(null);
      switch (outcome.status) {
        case "ready":
          setCopilotProposal(outcome.proposal);
          break;
        case "compile_failed":
          onToast(
            "AI chưa sửa được lỗi",
            `Dòng ${outcome.error.line}: ${outcome.error.message}. Hãy sửa tay hoặc gửi yêu cầu lại.`,
            "warn",
          );
          break;
        case "assistant_disabled":
          setAssistantDisabled(true);
          onToast("Chưa bật trợ lý AI", "Mở Hồ sơ để bật trợ lý AI rồi thử lại.", "warn");
          break;
        case "aborted":
          onToast("Đã dừng", "Yêu cầu AI đã hủy; mã trong trình soạn không thay đổi.", "warn");
          break;
        case "error":
          onToast("Không tạo được script bằng AI", outcome.message, "warn");
          break;
      }
    },
    [activeInstrument?.symbol, activeScriptResult, compileError, copilotRunning, csrfToken, interval, onToast, scriptCode],
  );

  const stopCopilot = useCallback(() => {
    copilotAbortRef.current?.abort();
  }, []);

  const applyCopilotProposal = useCallback(
    (runAfterApply: boolean) => {
      if (!copilotProposal) return;
      const { code, kind, autoFixRounds } = copilotProposal;
      setAiUndoSnapshot(scriptCode);
      setScriptCode(code);
      setCompileError(null);
      setSaveError(null);
      setSaveConflict(false);
      setCopilotProposal(null);
      if (csrfToken) {
        void auditAiScriptApply({ kind, auto_fix_rounds: autoFixRounds }, csrfToken).catch(() => {});
      }
      if (runAfterApply) {
        runCodeOnChart(code);
      }
    },
    [copilotProposal, csrfToken, runCodeOnChart, scriptCode],
  );

  const undoAiApply = useCallback(() => {
    if (aiUndoSnapshot === null) return;
    setScriptCode(aiUndoSnapshot);
    setCompileError(null);
    setSaveError(null);
    setSaveConflict(false);
    setAiUndoSnapshot(null);
  }, [aiUndoSnapshot]);

  const openAlertDrawerFromChart = useCallback(
    (explicitPrice?: number | null) => {
      if (!activeInstrument) {
        onToast("Chưa chọn mã", "Chọn một mã trước khi đặt cảnh báo.", "warn");
        return;
      }
      const lastBar = displayBars[displayBars.length - 1];
      const lastBarClose =
        lastBar && Number.isFinite(Number(lastBar.close)) && Number(lastBar.close) > 0
          ? Number(lastBar.close)
          : null;
      const suggested = suggestSeriesAlertPrice({
        cursorPrice: explicitPrice,
        lastBarClose,
        seriesSource,
        instrumentSource: activeInstrument.source,
        instrumentLast: activeInstrument.last,
        quote: liveQuotes[activeInstrument.id],
        priceDigits,
      });
      if (!suggested) {
        onToast("Chưa có giá hợp lệ", "Không thể xác định mức giá gợi ý khi chưa có dữ liệu giá.", "warn");
        return;
      }
      setAlertDrawer({ open: true, price: suggested });
    },
    [activeInstrument, displayBars, seriesSource, liveQuotes, priceDigits, onToast],
  );

  const drawingsKey = activeInstrument ? `${userId ?? "anon"}::${activeInstrument.id}` : null;

  // Nạp nét vẽ theo từng tài khoản và từng mã; tuần tự hóa PUT và bảo vệ bản nháp khi GET/PUT đến muộn.
  useEffect(() => {
    setDrawingTool(null);
    setToolFlyout({ openGroup: null, anchorRect: null });
    drawingsSyncRef.current?.activateSession(userId ?? null, activeInstrument?.id ?? null, csrfToken ?? null);
  }, [userId, activeInstrument?.id, csrfToken]);

  const scheduleDrawingsSave = useCallback(
    (nextDrawings: Drawing[]) => {
      drawingsSyncRef.current?.scheduleSave(nextDrawings);
    },
    [],
  );

  const drawHorizontalLineAt = useCallback(
    (p: number | null) => {
      const lastBar = displayBars[displayBars.length - 1];
      const priceVal = p ?? (lastBar ? Number(lastBar.close) : null);
      if (!lastBar || priceVal === null || !Number.isFinite(priceVal)) {
        onToast("Chưa có giá hợp lệ", "Không thể vẽ đường ngang khi chưa có nến.", "warn");
        return;
      }
      const created: Drawing = {
        id: typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `drw-${Date.now()}`,
        tool: "horizontal",
        points: [{ t: lastBar.open_time * 1000, p: priceVal }],
        style: { color: "#2BC4A4", width: 1.6, dash: false },
        locked: false,
        hidden: false,
      };
      const currentItems = drawingsState.key === drawingsKey ? drawingsState.items : [];
      scheduleDrawingsSave([...currentItems, created]);
    },
    [displayBars, drawingsKey, drawingsState.items, drawingsState.key, onToast, scheduleDrawingsSave],
  );

  useEffect(() => {
    if (!onChartSummaryChange) return;
    if (!activeInstrument || displayBars.length === 0) {
      onChartSummaryChange(null);
      return;
    }
    onChartSummaryChange(computeChartSummary(activeInstrument.symbol, interval, displayBars));
  }, [activeInstrument, displayBars, interval, onChartSummaryChange]);

  useEffect(() => () => {
    onChartSummaryChange?.(null);
  }, [onChartSummaryChange]);

  useEffect(() => {
    if (!onEconomicEventsChange) return;
    onEconomicEventsChange(eventsState.userId === userId && !eventsState.loading && !eventsState.error ? eventsState.items : null);
  }, [eventsState, userId, onEconomicEventsChange]);

  useEffect(() => () => onEconomicEventsChange?.(null), [onEconomicEventsChange]);

  useEffect(() => {
    if (!chartCommands || chartCommands.length === 0 || !onConsumeChartCommand) return;
    const chartReady = Boolean(selectionKey && chartState.key === selectionKey && !requestStatus.loading);
    const chartError = Boolean(selectionKey && requestStatus.key === selectionKey && requestStatus.error);
    const hasBars = chartReady && displayBars.length > 0;

    let pendingIndicators: ActiveIndicator[] = activeIndicators;
    let indicatorsChanged = false;

    for (const item of chartCommands) {
      const decision = resolvePendingChartCommand(item, {
        activeSymbol: activeInstrument?.symbol ?? null,
        chartReady,
        hasBars,
        chartError,
      });
      if (decision === "wait") continue;
      if (decision === "drop_error") {
        onToast("Không thực hiện được lệnh biểu đồ", "Không tải được dữ liệu nến để áp dụng thao tác.", "warn");
        onConsumeChartCommand(item.id);
        continue;
      }

      const cmd = item.command;
      switch (cmd.kind) {
        case "view":
          if (cmd.range) setRangePreset(cmd.range);
          if (cmd.chart_type) setChartType(cmd.chart_type);
          if (cmd.reset_view) engineRef.current?.resetView();
          break;
        case "indicator": {
          const { next, limitBlocked } = applyIndicatorAction(pendingIndicators, cmd.action, cmd.indicators);
          pendingIndicators = next;
          indicatorsChanged = true;
          if (limitBlocked.length > 0) {
            onToast(
              "Đã đạt giới hạn chỉ báo phụ",
              `Không thể bật thêm: ${limitBlocked.join(", ")} (tối đa 2 pane phụ).`,
              "warn",
            );
          }
          break;
        }
        case "price_action":
          setPriceActionConfig((prev) => applyPriceActionCommand(prev, cmd.action, cmd.features));
          break;
        case "draw_horizontal":
          drawHorizontalLineAt(cmd.price);
          break;
        case "open_dock":
          openDock(cmd.tab);
          break;
        case "open_replay":
          if (!isReplayActive && !replayPicking) {
            if (bars.length < MIN_REPLAY_BARS) {
              onToast("Chưa đủ dữ liệu nến", `Cần ít nhất ${MIN_REPLAY_BARS} nến để bật chế độ Replay.`, "warn");
            } else {
              setReplayPicking(true);
              engineRef.current?.startPick();
            }
          }
          break;
        case "refresh_alerts":
          setAlertsRetry((t) => t + 1);
          break;
        case "propose_script": {
          const compiled = compileScript(cmd.proposal.code);
          if (!compiled.ok) {
            onToast(
              "Đề xuất script chưa biên dịch được",
              `Dòng ${compiled.error.line}: ${compiled.error.message}`,
              "warn",
            );
            break;
          }
          openDock("ed");
          setCopilotProposal({
            kind: cmd.proposal.kind,
            name: cmd.proposal.name,
            code: cmd.proposal.code,
            summary: cmd.proposal.summary ?? "",
            compiled: compiled.program,
            autoFixRounds: 0,
          });
          break;
        }
      }
      onConsumeChartCommand(item.id);
    }

    if (indicatorsChanged) {
      setIndicatorsState({ userId, items: pendingIndicators });
      saveUserIndicators(userId, pendingIndicators);
    }
  }, [
    activeIndicators,
    activeInstrument?.symbol,
    bars.length,
    chartCommands,
    chartState.key,
    displayBars.length,
    drawHorizontalLineAt,
    isReplayActive,
    onConsumeChartCommand,
    onToast,
    openDock,
    replayPicking,
    requestStatus.error,
    requestStatus.key,
    requestStatus.loading,
    selectionKey,
    userId,
  ]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && replayPicking) {
        event.preventDefault();
        setReplayPicking(false);
        engineRef.current?.cancelPick();
        return;
      }
      const target = event.target as HTMLElement | null;
      const isEditingInput = Boolean(
        target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT" || target.isContentEditable),
      );
      if (isEditingInput) return;

      if (event.key === "Escape" && engineRef.current?.handleDrawingEscape()) {
        event.preventDefault();
        return;
      }
      if ((event.key === "Delete" || event.key === "Backspace") && engineRef.current?.deleteSelectedDrawing()) {
        event.preventDefault();
        return;
      }
      if (event.altKey) {
        const k = event.key.toLowerCase();
        if (k === "a") {
          event.preventDefault();
          const cursorPrice = engineRef.current?.getCursorPrice() ?? null;
          openAlertDrawerFromChart(cursorPrice);
          return;
        }
        if (k === "t") {
          event.preventDefault();
          setToolFlyout({ openGroup: null, anchorRect: null });
          setDrawingTool("trend");
          return;
        }
        if (k === "h") {
          event.preventDefault();
          setToolFlyout({ openGroup: null, anchorRect: null });
          setDrawingTool("horizontal");
          return;
        }
        if (k === "v") {
          event.preventDefault();
          setToolFlyout({ openGroup: null, anchorRect: null });
          setDrawingTool("vertical");
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [openAlertDrawerFromChart, replayPicking]);

  const handleCancelAlert = useCallback(
    async (alert: PriceAlert) => {
      if (!csrfToken || cancellingAlertId !== null) return;
      const expectedUserId = userId;
      setCancellingAlertId(alert.id);
      try {
        await cancelPriceAlert(alert.id, csrfToken);
        if (!mountedRef.current || userIdRef.current !== expectedUserId) return;
        syncGateRef.current.noteMutation(expectedUserId);
        triggerTrackerRef.current.noteLocalCancel(alert.id);
        refreshControllerRef.current?.abort();
        setAlertsState((prev) =>
          prev.userId === expectedUserId
            ? { ...prev, items: prev.items.filter((item) => item.id !== alert.id) }
            : prev,
        );
        onToast(
          `Đã hủy cảnh báo ${alert.symbol}`,
          "Cảnh báo không còn chạy. Bạn có thể đặt lại bất cứ lúc nào.",
        );
      } catch (err) {
        if (!mountedRef.current || userIdRef.current !== expectedUserId) return;
        onToast("Không hủy được cảnh báo", messageWithRequestId(err, "Vui lòng thử lại."), "warn");
      } finally {
        if (mountedRef.current && userIdRef.current === expectedUserId) {
          setCancellingAlertId(null);
        }
      }
    },
    [csrfToken, cancellingAlertId, userId, onToast],
  );

  let chartArea: React.ReactNode;
  if (!isReplayActive && candlesLoading && displayBars.length === 0) {
    chartArea = (
      <div className="chart-wrap" aria-busy="true">
        <div className="sk" style={{ position: "absolute", inset: "16px 80px 16px 16px" }} />
      </div>
    );
  } else if (!isReplayActive && candlesError && displayBars.length === 0) {
    chartArea = (
      <div className="chart-wrap" style={{ cursor: "default" }}>
        <div className="state error" role="alert" style={{ height: "100%" }}>
          <div className="ic">
            <Icon name="alert" size={24} />
          </div>
          <h3>Mất kết nối nguồn giá</h3>
          <p>Không thể tải dữ liệu biểu đồ từ nguồn giá. Bấm thử lại để kết nối lại.</p>
          <button
            type="button"
            className="btn"
            onClick={() => setRetryTick((t) => t + 1)}
          >
            <Icon name="refresh" size={16} />
            Thử lại ngay
          </button>
          {lastAttemptUtc ? <span className="rid">Lần thử cuối {lastAttemptUtc}</span> : null}
        </div>
      </div>
    );
  } else if (displayBars.length === 0) {
    chartArea = (
      <div className="chart-wrap" style={{ cursor: "default" }}>
        <div className="state" style={{ height: "100%" }}>
          <div className="ic">
            <Icon name="candle" size={24} />
          </div>
          <h3>Chưa có nến cho {sym}</h3>
          <p>Nguồn giá chưa gửi dữ liệu cho khung {interval}. Thử khung lớn hơn hoặc chọn mã khác.</p>
          {activeInstrument ? (
            <button
              type="button"
              className="btn"
              onClick={() => {
                setCandleLimit(DEFAULT_CANDLE_LIMIT);
                onSelectInstrument(activeInstrument.symbol, "1h");
              }}
            >
              Xem khung 1 giờ
            </button>
          ) : null}
        </div>
      </div>
    );
  } else {
    chartArea = (
      <div style={{ position: "relative", flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}>
        {!isReplayActive && candlesError ? (
          <div
            role="alert"
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
              padding: "6px 12px",
              background: "var(--s2)",
              borderBottom: "1px solid var(--dn)",
              fontSize: 12.5,
              color: "var(--dn)",
            }}
          >
            <span>Mất kết nối nguồn giá — đang hiển thị nến đã tải gần nhất.</span>
            <button type="button" className="btn sm ghost" onClick={() => setRetryTick((t) => t + 1)}>
              Thử lại ngay
            </button>
          </div>
        ) : null}
        {drawingsLoadState.key === drawingsKey && drawingsLoadState.error ? (
          <div
            role="alert"
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
              padding: "6px 12px",
              background: "var(--s2)",
              borderBottom: "1px solid var(--warn)",
              fontSize: 12.5,
              color: "var(--warn)",
            }}
          >
            <span>Không tải được nét vẽ đã lưu — đang giữ bản nháp cục bộ.</span>
            <button
              type="button"
              className="btn sm ghost"
              onClick={() => drawingsSyncRef.current?.retryLoad()}
            >
              Thử lại nét vẽ
            </button>
          </div>
        ) : null}
        <ChartCanvas
          ref={chartCanvasRef}
          symbol={sym}
          interval={interval}
          sourceLabel={sourceText}
          priceDigits={priceDigits}
          bars={displayBars}
          chartType={chartType}
          seriesKey={selectionKey ?? "none"}
          alerts={chartAlertLevels}
          indicators={activeIndicators}
          activeScript={activeScript}
          activeScriptName={activeScript?.name ?? null}
          onToggleIndicatorHidden={handleToggleIndicatorHidden}
          onRemoveIndicator={handleRemoveIndicator}
          onEditScript={() => openDock("ed")}
          onRemoveScript={() => {
            setActiveScript(null);
            onToast("Đã gỡ script khỏi biểu đồ", "Mã vẫn còn trong trình soạn.");
          }}
          replayPicking={replayPicking}
          replayActive={isReplayActive}
          onPickReplay={handlePickReplay}
          drawings={drawingsState.key === drawingsKey ? drawingsState.items : []}
          drawingTool={drawingTool}
          priceActionConfig={priceActionConfig}
          onDrawingsChange={scheduleDrawingsSave}
          onDrawingStateChange={(next) => {
            if (next.tool !== undefined) setDrawingTool(next.tool);
            setDrawingUiState({
              selectedId: next.selectedId,
              selectedLocked: next.selectedLocked,
              allHidden: next.allHidden,
            });
          }}
          replayBar={
            isReplayActive && replay
              ? {
                  open: true,
                  playing: replay.playing,
                  speed: replay.speed,
                  currentDateUtc: replayDateUtc,
                  onBack: () => {
                    clearReplayTimer();
                    engineRef.current?.back();
                    setReplay((prev) =>
                      prev ? { ...prev, playing: false, visibleCount: prev.startIndex + 1 } : null,
                    );
                  },
                  onTogglePlay: () => {
                    setReplay((prev) => (prev ? { ...prev, playing: !prev.playing } : null));
                  },
                  onStep: () => {
                    clearReplayTimer();
                    setReplay((prev) => (prev ? { ...prev, playing: false } : null));
                    stepReplayTick();
                  },
                  onSpeedChange: (speed) => {
                    setReplay((prev) => (prev ? { ...prev, speed } : null));
                  },
                  onExit: () => exitReplay(true),
                }
              : null
          }
          engineRefOut={engineRef}
          onContextMenu={(x, y, price) => setCtxMenu({ open: true, x, y, price })}
        />
        <ChartDrawingQuickBar
          activeTool={drawingTool}
          selectedDrawing={
            drawingUiState.selectedId && drawingsState.key === drawingsKey
              ? (drawingsState.items.find((item) => item.id === drawingUiState.selectedId) ?? null)
              : null
          }
          onChangeColor={(color) => {
            if (drawingsState.key !== drawingsKey || !drawingUiState.selectedId) return;
            const nextItems = drawingsState.items.map((item) =>
              item.id === drawingUiState.selectedId
                ? { ...item, style: { ...item.style, color } }
                : item,
            );
            setDrawingsState({ key: drawingsKey, items: nextItems });
            engineRef.current?.setDrawings(nextItems);
            scheduleDrawingsSave(nextItems);
          }}
          onDeleteSelected={() => {
            engineRef.current?.deleteSelectedDrawing();
          }}
          onCancel={() => {
            engineRef.current?.handleDrawingEscape();
            setDrawingTool(null);
            setDrawingUiState((prev) => ({ ...prev, selectedId: null, selectedLocked: false }));
          }}
        />
        <ChartFloatingControls
          onZoomOut={() => {
            if (chartCanvasRef.current) chartCanvasRef.current.zoomBy(0.8);
            else engineRef.current?.zoomBy(0.8);
          }}
          onZoomIn={() => {
            if (chartCanvasRef.current) chartCanvasRef.current.zoomBy(1.25);
            else engineRef.current?.zoomBy(1.25);
          }}
          onResetView={() => {
            if (chartCanvasRef.current) chartCanvasRef.current.resetView();
            else engineRef.current?.resetView();
          }}
          onScrollToLatest={() => {
            if (chartCanvasRef.current) chartCanvasRef.current.scrollToLatest();
            else engineRef.current?.scrollToLatest();
          }}
        />
      </div>
    );
  }

  return (
    <div
      ref={rootRef}
      className="ws"
      data-resizing={sideResizing ? "true" : undefined}
      style={{ ["--side-w" as string]: `${sideWidth}px` }}
    >
      <Toolbar
        activeTool={drawingTool}
        openGroup={toolFlyout.openGroup}
        selectedLocked={drawingUiState.selectedLocked}
        allHidden={drawingUiState.allHidden}
        priceActionOpen={priceActionMenu.open}
        priceActionActive={priceActionConfig.fvg || priceActionConfig.orderBlock || priceActionConfig.liquidity}
        onSelectCursor={() => {
          setToolFlyout({ openGroup: null, anchorRect: null });
          setPriceActionMenu({ open: false, anchorRect: null });
          setDrawingTool(null);
        }}
        onToggleGroup={(groupId, rect) => {
          setIndMenu({ open: false, anchorRect: null });
          setPriceActionMenu({ open: false, anchorRect: null });
          setToolFlyout((prev) =>
            prev.openGroup === groupId
              ? { openGroup: null, anchorRect: null }
              : { openGroup: groupId, anchorRect: rect },
          );
        }}
        onDeleteSelected={() => {
          engineRef.current?.deleteSelectedDrawing();
        }}
        onToggleLockSelected={() => {
          engineRef.current?.toggleLockSelectedDrawing();
        }}
        onToggleHiddenAll={() => {
          engineRef.current?.toggleHiddenAllDrawings();
        }}
        onTogglePriceAction={(rect) => {
          setIndMenu({ open: false, anchorRect: null });
          setToolFlyout({ openGroup: null, anchorRect: null });
          setPriceActionMenu((prev) =>
            prev.open ? { open: false, anchorRect: null } : { open: true, anchorRect: rect },
          );
        }}
      />

      <div className="ws-center">
        <div className="ws-bar">
          <button
            type="button"
            className="symbtn"
            id="symBtn"
            aria-label={`Đổi mã, đang xem ${sym}`}
            onClick={onOpenPalette}
          >
            <span
              className="badge-ic"
              style={{ background: "var(--up-bg)", color: "var(--up)", width: 22, height: 22, fontSize: 9 }}
            >
              {sym.slice(0, 2)}
            </span>
            {sym}
            <Icon name="search" size={14} />
          </button>

          <div className="seg" role="group" aria-label="Khung giờ">
            {INTERVAL_BUTTONS.map((btn) => (
              <button
                key={btn.id}
                type="button"
                aria-pressed={interval === btn.id}
                onClick={() => {
                  if (activeInstrument) {
                    setCandleLimit(DEFAULT_CANDLE_LIMIT);
                    onSelectInstrument(activeInstrument.symbol, btn.id);
                  }
                }}
              >
                {btn.label}
              </button>
            ))}
          </div>

          <div className="vsep" />

          <button
            type="button"
            className="btn sm ghost"
            aria-label={CHART_TYPE_META[chartType].aria}
            onClick={cycleChartType}
          >
            <Icon name="candle" size={16} />
            {CHART_TYPE_META[chartType].label}
          </button>

          <button
            ref={indButtonRef}
            type="button"
            className="btn sm ghost"
            data-act="inds"
            aria-haspopup="menu"
            aria-expanded={indMenu.open}
            onClick={() => {
              setToolFlyout({ openGroup: null, anchorRect: null });
              setIndMenu((prev) => {
                if (prev.open) return { open: false, anchorRect: null };
                const rect = indButtonRef.current?.getBoundingClientRect();
                return {
                  open: true,
                  anchorRect: rect ? { left: rect.left, bottom: rect.bottom } : null,
                };
              });
            }}
          >
            <Icon name="ind" size={16} />
            Chỉ báo
            <span className="count-badge num">{activeIndicators.length}</span>
          </button>

          <button
            type="button"
            className="btn sm ghost"
            onClick={() => openDock("ed")}
          >
            <Icon name="text" size={16} />
            Script
          </button>

          <button
            type="button"
            className="btn sm ghost"
            data-act="replay"
            aria-pressed={replayPicking || isReplayActive}
            onClick={handleToggleReplay}
          >
            <Icon name="refresh" size={16} />
            Replay
          </button>

          <button
            type="button"
            className="btn sm ghost"
            onClick={() => {
              onNavigate(
                "phan-tich",
                buildAnalysisNavigationParams(activeInstrument?.symbol, selectedPortfolioId),
              );
            }}
          >
            <Icon name="file" size={16} />
            Phân tích chi tiết
          </button>

          <div className="grow" />

          <span className="chip">{sourceText}</span>

          <button
            type="button"
            className="btn sm ws-alert-btn"
            onClick={() => openAlertDrawerFromChart(null)}
          >
            <Icon name="bell" size={15} />
            Đặt cảnh báo
            <kbd className="ws-alert-kbd" style={{ marginLeft: 2 }}>Alt A</kbd>
          </button>
        </div>

        {chartArea}

        <Dock
          open={dockOpen}
          tab={dockTab}
          height={effectiveDockHeight}
          maximized={dockMaximized}
          resizing={dockResizing}
          onSelectTab={(nextTab) => openDock(nextTab)}
          onToggleOpen={() => {
            setDockOpen((prev) => {
              if (prev) setDockMaximized(false);
              return !prev;
            });
          }}
          onHeightChange={(nextHeight) => {
            setDockMaximized(false);
            setDockHeight(nextHeight);
          }}
          onDragCollapse={() => {
            setDockMaximized(false);
            setDockOpen(false);
          }}
          onResizingChange={setDockResizing}
          onToggleMaximize={() => {
            if (!dockOpen) {
              setDockOpen(true);
              setDockMaximized(true);
            } else {
              setDockMaximized((prev) => !prev);
            }
          }}
          onResetHeight={() => {
            setDockMaximized(false);
            setDockHeight(DEFAULT_DOCK_HEIGHT);
          }}
        >
          {dockTab === "ed" ? (
            <ScriptEditor
              code={scriptCode}
              selectedTemplateId={selectedTemplateId}
              selectedSavedName={selectedSavedScript?.name ?? null}
              compileError={compileError}
              saveError={saveError}
              saveConflict={saveConflict}
              compiledActive={activeScript}
              saving={
                selectedSavedScript
                  ? savingScriptIds.has(selectedSavedScript.id)
                  : savingUnsavedSessions.has(editorSession)
              }
              canSave={
                Boolean(userId && csrfToken)
                && !(selectedSavedScript ? deletingScriptIds.has(selectedSavedScript.id) : false)
              }
              onSelectTemplate={selectTemplateInEditor}
              onCodeChange={(next) => {
                setScriptCode(next);
                setSaveError(null);
                setSaveConflict(false);
              }}
              onRun={handleRunScript}
              onSave={() => { void handleSaveScript(); }}
              onReloadScripts={() => {
                setSaveError(null);
                setSaveConflict(false);
                setScriptsRetry((r) => r + 1);
              }}
              textareaRefOut={editorTextareaRef}
              copilotRunning={copilotRunning}
              copilotPhaseLabel={copilotPhaseLabel}
              hasBacktestStats={Boolean(activeScriptResult?.stats)}
              canUndoAiApply={aiUndoSnapshot !== null}
              assistantDisabled={assistantDisabled}
              onCopilotCreate={(prompt) => { void runCopilot("create", prompt); }}
              onCopilotFix={() => { void runCopilot("fix", compileError ? `Sửa lỗi dòng ${compileError.line} bằng AI` : "Sửa lỗi biên dịch trong mã hiện tại"); }}
              onCopilotOptimize={() => { void runCopilot("optimize", "Nhờ AI phân tích và tối ưu chiến lược hiện tại"); }}
              onCopilotStop={stopCopilot}
              onUndoAiApply={undoAiApply}
              onOpenProfile={() => {
                onNavigate("ho-so");
              }}
            />
          ) : (
            <StrategyTester
              result={activeScriptResult}
              isStrategyActive={Boolean(activeScript?.isStrategy)}
              priceDigits={priceDigits}
              onOpenTemplateMa={() => {
                selectTemplateInEditor("ma");
                openDock("ed");
              }}
            />
          )}
        </Dock>

        {copilotProposal ? (
          <ScriptDiffModal
            proposal={copilotProposal}
            currentCode={scriptCode}
            onApply={() => applyCopilotProposal(false)}
            onApplyAndRun={() => applyCopilotProposal(true)}
            onClose={() => setCopilotProposal(null)}
          />
        ) : null}

        <div className="ranges" role="group" aria-label="Khoảng thời gian">
          {RANGE_BUTTONS.map((btn) => (
            <button
              key={btn.id}
              type="button"
              aria-pressed={rangePreset === btn.id}
              onClick={() => {
                setRangePreset(btn.id);
                if (activeInstrument) {
                  const preset = RANGE_PRESETS[btn.id];
                  setCandleLimit(preset.bars(new Date()));
                  onSelectInstrument(activeInstrument.symbol, preset.interval);
                }
              }}
            >
              {btn.label}
            </button>
          ))}
          <div className="grow" />
          <span className="num mut" style={{ fontSize: 12 }} id="clock">
            {utcClock}
          </span>
        </div>
      </div>

      <div
        className="side-resizer"
        role="separator"
        aria-orientation="vertical"
        aria-label="Kéo để thay đổi chiều rộng thanh bên"
        data-side-resizer=""
        tabIndex={0}
        onPointerDown={(e) => {
          if (e.button !== 0) return;
          e.preventDefault();
          try {
            e.currentTarget.setPointerCapture(e.pointerId);
          } catch {
            /* bỏ qua */
          }
          sideDragRef.current = { pointerId: e.pointerId, startX: e.clientX, startWidth: sideWidth };
          setSideResizing(true);
        }}
        onPointerMove={(e) => {
          const drag = sideDragRef.current;
          if (!drag || drag.pointerId !== e.pointerId) return;
          const containerW = rootRef.current?.getBoundingClientRect().width || window.innerWidth;
          // Dragging left (negative deltaX) widens the right side panel.
          const deltaX = e.clientX - drag.startX;
          setSideWidth(clampSideWidth(drag.startWidth - deltaX, containerW));
        }}
        onPointerUp={(e) => finishSideDrag(e.pointerId, e.currentTarget)}
        onPointerCancel={(e) => finishSideDrag(e.pointerId, e.currentTarget)}
        onDoubleClick={() => setSideWidth(DEFAULT_SIDE_WIDTH)}
        onKeyDown={(e) => {
          const containerW = rootRef.current?.getBoundingClientRect().width || window.innerWidth;
          if (e.key === "ArrowLeft") {
            e.preventDefault();
            setSideWidth((prev) => clampSideWidth(prev + 24, containerW));
          } else if (e.key === "ArrowRight") {
            e.preventDefault();
            setSideWidth((prev) => clampSideWidth(prev - 24, containerW));
          } else if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            setSideWidth(DEFAULT_SIDE_WIDTH);
          }
        }}
      />

      <SidePanel
        instruments={instruments}
        selectedSymbol={activeInstrument?.symbol ?? null}
        activeInstrument={activeInstrument}
        bars={bars}
        chartInterval={interval}
        liveQuote={activeInstrument ? (liveQuotes[activeInstrument.id] ?? null) : null}
        seriesSource={seriesSource}
        streamStatus={streamStatus}
        connection={connection}
        onNavigate={onNavigate}
        alerts={alertsState.userId === userId ? alertsState.items : []}
        alertsLoading={alertsState.userId !== userId || alertsState.loading}
        alertsError={alertsState.userId === userId && alertsState.error}
        onRetryAlerts={() => setAlertsRetry((t) => t + 1)}
        cancellingAlertId={cancellingAlertId}
        onCancelAlert={(alert) => { void handleCancelAlert(alert); }}
        onAddAlert={() => openAlertDrawerFromChart(null)}
        alertLog={alertLogState.userId === userId ? alertLogState.items : []}
        alertLogLoading={alertLogState.userId !== userId || alertLogState.loading}
        alertLogError={alertLogState.userId === userId && alertLogState.error}
        onRetryAlertLog={() => setAlertLogRetry((t) => t + 1)}
        events={eventsState.userId === userId ? eventsState.items : []}
        eventsLoading={eventsState.userId !== userId || eventsState.loading}
        eventsError={eventsState.userId === userId && eventsState.error}
        onRetryEvents={() => setEventsRetry((t) => t + 1)}
        onSelectSymbol={(nextSym) => {
          setCandleLimit(DEFAULT_CANDLE_LIMIT);
          onSelectInstrument(nextSym, interval);
        }}
        onToggleFlag={onToggleFlag}
        onPlannedFeature={notifyPlanned}
      />

      <ContextMenu
        open={ctxMenu.open}
        x={ctxMenu.x}
        y={ctxMenu.y}
        symbol={sym}
        price={ctxMenu.price}
        priceDigits={priceDigits}
        onClose={handleCloseCtxMenu}
        onAddAlert={(p) => openAlertDrawerFromChart(p)}
        onAskAssistant={() => {
          if (onAskAssistant) onAskAssistant(`Phân tích dữ liệu biểu đồ ${sym}`);
          else onToast("Trợ lý AI", `Hỏi trợ lý về ${sym} chưa khả dụng.`);
        }}
        onDrawHorizontalLine={drawHorizontalLineAt}
        onResetView={() => engineRef.current?.resetView()}
      />

      <ToolFlyout
        openGroup={toolFlyout.openGroup}
        anchorRect={toolFlyout.anchorRect}
        onSelectTool={(toolId) => setDrawingTool(toolId)}
        onClose={() => setToolFlyout({ openGroup: null, anchorRect: null })}
      />

      <PriceActionMenu
        open={priceActionMenu.open}
        anchorRect={priceActionMenu.anchorRect}
        config={priceActionConfig}
        onToggleLayer={(key) => setPriceActionConfig((prev) => ({ ...prev, [key]: !prev[key] }))}
        onClose={() => setPriceActionMenu({ open: false, anchorRect: null })}
      />

      <IndicatorMenu
        open={indMenu.open}
        anchorRect={indMenu.anchorRect}
        active={activeIndicators}
        savedScripts={savedScripts}
        savedScriptsLoading={Boolean(userId) && (savedScriptsState.userId !== userId || savedScriptsState.loading)}
        savedScriptsError={savedScriptsState.userId === userId && savedScriptsState.error}
        onToggle={handleToggleIndicator}
        onSelectTemplate={(templateId) => {
          selectTemplateInEditor(templateId);
          openDock("ed");
        }}
        onSelectSavedScript={(script) => {
          selectSavedScriptInEditor(script);
          openDock("ed");
        }}
        onDeleteSavedScript={(script) => {
          void handleDeleteSavedScript(script);
        }}
        onRetrySavedScripts={() => setScriptsRetry((r) => r + 1)}
        onOpenScriptEditor={() => openDock("ed")}
        onClose={() => {
          setIndMenu({ open: false, anchorRect: null });
          indButtonRef.current?.focus();
        }}
      />

      <AlertDrawer
        open={alertDrawer.open}
        symbol={activeInstrument?.symbol}
        price={alertDrawer.price}
        instruments={instruments}
        liveQuotes={liveQuotes}
        userEmail={userEmail}
        csrfToken={csrfToken}
        onNavigateHoSo={() => onNavigate("ho-so")}
        onClose={() => setAlertDrawer({ open: false, price: null })}
        onCreated={(created) => {
          const expectedUserId = userId;
          if (!mountedRef.current || userIdRef.current !== expectedUserId) return;
          syncGateRef.current.noteMutation(expectedUserId);
          triggerTrackerRef.current.noteLocalCreate(created.id);
          refreshControllerRef.current?.abort();
          setAlertsState((prev) =>
            prev.userId === expectedUserId
              ? { ...prev, loading: false, error: false, items: [created, ...prev.items] }
              : prev,
          );
          const num = Number(created.target_price);
          const formatted = Number.isFinite(num) ? nf(num, priceDigits) : created.target_price;
          onToast(
            `Đã thêm cảnh báo ${created.symbol} tại ${formatted}`,
            "Sẽ gửi email và thông báo khi giá chạm.",
          );
        }}
      />
    </div>
  );
}
