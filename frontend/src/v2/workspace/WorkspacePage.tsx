import { useEffect, useMemo, useState, type FormEvent } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  getInstrumentCandles,
  listInstruments,
  type CandleSeries,
  type InstrumentRow,
} from "../../api/workspace";
import { LiveChart, type ChartKind } from "./LiveChart";
import {
  DEFAULT_CANDLE_LIMIT,
  INTERVAL_OPTIONS,
  parseWorkspaceHash,
  priceDigitsOf,
  workspaceHash,
} from "./workspace-model";
import "./workspace.css";

const SIMULATED = "simulated";

/** Bàn biểu đồ: thanh trên, biểu đồ nến ở giữa, ba khung trống bên phải (Task 18–19 điền nội dung). */
export function WorkspacePage({ hash }: { hash: string }) {
  const { symbol: requested, interval } = parseWorkspaceHash(hash);
  const [instruments, setInstruments] = useState<InstrumentRow[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [series, setSeries] = useState<CandleSeries | null>(null);
  const [seriesError, setSeriesError] = useState<string | null>(null);
  const [loadingSeries, setLoadingSeries] = useState(false);
  const [kind, setKind] = useState<ChartKind>("candle");
  const [draft, setDraft] = useState(requested ?? "");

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

  function openSymbol(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = draft.trim().toUpperCase();
    if (next !== "") window.location.hash = workspaceHash(next, interval);
  }

  return (
    <div className="ws-page">
      <div className="ws-topbar">
        <form className="ws-symbol-form" role="search" onSubmit={openSymbol}>
          <label className="ws-visually-hidden" htmlFor="ws-symbol">Mã</label>
          <input
            id="ws-symbol"
            className="ws-symbol-input"
            list="ws-symbol-options"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Mã, ví dụ BTCUSDT"
            autoComplete="off"
          />
          <datalist id="ws-symbol-options">
            {(instruments ?? []).map((row) => (
              <option key={row.id} value={row.symbol}>{row.name}</option>
            ))}
          </datalist>
          <button type="submit" className="ws-button">Mở</button>
        </form>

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
          <ChartHeader instrument={instrument} source={series?.source ?? null} />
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
          <Panel title="Danh sách theo dõi" />
          <Panel title="Cảnh báo" />
          <Panel title="Lịch kinh tế" />
        </aside>
      </div>
    </div>
  );
}

function ChartHeader({ instrument, source }: { instrument: InstrumentRow | null; source: string | null }) {
  if (!instrument) return null;
  const digits = priceDigitsOf(instrument);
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

function Panel({ title }: { title: string }) {
  return (
    <section className="ws-panel" aria-label={title}>
      <h2 className="ws-panel-title">{title}</h2>
      <p className="ws-panel-empty">Chưa có nội dung.</p>
    </section>
  );
}

function formatPrice(value: string, digits: number): string {
  return Number(value).toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
