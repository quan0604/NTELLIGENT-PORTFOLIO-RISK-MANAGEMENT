import { useEffect, useMemo, useRef, useState } from "react";
import {
  getInstrumentSeasonality,
  getInstrumentStats,
  getInstrumentTechnicals,
  type InstrumentSeasonality,
  type InstrumentStats,
  type InstrumentTechnicals,
  type InstrumentTechnicalsInterval,
} from "../../api/instruments-analysis";
import type { InstrumentBar, InstrumentRow, WsInterval } from "../../api/workspace";
import type { ConnectionState, QuoteEvent, StreamStatus } from "../../v2/workspace/live-model";
import { KIND_LABELS, gaugeScoreFromCounts, resolveAnalysisPriceState } from "../analysis/analysis-model";
import { Gauge } from "../analysis/Gauge";
import {
  computeTechnicalSummary,
  mapChartIntervalToTechInterval,
  mergeLiveQuoteIntoBars,
} from "../analysis/live-technicals";
import { PerformanceGrid } from "../analysis/PerformanceGrid";
import { SeasonalChart } from "../analysis/SeasonalChart";
import type { Bar } from "./engine/scales";
import type { RouteId, RouteParams } from "../router";

export interface SymbolInfoPanelProps {
  instrument: InstrumentRow;
  bars: readonly InstrumentBar[];
  chartInterval: WsInterval;
  liveQuote: QuoteEvent | null;
  quoteAt?: number | null;
  seriesSource?: string | null;
  streamStatus?: StreamStatus | string | null;
  connection?: ConnectionState | string;
  onNavigate?: (id: RouteId, params?: RouteParams) => void;
}

const TECH_TIMEFRAMES: readonly { id: InstrumentTechnicalsInterval; label: string }[] = [
  { id: "1m", label: "1m" },
  { id: "5m", label: "5m" },
  { id: "15m", label: "15m" },
  { id: "hour", label: "1H" },
  { id: "4hour", label: "4H" },
  { id: "day", label: "1D" },
];

const DISCLAIMER_TEXT = "Mô tả trạng thái chỉ báo, không phải khuyến nghị mua bán";
const THROTTLE_MS = 300;

function toEngineBars(bars: readonly InstrumentBar[]): Bar[] {
  return bars.map((b) => ({
    t: b.open_time * 1000,
    o: Number(b.open),
    h: Number(b.high),
    l: Number(b.low),
    c: Number(b.close),
    v: Number(b.volume),
  }));
}

export function SymbolInfoPanel({
  instrument,
  bars,
  chartInterval,
  liveQuote,
  quoteAt = null,
  seriesSource = null,
  streamStatus = null,
  connection = "open",
  onNavigate,
}: SymbolInfoPanelProps) {
  const mappedChartTf = mapChartIntervalToTechInterval(chartInterval);
  const [techInterval, setTechInterval] = useState<InstrumentTechnicalsInterval>(mappedChartTf);

  const [stats, setStats] = useState<InstrumentStats | null>(null);
  const [seasonality, setSeasonality] = useState<InstrumentSeasonality | null>(null);
  const [remoteTech, setRemoteTech] = useState<InstrumentTechnicals | null>(null);
  const [techLoading, setTechLoading] = useState(false);

  const statsCacheRef = useRef<Map<number, InstrumentStats>>(new Map());
  const seasonalCacheRef = useRef<Map<number, InstrumentSeasonality>>(new Map());
  const techCacheRef = useRef<Map<string, InstrumentTechnicals>>(new Map());

  // Sync technical timeframe selector when user switches chart interval
  useEffect(() => {
    setTechInterval(mappedChartTf);
  }, [mappedChartTf]);

  // Price & status badge reusing resolveAnalysisPriceState
  const priceState = useMemo(
    () =>
      resolveAnalysisPriceState({
        instrumentId: instrument.id,
        instrumentLast: instrument.last,
        instrumentChange: instrument.day_change_pct,
        statsSource: stats?.source ?? seriesSource ?? instrument.source,
        liveQuote: liveQuote
          ? {
              id: liveQuote.id,
              price: liveQuote.price,
              day_change_pct: liveQuote.day_change_pct,
              state: liveQuote.state,
              source: liveQuote.source,
            }
          : null,
        quoteAt,
        streamStatus,
        connection,
      }),
    [instrument, stats?.source, seriesSource, liveQuote, quoteAt, streamStatus, connection],
  );

  // Subtle tick flash (up/down) when live price changes
  const prevPriceRef = useRef<{ id: number; price: number | null }>({ id: instrument.id, price: priceState.price });
  const [flashClass, setFlashClass] = useState<"" | "sym-flash-up" | "sym-flash-dn">("");
  useEffect(() => {
    const prev = prevPriceRef.current;
    prevPriceRef.current = { id: instrument.id, price: priceState.price };
    if (prev.id !== instrument.id || prev.price === null || priceState.price === null || prev.price === priceState.price) {
      return;
    }
    setFlashClass(priceState.price > prev.price ? "sym-flash-up" : "sym-flash-dn");
    const timer = window.setTimeout(() => setFlashClass(""), 450);
    return () => window.clearTimeout(timer);
  }, [instrument.id, priceState.price]);

  // Fetch stats + 3-year seasonality with AbortController & in-memory cache
  useEffect(() => {
    const cachedStats = statsCacheRef.current.get(instrument.id) ?? null;
    const cachedSeason = seasonalCacheRef.current.get(instrument.id) ?? null;
    setStats(cachedStats);
    setSeasonality(cachedSeason);

    const controller = new AbortController();
    getInstrumentStats(instrument.id, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        statsCacheRef.current.set(instrument.id, res);
        setStats(res);
      })
      .catch(() => {
        /* giữ dữ liệu cache hoặc trạng thái rỗng */
      });

    getInstrumentSeasonality(instrument.id, 3, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        seasonalCacheRef.current.set(instrument.id, res);
        setSeasonality(res);
      })
      .catch(() => {
        /* giữ dữ liệu cache hoặc trạng thái rỗng */
      });

    return () => {
      controller.abort();
    };
  }, [instrument.id]);

  const useLiveClient = techInterval === mappedChartTf && bars.length > 0;

  // Fetch remote technicals ONLY when selected timeframe differs from chart interval (or chart has no bars)
  useEffect(() => {
    if (useLiveClient) {
      setTechLoading(false);
      return;
    }
    const cacheKey = `${instrument.id}::${techInterval}`;
    const cached = techCacheRef.current.get(cacheKey) ?? null;
    setRemoteTech(cached);
    setTechLoading(!cached);

    const controller = new AbortController();
    getInstrumentTechnicals(instrument.id, techInterval, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        techCacheRef.current.set(cacheKey, res);
        setRemoteTech(res);
        setTechLoading(false);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setTechLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, [instrument.id, techInterval, useLiveClient]);

  // Throttled (300ms) live 24-indicator recomputation from chart bars + liveQuote
  const baseEngineBars = useMemo(() => toEngineBars(bars), [bars]);
  const [liveSummary, setLiveSummary] = useState(() =>
    baseEngineBars.length > 0
      ? computeTechnicalSummary(mergeLiveQuoteIntoBars(baseEngineBars, priceState.price))
      : null,
  );
  const lastComputeAtRef = useRef<number>(0);

  useEffect(() => {
    if (!useLiveClient) return;
    const run = () => {
      lastComputeAtRef.current = Date.now();
      const merged = mergeLiveQuoteIntoBars(baseEngineBars, priceState.price);
      setLiveSummary(computeTechnicalSummary(merged));
    };

    const elapsed = Date.now() - lastComputeAtRef.current;
    if (elapsed >= THROTTLE_MS) {
      run();
      return;
    }
    const timer = window.setTimeout(run, THROTTLE_MS - elapsed);
    return () => window.clearTimeout(timer);
  }, [useLiveClient, baseEngineBars, priceState.price]);

  const activeOverall = useLiveClient ? liveSummary?.overall ?? null : remoteTech?.overall ?? null;
  const gaugeScore = activeOverall
    ? gaugeScoreFromCounts(activeOverall.up, activeOverall.neutral, activeOverall.down)
    : 0;
  const gaugeVerdict = activeOverall?.label ?? (techLoading ? "Đang tải…" : "Chưa đủ dữ liệu");
  const gaugeCounts = activeOverall
    ? { down: activeOverall.down, neutral: activeOverall.neutral, up: activeOverall.up }
    : undefined;

  const badgeClass =
    priceState.badgeTone === "up"
      ? "chip up"
      : priceState.badgeTone === "dn"
        ? "chip dn"
        : priceState.badgeTone === "warn"
          ? "chip warn"
          : "chip";

  const priceText =
    priceState.price !== null
      ? priceState.price.toFixed(Math.max(0, Math.min(6, instrument.price_decimals)))
      : "—";
  const changeText =
    priceState.change !== null
      ? `${priceState.change > 0 ? "+" : ""}${priceState.change.toFixed(2)}%`
      : "—";
  const changeTone =
    priceState.change === null || priceState.change === 0 ? "tx2" : priceState.change > 0 ? "up" : "dn";

  return (
    <div className="sym-info-panel">
      {/* 1) Header mã */}
      <div className="sym-info-header">
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
          <span className="sym-kind-badge">{KIND_LABELS[instrument.kind] ?? instrument.kind}</span>
          <span className="sym-info-symbol">{instrument.symbol}</span>
          <span className={badgeClass} style={{ marginLeft: "auto", fontSize: 10.5 }}>
            {priceState.badgeText}
          </span>
        </div>
        <div className="mut" style={{ fontSize: 11.5, marginTop: 2 }}>{instrument.name}</div>
        <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginTop: 6 }}>
          <span className={`sym-info-price num ${flashClass}`}>{priceText}</span>
          <span className={`num ${changeTone}`} style={{ fontSize: 12.5, fontWeight: 600 }}>
            {changeText}
          </span>
        </div>
      </div>

      {/* 2) Hiệu suất 2x3 */}
      <div className="sym-info-block">
        <div className="sym-info-title">Hiệu suất</div>
        <PerformanceGrid stats={stats} livePrice={priceState.price} compact />
      </div>

      {/* 3) Mùa vụ theo ngày (compact 3 năm) */}
      <div className="sym-info-block">
        <div className="sym-info-title">Mùa vụ</div>
        <SeasonalChart
          symbol={instrument.symbol}
          data={seasonality}
          compact
          onMoreSeasonals={() => onNavigate?.("phan-tich", { symbol: instrument.symbol, tab: "mv" })}
        />
      </div>

      {/* 4) Kỹ thuật dao động live */}
      <div className="sym-info-block">
        <div className="sym-info-title">Kỹ thuật</div>
        <div className="seg sym-tech-tf" role="group" aria-label="Khung thời gian kỹ thuật">
          {TECH_TIMEFRAMES.map((tf) => (
            <button
              key={tf.id}
              type="button"
              aria-pressed={techInterval === tf.id}
              onClick={() => setTechInterval(tf.id)}
            >
              {tf.label}
            </button>
          ))}
        </div>
        <Gauge
          label="Tổng hợp"
          score={gaugeScore}
          verdict={gaugeVerdict}
          counts={gaugeCounts}
          compact
        />
        <p className="sym-info-disclaimer mut">{DISCLAIMER_TEXT}</p>
        <button
          type="button"
          className="btn sm"
          style={{ width: "100%", marginTop: 6, justifyContent: "center" }}
          onClick={() => onNavigate?.("phan-tich", { symbol: instrument.symbol, tab: "kt" })}
        >
          Chi tiết kỹ thuật
        </button>
      </div>
    </div>
  );
}
