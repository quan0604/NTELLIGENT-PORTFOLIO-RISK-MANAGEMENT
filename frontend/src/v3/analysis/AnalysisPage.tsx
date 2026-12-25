import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  getInstrumentNews,
  getInstrumentSeasonality,
  getInstrumentStats,
  getInstrumentTechnicals,
  type InstrumentSeasonality,
  type InstrumentSeasonalityYears,
  type InstrumentStats,
  type InstrumentTechnicals,
  type InstrumentTechnicalsInterval,
} from "../../api/instruments-analysis";
import type { ConnectionState, QuoteEvent, StreamStatus } from "../../v2/workspace/live-model";
import type { NewsItem } from "../../api/market";
import { getInstrumentCandles, type InstrumentRow, type WsInterval } from "../../api/workspace";
import { arrow, nf, pct } from "../design/format";
import { Icon } from "../design/icons";
import type { RouteId } from "../router";
import type { Bar } from "../chart/engine/scales";
import {
  ANALYSIS_TABS,
  KIND_LABELS,
  nextTabByKey,
  resolveAnalysisPriceState,
  type AnalysisTabId,
} from "./analysis-model";
import { computeTechnicalSummary, mergeLiveQuoteIntoBars } from "./live-technicals";
import { NewsTab } from "./NewsTab";
import { OverviewTab } from "./OverviewTab";
import { RangeBar } from "./RangeBar";
import { SeasonalTab } from "./SeasonalTab";
import { TechnicalTab } from "./TechnicalTab";

const LIVE_THROTTLE_MS = 300;

function techIntervalToCandleInterval(interval: InstrumentTechnicalsInterval): WsInterval | null {
  switch (interval) {
    case "1m":
      return "1m";
    case "5m":
      return "5m";
    case "15m":
      return "15m";
    case "hour":
      return "1h";
    case "4hour":
      return "4h";
    case "day":
      return "1d";
    case "week":
    case "month":
      return null;
  }
}

export interface AnalysisPageProps {
  userId: string | null;
  instrument: InstrumentRow | null;
  instrumentsLoading: boolean;
  instrumentsError: boolean;
  portfolioId: string | null;
  csrfToken: string | null;
  onNavigate: (id: RouteId, params?: Record<string, string | undefined>) => void;
  onAskAssistant: (prompt?: string) => void;
  requestedSymbol?: string | null;
  requestedTab?: AnalysisTabId | null;
  liveQuote?: QuoteEvent | null;
  quoteAt?: number | null;
  now?: number;
  streamStatus?: StreamStatus | null;
  connection?: ConnectionState | string;
}

const ACCENT_BY_KIND: Record<string, string> = {
  crypto: "#F59E0B",
  commodity: "#EAB308",
  forex: "#60A5FA",
  index: "#A78BFA",
  stock: "#2BC4A4",
  etf: "#22D3EE",
};

export function AnalysisPage({
  userId,
  instrument,
  instrumentsLoading,
  instrumentsError,
  portfolioId,
  csrfToken,
  onNavigate,
  onAskAssistant,
  requestedSymbol = null,
  requestedTab = null,
  liveQuote = null,
  quoteAt = null,
  now,
  streamStatus = null,
  connection = "open",
}: AnalysisPageProps) {
  const [activeTab, setActiveTab] = useState<AnalysisTabId>(requestedTab ?? "tq");
  const [techInterval, setTechInterval] = useState<InstrumentTechnicalsInterval>("day");
  const [seasonYears, setSeasonYears] = useState<InstrumentSeasonalityYears>(3);

  useEffect(() => {
    if (requestedTab) setActiveTab(requestedTab);
  }, [requestedTab]);

  const [stats, setStats] = useState<InstrumentStats | null>(null);
  const [statsLoading, setStatsLoading] = useState(false);
  const [statsError, setStatsError] = useState(false);
  const [statsRetry, setStatsRetry] = useState(0);

  const [tech, setTech] = useState<InstrumentTechnicals | null>(null);
  const [techCandles, setTechCandles] = useState<Bar[]>([]);
  const [techCandlesMeta, setTechCandlesMeta] = useState<{ source: string | null; isSimulated: boolean }>({
    source: null,
    isSimulated: true,
  });
  const [techLoading, setTechLoading] = useState(false);
  const [techError, setTechError] = useState(false);
  const [techRetry, setTechRetry] = useState(0);

  const [season, setSeason] = useState<InstrumentSeasonality | null>(null);
  const [seasonLoading, setSeasonLoading] = useState(false);
  const [seasonError, setSeasonError] = useState(false);
  const [seasonRetry, setSeasonRetry] = useState(0);

  const [newsItems, setNewsItems] = useState<NewsItem[]>([]);
  const [newsLoading, setNewsLoading] = useState(false);
  const [newsError, setNewsError] = useState(false);
  const [newsRetry, setNewsRetry] = useState(0);

  const tabRefs = useRef<Partial<Record<AnalysisTabId, HTMLButtonElement | null>>>({});
  const tabIndRef = useRef<HTMLElement | null>(null);
  const tabReadyRef = useRef(false);

  const instId = instrument?.id ?? null;

  useEffect(() => {
    setStats(null);
    setTech(null);
    setTechCandles([]);
    setSeason(null);
    setNewsItems([]);
  }, [userId, instId]);

  useEffect(() => {
    if (!instId) return;
    const ctrl = new AbortController();
    setStatsLoading(true);
    setStatsError(false);
    getInstrumentStats(instId, ctrl.signal)
      .then((res) => {
        if (!ctrl.signal.aborted) {
          setStats(res);
          setStatsLoading(false);
        }
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setStatsLoading(false);
          setStatsError(true);
        }
      });
    return () => ctrl.abort();
  }, [userId, instId, statsRetry]);

  const liveCandleInterval = techIntervalToCandleInterval(techInterval);

  useEffect(() => {
    if (!instId || activeTab !== "kt") return;
    const ctrl = new AbortController();
    setTechLoading(true);
    setTechError(false);

    if (liveCandleInterval !== null) {
      getInstrumentCandles(String(instId), liveCandleInterval, 500, ctrl.signal)
        .then((res) => {
          if (ctrl.signal.aborted) return;
          if (!Array.isArray(res.bars) || res.bars.length === 0) {
            setTechCandles([]);
            getInstrumentTechnicals(instId, techInterval, ctrl.signal)
              .then((fallback) => {
                if (!ctrl.signal.aborted) {
                  setTech(fallback);
                  setTechLoading(false);
                }
              })
              .catch(() => {
                if (!ctrl.signal.aborted) {
                  setTechLoading(false);
                  setTechError(true);
                }
              });
            return;
          }
          const mapped: Bar[] = res.bars.map((b) => ({
            t: b.open_time * 1000,
            o: Number(b.open),
            h: Number(b.high),
            l: Number(b.low),
            c: Number(b.close),
            v: Number(b.volume),
          }));
          setTechCandles(mapped);
          setTechCandlesMeta({ source: res.source, isSimulated: res.source === "simulated" || res.source === null });
          setTechLoading(false);
        })
        .catch(() => {
          if (!ctrl.signal.aborted) {
            setTechLoading(false);
            setTechError(true);
          }
        });
    } else {
      setTechCandles([]);
      getInstrumentTechnicals(instId, techInterval, ctrl.signal)
        .then((res) => {
          if (!ctrl.signal.aborted) {
            setTech(res);
            setTechLoading(false);
          }
        })
        .catch(() => {
          if (!ctrl.signal.aborted) {
            setTechLoading(false);
            setTechError(true);
          }
        });
    }
    return () => ctrl.abort();
  }, [userId, instId, activeTab, techInterval, liveCandleInterval, techRetry]);

  const liveQuotePrice = useMemo(() => {
    if (!liveQuote || liveQuote.id !== instId) return null;
    const p = Number(liveQuote.price);
    return Number.isFinite(p) ? p : null;
  }, [liveQuote, instId]);

  const lastTechComputeRef = useRef<number>(0);
  useEffect(() => {
    if (!instId || activeTab !== "kt" || liveCandleInterval === null || techCandles.length === 0) return;

    const run = () => {
      lastTechComputeRef.current = Date.now();
      const merged = mergeLiveQuoteIntoBars(techCandles, liveQuotePrice);
      const summary = computeTechnicalSummary(merged);
      const lastBar = merged[merged.length - 1];
      setTech({
        instrument_id: instId,
        asset_id: instrument?.asset_id !== null && instrument?.asset_id !== undefined ? String(instrument.asset_id) : null,
        source: techCandlesMeta.source,
        interval: techInterval,
        as_of: lastBar ? new Date(lastBar.t).toISOString().slice(0, 10) : null,
        indicators: summary.indicators,
        oscillators: summary.oscillators,
        moving_averages: summary.moving_averages,
        overall: summary.overall,
        up_volume_share: summary.up_volume_share,
        is_simulated: techCandlesMeta.isSimulated,
      });
    };

    const elapsed = Date.now() - lastTechComputeRef.current;
    if (elapsed >= LIVE_THROTTLE_MS) {
      run();
      return;
    }
    const timer = window.setTimeout(run, LIVE_THROTTLE_MS - elapsed);
    return () => window.clearTimeout(timer);
  }, [instId, instrument?.asset_id, activeTab, techInterval, liveCandleInterval, techCandles, techCandlesMeta, liveQuotePrice]);

  useEffect(() => {
    if (!instId || activeTab !== "mv") return;
    const ctrl = new AbortController();
    setSeasonLoading(true);
    setSeasonError(false);
    getInstrumentSeasonality(instId, seasonYears, ctrl.signal)
      .then((res) => {
        if (!ctrl.signal.aborted) {
          setSeason(res);
          setSeasonLoading(false);
        }
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setSeasonLoading(false);
          setSeasonError(true);
        }
      });
    return () => ctrl.abort();
  }, [userId, instId, activeTab, seasonYears, seasonRetry]);

  useEffect(() => {
    if (!instId || activeTab !== "tt") return;
    const ctrl = new AbortController();
    setNewsLoading(true);
    setNewsError(false);
    getInstrumentNews(instId, 20, ctrl.signal)
      .then((res) => {
        if (!ctrl.signal.aborted) {
          setNewsItems(res.items);
          setNewsLoading(false);
        }
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setNewsLoading(false);
          setNewsError(true);
        }
      });
    return () => ctrl.abort();
  }, [userId, instId, activeTab, newsRetry]);

  const syncTabIndicator = useCallback(() => {
    const ind = tabIndRef.current;
    const btn = tabRefs.current[activeTab];
    if (!ind || !btn) return;
    if (!tabReadyRef.current) {
      ind.style.transition = "none";
      tabReadyRef.current = true;
    }
    ind.style.left = `${btn.offsetLeft}px`;
    ind.style.width = `${btn.offsetWidth}px`;
    ind.style.top = `${btn.offsetTop + btn.offsetHeight - 2}px`;
    void ind.offsetWidth;
    ind.style.transition = "";
  }, [activeTab]);

  useLayoutEffect(() => {
    syncTabIndicator();
  }, [syncTabIndicator, instrument?.id]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    window.addEventListener("resize", syncTabIndicator);
    return () => window.removeEventListener("resize", syncTabIndicator);
  }, [syncTabIndicator]);

  if (instrumentsLoading && !instrument) {
    return (
      <div className="card">
        <div className="state">
          <div className="ic"><Icon name="ind" size={24} /></div>
          <h3>Đang tải phân tích mã…</h3>
        </div>
      </div>
    );
  }

  if (instrumentsError || !instrument) {
    return (
      <div className="card">
        <div className="state">
          <div className="ic"><Icon name="ind" size={24} /></div>
          <h3>{requestedSymbol ? `Không tìm thấy mã ${requestedSymbol}` : "Chưa có dữ liệu phân tích"}</h3>
          <p>
            {requestedSymbol
              ? "Mã này không có trong danh mục hoặc chưa được hỗ trợ. Chọn mã khác bằng Ctrl+K."
              : "Nguồn giá chưa có lịch sử cho mã này. Chọn mã khác bằng Ctrl+K."}
          </p>
        </div>
      </div>
    );
  }

  const d = instrument.price_decimals;
  const priceState = resolveAnalysisPriceState({
    instrumentId: instrument.id,
    instrumentLast: instrument.last,
    instrumentChange: instrument.day_change_pct,
    statsSource: stats?.source ?? null,
    liveQuote,
    quoteAt,
    now,
    streamStatus,
    connection,
  });
  const priceNum = priceState.price;
  const chgNum = priceState.change;
  const dayLow = stats?.day_low ? Number(stats.day_low) : null;
  const dayHigh = stats?.day_high ? Number(stats.day_high) : null;
  const low52 = stats?.low_52w ? Number(stats.low_52w) : null;
  const high52 = stats?.high_52w ? Number(stats.high_52w) : null;
  const accent = ACCENT_BY_KIND[instrument.kind] ?? "#2BC4A4";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <section className="card analysis-hero">
        <div style={{ display: "flex", gap: 14, alignItems: "center", minWidth: 0 }}>
          <span
            className="badge-ic"
            style={{ width: 48, height: 48, borderRadius: 12, fontSize: 14, background: `${accent}22`, color: accent }}
          >
            {instrument.symbol.slice(0, 2)}
          </span>
          <div style={{ minWidth: 0 }}>
            <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <h2 style={{ margin: 0, fontSize: 20 }}>{instrument.symbol}</h2>
              <span className="chip">{KIND_LABELS[instrument.kind] ?? instrument.kind}</span>
              <span className={`chip ${priceState.badgeTone}`}>
                {priceState.badgeText}
              </span>
            </div>
            <div className="mut" style={{ fontSize: 13 }}>{instrument.name}</div>
            <div style={{ display: "flex", gap: 10, alignItems: "baseline", marginTop: 6 }}>
              <span className="num" style={{ fontSize: 30, fontWeight: 600 }} data-px={instrument.symbol}>
                {priceNum !== null && Number.isFinite(priceNum) ? nf(priceNum, d) : "—"}
              </span>
              {chgNum !== null && Number.isFinite(chgNum) ? (
                <span className={`num ${chgNum >= 0 ? "up" : "dn"}`} data-chg={instrument.symbol}>
                  {arrow(chgNum)} {pct(chgNum)}
                </span>
              ) : null}
            </div>
          </div>
        </div>
        <RangeBar label="Biên độ hôm nay" low={dayLow} high={dayHigh} current={priceNum} decimals={d} />
        <RangeBar label="Biên độ 52 tuần" low={low52} high={high52} current={priceNum} decimals={d} />
      </section>

      <div className="analysis-tabs-bar">
        <div
          className="tabs"
          role="tablist"
          aria-label="Nội dung phân tích"
          onKeyDown={(e) => {
            const next = nextTabByKey(activeTab, e.key);
            if (!next) return;
            e.preventDefault();
            setActiveTab(next);
            window.requestAnimationFrame(() => {
              tabRefs.current[next]?.focus();
            });
          }}
        >
          {ANALYSIS_TABS.map((t) => (
            <button
              key={t.id}
              ref={(el) => {
                tabRefs.current[t.id] = el;
              }}
              type="button"
              role="tab"
              id={`tab-${t.id}`}
              aria-controls={`panel-${t.id}`}
              aria-selected={activeTab === t.id}
              tabIndex={activeTab === t.id ? 0 : -1}
              data-atab={t.id}
              onClick={() => setActiveTab(t.id)}
            >
              {t.label}
            </button>
          ))}
          <i ref={tabIndRef} className="tab-ind" aria-hidden="true" />
        </div>
        <div className="analysis-tabs-actions">
          <button
            type="button"
            className="btn sm"
            onClick={() => onNavigate("bieu-do", { s: instrument.symbol })}
          >
            <Icon name="chart" size={15} />
            Mở trên Bàn biểu đồ
          </button>
          <button
            type="button"
            className="btn sm"
            onClick={() => onAskAssistant(`Giải thích tín hiệu kỹ thuật của ${instrument.symbol}`)}
          >
            <Icon name="spark" size={15} />
            Hỏi trợ lý
          </button>
        </div>
      </div>

      <div
        role="tabpanel"
        id={`panel-${activeTab}`}
        aria-labelledby={`tab-${activeTab}`}
        className="tabpanel"
      >
        {activeTab === "tq" ? (
          <OverviewTab
            userId={userId}
            instrument={instrument}
            stats={stats}
            statsLoading={statsLoading}
            statsError={statsError}
            onRetryStats={() => setStatsRetry((n) => n + 1)}
            portfolioId={portfolioId}
            csrfToken={csrfToken}
            isLive={priceState.isLive}
            source={priceState.source}
            sourceLabel={priceState.sourceLabel}
            livePrice={priceState.price}
          />
        ) : null}
        {activeTab === "kt" ? (
          <TechnicalTab
            interval={techInterval}
            onIntervalChange={setTechInterval}
            data={tech}
            loading={techLoading}
            error={techError}
            onRetry={() => setTechRetry((n) => n + 1)}
            priceDecimals={d}
          />
        ) : null}
        {activeTab === "mv" ? (
          <SeasonalTab
            symbol={instrument.symbol}
            years={seasonYears}
            onYearsChange={setSeasonYears}
            data={season}
            loading={seasonLoading}
            error={seasonError}
            onRetry={() => setSeasonRetry((n) => n + 1)}
          />
        ) : null}
        {activeTab === "tt" ? (
          <NewsTab
            items={newsItems}
            loading={newsLoading}
            error={newsError}
            onRetry={() => setNewsRetry((n) => n + 1)}
          />
        ) : null}
      </div>
    </div>
  );
}
