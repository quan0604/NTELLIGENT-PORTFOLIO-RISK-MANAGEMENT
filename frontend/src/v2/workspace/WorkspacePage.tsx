import { useEffect, useMemo, useRef, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  getInstrumentCandles,
  listInstruments,
  setFlag,
  type CandleSeries,
  type InstrumentRow,
} from "../../api/workspace";
import { AlertsPanel } from "./AlertsPanel";
import { CalendarPanel } from "./CalendarPanel";
import { LiveChart, type ChartKind } from "./LiveChart";
import { SymbolSearch } from "./SymbolSearch";
import { WatchlistPanel } from "./WatchlistPanel";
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

/**
 * Bàn biểu đồ: thanh trên (mã, khung giờ, loại biểu đồ), biểu đồ nến ở giữa, cột phải gồm
 * danh sách theo dõi và hai khung trống (Task 19 điền nội dung).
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
  const [instruments, setInstruments] = useState<InstrumentRow[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [series, setSeries] = useState<CandleSeries | null>(null);
  const [seriesError, setSeriesError] = useState<string | null>(null);
  const [loadingSeries, setLoadingSeries] = useState(false);
  const [kind, setKind] = useState<ChartKind>("candle");
  const [searchOpen, setSearchOpen] = useState(false);
  const [flagNotice, setFlagNotice] = useState<string | null>(null);
  const [flagGate] = useState(() => new FlagGate());
  const [busyIds, setBusyIds] = useState<ReadonlySet<number>>(() => new Set());
  const returnFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    listInstruments({}, controller.signal)
      .then(setInstruments)
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setListError(messageWithRequestId(error, "Không tải được danh mục mã."));
      });
    return () => controller.abort();
  }, []);

  const instrument = useMemo<InstrumentRow | null>(() => {
    if (!instruments || instruments.length === 0) return null;
    if (requested === null) return instruments[0];
    return instruments.find((row) => row.symbol === requested) ?? null;
  }, [instruments, requested]);

  const instrumentId = instrument?.id ?? null;
  useEffect(() => {
    if (instrumentId === null) {
      setSeries(null);
      return;
    }
    const controller = new AbortController();
    setSeries(null);
    setSeriesError(null);
    setLoadingSeries(true);
    getInstrumentCandles(String(instrumentId), interval, DEFAULT_CANDLE_LIMIT, controller.signal)
      .then((loaded) => {
        setSeries(loaded);
        setLoadingSeries(false);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setSeriesError(messageWithRequestId(error, "Không tải được nến."));
        setLoadingSeries(false);
      });
    return () => controller.abort();
  }, [instrumentId, interval]);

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
          <ChartHeader instrument={instrument} source={series?.source ?? null} portfolioId={portfolioId} />
          <ChartBody
            listError={listError}
            instruments={instruments}
            requested={requested}
            instrument={instrument}
            series={series}
            seriesError={seriesError}
            loadingSeries={loadingSeries}
            kind={kind}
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
          <AlertsPanel />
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
    </div>
  );
}

function ChartHeader({
  instrument,
  source,
  portfolioId,
}: {
  instrument: InstrumentRow | null;
  source: string | null;
  portfolioId: string | null;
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
        {source === SIMULATED ? <span className="ws-badge ws-badge-sim">Mô phỏng</span> : null}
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
  series: CandleSeries | null;
  seriesError: string | null;
  loadingSeries: boolean;
  kind: ChartKind;
}) {
  const { listError, instruments, requested, instrument, series, seriesError, loadingSeries, kind } = props;
  if (listError) return <p className="ws-state ws-state-error" role="alert">{listError}</p>;
  if (instruments === null) return <p className="ws-state">Đang tải danh mục mã…</p>;
  if (instruments.length === 0) return <p className="ws-state">Chưa có mã nào trong danh mục.</p>;
  if (instrument === null) return <p className="ws-state">Không có mã «{requested}» trong danh mục.</p>;
  if (seriesError) return <p className="ws-state ws-state-error" role="alert">{seriesError}</p>;
  if (loadingSeries || series === null) return <p className="ws-state">Đang tải nến…</p>;
  if (series.bars.length === 0) return <p className="ws-state">Chưa có nến cho mã này ở khung đã chọn.</p>;
  return <LiveChart bars={series.bars} priceDigits={priceDigitsOf(instrument)} kind={kind} />;
}

function formatPrice(value: string, digits: number): string {
  return Number(value).toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
