import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import { getAssets, getHoldings, getRiskProfile } from "../../api/resources";
import type { Asset, Currency, Holdings, Portfolio } from "../../api/types";
import { arrow, nf, pct } from "../design/format";
import { Icon } from "../design/icons";
import { staggerIn, syncPills } from "../design/motion";
import type { RouteId, RouteParams } from "../router";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import { getRisk, getValuation, type ValuationSnapshot, type ValuedPositionSnapshot } from "./overview-api";
import {
  concentration,
  formatPortfolioMoney,
  formatPositionPrice,
  formatPositionQty,
  sortPositions,
  type PositionRow,
  type SortDir,
  type SortKey,
} from "./portfolio-model";
import { TransactionDrawer } from "./TransactionDrawer";
import { WhatIfDrawer } from "./WhatIfDrawer";

const BADGE_COLORS = ["#2bc48a", "#f06560", "#f57c20", "#3b82f6", "#f0b429", "#a855f7"] as const;

const RISK_LIMIT_BY_CATEGORY: Record<string, number> = {
  conservative: 15,
  balanced: 20,
  aggressive: 30,
};

interface PortfolioBundle {
  holdings: Holdings;
  valuation: ValuationSnapshot;
  assets: Asset[];
  concentrationLimit: number;
}

export interface PortfolioPageProps {
  portfolios: readonly Portfolio[];
  portfoliosLoading: boolean;
  portfoliosError: { message: string; requestId?: string | null } | null;
  selectedPortfolioId: string | null;
  onSelectPortfolio: (id: string) => void;
  onRetryPortfolios: () => void;
  csrfToken: string | null;
  onNavigate: (route: RouteId, params?: RouteParams) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
}

export function PortfolioPage({
  portfolios,
  portfoliosLoading,
  portfoliosError,
  selectedPortfolioId,
  onSelectPortfolio,
  onRetryPortfolios,
  csrfToken,
  onNavigate,
  onToast,
}: PortfolioPageProps) {
  const [bundle, setBundle] = useState<PortfolioBundle | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ requestId?: string | null } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [sort, setSort] = useState<{ k: SortKey; dir: SortDir }>({ k: "val", dir: -1 });
  const [addOpen, setAddOpen] = useState(false);
  const [whatIfOpen, setWhatIfOpen] = useState(false);

  const rootRef = useRef<HTMLDivElement>(null);
  const activePortfolioRef = useRef<string | null>(selectedPortfolioId);
  const seqRef = useRef(0);

  const activePortfolio = useMemo(
    () => portfolios.find((item) => item.id === selectedPortfolioId) ?? portfolios[0] ?? null,
    [portfolios, selectedPortfolioId],
  );
  const activeId = activePortfolio?.id ?? null;
  activePortfolioRef.current = activeId;

  useEffect(() => {
    if (rootRef.current) {
      syncPills(rootRef.current);
      staggerIn(rootRef.current);
    }
  }, [bundle, activeId, portfolios.length]);

  useEffect(() => {
    if (!activeId) {
      setBundle(null);
      setError(null);
      setLoading(false);
      return;
    }

    const seq = ++seqRef.current;
    const controller = new AbortController();
    setBundle(null);
    setError(null);
    setLoading(true);

    Promise.all([
      getHoldings(activeId, controller.signal),
      getValuation(activeId, controller.signal),
      getRisk(activeId, "ALL", controller.signal).catch(() => null),
      getRiskProfile(controller.signal).catch(() => null),
      getAssets("", controller.signal).catch(() => ({ items: [] as Asset[] })),
    ])
      .then(([holdings, valuation, _risk, riskProfile, assetsRes]) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        const limit = riskProfile?.risk_category
          ? (RISK_LIMIT_BY_CATEGORY[riskProfile.risk_category] ?? 20)
          : 20;
        setBundle({
          holdings,
          valuation,
          assets: assetsRes.items,
          concentrationLimit: limit,
        });
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setError({ requestId: err instanceof ApiError ? err.requestId : null });
        setLoading(false);
      });

    return () => controller.abort();
  }, [activeId, reloadTick]);

  const currency: Currency =
    bundle?.valuation?.base_currency
    ?? bundle?.holdings?.base_currency
    ?? activePortfolio?.base_currency
    ?? "VND";

  const cashVal = useMemo(() => {
    const raw = bundle?.holdings?.cash_total_base ?? bundle?.holdings?.cash ?? bundle?.valuation?.cash ?? "0";
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? parsed : 0;
  }, [bundle]);

  const navVal = useMemo(() => {
    const raw = bundle?.valuation?.nav;
    if (raw !== null && raw !== undefined) {
      const parsed = Number(raw);
      if (Number.isFinite(parsed)) return parsed;
    }
    return null;
  }, [bundle]);

  const rows: PositionRow[] = useMemo(() => {
    if (!bundle) return [];
    const assetByKey = new Map<string, Asset>();
    const assetBySymbol = new Map<string, Asset>();
    for (const item of bundle.assets) {
      const sym = item.symbol.toLocaleUpperCase("en-US");
      const exch = item.exchange?.toLocaleUpperCase("en-US") ?? "";
      if (exch) assetByKey.set(`${sym}::${exch}`, item);
      if (!assetBySymbol.has(sym)) assetBySymbol.set(sym, item);
    }

    const valPositions = bundle.valuation?.positions ?? [];
    const valByKey = new Map<string, ValuedPositionSnapshot>();
    const valBySymbol = new Map<string, ValuedPositionSnapshot>();
    for (const vp of valPositions) {
      const sym = vp.symbol.toLocaleUpperCase("en-US");
      const exch = vp.exchange?.toLocaleUpperCase("en-US") ?? "";
      if (exch) valByKey.set(`${sym}::${exch}`, vp);
      if (!valBySymbol.has(sym)) valBySymbol.set(sym, vp);
    }

    return (bundle.holdings.positions ?? []).map((pos, index) => {
      const sym = pos.symbol.toLocaleUpperCase("en-US");
      const exch = pos.exchange?.toLocaleUpperCase("en-US") ?? "";
      const valuationPos = exch ? valByKey.get(`${sym}::${exch}`) : valBySymbol.get(sym);
      const meta = (exch ? assetByKey.get(`${sym}::${exch}`) : undefined) ?? assetBySymbol.get(sym);

      const q = Number(pos.quantity) || 0;
      const cost = Number(pos.average_cost) || 0;
      const quoteCurrency: Currency = pos.currency ?? valuationPos?.currency ?? meta?.currency ?? currency;

      const parsedPx = valuationPos?.price !== null && valuationPos?.price !== undefined ? Number(valuationPos.price) : NaN;
      const px = Number.isFinite(parsedPx) ? parsedPx : null;

      const rawVal = pos.market_value_base ?? valuationPos?.market_value ?? null;
      const parsedVal = rawVal !== null && rawVal !== undefined ? Number(rawVal) : NaN;
      const val = Number.isFinite(parsedVal) ? parsedVal : null;

      let pnl: number | null = null;
      if (pos.unrealized_price_gain_base != null || pos.unrealized_fx_gain_base != null) {
        const pg = pos.unrealized_price_gain_base != null ? Number(pos.unrealized_price_gain_base) : 0;
        const fg = pos.unrealized_fx_gain_base != null ? Number(pos.unrealized_fx_gain_base) : 0;
        if (Number.isFinite(pg) && Number.isFinite(fg)) pnl = pg + fg;
      } else if (valuationPos?.unrealized_pnl != null) {
        const parsedPnl = Number(valuationPos.unrealized_pnl);
        if (Number.isFinite(parsedPnl)) pnl = parsedPnl;
      }

      let costBasisBase: number | null = null;
      if (valuationPos?.cost_basis != null) {
        const parsedCb = Number(valuationPos.cost_basis);
        if (Number.isFinite(parsedCb) && parsedCb > 0) costBasisBase = parsedCb;
      } else if (pos.fx_rate != null) {
        const fx = Number(pos.fx_rate);
        const cb = Number(pos.cost_basis);
        if (Number.isFinite(fx) && fx > 0 && Number.isFinite(cb) && cb > 0) costBasisBase = cb * fx;
      } else if (quoteCurrency === currency) {
        const cb = Number(pos.cost_basis);
        if (Number.isFinite(cb) && cb > 0) costBasisBase = cb;
      }

      const pp = pnl !== null && costBasisBase !== null && costBasisBase > 0
        ? (pnl / costBasisBase) * 100
        : null;
      const w = val !== null && navVal !== null && navVal > 0 ? (val / navVal) * 100 : null;

      return {
        s: pos.symbol,
        exchange: pos.exchange,
        quoteCurrency,
        name: meta?.name ?? pos.symbol,
        sector: meta?.sector || "Chưa phân loại",
        color: BADGE_COLORS[index % BADGE_COLORS.length],
        q,
        cost,
        px,
        val,
        pnl,
        pp,
        w,
      };
    });
  }, [bundle, currency, navVal]);

  const sortedRows = useMemo(() => sortPositions(rows, sort.k, sort.dir), [rows, sort]);
  const limit = bundle?.concentrationLimit ?? 20;
  const breach = useMemo(() => concentration(rows, limit), [rows, limit]);

  const toggleSort = (key: SortKey) => {
    setSort((prev) => ({
      k: key,
      dir: prev.k === key ? (prev.dir === 1 ? -1 : 1) : -1,
    }));
  };

  const sortHeader = (key: SortKey, label: string, right = false) => (
    <th
      className={right ? "r" : undefined}
      aria-sort={sort.k === key ? (sort.dir > 0 ? "ascending" : "descending") : "none"}
    >
      <button type="button" onClick={() => toggleSort(key)}>
        {label}
        {sort.k === key ? (sort.dir > 0 ? " ↑" : " ↓") : ""}
      </button>
    </th>
  );

  if (portfoliosLoading) return <Loading label="Đang tải danh mục" />;
  if (portfoliosError) {
    return (
      <ErrorBlock
        title="Không tải được danh mục"
        requestId={portfoliosError.requestId}
        onRetry={onRetryPortfolios}
      />
    );
  }

  const headerBar = (
    <div className="portfolio-header">
      <div className="portfolio-seg-wrap">
        <div className="seg" role="group" aria-label="Chọn danh mục">
          {portfolios.map((pf) => (
            <button
              key={pf.id}
              type="button"
              aria-pressed={pf.id === activeId}
              onClick={() => onSelectPortfolio(pf.id)}
            >
              {pf.name}
            </button>
          ))}
        </div>
      </div>
      <div className="portfolio-actions">
        <button type="button" className="btn" disabled={!activeId} onClick={() => setWhatIfOpen(true)}>
          <Icon name="ind" size={16} />
          Thử trước khi mua
        </button>
        <button type="button" className="btn primary" disabled={!activeId} onClick={() => setAddOpen(true)}>
          <Icon name="plus" size={16} />
          Thêm giao dịch
        </button>
      </div>
    </div>
  );

  if (portfolios.length === 0) {
    return (
      <Empty
        title="Danh mục chưa có vị thế"
        body="Nạp tiền rồi ghi lệnh mua đầu tiên, hoặc nhập sao kê từ công ty chứng khoán."
        icon="wallet"
        action={{ label: "Thêm giao dịch", onClick: () => onNavigate("giao-dich") }}
      />
    );
  }

  if (loading || (!bundle && !error)) {
    return (
      <div ref={rootRef}>
        {headerBar}
        <Loading label="Đang tải danh mục" />
      </div>
    );
  }

  if (error || !bundle) {
    return (
      <div ref={rootRef}>
        {headerBar}
        <ErrorBlock
          title="Không tải được danh mục"
          requestId={error?.requestId}
          onRetry={() => setReloadTick((tick) => tick + 1)}
        />
      </div>
    );
  }

  const positionsTotal = bundle.valuation?.positions_value !== undefined
    ? (bundle.valuation.positions_value !== null && Number.isFinite(Number(bundle.valuation.positions_value))
      ? Number(bundle.valuation.positions_value)
      : null)
    : (rows.every((r) => r.val !== null) ? rows.reduce((sum, r) => sum + (r.val ?? 0), 0) : null);
  const pnlTotal = bundle.valuation?.unrealized_pnl !== undefined
    ? (bundle.valuation.unrealized_pnl !== null && Number.isFinite(Number(bundle.valuation.unrealized_pnl))
      ? Number(bundle.valuation.unrealized_pnl)
      : null)
    : (rows.every((r) => r.pnl !== null) ? rows.reduce((sum, r) => sum + (r.pnl ?? 0), 0) : null);

  return (
    <div ref={rootRef}>
      {headerBar}

      {rows.length === 0 ? (
        <Empty
          title="Danh mục chưa có vị thế"
          body="Nạp tiền rồi ghi lệnh mua đầu tiên, hoặc nhập sao kê từ công ty chứng khoán."
          icon="wallet"
          action={{ label: "Thêm giao dịch", onClick: () => setAddOpen(true) }}
        />
      ) : (
        <>
              {breach && breach.w !== null ? (
            <div className="banner warn" role="status" style={{ marginBottom: 12 }}>
              <Icon name="warn" size={18} />
              <div>
                <b>
                  {breach.s} chiếm {nf(breach.w, 1)}% danh mục
                </b>
                , cao hơn ngưỡng {nf(limit, 0)}% trong hồ sơ rủi ro của bạn.{" "}
                <a
                  href={`#/rui-ro?p=${encodeURIComponent(activeId ?? "")}`}
                  style={{ color: "var(--warn)" }}
                  onClick={(e) => {
                    e.preventDefault();
                    onNavigate("rui-ro", activeId ? { p: activeId } : undefined);
                  }}
                >
                  Xem phân tích rủi ro
                </a>
              </div>
            </div>
          ) : null}

          <div className="kpis" style={{ marginBottom: 12 }}>
            <div className="card kpi">
              <div className="lbl">Giá trị cổ phiếu</div>
              <div className="val num">
                {positionsTotal !== null ? formatPortfolioMoney(positionsTotal, currency) : "—"}
              </div>
            </div>
            <div className="card kpi">
              <div className="lbl">Tiền mặt</div>
              <div className="val num">{formatPortfolioMoney(cashVal, currency)}</div>
            </div>
            <div className="card kpi">
              <div className="lbl">Lãi/lỗ chưa chốt</div>
              <div className={`val num ${pnlTotal === null ? "" : pnlTotal >= 0 ? "up" : "dn"}`}>
                {pnlTotal === null
                  ? "—"
                  : `${pnlTotal >= 0 ? "+" : "−"}${formatPortfolioMoney(Math.abs(pnlTotal), currency)}`}
              </div>
            </div>
            <div className="card kpi">
              <div className="lbl">Số mã nắm giữ</div>
              <div className="val num">{rows.length}</div>
            </div>
          </div>

          <section className="card">
            <div className="scroll" style={{ maxHeight: "none" }}>
              <table className="tbl">
                <caption className="sr">Vị thế đang nắm giữ, sắp xếp được</caption>
                <thead>
                  <tr>
                    {sortHeader("s", "Mã")}
                    {sortHeader("q", "Số lượng", true)}
                    {sortHeader("cost", "Giá vốn", true)}
                    {sortHeader("px", "Giá hiện tại", true)}
                    {sortHeader("val", "Giá trị", true)}
                    {sortHeader("pnl", "Lãi/lỗ", true)}
                    {sortHeader("w", "Tỷ trọng", true)}
                  </tr>
                </thead>
                <tbody>
                  {sortedRows.map((row) => (
                    <tr key={`${row.s}::${row.exchange ?? ""}`}>
                      <td>
                        <div className="sym">
                          <span
                            className="badge-ic"
                            style={{ background: `${row.color}22`, color: row.color }}
                          >
                            {row.s}
                          </span>
                          <span>
                            <b>{row.s}</b>
                            <div className="mut" style={{ fontSize: 12 }}>
                              {row.name} · {row.sector}
                            </div>
                          </span>
                        </div>
                      </td>
                      <td className="r num">{formatPositionQty(row.q)}</td>
                      <td className="r num">{formatPositionPrice(row.cost, row.quoteCurrency, currency)}</td>
                      <td className="r num">
                        {row.px !== null ? formatPositionPrice(row.px, row.quoteCurrency, currency) : "—"}
                      </td>
                      <td className="r num">
                        {row.val !== null ? formatPortfolioMoney(row.val, currency) : "—"}
                      </td>
                      <td className={`r num ${row.pnl === null ? "" : row.pnl >= 0 ? "up" : "dn"}`}>
                        {row.pnl === null ? (
                          "—"
                        ) : (
                          <>
                            {row.pnl >= 0 ? "+" : "−"}
                            {formatPortfolioMoney(Math.abs(row.pnl), currency)}
                            <div style={{ fontSize: 11.5 }}>
                              {row.pp !== null ? `${arrow(row.pp)} ${pct(row.pp)}` : "—"}
                            </div>
                          </>
                        )}
                      </td>
                      <td className="r">
                        {row.w === null ? (
                          <span className="num">—</span>
                        ) : (
                          <div style={{ display: "flex", alignItems: "center", gap: 8, justifyContent: "flex-end" }}>
                            <span className="num">{nf(row.w, 1)}%</span>
                            <div className="bar" style={{ width: 70 }}>
                              <i
                                style={{
                                  width: `${Math.min(100, row.w * 2)}%`,
                                  ...(row.w > limit ? { background: "var(--warn)" } : {}),
                                }}
                              />
                            </div>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      <TransactionDrawer
        open={addOpen}
        portfolioId={activeId}
        portfolioCurrency={currency}
        cash={cashVal}
        csrfToken={csrfToken}
        defaultSymbol={sortedRows[0]?.s ?? "FPT"}
        onClose={() => setAddOpen(false)}
        onCreated={(pid) => {
          if (pid === activeId) setReloadTick((tick) => tick + 1);
          onToast("Đã lưu giao dịch", "Danh mục và sổ giao dịch đã được cập nhật.");
        }}
      />

      <WhatIfDrawer
        open={whatIfOpen}
        portfolioId={activeId}
        csrfToken={csrfToken}
        defaultSymbol={sortedRows[0]?.s}
        onClose={() => setWhatIfOpen(false)}
      />
    </div>
  );
}
