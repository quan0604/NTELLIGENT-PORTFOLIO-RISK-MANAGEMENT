import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import { getAllTransactions, getHoldings } from "../../api/resources";
import type { Currency, Portfolio, Transaction } from "../../api/types";
import { nf } from "../design/format";
import { Icon } from "../design/icons";
import { staggerIn, syncPills } from "../design/motion";
import type { RouteId, RouteParams } from "../router";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import {
  TX_FILTER_TABS,
  filterTransactions,
  formatIsoToDdMmYyyy,
  transactionTypeLabel,
  transactionTypeTone,
  type TxFilterTab,
} from "./portfolio-model";
import { TransactionDrawer } from "./TransactionDrawer";

export interface TransactionsPageProps {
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

export function TransactionsPage({
  portfolios,
  portfoliosLoading,
  portfoliosError,
  selectedPortfolioId,
  onSelectPortfolio,
  onRetryPortfolios,
  csrfToken,
  onNavigate,
  onToast,
}: TransactionsPageProps) {
  const [tab, setTab] = useState<TxFilterTab>("all");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Transaction[] | null>(null);
  const [cash, setCash] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ requestId?: string | null } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [addOpen, setAddOpen] = useState(false);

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
  }, [items, tab]);

  useEffect(() => {
    if (!activeId) {
      setItems(null);
      setError(null);
      setLoading(false);
      return;
    }

    const seq = ++seqRef.current;
    const controller = new AbortController();
    setItems(null);
    setError(null);
    setLoading(true);

    Promise.all([
      getAllTransactions(activeId, controller.signal),
      getHoldings(activeId, controller.signal).catch(() => null),
    ])
      .then(([txList, holdings]) => {
        if (controller.signal.aborted || seqRef.current !== seq || activePortfolioRef.current !== activeId) {
          return;
        }
        setItems(txList);
        const rawCash = holdings?.cash_total_base ?? holdings?.cash ?? "0";
        const parsedCash = Number(rawCash);
        setCash(Number.isFinite(parsedCash) ? parsedCash : 0);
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

  const filtered = useMemo(
    () => filterTransactions(items ?? [], tab, query),
    [items, tab, query],
  );

  if (portfoliosLoading) return <Loading label="Đang tải sổ giao dịch" />;
  if (portfoliosError) {
    return (
      <ErrorBlock
        title="Không tải được sổ giao dịch"
        requestId={portfoliosError.requestId}
        onRetry={onRetryPortfolios}
      />
    );
  }

  const currency: Currency = activePortfolio?.base_currency ?? "VND";

  const toolbar = (
    <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 14, flexWrap: "wrap" }}>
      {portfolios.length > 1 ? (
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
      ) : null}
      <div className="seg" role="group" aria-label="Loại giao dịch">
        {TX_FILTER_TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={tab === item.id}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>
      <label className="kbar" style={{ minWidth: 0, flex: "1 1 180px", maxWidth: "100%", cursor: "text" }}>
        <Icon name="search" size={16} />
        <input
          style={{ border: 0, background: "transparent", outline: 0, flex: 1 }}
          placeholder="Lọc theo mã"
          aria-label="Lọc theo mã"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </label>
      <div className="grow" />
      <button
        type="button"
        className="btn"
        onClick={() => onNavigate("nhap-sao-ke", activeId ? { p: activeId } : undefined)}
      >
        <Icon name="upload" size={16} />
        Nhập sao kê
      </button>
      <button
        type="button"
        className="btn primary"
        disabled={!activeId}
        onClick={() => setAddOpen(true)}
      >
        <Icon name="plus" size={16} />
        Thêm giao dịch
      </button>
    </div>
  );

  if (portfolios.length === 0) {
    return (
      <Empty
        title="Chưa có giao dịch nào"
        body="Ghi lệnh mua, bán, nạp tiền hoặc nhập sao kê CSV để bắt đầu."
        icon="list"
        action={{ label: "Thêm giao dịch", onClick: () => onNavigate("danh-muc") }}
      />
    );
  }

  if (loading || (items === null && !error)) {
    return (
      <div ref={rootRef}>
        {toolbar}
        <Loading label="Đang tải sổ giao dịch" />
      </div>
    );
  }

  if (error || items === null) {
    return (
      <div ref={rootRef}>
        {toolbar}
        <ErrorBlock
          title="Không tải được sổ giao dịch"
          requestId={error?.requestId}
          onRetry={() => setReloadTick((tick) => tick + 1)}
        />
      </div>
    );
  }

  return (
    <div ref={rootRef}>
      {toolbar}

      {items.length === 0 ? (
        <Empty
          title="Chưa có giao dịch nào"
          body="Ghi lệnh mua, bán, nạp tiền hoặc nhập sao kê CSV để bắt đầu."
          icon="list"
          action={{ label: "Thêm giao dịch", onClick: () => setAddOpen(true) }}
        />
      ) : (
        <section className="card">
          <div className="tbl-wrap">
            <table className="tbl">
            <caption className="sr">Sổ giao dịch</caption>
            <thead>
              <tr>
                <th>Ngày</th>
                <th>Loại</th>
                <th>Mã</th>
                <th className="r">Số lượng</th>
                <th className="r">Giá / Số tiền</th>
                <th className="r">Phí và thuế</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((tx) => {
                const txCurrency = tx.currency ?? currency;
                const decimals = txCurrency === "VND" ? 0 : 2;
                const qtyNum = tx.quantity != null ? Number(tx.quantity) : null;
                const priceOrAmt = tx.price != null ? Number(tx.price) : tx.amount != null ? Number(tx.amount) : null;
                const feeAndTax = Number(tx.fee || 0) + Number(tx.tax || 0);
                const tone = transactionTypeTone(tx.type);
                return (
                  <tr key={tx.id}>
                    <td className="num tx2">{formatIsoToDdMmYyyy(tx.trade_date)}</td>
                    <td>
                      <span className={`chip${tone ? ` ${tone}` : ""}`}>
                        {transactionTypeLabel(tx.type)}
                      </span>
                    </td>
                    <td>
                      <b>{tx.symbol ?? "—"}</b>
                    </td>
                    <td className="r num">
                      {qtyNum !== null && Number.isFinite(qtyNum) ? nf(qtyNum, 0) : "—"}
                    </td>
                    <td className="r num">
                      {priceOrAmt !== null && Number.isFinite(priceOrAmt) ? nf(priceOrAmt, decimals) : "—"}
                    </td>
                    <td className="r num mut">
                      {Number.isFinite(feeAndTax) ? nf(feeAndTax, decimals) : "0"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
            </table>
          </div>
        </section>
      )}

      <TransactionDrawer
        open={addOpen}
        portfolioId={activeId}
        portfolioCurrency={currency}
        cash={cash}
        csrfToken={csrfToken}
        onClose={() => setAddOpen(false)}
        onCreated={(pid) => {
          if (pid === activeId) setReloadTick((tick) => tick + 1);
          onToast("Đã lưu giao dịch", "Sổ giao dịch đã được cập nhật.");
        }}
      />
    </div>
  );
}
