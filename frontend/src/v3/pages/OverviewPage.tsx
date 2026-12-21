import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getEconomicEvents, type EconomicEvent } from "../../api/market";
import { createPortfolio, getBenchmarkAnalytics, getHoldings } from "../../api/resources";
import type { BenchmarkAnalytics, Currency, Holdings, Portfolio } from "../../api/types";
import { getAlertLog, type InstrumentRow, type PriceAlert } from "../../api/workspace";
import { AreaChart } from "../components/AreaChart";
import { AlertLogRow } from "../components/AlertLogRow";
import { Donut } from "../components/Donut";
import { EventRow } from "../components/EventRow";
import { nextEconomicPollMs } from "../components/economic-model";
import { arrow, nf, pct } from "../design/format";
import { staggerIn, syncPills } from "../design/motion";
import type { RouteId, RouteParams } from "../router";
import { Drawer } from "../shell/Drawer";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import {
  getAllocation,
  getPerformance,
  getRisk,
  getValuation,
  type AllocationSnapshot,
  type PerformanceSnapshot,
  type RiskSnapshot,
  type ValuationSnapshot,
} from "./overview-api";
import {
  OVERVIEW_PERIODS,
  computeVarDisplay,
  filterTodayVnEvents,
  formatMoneyCompact,
  formatSignedMoneyCompact,
  latestDailyReturnPct,
  sectorSlices,
  topMovers,
  type OverviewPeriod,
} from "./overview-model";

interface OverviewBundle {
  valuation: ValuationSnapshot;
  chartPerformance: PerformanceSnapshot;
  ytdPerformance: PerformanceSnapshot | null;
  holdings: Holdings;
  allocation: AllocationSnapshot;
  risk: RiskSnapshot;
  benchmark: BenchmarkAnalytics | null;
  events: EconomicEvent[];
  alertLog: PriceAlert[];
}

function benchmarkDisplayName(code: string | null | undefined): string {
  if (!code) return "Benchmark";
  if (code === "VNINDEX") return "VN-Index";
  return code;
}

export interface OverviewPageProps {
  portfolios: readonly Portfolio[];
  portfoliosLoading: boolean;
  portfoliosError: { message: string; requestId?: string | null } | null;
  selectedPortfolioId: string | null;
  onSelectPortfolio: (portfolioId: string) => void;
  onRetryPortfolios: () => void;
  onPortfolioCreated: (portfolio: Portfolio) => void;
  csrfToken: string | null;
  instruments: readonly InstrumentRow[];
  onNavigate: (route: RouteId, params?: RouteParams) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
}

export function OverviewPage({
  portfolios,
  portfoliosLoading,
  portfoliosError,
  selectedPortfolioId,
  onSelectPortfolio,
  onRetryPortfolios,
  onPortfolioCreated,
  csrfToken,
  instruments,
  onNavigate,
  onToast,
}: OverviewPageProps) {
  const [period, setPeriod] = useState<OverviewPeriod>("YTD");
  const [bundle, setBundle] = useState<OverviewBundle | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ requestId?: string | null } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newCurrency, setNewCurrency] = useState<Currency>("VND");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [showLevel2Events, setShowLevel2Events] = useState(false);

  const rootRef = useRef<HTMLDivElement>(null);
  const activePortfolioRef = useRef<string | null>(selectedPortfolioId);
  const eventsRef = useRef<EconomicEvent[]>([]);
  const loadSeqRef = useRef(0);
  const periodSeqRef = useRef(0);

  activePortfolioRef.current = selectedPortfolioId;
  eventsRef.current = bundle?.events ?? [];

  const activePortfolio = useMemo(
    () => portfolios.find((item) => item.id === selectedPortfolioId) ?? portfolios[0] ?? null,
    [portfolios, selectedPortfolioId],
  );
  const activeId = activePortfolio?.id ?? null;

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 1_000);
    return () => window.clearInterval(timer);
  }, []);

  const bundleEvents = bundle?.events ?? null;
  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    let timer: number | undefined;
    const controller = new AbortController();

    const runPoll = () => {
      if (cancelled) return;
      if (typeof document !== "undefined" && document.hidden) {
        return;
      }
      const delay = nextEconomicPollMs(eventsRef.current, Date.now());
      timer = window.setTimeout(() => {
        if (cancelled) return;
        if (typeof document !== "undefined" && document.hidden) return;
        getEconomicEvents(2, controller.signal)
          .then((res) => {
            if (cancelled || controller.signal.aborted) return;
            const currentActive = activePortfolioRef.current ?? activeId;
            if (currentActive !== activeId) return;
            const nextItems = res.items ?? [];
            eventsRef.current = nextItems;
            setBundle((prev) => (prev ? { ...prev, events: nextItems } : prev));
          })
          .catch(() => undefined)
          .finally(() => {
            if (!cancelled && timer !== undefined) {
              runPoll();
            }
          });
      }, delay);
    };

    const onVisibilityChange = () => {
      if (cancelled) return;
      if (timer !== undefined) {
        window.clearTimeout(timer);
        timer = undefined;
      }
      if (!document.hidden) {
        runPoll();
      }
    };

    document.addEventListener("visibilitychange", onVisibilityChange);
    runPoll();
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVisibilityChange);
      controller.abort();
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [activeId, bundleEvents]);

  useEffect(() => {
    if (rootRef.current) {
      syncPills(rootRef.current);
      staggerIn(rootRef.current);
    }
  }, [bundle, period]);

  useEffect(() => {
    if (!activeId) {
      setBundle(null);
      setError(null);
      setLoading(false);
      return;
    }

    const seq = ++loadSeqRef.current;
    const controller = new AbortController();
    // Xóa ngay số liệu danh mục cũ để tránh lộ chéo khi đổi danh mục.
    setBundle(null);
    setError(null);
    setLoading(true);

    const loadAll = async () => {
      try {
        const [valuation, chartPerformance, holdings, allocation, risk, ytdPerf, benchmark, eventsRes, alertLog] =
          await Promise.all([
            getValuation(activeId, controller.signal),
            getPerformance(activeId, period, controller.signal),
            getHoldings(activeId, controller.signal),
            getAllocation(activeId, "sector", controller.signal),
            getRisk(activeId, "ALL", controller.signal),
            period === "YTD" ? Promise.resolve(null) : getPerformance(activeId, "YTD", controller.signal).catch(() => null),
            getBenchmarkAnalytics(activeId, { period: "YTD" }, controller.signal).catch(() => null),
            getEconomicEvents(2, controller.signal).catch(() => ({ items: [] as EconomicEvent[] })),
            getAlertLog(controller.signal).catch(() => [] as PriceAlert[]),
          ]);
        if (controller.signal.aborted || loadSeqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setBundle({
          valuation: valuation ?? { portfolio_id: activeId, as_of: "", data_status: "no_data", nav: null },
          chartPerformance: chartPerformance ?? { portfolio_id: activeId, as_of: "", period: { type: period, start: "", end: "" }, data_status: "no_data", twr: { value: null, status: "no_data" }, series: [] },
          ytdPerformance: period === "YTD" ? chartPerformance : ytdPerf,
          holdings: holdings ?? { portfolio_id: activeId, currency: "USD", as_of: "", cash: "0", realized_pnl: "0", positions: [] },
          allocation: allocation ?? { portfolio_id: activeId, as_of: "", data_status: "no_data", nav: null, items: [], cash: { value: null, weight: { value: null } } },
          risk: risk ?? { portfolio_id: activeId, as_of: "", data_status: "no_data", metrics: {} },
          benchmark,
          events: eventsRes?.items ?? [],
          alertLog: Array.isArray(alertLog) ? alertLog : [],
        });
        setLoading(false);
      } catch (err) {
        if (controller.signal.aborted || loadSeqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        const requestId = err instanceof ApiError ? err.requestId : null;
        setError({ requestId });
        setLoading(false);
      }
    };

    void loadAll();
    return () => controller.abort();
    // period đổi sau khi tải danh mục được xử lý riêng để không xóa toàn bộ màn.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, reloadTick]);

  const handlePeriodChange = useCallback(
    (nextPeriod: OverviewPeriod) => {
      setPeriod(nextPeriod);
      if (!activeId) return;
      const seq = ++periodSeqRef.current;
      const controller = new AbortController();
      const targetId = activeId;
      void getPerformance(targetId, nextPeriod, controller.signal)
        .then((nextPerf) => {
          if (controller.signal.aborted || periodSeqRef.current !== seq || activePortfolioRef.current !== targetId) {
            return;
          }
          setBundle((prev) =>
            prev
              ? {
                  ...prev,
                  chartPerformance: nextPerf,
                  ytdPerformance: nextPeriod === "YTD" ? nextPerf : prev.ytdPerformance,
                }
              : prev,
          );
        })
        .catch(() => {
          // Giữ chuỗi đang hiển thị nếu đổi kỳ lỗi tạm thời.
        });
    },
    [activeId],
  );

  const handleCreateSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (creating || !csrfToken) return;
    const trimmed = newName.trim();
    if (!trimmed) {
      setCreateError("Nhập tên danh mục.");
      return;
    }
    setCreating(true);
    setCreateError(null);
    try {
      const created = await createPortfolio({ name: trimmed, base_currency: newCurrency }, csrfToken);
      setCreateOpen(false);
      setNewName("");
      onPortfolioCreated(created);
      onToast("Đã tạo danh mục", created.name);
    } catch (err) {
      setCreateError(messageWithRequestId(err, "Không tạo được danh mục."));
    } finally {
      setCreating(false);
    }
  };

  if (portfoliosLoading) {
    return <Loading label="Đang tải tổng quan" />;
  }

  if (portfoliosError) {
    return (
      <ErrorBlock
        title="Không tải được tổng quan"
        requestId={portfoliosError.requestId}
        onRetry={onRetryPortfolios}
      />
    );
  }

  if (portfolios.length === 0) {
    return (
      <>
        <Empty
          title="Chưa có danh mục nào"
          body="Tạo danh mục đầu tiên để thấy tổng tài sản, lợi suất và rủi ro ở đây."
          icon="wallet"
          action={{ label: "Tạo danh mục", onClick: () => setCreateOpen(true) }}
        />
        <Drawer open={createOpen} title="Tạo danh mục" onClose={() => setCreateOpen(false)}>
          <form style={{ display: "flex", flexDirection: "column", gap: 14 }} onSubmit={(e) => { void handleCreateSubmit(e); }}>
            <div className="field">
              <label htmlFor="newPfName">Tên danh mục</label>
              <input
                id="newPfName"
                className="input"
                type="text"
                placeholder="Danh mục chính"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="newPfCcy">Tiền cơ sở</label>
              <select
                id="newPfCcy"
                className="input"
                value={newCurrency}
                onChange={(e) => setNewCurrency(e.target.value as Currency)}
              >
                <option value="VND">VND</option>
                <option value="USD">USD</option>
              </select>
            </div>
            {createError ? <p className="err-text" role="alert">{createError}</p> : null}
            <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
              <button type="button" className="btn" onClick={() => setCreateOpen(false)}>Hủy</button>
              <button type="submit" className="btn primary" disabled={creating}>
                {creating ? "Đang tạo..." : "Tạo danh mục"}
              </button>
            </div>
          </form>
        </Drawer>
      </>
    );
  }

  const portfolioSwitcher = portfolios.length > 1 ? (
    <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 12 }}>
      <select
        className="input"
        aria-label="Chọn danh mục"
        value={activeId ?? ""}
        onChange={(e) => onSelectPortfolio(e.target.value)}
        style={{ width: "auto", height: 32, padding: "0 10px", fontSize: 12.5 }}
      >
        {portfolios.map((pf) => (
          <option key={pf.id} value={pf.id}>
            {pf.name}
          </option>
        ))}
      </select>
    </div>
  ) : null;

  if (loading || (!bundle && !error)) {
    return (
      <>
        {portfolioSwitcher}
        <Loading label="Đang tải tổng quan" />
      </>
    );
  }

  if (error || !bundle) {
    return (
      <>
        {portfolioSwitcher}
        <ErrorBlock
          title="Không tải được tổng quan"
          requestId={error?.requestId}
          onRetry={() => setReloadTick((tick) => tick + 1)}
        />
      </>
    );
  }

  const currency: Currency =
    bundle.valuation?.base_currency ?? bundle.valuation?.currency ?? activePortfolio?.base_currency ?? "USD";
  const navRaw = bundle.valuation?.nav ?? null;
  const navNum = navRaw !== null ? Number(navRaw) : null;

  const series = bundle.chartPerformance?.series ?? [];
  const latestDayReturnPct = latestDailyReturnPct(series);

  const positions = bundle.holdings?.positions ?? [];
  const positionCostTotal = positions.reduce((sum, pos) => {
    const cb = Number(pos.cost_basis);
    return sum + (Number.isFinite(cb) ? cb : 0);
  }, 0);
  const holdingsUnrealized = positions.reduce((sum, pos) => {
    const priceGain = Number(pos.unrealized_price_gain_base ?? 0);
    const fxGain = Number(pos.unrealized_fx_gain_base ?? 0);
    if (pos.unrealized_price_gain_base !== undefined) {
      return sum + (Number.isFinite(priceGain) ? priceGain : 0) + (Number.isFinite(fxGain) ? fxGain : 0);
    }
    const mv = Number(pos.market_value_base ?? 0);
    const cb = Number(pos.cost_basis);
    return sum + (Number.isFinite(mv) && Number.isFinite(cb) ? mv - cb : 0);
  }, 0);
  const unrealizedNum =
    bundle.valuation?.unrealized_pnl !== undefined && bundle.valuation.unrealized_pnl !== null
      ? Number(bundle.valuation.unrealized_pnl)
      : positions.length > 0
        ? holdingsUnrealized
        : null;

  const ytdTwrPct =
    bundle.ytdPerformance?.twr?.value != null ? Number(bundle.ytdPerformance.twr.value) : null;
  const benchTwrPct =
    bundle.benchmark?.twr_benchmark != null ? Number(bundle.benchmark.twr_benchmark) * 100 : null;
  const benchLabel = benchmarkDisplayName(bundle.benchmark?.benchmark ?? bundle.risk?.benchmark_code);

  const varDisplay = computeVarDisplay(
    bundle.risk?.metrics?.var_95_1d?.value,
    navRaw,
    currency,
  );

  const chartValues = series
    .map((pt) => (pt.nav !== null ? Number(pt.nav) : NaN))
    .filter((v) => Number.isFinite(v));

  const cashVal = bundle.allocation?.cash?.value != null ? Number(bundle.allocation.cash.value) : 0;
  const slices = sectorSlices(
    (bundle.allocation?.items ?? []).map((item) => ({
      label: item.label,
      value: item.value != null ? Number(item.value) : 0,
    })),
    cashVal,
  );

  const movers = topMovers(instruments, 5);
  const events = filterTodayVnEvents(bundle.events ?? []);
  const alertLog = bundle.alertLog ?? [];

  return (
    <div ref={rootRef}>
      {portfolioSwitcher}
      <div className="kpis">
        <div className="card kpi">
          <div className="lbl">Tổng tài sản</div>
          <div className="val num">
            {navNum !== null && Number.isFinite(navNum) ? formatMoneyCompact(navNum, currency) : "Chưa đủ dữ liệu"}
          </div>
          <div className={`sub num ${latestDayReturnPct === null ? "mut" : latestDayReturnPct >= 0 ? "up" : "dn"}`}>
            {latestDayReturnPct !== null
              ? `${arrow(latestDayReturnPct)} ${pct(latestDayReturnPct)} hôm nay`
              : "Chưa có lợi suất ngày"}
          </div>
        </div>

        <div className="card kpi">
          <div className="lbl">Lãi/lỗ chưa chốt</div>
          <div className={`val num ${unrealizedNum === null ? "" : unrealizedNum >= 0 ? "up" : "dn"}`}>
            {unrealizedNum !== null && Number.isFinite(unrealizedNum)
              ? formatSignedMoneyCompact(unrealizedNum, currency)
              : "—"}
          </div>
          <div className="sub mut">
            Trên giá vốn {formatMoneyCompact(positionCostTotal, currency)}
          </div>
        </div>

        <div className="card kpi">
          <div className="lbl">Lợi suất từ đầu năm (TWR)</div>
          <div className={`val num ${ytdTwrPct === null ? "" : ytdTwrPct >= 0 ? "up" : "dn"}`}>
            {ytdTwrPct !== null && Number.isFinite(ytdTwrPct) ? pct(ytdTwrPct) : "—"}
          </div>
          <div className="sub mut">
            {benchTwrPct !== null && Number.isFinite(benchTwrPct)
              ? `${benchLabel} ${pct(benchTwrPct)}`
              : `${benchLabel} —`}
          </div>
        </div>

        <div className="card kpi">
          <div className="lbl">VaR 95% · 1 ngày</div>
          <div className="val num">{varDisplay.amountText}</div>
          <div className="sub">
            {varDisplay.available && varDisplay.chipClass && varDisplay.level ? (
              <span className={`chip ${varDisplay.chipClass}`}>{varDisplay.level}</span>
            ) : (
              <span className="mut">Cần ≥ 60 phiên</span>
            )}
          </div>
        </div>
      </div>

      <div className="grid2">
        <section className="card">
          <div className="card-h">
            <h2>Giá trị tài sản</h2>
            <div className="grow" />
            <div className="seg" role="group" aria-label="Khoảng thời gian">
              {OVERVIEW_PERIODS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  aria-pressed={period === p.id}
                  onClick={() => handlePeriodChange(p.id)}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
          <div className="card-b">
            <AreaChart
              values={chartValues}
              width={800}
              height={260}
              color="var(--acc)"
              label="Biểu đồ giá trị tài sản"
            />
          </div>
        </section>

        <section className="card">
          <div className="card-h">
            <h2>Phân bổ</h2>
          </div>
          <div className="card-b" style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
            <Donut slices={slices} size={160} />
            <ul
              style={{
                listStyle: "none",
                margin: 0,
                padding: 0,
                flex: 1,
                minWidth: 140,
                display: "flex",
                flexDirection: "column",
                gap: 8,
              }}
            >
              {slices.map((slice) => (
                <li
                  key={slice.label}
                  style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}
                >
                  <i
                    style={{
                      width: 8,
                      height: 8,
                      borderRadius: 2,
                      background: slice.color,
                    }}
                  />
                  {slice.label}
                  <span className="num mut" style={{ marginLeft: "auto" }}>
                    {nf(slice.pct, 1)}%
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </div>

      <div className="grid3">
        <section className="card">
          <div className="card-h">
            <h2>Biến động mạnh trong watchlist</h2>
          </div>
          <div className="card-b" style={{ paddingTop: 8 }}>
            {movers.length === 0 ? (
              <p className="mut" style={{ margin: "8px 0" }}>
                Chưa có dữ liệu biến động trong watchlist.
              </p>
            ) : (
              movers.map((item) => {
                const change = Number(item.day_change_pct ?? 0);
                const lastPrice = item.last !== null ? Number(item.last) : null;
                return (
                  <button
                    key={item.id}
                    type="button"
                    className="wl-row"
                    style={{ gridTemplateColumns: "minmax(0,1fr) 56px 90px", padding: "8px 0" }}
                    onClick={() => onNavigate("bieu-do", { s: item.symbol })}
                  >
                    <span>
                      <span className="nm">{item.symbol}</span>
                      <span className="sub">{item.name}</span>
                    </span>
                    <span
                      className="mut num"
                      aria-label="Chưa có dữ liệu biểu đồ"
                      style={{ display: "inline-flex", width: 56, height: 22, alignItems: "center", justifyContent: "center" }}
                    >
                      —
                    </span>
                    <span>
                      <span className="px num">
                        {lastPrice !== null && Number.isFinite(lastPrice)
                          ? nf(lastPrice, item.price_decimals)
                          : "—"}
                      </span>
                      <span className={`chg num ${change >= 0 ? "up" : "dn"}`}>
                        {arrow(change)} {pct(change)}
                      </span>
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </section>

        <section className="card">
          <div className="card-h">
            <h2>Lịch kinh tế hôm nay</h2>
            <div className="grow" />
            <button
              type="button"
              className="btn sm ghost"
              aria-pressed={showLevel2Events}
              onClick={() => setShowLevel2Events((prev) => !prev)}
            >
              {showLevel2Events ? "Chỉ mức 3" : "Xem mức 2"}
            </button>
            <span className="chip">Giờ Việt Nam</span>
          </div>
          <div className="card-b" style={{ padding: "8px 0 4px" }}>
            {(() => {
              const minImp = showLevel2Events ? 2 : 3;
              const visibleEvents = events.filter((ev) => ev.importance >= minImp);
              if (visibleEvents.length === 0) {
                return (
                  <p className="mut" style={{ margin: "8px 16px" }}>
                    {events.length > 0 ? "Chưa có sự kiện mức 3 hôm nay." : "Chưa có sự kiện kinh tế hôm nay."}
                  </p>
                );
              }
              return visibleEvents.slice(0, 4).map((ev) => <EventRow key={ev.id} event={ev} nowMs={nowMs} />);
            })()}
          </div>
        </section>

        <section className="card">
          <div className="card-h">
            <h2>Cảnh báo gần đây</h2>
            <div className="grow" />
            <button
              type="button"
              className="btn sm ghost"
              onClick={() => onNavigate("canh-bao")}
            >
              Xem tất cả
            </button>
          </div>
          <div className="card-b" style={{ padding: "6px 0" }}>
            {alertLog.length === 0 ? (
              <p className="mut" style={{ margin: "8px 16px" }}>
                Chưa có cảnh báo nào kích hoạt gần đây.
              </p>
            ) : (
              alertLog.slice(0, 4).map((item) => <AlertLogRow key={item.id} alert={item} />)
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
