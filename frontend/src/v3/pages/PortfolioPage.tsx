import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import { getAssets, getHoldings, getRiskProfile } from "../../api/resources";
import type { Asset, Currency, Holdings, Portfolio } from "../../api/types";
import { arrow, nf, pct } from "../design/format";
import { Icon } from "../design/icons";
import { staggerIn, syncPills } from "../design/motion";
import type { RouteId, RouteParams } from "../router";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import { getRisk, getValuation, type ValuationSnapshot } from "./overview-api";
import {
  concentration,
  formatPortfolioMoney,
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
    return cashVal;
  }, [bundle, cashVal]);

  const rows: PositionRow[] = useMemo(() => {
    if (!bundle) return [];
    const assetBySymbol = new Map<string, Asset>();
    for (const item of bundle.assets) {
      assetBySymbol.set(item.symbol.toLocaleUpperCase("en-US"), item);
    }

    return (bundle.holdings.positions ?? []).map((pos, index) => {
      const q = Number(pos.quantity) || 0;
      const cost = Number(pos.average_cost) || 0;
      const costBasis = Number(pos.cost_basis) || q * cost;
      const mv = pos.market_value_base != null ? Number(pos.market_value_base) : costBasis;
      const priceGain = pos.unrealized_price_gain_base != null ? Number(pos.unrealized_price_gain_base) : mv - costBasis;
      const fxGain = pos.unrealized_fx_gain_base != null ? Number(pos.unrealized_fx_gain_base) : 0;
      const pnl = priceGain + fxGain;
      const px = q > 0 ? mv / q : cost;
      const pp = costBasis > 0 ? (pnl / costBasis) * 100 : 0;
      const w = navVal > 0 ? (mv / navVal) * 100 : 0;
      const meta = assetBySymbol.get(pos.symbol.toLocaleUpperCase("en-US"));
      return {
        s: pos.symbol,
        name: meta?.name ?? pos.symbol,
        sector: meta?.sector || "Chưa phân loại",
        color: BADGE_COLORS[index % BADGE_COLORS.length],
        q,
        cost,
        px,
        val: mv,
        pnl,
        pp,
        w,
      };
    });
  }, [bundle, navVal]);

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
    <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 14, flexWrap: "wrap" }}>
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
      <div className="grow" />
      <button type="button" className="btn" disabled={!activeId} onClick={() => setWhatIfOpen(true)}>
        <Icon name="ind" size={16} />
        Thử trước khi mua
      </button>
      <button type="button" className="btn primary" disabled={!activeId} onClick={() => setAddOpen(true)}>
        <Icon name="plus" size={16} />
        Thêm giao dịch
      </button>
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

  const positionsTotal = rows.reduce((sum, r) => sum + r.val, 0);
  const pnlTotal = rows.reduce((sum, r) => sum + r.pnl, 0);
  const priceDecimals = currency === "VND" ? 0 : 2;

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
          {breach ? (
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
              <div className="val num">{formatPortfolioMoney(positionsTotal, currency)}</div>
            </div>
            <div className="card kpi">
              <div className="lbl">Tiền mặt</div>
              <div className="val num">{formatPortfolioMoney(cashVal, currency)}</div>
            </div>
            <div className="card kpi">
              <div className="lbl">Lãi/lỗ chưa chốt</div>
              <div className={`val num ${pnlTotal >= 0 ? "up" : "dn"}`}>
                {pnlTotal >= 0 ? "+" : "−"}
                {formatPortfolioMoney(Math.abs(pnlTotal), currency)}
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
                    <tr key={row.s}>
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
                      <td className="r num">{nf(row.q, 0)}</td>
                      <td className="r num">{nf(row.cost, priceDecimals)}</td>
                      <td className="r num">{nf(row.px, priceDecimals)}</td>
                      <td className="r num">{formatPortfolioMoney(row.val, currency)}</td>
                      <td className={`r num ${row.pnl >= 0 ? "up" : "dn"}`}>
                        {row.pnl >= 0 ? "+" : "−"}
                        {formatPortfolioMoney(Math.abs(row.pnl), currency)}
                        <div style={{ fontSize: 11.5 }}>
                          {arrow(row.pp)} {pct(row.pp)}
                        </div>
                      </td>
                      <td className="r">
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
