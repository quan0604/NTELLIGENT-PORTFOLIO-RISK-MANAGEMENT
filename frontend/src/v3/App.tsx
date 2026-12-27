import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { checkAiHealth, createInitialAiHealth, type AiChartSummary, type AiHealthState, type SuggestedAction } from "../api/aiChat";
import { ApiError, apiRequest } from "../api/client";
import type { EconomicEvent } from "../api/market";
import { getCurrentSession, getPortfolios } from "../api/resources";
import type { AuthSession, Portfolio } from "../api/types";
import { listInstruments, setFlag, type InstrumentRow, type WsInterval } from "../api/workspace";
import { LoginPage } from "./pages/LoginPage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PortfolioPage } from "./pages/PortfolioPage";
import { ProfilePage, type DensityMode, type ThemeMode } from "./pages/ProfilePage";
import { AlertsPage } from "./pages/AlertsPage";
import { LegacyPage, type LegacyRouteId } from "./pages/LegacyPage";
import { ReportsPage } from "./pages/ReportsPage";
import { RiskPage } from "./pages/RiskPage";
import { TransactionsPage } from "./pages/TransactionsPage";
import { WorkspacePage } from "./chart/WorkspacePage";
import { buildQuoteFromBar, buildWatchIds, syncBarIntoInstruments } from "./price-sync";
import { AnalysisPage } from "./analysis/AnalysisPage";
import type { PaperGroup } from "../v2/pages/PaperGroupsPage";
import { SessionProvider, useSession } from "../v2/session";
import { pickBadge, type BarEvent, type QuoteEvent, type StreamStatus, type TriggeredAlertEvent, type ViewedQuote } from "../v2/workspace/live-model";
import { nf } from "./design/format";
import { DEFAULT_INTERVAL } from "../v2/workspace/workspace-model";
import { useLiveStream } from "../v2/workspace/useLiveStream";
import { Icon, type IconName } from "./design/icons";
import { isPublicRoute, navigate, parseRoute, replaceRoute, shouldConsumeGoogleParams, type RouteId, type RouteParams } from "./router";
import { CommandPalette, isFocusableElement } from "./shell/CommandPalette";
import { Rail } from "./shell/Rail";
import { Topbar, routeTitle } from "./shell/Topbar";
import { ErrorBlock, Loading } from "./shell/States";
import { Toasts, type ToastItem } from "./shell/Toasts";
import type { FeedBadgeStatus } from "./shell/StatusBadge";
import { AssistantDrawer } from "./assistant/AssistantDrawer";
import { buildUserContext, summarizeContextLabel } from "./assistant/context";
import { resolveInstrumentBySymbol } from "./assistant/price-alert-normalize";
import { executeSkillAction } from "./assistant/skills";
import { getProfileSettings } from "./pages/profile-api";
import type { ChartCommand, ChartCommandItem } from "./assistant/types";

const ROUTE_ICONS: Partial<Record<RouteId, IconName>> = {
  "tong-quan": "grid", "bieu-do": "chart", "phan-tich": "ind", "danh-muc": "wallet", "giao-dich": "list",
  "rui-ro": "shield", "canh-bao": "bell", "bao-cao": "file", "ho-so": "user", "dang-nhap": "user",
};

function V3Workspace() {
  const session = useSession();
  const [route, setRoute] = useState(() => parseRoute(window.location.hash));
  const [loginStartMode, setLoginStartMode] = useState<"login" | "forgot">("login");
  const [googleLoginError, setGoogleLoginError] = useState<string | null>(null);
  const [googleLinkError, setGoogleLinkError] = useState<string | null>(null);
  const [googleLinkedNotice, setGoogleLinkedNotice] = useState(false);
  const [theme, setTheme] = useState<ThemeMode>(() => {
    try {
      const saved = localStorage.getItem("v3-theme");
      if (saved === "light" || saved === "dark") return saved;
    } catch { /* storage may be disabled */ }
    return document.documentElement.dataset.theme === "light" ? "light" : "dark";
  });
  const [density, setDensity] = useState<DensityMode>(() => {
    try {
      if (localStorage.getItem("v3-density") === "roomy") return "roomy";
    } catch { /* storage may be disabled */ }
    return document.documentElement.dataset.density === "roomy" ? "roomy" : "compact";
  });
  const [instruments, setInstruments] = useState<InstrumentRow[]>([]);
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [portfoliosLoading, setPortfoliosLoading] = useState(true);
  const [portfoliosError, setPortfoliosError] = useState<{ message: string; requestId?: string | null } | null>(null);
  const [portfoliosRetryTick, setPortfoliosRetryTick] = useState(0);
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [unread, setUnread] = useState(0);
  const [streamStatus, setStreamStatus] = useState<StreamStatus | null>(null);
  const [viewedQuote, setViewedQuote] = useState<ViewedQuote | null>(null);
  const [quoteCache, setQuoteCache] = useState<{
    owner: string | null;
    quotes: Record<number, QuoteEvent>;
    at: Record<number, number>;
  }>({ owner: null, quotes: {}, at: {} });
  const [connectionAt, setConnectionAt] = useState(Date.now());
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [scriptEditorRequest, setScriptEditorRequest] = useState(0);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiDraftPrompt, setAiDraftPrompt] = useState<string | null>(null);
  const [aiHealth, setAiHealth] = useState<AiHealthState>(() => createInitialAiHealth());
  const [chartSummary, setChartSummary] = useState<AiChartSummary | null>(null);
  const [aiEconomicEvents, setAiEconomicEvents] = useState<readonly EconomicEvent[] | null>(null);
  const [chartCommands, setChartCommands] = useState<ChartCommandItem[]>([]);
  const [reportsRefreshTick, setReportsRefreshTick] = useState(0);
  const [alertsRefreshTick, setAlertsRefreshTick] = useState(0);
  const [notifyEmailEnabled, setNotifyEmailEnabled] = useState<boolean | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const chartCmdSeqRef = useRef(0);
  const healthCheckSeqRef = useRef(0);
  const aiHealthRef = useRef<AiHealthState>(aiHealth);
  aiHealthRef.current = aiHealth;
  const [instrumentsLoading, setInstrumentsLoading] = useState(true);
  const [instrumentsError, setInstrumentsError] = useState(false);
  const [seriesSource, setSeriesSource] = useState<string | null>(null);
  const barListenersRef = useRef(new Set<(bar: BarEvent) => void>());
  const reopenListenersRef = useRef(new Set<() => void>());
  const [paperGroup, setPaperGroup] = useState<{ owner: string | null; group: PaperGroup | null }>({
    owner: null,
    group: null,
  });
  const searchButton = useRef<HTMLButtonElement>(null);
  const returnFocusRef = useRef<HTMLElement | null>(null);
  const focusReturnFrameRef = useRef<number | null>(null);
  const scriptEditorRequestSeqRef = useRef(0);
  const paletteOpenRef = useRef(paletteOpen);
  paletteOpenRef.current = paletteOpen;
  const openedAtHashRef = useRef<string | null>(null);
  const toastTimers = useRef(new Map<string, number>());

  const navigateTo = useCallback((id: RouteId, params?: RouteParams) => {
    if (id !== "bieu-do") setScriptEditorRequest(0);
    navigate(id, params);
  }, []);

  useEffect(() => {
    const update = () => {
      const nextRoute = parseRoute(window.location.hash);
      setRoute(nextRoute);
      if (nextRoute.id !== "bieu-do") setScriptEditorRequest(0);
      if (paletteOpenRef.current && window.location.hash !== openedAtHashRef.current) {
        openedAtHashRef.current = null;
        returnFocusRef.current = null;
        setPaletteOpen(false);
      }
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("v3-theme", theme); } catch { /* storage may be disabled */ }
  }, [theme]);

  useEffect(() => {
    if (density === "roomy") document.documentElement.dataset.density = "roomy";
    else delete document.documentElement.dataset.density;
    try { localStorage.setItem("v3-density", density); } catch { /* storage may be disabled */ }
  }, [density]);

  useEffect(() => {
    if (session.status === "signed-out" && !isPublicRoute(route.id)) navigate("dang-nhap");
    else if (session.status === "signed-in" && route.id === "dang-nhap") navigate("tong-quan");
    else if (session.status === "signed-in" && route.id === "quan-tri" && session.role !== "admin") navigate("tong-quan");
  }, [session.status, session.role, route.id]);

  useEffect(() => {
    if (route.id !== "dang-nhap" && route.id !== "dat-lai-mat-khau") {
      setLoginStartMode("login");
    }
    if (route.id !== "ho-so") {
      setGoogleLinkError(null);
      setGoogleLinkedNotice(false);
    }
    if (!shouldConsumeGoogleParams(route.id, session.status)) return;
    if (route.id === "dang-nhap") {
      const err = route.params.get("google_error");
      if (err) {
        setGoogleLoginError(err);
        replaceRoute("dang-nhap");
      }
    } else if (route.id === "ho-so") {
      const err = route.params.get("google_error");
      const linked = route.params.get("google_linked") === "1";
      if (err || linked) {
        setGoogleLinkError(err);
        setGoogleLinkedNotice(linked);
        replaceRoute("ho-so");
      }
    }
  }, [route, session.status]);

  useEffect(() => {
    if (session.status !== "signed-in") return;
    const controller = new AbortController();
    setInstrumentsLoading(true);
    listInstruments({}, controller.signal).then((rows) => {
      if (!controller.signal.aborted) { setInstruments(rows); setInstrumentsError(false); setInstrumentsLoading(false); }
    }).catch(() => { if (!controller.signal.aborted) { setInstrumentsError(true); setInstrumentsLoading(false); } });
    apiRequest<{ items?: unknown[]; unread_count?: number }>("/notifications", { signal: controller.signal })
      .then((response) => { if (!controller.signal.aborted) setUnread(Math.max(0, response.unread_count ?? 0)); })
      .catch(() => { if (!controller.signal.aborted) setUnread(0); });
    getCurrentSession(controller.signal).then((current) => {
      if (!controller.signal.aborted) {
        setDisplayName(current.user.display_name);
        setUserEmail(current.user.email);
      }
    }).catch(() => {});
    return () => controller.abort();
  }, [session.status, session.userId]);

  useEffect(() => {
    if (session.status !== "signed-in") return;
    const controller = new AbortController();
    setPortfoliosLoading(true);
    setPortfoliosError(null);
    getPortfolios(controller.signal).then(
      (response) => {
        if (controller.signal.aborted) return;
        setPortfolios(response.items);
        setSelectedPortfolioId((prev) =>
          prev && response.items.some((item) => item.id === prev) ? prev : (response.items[0]?.id ?? null),
        );
        setPortfoliosLoading(false);
      },
      (err: unknown) => {
        if (controller.signal.aborted) return;
        setPortfoliosError({
          message: err instanceof Error ? err.message : "Không tải được tổng quan",
          requestId: err instanceof ApiError ? err.requestId : null,
        });
        setPortfoliosLoading(false);
      },
    );
    return () => controller.abort();
  }, [session.status, session.userId, portfoliosRetryTick]);

  useEffect(() => () => {
    for (const timer of toastTimers.current.values()) window.clearTimeout(timer);
    toastTimers.current.clear();
    if (focusReturnFrameRef.current !== null) cancelAnimationFrame(focusReturnFrameRef.current);
  }, []);

  const addToast = useCallback((title: string, body?: string, tone: ToastItem["tone"] = "normal") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    setToasts((items) => [...items, { id, title, body, tone }]);
    const timer = window.setTimeout(() => {
      setToasts((items) => items.filter((item) => item.id !== id));
      toastTimers.current.delete(id);
    }, 4500);
    toastTimers.current.set(id, timer);
  }, []);

  const requestedSymbol = (route.params.get("symbol") ?? route.params.get("s"))?.trim() ?? "";
  const rawRequestedTab = route.params.get("tab")?.trim() ?? "";
  const requestedTab = (rawRequestedTab === "tq" || rawRequestedTab === "kt" || rawRequestedTab === "mv" || rawRequestedTab === "tt")
    ? rawRequestedTab
    : null;
  const selectedInstrument = useMemo(() => {
    return requestedSymbol
      ? instruments.find(
          (item) =>
            item.symbol.toLocaleUpperCase("en-US") === requestedSymbol.toLocaleUpperCase("en-US") ||
            String(item.id) === requestedSymbol,
        ) ?? null
      : null;
  }, [instruments, requestedSymbol]);
  const effectiveInstrument =
    selectedInstrument ??
    (route.id === "bieu-do" && instruments.length > 0
      ? instruments[0]
      : route.id === "phan-tich" && requestedSymbol === "" && instruments.length > 0
        ? instruments[0]
        : null);
  const rawInterval = route.params.get("i");
  const activeInterval: WsInterval =
    rawInterval === "1m" || rawInterval === "5m" || rawInterval === "15m" || rawInterval === "1h" || rawInterval === "4h" || rawInterval === "1d"
      ? rawInterval
      : DEFAULT_INTERVAL;
  const watchIds = useMemo(
    () => buildWatchIds(instruments, effectiveInstrument?.id ?? null),
    [instruments, effectiveInstrument?.id],
  );
  const instrumentsRef = useRef<InstrumentRow[]>(instruments);
  instrumentsRef.current = instruments;
  const sessionOwner = session.status === "signed-in" ? session.userId : null;
  const liveQuotes = quoteCache.owner === sessionOwner ? quoteCache.quotes : {};
  const liveQuoteAt = quoteCache.owner === sessionOwner ? quoteCache.at : {};

  useEffect(() => {
    setQuoteCache({ owner: sessionOwner, quotes: {}, at: {} });
    setViewedQuote(null);
    setStreamStatus(null);
  }, [sessionOwner]);

  const onStreamStatus = useCallback((status: StreamStatus) => setStreamStatus(status), []);
  const onQuote = useCallback((quote: QuoteEvent) => {
    const receivedAt = Date.now();
    if (quote.id === effectiveInstrument?.id) setViewedQuote({ state: quote.state, source: quote.source, at: receivedAt, market_closed: quote.market_closed });
    setQuoteCache((prev) => {
      const sameOwner = prev.owner === sessionOwner;
      return {
        owner: sessionOwner,
        quotes: { ...(sameOwner ? prev.quotes : {}), [quote.id]: quote },
        at: { ...(sameOwner ? prev.at : {}), [quote.id]: receivedAt },
      };
    });
    setInstruments((items) =>
      items.map((item) =>
        item.id === quote.id
          ? { ...item, last: quote.price, day_change_pct: quote.day_change_pct ?? item.day_change_pct }
          : item,
      ),
    );
  }, [effectiveInstrument?.id, sessionOwner]);
  const onBar = useCallback((bar: BarEvent) => {
    for (const listener of barListenersRef.current) listener(bar);
    const receivedAt = Date.now();
    const matched = instrumentsRef.current.find((item) => item.id === bar.id);
    setInstruments((items) => syncBarIntoInstruments(items, bar) as InstrumentRow[]);
    setQuoteCache((prev) => {
      const sameOwner = prev.owner === sessionOwner;
      const existing = sameOwner ? prev.quotes[bar.id] : undefined;
      const synthesized = buildQuoteFromBar(existing, bar, matched);
      if (!synthesized) return prev;
      return {
        owner: sessionOwner,
        quotes: { ...(sameOwner ? prev.quotes : {}), [bar.id]: synthesized },
        at: { ...(sameOwner ? prev.at : {}), [bar.id]: receivedAt },
      };
    });
    if (bar.id === effectiveInstrument?.id) {
      const synthesized = buildQuoteFromBar(undefined, bar, matched);
      if (synthesized) {
        setViewedQuote((prev) => ({
          state: synthesized.state,
          source: synthesized.source,
          at: receivedAt,
          market_closed: prev?.market_closed ?? synthesized.market_closed,
        }));
      }
    }
  }, [effectiveInstrument?.id, sessionOwner]);
  const handleInitialBarPrice = useCallback((instrumentId: number, close: string, source: string | null) => {
    if (!source) return;
    const syntheticBar: BarEvent = {
      id: instrumentId,
      interval: activeInterval,
      open_time: 0,
      open: close,
      high: close,
      low: close,
      close,
      volume: "0",
      source,
    };
    setInstruments((items) => syncBarIntoInstruments(items, syntheticBar) as InstrumentRow[]);
  }, [activeInterval]);
  const onReopened = useCallback(() => {
    for (const listener of reopenListenersRef.current) listener();
  }, []);
  const onAlert = useCallback((alert: TriggeredAlertEvent) => {
    setAlertsRefreshTick((tick) => tick + 1);
    setChartCommands((prev) => [...prev, { id: ++chartCmdSeqRef.current, command: { kind: "refresh_alerts" } }]);
    if (alert.notify_in_app === false) return;
    const inst = instrumentsRef.current.find((item) => item.id === alert.instrument_id);
    const digits = inst?.price_decimals ?? 2;
    const targetNum = Number(alert.target_price);
    const triggeredNum = alert.triggered_price !== null ? Number(alert.triggered_price) : null;
    const targetText = Number.isFinite(targetNum) ? nf(targetNum, digits) : alert.target_price;
    const priceText = triggeredNum !== null && Number.isFinite(triggeredNum) ? nf(triggeredNum, digits) : (alert.triggered_price ?? "");
    const emailNote =
      alert.email_status === "sent"
        ? "Đã gửi email thông báo."
        : alert.email_status === "pending"
          ? "Đang gửi email thông báo..."
          : "";
    const detail = [priceText ? `Giá khớp: ${priceText}` : "", emailNote].filter(Boolean).join(" · ");
    addToast(`${alert.symbol} đã chạm ${targetText}`, detail || undefined);
  }, [addToast]);
  const subscribeBarEvents = useCallback((listener: (bar: BarEvent) => void) => {
    barListenersRef.current.add(listener);
    return () => { barListenersRef.current.delete(listener); };
  }, []);
  const subscribeReopened = useCallback((listener: () => void) => {
    reopenListenersRef.current.add(listener);
    return () => { reopenListenersRef.current.delete(listener); };
  }, []);
  const streamTarget =
    route.id === "bieu-do" && effectiveInstrument
      ? { id: String(effectiveInstrument.id), interval: activeInterval }
      : route.id === "phan-tich" && effectiveInstrument
        ? { id: String(effectiveInstrument.id), interval: "1m" as const }
        : (route.id === "tong-quan" || route.id === "canh-bao") && instruments.length > 0
          ? { id: String(instruments[0].id), interval: "1m" as const }
          : null;
  const connection = useLiveStream(
    streamTarget,
    watchIds,
    { onStatus: onStreamStatus, onQuote, onBar, onAlert, onReopened },
  );
  useEffect(() => { setConnectionAt(Date.now()); }, [connection, route.id, effectiveInstrument?.id, activeInterval]);
  useEffect(() => {
    setStreamStatus(null);
    setViewedQuote(null);
    setSeriesSource(null);
  }, [route.id, effectiveInstrument?.id, activeInterval]);
  useEffect(() => {
    if (!effectiveInstrument) return;
    const timer = window.setInterval(() => setConnectionAt(Date.now()), 5_000);
    return () => window.clearInterval(timer);
  }, [effectiveInstrument?.id]);

  const feedStatus: FeedBadgeStatus = (route.id === "bieu-do" || route.id === "phan-tich") && effectiveInstrument
    ? pickBadge({ connection, status: streamStatus, quote: viewedQuote, seriesSource, now: connectionAt, staleMs: 20_000 })
    : "idle";

  const openPalette = useCallback((opener?: HTMLElement | null) => {
    if (focusReturnFrameRef.current !== null) {
      cancelAnimationFrame(focusReturnFrameRef.current);
      focusReturnFrameRef.current = null;
    }
    if (!paletteOpenRef.current) {
      const explicitOpener = opener instanceof HTMLElement ? opener : null;
      const active = explicitOpener ?? (document.activeElement instanceof HTMLElement ? document.activeElement : null);
      const isValidOpener = active
        && active !== document.body
        && active !== document.documentElement
        && !active.closest(".palette, .scrim");
      returnFocusRef.current = isValidOpener ? active : null;
    }
    openedAtHashRef.current = window.location.hash;
    setPaletteOpen(true);
  }, []);
  const closePalette = useCallback((options?: { restoreFocus?: boolean }) => {
    openedAtHashRef.current = null;
    setPaletteOpen(false);
    if (focusReturnFrameRef.current !== null) {
      cancelAnimationFrame(focusReturnFrameRef.current);
      focusReturnFrameRef.current = null;
    }
    const preferred = returnFocusRef.current;
    returnFocusRef.current = null;
    if (options?.restoreFocus === false) return;
    focusReturnFrameRef.current = requestAnimationFrame(() => {
      focusReturnFrameRef.current = null;
      const target = preferred && isFocusableElement(preferred)
        ? preferred
        : searchButton.current && isFocusableElement(searchButton.current)
          ? searchButton.current
          : null;
      target?.focus();
    });
  }, []);
  const handleScriptEditorRequestHandled = useCallback((requestId: number) => {
    setScriptEditorRequest((current) => (current === requestId ? 0 : current));
  }, []);
  const openScriptEditor = useCallback(() => {
    const nextRequestId = ++scriptEditorRequestSeqRef.current;
    setScriptEditorRequest(nextRequestId);
    if (parseRoute(window.location.hash).id !== "bieu-do") navigate("bieu-do");
  }, []);
  const recheckAiHealth = useCallback(async () => {
    const seq = ++healthCheckSeqRef.current;
    setAiHealth((prev) => ({ ...prev, status: "checking" }));
    const next = await checkAiHealth();
    if (healthCheckSeqRef.current === seq) {
      setAiHealth(next);
    }
  }, []);

  useEffect(() => {
    if (session.status !== "signed-in") return;
    void recheckAiHealth();
  }, [session.status, session.userId, recheckAiHealth]);

  useEffect(() => {
    if (!aiOpen) return;
    const current = aiHealthRef.current;
    const stale = current.checkedAt === null || Date.now() - current.checkedAt > 15_000;
    if (current.status !== "connected" || stale) {
      void recheckAiHealth();
    }
  }, [aiOpen, recheckAiHealth]);

  const handleAI = useCallback((prompt?: string) => {
    if (typeof prompt === "string" && prompt.length > 0) {
      setAiDraftPrompt(prompt);
      setAiOpen(true);
    } else {
      setAiOpen((open) => !open);
    }
  }, []);

  const dispatchChartCommand = useCallback((command: ChartCommand) => {
    const id = ++chartCmdSeqRef.current;
    setChartCommands((prev) => [...prev, { id, command }]);
  }, []);

  const consumeChartCommand = useCallback((id: number) => {
    setChartCommands((prev) => prev.filter((item) => item.id !== id));
  }, []);

  useLayoutEffect(() => {
    const onKeys = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (paletteOpenRef.current) closePalette();
        else openPalette();
      } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "j") {
        event.preventDefault();
        handleAI();
      }
    };
    window.addEventListener("keydown", onKeys);
    return () => window.removeEventListener("keydown", onKeys);
  }, [closePalette, handleAI, openPalette]);

  const toggleFlag = useCallback(async (instrument: InstrumentRow) => {
    if (!session.csrfToken) return;
    const next = !instrument.flagged;
    try {
      await setFlag(String(instrument.id), next, session.csrfToken);
      setInstruments((items) => items.map((item) => item.id === instrument.id ? { ...item, flagged: next } : item));
      addToast(next ? `Đã gắn cờ ${instrument.symbol}` : `Đã bỏ cờ ${instrument.symbol}`);
    } catch {
      addToast("Không lưu được cờ mã", "Kiểm tra kết nối rồi thử lại.", "warn");
    }
  }, [session.csrfToken, addToast]);

  const effectivePortfolioId = route.params.get("p") ?? selectedPortfolioId ?? portfolios[0]?.id ?? null;
  const activePortfolio = useMemo(
    () => portfolios.find((portfolio) => portfolio.id === effectivePortfolioId) ?? null,
    [portfolios, effectivePortfolioId],
  );
  const aiContextLabel = useMemo(
    () =>
      summarizeContextLabel({
        routeId: route.id,
        instrumentSymbol: effectiveInstrument?.symbol ?? null,
        interval: activeInterval,
        portfolioName: activePortfolio?.name ?? null,
      }),
    [route.id, effectiveInstrument?.symbol, activeInterval, activePortfolio?.name],
  );
  const aiUserContext = useMemo(
    () =>
      buildUserContext({
        routeId: route.id,
        activePortfolio,
        portfolioCount: portfolios.length,
        instrument: effectiveInstrument,
        interval: activeInterval,
        livePrice: effectiveInstrument && liveQuotes[effectiveInstrument.id]?.price != null
          ? Number(liveQuotes[effectiveInstrument.id].price)
          : null,
        dayChangePct: effectiveInstrument && liveQuotes[effectiveInstrument.id]?.day_change_pct != null
          ? Number(liveQuotes[effectiveInstrument.id].day_change_pct)
          : null,
        chartSummary: route.id === "bieu-do" ? chartSummary : null,
        economicEvents: route.id === "bieu-do" ? aiEconomicEvents : null,
      }),
    [route.id, activePortfolio, portfolios.length, effectiveInstrument, activeInterval, liveQuotes, chartSummary, aiEconomicEvents],
  );
  useEffect(() => {
    if (session.status !== "signed-in") {
      setNotifyEmailEnabled(null);
      return;
    }
    const controller = new AbortController();
    getProfileSettings(controller.signal)
      .then((profile) => {
        if (!controller.signal.aborted) setNotifyEmailEnabled(profile.notify_email);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [session.status, session.userId, route.id]);

  const resolveReferencePrice = useCallback(
    (sym: string): number | null => {
      const inst = resolveInstrumentBySymbol(instruments, sym);
      if (!inst) return null;
      const live = liveQuotes[inst.id]?.price;
      const raw = live ?? inst.last;
      if (raw === null || raw === undefined) return null;
      const num = Number(raw);
      return Number.isFinite(num) && num > 0 ? num : null;
    },
    [instruments, liveQuotes],
  );

  const handleExecuteAiAction = useCallback(
    (action: SuggestedAction) =>
      executeSkillAction(action, {
        csrfToken: session.csrfToken,
        portfolioId: effectivePortfolioId,
        routeId: route.id,
        currentSymbol: effectiveInstrument?.symbol ?? null,
        currentInterval: activeInterval,
        findInstrument: (sym) => resolveInstrumentBySymbol(instruments, sym),
        getReferencePrice: (inst) => {
          const raw = liveQuotes[inst.id]?.price ?? inst.last;
          if (raw === null || raw === undefined) return null;
          const num = Number(raw);
          return Number.isFinite(num) && num > 0 ? num : null;
        },
        notifyEmailEnabled,
        onAlertCreated: () => setAlertsRefreshTick((tick) => tick + 1),
        onInstrumentFlagged: (instrumentId) => {
          setInstruments((items) =>
            items.map((item) => (item.id === instrumentId ? { ...item, flagged: true } : item)),
          );
        },
        onReportCreated: () => setReportsRefreshTick((tick) => tick + 1),
        navigate,
        dispatchChart: dispatchChartCommand,
        toast: addToast,
      }),
    [
      session.csrfToken,
      effectivePortfolioId,
      route.id,
      effectiveInstrument?.symbol,
      activeInterval,
      instruments,
      liveQuotes,
      notifyEmailEnabled,
      dispatchChartCommand,
      addToast,
    ],
  );
  const activePaperGroup = paperGroup.owner === session.userId ? paperGroup.group : null;
  const isLegacyRoute =
    route.id === "nhom-giay"
    || route.id === "lenh-giay"
    || route.id === "bo-loc"
    || route.id === "nhap-sao-ke"
    || route.id === "so-sanh-chi-so"
    || route.id === "quan-tri";
  const crumb = effectiveInstrument?.symbol
    ?? (route.id === "danh-muc"
      || route.id === "giao-dich"
      || route.id === "tong-quan"
      || route.id === "rui-ro"
      || route.id === "bao-cao"
      || route.id === "nhap-sao-ke"
      || route.id === "so-sanh-chi-so"
      ? portfolios.find((portfolio) => portfolio.id === effectivePortfolioId)?.name
      : undefined);

  if (route.id === "xac-thuc-email") {
    return (
      <VerifyEmailPage
        token={route.params.get("token")}
        onGoToLogin={() => navigate("dang-nhap")}
      />
    );
  }
  if (route.id === "dat-lai-mat-khau") {
    return (
      <ResetPasswordPage
        token={route.params.get("token")}
        onGoToLogin={() => {
          setLoginStartMode("login");
          navigate("dang-nhap");
        }}
        onRequestNewLink={() => {
          setLoginStartMode("forgot");
          navigate("dang-nhap");
        }}
        onPasswordReset={() => session.retry()}
      />
    );
  }
  if (session.status === "checking") return <main className="app" style={{ gridTemplateColumns: "1fr" }}><div className="main"><div className="page scroll"><Loading /></div></div></main>;
  if (session.status === "error") return <main className="app" style={{ gridTemplateColumns: "1fr" }}><div className="main"><div className="page scroll"><ErrorBlock title="Không kiểm tra được phiên đăng nhập" onRetry={session.retry} /></div></div></main>;
  if (session.status === "signed-out" || route.id === "dang-nhap") {
    return (
      <LoginPage
        key={loginStartMode}
        initialMode={loginStartMode}
        onSignedIn={(auth: AuthSession) => {
          setLoginStartMode("login");
          setGoogleLoginError(null);
          setDisplayName(auth.user.display_name);
          session.signIn(auth);
          navigate("tong-quan");
        }}
        notice={session.notice}
        onClearNotice={session.clearNotice}
        googleError={googleLoginError}
        onClearGoogleError={() => setGoogleLoginError(null)}
      />
    );
  }

  const routeIcon = ROUTE_ICONS[route.id] ?? "file";
  const pageBody = route.id === "tong-quan"
    ? (
      <OverviewPage
        portfolios={portfolios}
        portfoliosLoading={portfoliosLoading}
        portfoliosError={portfoliosError}
        selectedPortfolioId={effectivePortfolioId}
        onSelectPortfolio={(id) => {
          setSelectedPortfolioId(id);
          navigate("tong-quan", { p: id });
        }}
        onRetryPortfolios={() => setPortfoliosRetryTick((tick) => tick + 1)}
        onPortfolioCreated={(created) => {
          setPortfolios((items) => [...items, created]);
          setSelectedPortfolioId(created.id);
        }}
        csrfToken={session.csrfToken}
        instruments={instruments}
        onNavigate={(id, params) => navigate(id, params)}
        onToast={addToast}
      />
    )
    : route.id === "danh-muc"
      ? (
        <PortfolioPage
          portfolios={portfolios}
          portfoliosLoading={portfoliosLoading}
          portfoliosError={portfoliosError}
          selectedPortfolioId={effectivePortfolioId}
          onSelectPortfolio={(id) => {
            setSelectedPortfolioId(id);
            navigate("danh-muc", { p: id });
          }}
          onRetryPortfolios={() => setPortfoliosRetryTick((tick) => tick + 1)}
          csrfToken={session.csrfToken}
          onNavigate={(id, params) => navigate(id, params)}
          onToast={addToast}
        />
      )
      : route.id === "giao-dich"
        ? (
          <TransactionsPage
            portfolios={portfolios}
            portfoliosLoading={portfoliosLoading}
            portfoliosError={portfoliosError}
            selectedPortfolioId={effectivePortfolioId}
            onSelectPortfolio={(id) => {
              setSelectedPortfolioId(id);
              navigate("giao-dich", { p: id });
            }}
            onRetryPortfolios={() => setPortfoliosRetryTick((tick) => tick + 1)}
            csrfToken={session.csrfToken}
            onNavigate={(id, params) => navigate(id, params)}
            onToast={addToast}
          />
        )
        : route.id === "rui-ro"
          ? (
            <RiskPage
              portfolios={portfolios}
              portfoliosLoading={portfoliosLoading}
              portfoliosError={portfoliosError}
              selectedPortfolioId={effectivePortfolioId}
              onRetryPortfolios={() => setPortfoliosRetryTick((tick) => tick + 1)}
            />
          )
          : route.id === "canh-bao"
            ? (
              <AlertsPage
                csrfToken={session.csrfToken}
                instruments={instruments}
                liveQuotes={liveQuotes}
                selectedPortfolioId={effectivePortfolioId}
                userEmail={userEmail}
                onNavigate={(id, params) => navigate(id, params)}
                onToast={addToast}
                externalRefreshTick={alertsRefreshTick}
              />
            )
            : route.id === "bao-cao"
              ? (
                <ReportsPage
                  portfolios={portfolios}
                  portfoliosLoading={portfoliosLoading}
                  portfoliosError={portfoliosError}
                  selectedPortfolioId={effectivePortfolioId}
                  onRetryPortfolios={() => setPortfoliosRetryTick((tick) => tick + 1)}
                  csrfToken={session.csrfToken}
                  onToast={addToast}
                  externalRefreshTick={reportsRefreshTick}
                />
              )
              : isLegacyRoute
                ? (
                  <LegacyPage
                    id={route.id as LegacyRouteId}
                    userId={session.userId}
                    role={session.role}
                    csrfToken={session.csrfToken}
                    portfolios={portfolios}
                    portfoliosLoading={portfoliosLoading}
                    portfoliosError={portfoliosError}
                    selectedPortfolioId={effectivePortfolioId}
                    onSelectPortfolio={(id) => {
                      setSelectedPortfolioId(id);
                      navigate(route.id, { p: id });
                    }}
                    onRetryPortfolios={() => setPortfoliosRetryTick((tick) => tick + 1)}
                    paperGroup={activePaperGroup}
                    onPaperGroup={(group) => setPaperGroup({ owner: session.userId, group })}
                  />
                )
                : route.id === "ho-so"
      ? (
        <ProfilePage
          userId={session.userId}
          csrfToken={session.csrfToken}
          role={session.role}
          theme={theme}
          density={density}
          onThemeChange={setTheme}
          onDensityChange={setDensity}
          onSignOut={async () => {
            await session.signOut();
            navigate("dang-nhap");
          }}
          onNavigate={(id) => navigate(id)}
          onToast={addToast}
          googleLinkedNotice={googleLinkedNotice}
          googleError={googleLinkError}
          onClearGoogleParams={() => {
            setGoogleLinkedNotice(false);
            setGoogleLinkError(null);
          }}
        />
      )
      : route.id === "phan-tich"
        ? (
          <AnalysisPage
            userId={session.userId}
            instrument={effectiveInstrument}
            instrumentsLoading={instrumentsLoading}
            instrumentsError={Boolean(instrumentsError)}
            portfolioId={effectivePortfolioId}
            csrfToken={session.csrfToken}
            onNavigate={(id, params) => navigate(id, params)}
            onAskAssistant={(prompt) => handleAI(prompt)}
            requestedSymbol={requestedSymbol || null}
            requestedTab={requestedTab}
            liveQuote={effectiveInstrument ? (liveQuotes[effectiveInstrument.id] ?? null) : null}
            quoteAt={effectiveInstrument ? (liveQuoteAt[effectiveInstrument.id] ?? null) : null}
            now={connectionAt}
            streamStatus={streamStatus}
            connection={connection}
          />
        )
      : instrumentsError
        ? <ErrorBlock title="Không tải được danh mục mã" requestId={undefined} onRetry={() => window.location.reload()} />
        : <div className="card"><div className="state"><div className="ic"><Icon name={routeIcon} size={24} /></div><h3>Khung ứng dụng đã sẵn sàng</h3><p>Nội dung màn hình này sẽ được triển khai trong task giao diện tương ứng.</p></div></div>;

  return <div className="app">
    <Rail route={route.id} role={session.role} theme={theme} onNavigate={(id) => navigateTo(id)} onThemeToggle={() => setTheme((current) => current === "dark" ? "light" : "dark")} />
    <div className="main" inert={paletteOpen}>
      <Topbar
        route={route.id}
        crumb={crumb}
        status={feedStatus}
        unread={unread}
        displayName={displayName || "IPRM"}
        onSearch={() => openPalette(searchButton.current)}
        onAI={() => handleAI()}
        onBell={() => navigateTo("canh-bao")}
        onProfile={() => navigateTo("ho-so")}
        searchRef={searchButton}
        aiOpen={aiOpen}
        aiStatus={aiHealth.status}
      />
      <div className="view">
        {route.id === "bieu-do"
          ? (
            instrumentsLoading && instruments.length === 0
              ? <div className="page scroll"><Loading /></div>
              : (
                <WorkspacePage
                  userId={session.userId}
                  csrfToken={session.csrfToken}
                  userEmail={userEmail}
                  liveQuotes={liveQuotes}
                  instruments={instruments}
                  instrumentsError={instrumentsError}
                  selectedInstrument={effectiveInstrument}
                  interval={activeInterval}
                  selectedPortfolioId={effectivePortfolioId}
                  subscribeBarEvents={subscribeBarEvents}
                  subscribeReopened={subscribeReopened}
                  onSelectInstrument={(symbol, nextInterval) => navigate("bieu-do", { s: symbol, i: nextInterval })}
                  onToggleFlag={(instrument) => { void toggleFlag(instrument); }}
                  onOpenPalette={openPalette}
                  onNavigate={(id, params) => navigate(id, params)}
                  onToast={addToast}
                  onSeriesSourceChange={setSeriesSource}
                  onInitialBarPrice={handleInitialBarPrice}
                  streamStatus={streamStatus}
                  connection={connection}
                  onAskAssistant={handleAI}
                  chartCommands={chartCommands}
                  onConsumeChartCommand={consumeChartCommand}
                  onChartSummaryChange={setChartSummary}
                  onEconomicEventsChange={setAiEconomicEvents}
                  scriptEditorRequest={scriptEditorRequest}
                  onScriptEditorRequestHandled={handleScriptEditorRequestHandled}
                />
              )
          )
          : <div className="page scroll"><div className="view-content">{pageBody}</div></div>}
      </div>
    </div>
    <CommandPalette
      open={paletteOpen}
      instruments={instruments}
      role={session.role}
      onClose={closePalette}
      onNavigate={(id, params) => navigateTo(id, params)}
      onToggleFlag={(instrument) => { void toggleFlag(instrument); }}
      onAction={(action) => { if (action === "assistant") handleAI(); else openScriptEditor(); }}
    />
    <AssistantDrawer
      open={aiOpen}
      csrfToken={session.csrfToken}
      routeId={route.id}
      instrumentSymbol={effectiveInstrument?.symbol ?? null}
      contextLabel={aiContextLabel}
      userContext={aiUserContext}
      draftPrompt={aiDraftPrompt}
      onConsumeDraftPrompt={() => setAiDraftPrompt(null)}
      health={aiHealth}
      onRecheckHealth={() => { void recheckAiHealth(); }}
      onExecuteAction={handleExecuteAiAction}
      resolveReferencePrice={resolveReferencePrice}
      onNavigateProfile={() => {
        setAiOpen(false);
        navigate("ho-so");
      }}
      onClose={() => setAiOpen(false)}
    />
    <Toasts items={toasts} onDismiss={(id) => setToasts((items) => items.filter((item) => item.id !== id))} />
  </div>;
}

export function App() {
  return <SessionProvider><SessionScopedWorkspace /></SessionProvider>;
}

function SessionScopedWorkspace() {
  const { userId } = useSession();
  return <V3Workspace key={userId ?? "anonymous"} />;
}
