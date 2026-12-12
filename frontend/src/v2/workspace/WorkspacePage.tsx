import { useEffect, useMemo, useRef, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  getInstrumentCandles,
  listInstruments,
  setFlag,
  type CandleSeries,
  type InstrumentBar,
  type InstrumentRow,
  type PriceAlert,
  type WsInterval,
} from "../../api/workspace";
import { alertsForChart, priceToTargetText } from "./alert-model";
import { AlertDialog, AlertsPanel, usePriceAlertFeed, type AlertDialogTarget } from "./AlertsPanel";
import { CalendarPanel } from "./CalendarPanel";
import { LiveChart, type ChartKind } from "./LiveChart";
import {
  RESYNC_MIN_GAP_MS,
  applyBar,
  applyQuote,
  canResync,
  keyMatches,
  mergeHistory,
  toBar,
  withFlash,
  type BarEvent,
  type ConnectionState,
  type QuoteEvent,
  type StreamKey,
  type StreamState,
  type StreamStatus,
  type ViewedQuote,
  type WatchRow,
} from "./live-model";
import { SymbolSearch } from "./SymbolSearch";
import { StatusBadge } from "./StatusBadge";
import { WatchlistPanel } from "./WatchlistPanel";
import { useLiveStream } from "./useLiveStream";
import {
  DEFAULT_CANDLE_LIMIT,
  FlagGate,
  INTERVAL_OPTIONS,
  analysisLinkFor,
  parseWorkspaceHash,
  priceDigitsOf,
  runFlagWrite,
  setFlagInRows,
  workspaceHash,
} from "./workspace-model";
import "./workspace.css";

const SIMULATED = "simulated";

/** Chuỗi nến đã tải cho một khóa. Chỉ dùng khi khóa khớp với mã và khung đang xem. */
interface LoadedSeries {
  key: StreamKey;
  series: CandleSeries;
}

/** Một lượt tải lịch sử. `received` gom nến SSE nhận trong lúc tải để trộn sau khi phản hồi về. */
interface PendingLoad {
  key: StreamKey;
  controller: AbortController;
  initial: boolean;
  received: InstrumentBar[];
}

function sameKey(a: StreamKey, b: StreamKey): boolean {
  return a.id === b.id && a.interval === b.interval;
}

/**
 * Bàn biểu đồ: thanh trên (mã, khung giờ, loại biểu đồ), biểu đồ nến ở giữa, cột phải gồm
 * danh sách theo dõi (giá trực tiếp) và hai khung trống (Task 19 điền nội dung).
 * `csrfToken` và `portfolioId` lấy từ phiên hiện có. Thiếu CSRF thì thao tác ghi cờ bị chặn.
 */
export function WorkspacePage({
  hash,
  csrfToken = null,
  portfolioId = null,
}: {
  hash: string;
  csrfToken?: string | null;
  portfolioId?: string | null;
}) {
  const { symbol: requested, interval } = parseWorkspaceHash(hash);
  const [instruments, setInstruments] = useState<WatchRow[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState<LoadedSeries | null>(null);
  const [seriesError, setSeriesError] = useState<string | null>(null);
  const [loadingSeries, setLoadingSeries] = useState(false);
  const [syncNotice, setSyncNotice] = useState<string | null>(null);
  const [quotes, setQuotes] = useState<Record<number, ViewedQuote>>({});
  const [streamStatus, setStreamStatus] = useState<StreamStatus | null>(null);
  const [kind, setKind] = useState<ChartKind>("candle");
  const [searchOpen, setSearchOpen] = useState(false);
  const [flagNotice, setFlagNotice] = useState<string | null>(null);
  const [flagGate] = useState(() => new FlagGate());
  const [busyIds, setBusyIds] = useState<ReadonlySet<number>>(() => new Set());
  const returnFocusRef = useRef<HTMLElement | null>(null);
  const loadRef = useRef<PendingLoad | null>(null);
  const lastResyncRef = useRef<number | null>(null);
  const viewedStateRef = useRef<StreamState | null>(null);
  const [alertDialog, setAlertDialog] = useState<AlertDialogTarget | null>(null);
  const alertDialogRef = useRef<AlertDialogTarget | null>(null);
  alertDialogRef.current = alertDialog;
  const dialogTokenRef = useRef(0);
  const alertReturnFocusRef = useRef<HTMLElement | null>(null);
  const alertFeed = usePriceAlertFeed(csrfToken);

  useEffect(() => {
    const controller = new AbortController();
    listInstruments({}, controller.signal)
      .then(setInstruments)
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setListError(messageWithRequestId(error, "Không tải được danh mục mã."));
      });
    return () => controller.abort();
  }, []);

  const instrument = useMemo<WatchRow | null>(() => {
    if (!instruments || instruments.length === 0) return null;
    if (requested === null) return instruments[0];
    return instruments.find((row) => row.symbol === requested) ?? null;
  }, [instruments, requested]);

  const instrumentId = instrument?.id ?? null;
  const streamKey = useMemo<StreamKey | null>(
    () => (instrumentId === null ? null : { id: String(instrumentId), interval }),
    [instrumentId, interval],
  );

  function cancelLoad() {
    loadRef.current?.controller.abort();
    loadRef.current = null;
  }

  /**
   * Tải lịch sử cho đúng khóa. Lần đầu (`initial`) biểu đồ trống và hiện "Đang tải nến…".
   * Đồng bộ lại thì không xóa gì: biểu đồ giữ nguyên, khi phản hồi về nến SSE nhận trong lúc chờ được trộn vào.
   * Lượt cũ bị hủy bằng AbortController và bỏ qua khi phản hồi đến muộn (so sánh đúng đối tượng lượt).
   */
  function startLoad(key: StreamKey, initial: boolean) {
    // Nếu đang chờ lượt đầu tiên mà có lượt đồng bộ chen vào, lượt mới vẫn coi là lượt đầu.
    const isInitial = initial || loadRef.current?.initial === true;
    cancelLoad();
    const pending: PendingLoad = { key, controller: new AbortController(), initial: isInitial, received: [] };
    loadRef.current = pending;
    if (initial) {
      setLoaded(null);
      setSeriesError(null);
      setLoadingSeries(true);
    }
    getInstrumentCandles(key.id, key.interval, DEFAULT_CANDLE_LIMIT, pending.controller.signal)
      .then((fetched) => {
        if (loadRef.current !== pending) return;
        loadRef.current = null;
        const live = pending.received.filter((bar) => bar.source === fetched.source);
        setLoaded({ key, series: { ...fetched, bars: mergeHistory(fetched.bars, live) } });
        setSeriesError(null);
        setLoadingSeries(false);
        setSyncNotice(null);
      })
      .catch((error: unknown) => {
        if (pending.controller.signal.aborted || loadRef.current !== pending) return;
        loadRef.current = null;
        if (pending.initial) {
          setSeriesError(messageWithRequestId(error, "Không tải được nến."));
          setLoadingSeries(false);
        } else {
          setSyncNotice("Không đồng bộ được lịch sử. Biểu đồ vẫn nhận nến trực tiếp.");
        }
      });
  }

  /**
   * Đồng bộ lại lịch sử. Lệch nguồn hoặc quote vừa trở về live thì giới hạn tần suất để tránh lặp vô hạn.
   * Luồng vừa nối lại thì `force`: khoảng trống do mất kết nối phải được lấp, không bị chặn bởi lần trước.
   */
  function requestResync(force = false) {
    if (streamKey === null) return;
    const now = Date.now();
    if (!force && !canResync(lastResyncRef.current, now, RESYNC_MIN_GAP_MS)) return;
    lastResyncRef.current = now;
    startLoad(streamKey, false);
  }

  // Đổi mã hoặc khung: tải lịch sử của khóa mới; lượt của khóa cũ bị hủy khi effect được dọn.
  useEffect(() => {
    if (streamKey === null) {
      setLoaded(null);
      return;
    }
    viewedStateRef.current = null;
    lastResyncRef.current = null;
    startLoad(streamKey, true);
    return () => cancelLoad();
  }, [streamKey]);

  function handleQuote(quote: QuoteEvent) {
    setInstruments((previous) => {
      if (previous === null) return previous;
      const result = applyQuote(previous, quote);
      if (result.rows === previous) return previous;
      return result.flash === null ? result.rows : withFlash(result.rows, quote.id, result.flash);
    });
    const receivedAt = Date.now();
    setQuotes((previous) => ({ ...previous, [quote.id]: { state: quote.state, source: quote.source, at: receivedAt } }));
    // Quote của mã có cảnh báo đang chạy: làm mới danh sách sớm (có chặn tần suất) để thấy cảnh báo đã kích hoạt.
    alertFeed.nudge(quote.id);
    if (streamKey !== null && String(quote.id) === streamKey.id) {
      const before = viewedStateRef.current;
      viewedStateRef.current = quote.state;
      if (quote.state === "live" && (before === "down" || before === "stale")) requestResync();
    }
  }

  function handleBar(event: BarEvent) {
    const pending = loadRef.current;
    if (pending !== null && keyMatches(event, pending.key)) pending.received.push(toBar(event));
    if (loaded === null || !keyMatches(event, loaded.key)) return;
    if (loaded.series.source !== event.source) {
      requestResync();
      return;
    }
    setLoaded((previous) => {
      if (previous === null || !keyMatches(event, previous.key) || previous.series.source !== event.source) return previous;
      return { ...previous, series: { ...previous.series, bars: applyBar(previous.series.bars, event, previous.key) } };
    });
  }

  const connection: ConnectionState = useLiveStream(streamKey, (instruments ?? []).map((row) => String(row.id)), {
    onStatus: setStreamStatus,
    onQuote: handleQuote,
    onBar: handleBar,
    onReopened: () => requestResync(true),
  });

  // Ctrl+K (hoặc Cmd+K) mở hộp tìm mã. Khi đang mở thì phím này không làm gì thêm.
  useEffect(() => {
    if (searchOpen) return;
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openSearch();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [searchOpen]);

  function openSearch() {
    const active = document.activeElement;
    returnFocusRef.current = active instanceof HTMLElement && active !== document.body ? active : null;
    setSearchOpen(true);
  }

  function closeSearch() {
    setSearchOpen(false);
    returnFocusRef.current?.focus();
    returnFocusRef.current = null;
  }

  function pickSymbol(row: InstrumentRow) {
    window.location.hash = workspaceHash(row.symbol, interval);
    closeSearch();
  }

  /**
   * Đổi cờ. Mỗi mã chỉ có một yêu cầu đang chạy: bấm lần hai cho cùng mã bị từ chối ngay trong handler,
   * còn trong lúc chờ mã đó hiện trạng thái bận ở Watchlist, nhóm Yêu thích và hộp tìm kiếm.
   * Thành công giữ trạng thái mới; lỗi hoàn về trạng thái trước lần bấm, báo lỗi và mở lại nút.
   */
  function toggleFlag(row: InstrumentRow) {
    if (csrfToken === null) {
      setFlagNotice("Chưa có phiên làm việc, chưa đổi được cờ. Tải lại trang rồi thử lại.");
      return;
    }
    const on = !row.flagged;
    setFlagNotice(null);
    void runFlagWrite({
      gate: flagGate,
      id: row.id,
      on,
      write: () => setFlag(String(row.id), on, csrfToken),
      setLocal: (value) => setInstruments((previous) => (previous === null ? previous : setFlagInRows(previous, row.id, value))),
      onBusyChange: setBusyIds,
      onError: () => setFlagNotice(`Không đổi được cờ ${row.symbol}. Kiểm tra kết nối rồi thử lại.`),
    });
  }

  const flagsEnabled = csrfToken !== null;
  const rows = instruments ?? [];
  // Chỉ vẽ chuỗi của đúng khóa đang xem; chuỗi của khóa cũ không bao giờ được hiện.
  const shownSeries = loaded !== null && streamKey !== null && sameKey(loaded.key, streamKey) ? loaded.series : null;
  const viewedQuote = instrument === null ? null : (quotes[instrument.id] ?? null);
  // Đường cảnh báo chỉ của đúng mã và đúng nguồn đang hiển thị. Chưa có nguồn (đang tải) thì không vẽ.
  const chartAlerts = useMemo(
    () => alertsForChart(alertFeed.active ?? [], instrumentId, shownSeries?.source ?? null),
    [alertFeed.active, instrumentId, shownSeries?.source],
  );
  const blockedForChart = alertDialog !== null || searchOpen;

  // Đổi mã hoặc khung khi hộp đang mở: hộp của mã cũ đóng, không mở lại trên mã mới.
  useEffect(() => {
    setAlertDialog(null);
  }, [streamKey]);

  function rememberFocus() {
    const active = document.activeElement;
    alertReturnFocusRef.current = active instanceof HTMLElement && active !== document.body ? active : null;
  }

  function openCreate(price: number) {
    if (instrument === null || alertDialog !== null) return;
    const initial = priceToTargetText(price, priceDigitsOf(instrument));
    if (initial === null) return;
    rememberFocus();
    dialogTokenRef.current += 1;
    setAlertDialog({ token: dialogTokenRef.current, mode: "create", instrumentId: instrument.id, symbol: instrument.symbol, initial });
  }

  function openEdit(alert: PriceAlert) {
    if (alertDialog !== null) return;
    rememberFocus();
    dialogTokenRef.current += 1;
    setAlertDialog({ token: dialogTokenRef.current, mode: "edit", alert });
  }

  /** Đóng hộp của đúng `token`. Hộp đã bị thay bởi hộp khác thì không làm gì. */
  function finishAlertDialog(token: number, restoreFocus: boolean) {
    if (alertDialogRef.current?.token !== token) return;
    setAlertDialog(null);
    if (restoreFocus) alertReturnFocusRef.current?.focus();
    alertReturnFocusRef.current = null;
  }

  return (
    <div className="ws-page">
      <div className="ws-topbar">
        <button
          type="button"
          className="ws-button ws-symbol-trigger"
          aria-haspopup="dialog"
          aria-expanded={searchOpen}
          onClick={openSearch}
        >
          <span className="ws-symbol">{instrument?.symbol ?? requested ?? "Chọn mã"}</span>
          <kbd className="ws-kbd">Ctrl K</kbd>
        </button>

        <div className="ws-group" role="group" aria-label="Khung giờ">
          {INTERVAL_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              className="ws-button"
              aria-pressed={option.value === interval}
              onClick={() => {
                window.location.hash = workspaceHash(instrument?.symbol ?? requested, option.value);
              }}
            >
              {option.label}
            </button>
          ))}
        </div>

        <div className="ws-group" role="group" aria-label="Loại biểu đồ">
          <button type="button" className="ws-button" aria-pressed={kind === "candle"} onClick={() => setKind("candle")}>Nến</button>
          <button type="button" className="ws-button" aria-pressed={kind === "line"} onClick={() => setKind("line")}>Đường</button>
        </div>
      </div>

      <div className="ws-grid">
        <div className="ws-toolbar" aria-hidden="true" />

        <section className="ws-center" aria-label="Biểu đồ">
          <ChartHeader
            instrument={instrument}
            source={shownSeries?.source ?? null}
            portfolioId={portfolioId}
            connection={connection}
            status={streamStatus}
            quote={viewedQuote}
          />
          {syncNotice ? <p className="ws-notice" role="alert">{syncNotice}</p> : null}
          <ChartBody
            listError={listError}
            instruments={instruments}
            requested={requested}
            instrument={instrument}
            interval={interval}
            series={shownSeries}
            seriesError={seriesError}
            loadingSeries={loadingSeries}
            kind={kind}
            alerts={chartAlerts}
            blocked={blockedForChart}
            onCreateAt={openCreate}
            onEditAlert={openEdit}
          />
        </section>

        <aside className="ws-right" aria-label="Thông tin bổ sung">
          <WatchlistPanel
            rows={instruments}
            error={listError}
            activeId={instrument?.id ?? null}
            flagsEnabled={flagsEnabled}
            busyIds={busyIds}
            notice={flagNotice}
            onPick={pickSymbol}
            onToggleFlag={toggleFlag}
          />
          <AlertsPanel feed={alertFeed} canWrite={csrfToken !== null} onEdit={openEdit} />
          <CalendarPanel />
        </aside>
      </div>

      <SymbolSearch
        open={searchOpen}
        rows={rows}
        flagsEnabled={flagsEnabled}
        busyIds={busyIds}
        onPick={pickSymbol}
        onToggleFlag={toggleFlag}
        onClose={closeSearch}
      />
      {alertDialog !== null ? (
        <AlertDialog
          key={alertDialog.token}
          target={alertDialog}
          csrf={csrfToken}
          onSaved={() => {
            alertFeed.reload();
            finishAlertDialog(alertDialog.token, true);
          }}
          onClose={() => finishAlertDialog(alertDialog.token, true)}
        />
      ) : null}
    </div>
  );
}

function ChartHeader({
  instrument,
  source,
  portfolioId,
  connection,
  status,
  quote,
}: {
  instrument: InstrumentRow | null;
  source: string | null;
  portfolioId: string | null;
  connection: ConnectionState;
  status: StreamStatus | null;
  quote: ViewedQuote | null;
}) {
  if (!instrument) return null;
  const digits = priceDigitsOf(instrument);
  // Chỉ hiện liên kết phân tích khi mã có asset_id (BTCUSDT, XAUUSD hiện chưa có).
  const analysis = analysisLinkFor(instrument, portfolioId);
  return (
    <header className="ws-chart-head">
      <div>
        <strong className="ws-symbol">{instrument.symbol}</strong>{" "}
        <span className="ws-name">{instrument.name}</span>
      </div>
      <div className="ws-chart-meta">
        {instrument.last !== null ? <span className="ws-last">{formatPrice(instrument.last, digits)}</span> : null}
        <StatusBadge connection={connection} status={status} quote={quote} seriesSource={source} />
        {source !== null && source !== SIMULATED ? <span className="ws-badge">Nguồn Binance</span> : null}
        {instrument.symbol === "XAUUSD" ? <span className="ws-source-note">Hợp đồng Binance XAUUSDT</span> : null}
        {analysis !== null ? <a className="ws-link" href={analysis}>Phân tích chi tiết</a> : null}
      </div>
    </header>
  );
}

function ChartBody(props: {
  listError: string | null;
  instruments: InstrumentRow[] | null;
  requested: string | null;
  instrument: InstrumentRow | null;
  interval: WsInterval;
  series: CandleSeries | null;
  seriesError: string | null;
  loadingSeries: boolean;
  kind: ChartKind;
  alerts: PriceAlert[];
  blocked: boolean;
  onCreateAt: (price: number) => void;
  onEditAlert: (alert: PriceAlert) => void;
}) {
  const { listError, instruments, requested, instrument, interval, series, seriesError, loadingSeries, kind } = props;
  if (listError) return <p className="ws-state ws-state-error" role="alert">{listError}</p>;
  if (instruments === null) return <p className="ws-state">Đang tải danh mục mã…</p>;
  if (instruments.length === 0) return <p className="ws-state">Chưa có mã nào trong danh mục.</p>;
  if (instrument === null) return <p className="ws-state">Không có mã «{requested}» trong danh mục.</p>;
  if (seriesError) return <p className="ws-state ws-state-error" role="alert">{seriesError}</p>;
  if (loadingSeries || series === null) return <p className="ws-state">Đang tải nến…</p>;
  if (series.bars.length === 0) return <p className="ws-state">Chưa có nến cho mã này ở khung đã chọn.</p>;
  return (
    <LiveChart
      bars={series.bars}
      symbol={instrument.symbol}
      interval={interval}
      priceDigits={priceDigitsOf(instrument)}
      kind={kind}
      alerts={props.alerts}
      blocked={props.blocked}
      onCreateAt={props.onCreateAt}
      onEditAlert={props.onEditAlert}
    />
  );
}

function formatPrice(value: string, digits: number): string {
  return Number(value).toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
