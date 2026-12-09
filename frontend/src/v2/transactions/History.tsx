import type { ApiErrorDetail } from "../../api/client";
import type { Currency, Holdings, Transaction } from "../../api/types";
import {
  describeTransaction,
  isTransactionIncludedAtCutoff,
  transactionAmountLabel,
  transactionIssueMatches,
  transactionTypeLabels,
} from "../../features/transactions/transaction-model";
import { formatMoney } from "../portfolio/format";
import { EmptyState } from "../components/States";
import { pageWindow } from "./ledger";

interface HistoryProps {
  transactions: Transaction[];
  total: number;
  limit: number;
  offset: number;
  currency: Currency;
  holdings: Holdings | null;
  affectedIssue: ApiErrorDetail | null;
  loadError: boolean;
  busy: boolean;
  onAdd: () => void;
  onPrev: () => void;
  onNext: () => void;
}

/** Nhãn số tiền/chi tiết của một dòng, định dạng theo đồng tiền của giao dịch (mặc định đồng tiền danh mục). */
export function amountOrDetailLabel(transaction: Transaction, currency: Currency): string {
  return transactionAmountLabel(transaction, currency);
}

/** Lịch sử giao dịch phân trang theo hợp đồng GET transactions (limit/offset, tăng dần theo ngày rồi thứ tự). */
export function TransactionHistory({
  transactions,
  total,
  limit,
  offset,
  currency,
  holdings,
  affectedIssue,
  loadError,
  busy,
  onAdd,
  onPrev,
  onNext,
}: HistoryProps) {
  const pager = pageWindow(offset, limit, total, transactions.length);

  return (
    <section className="v2-card v2-section" aria-labelledby="v2-tx-history-title">
      <div className="v2-section-head">
        <div>
          <p className="v2-eyebrow">THEO NGÀY GIAO DỊCH VÀ THỨ TỰ GHI</p>
          <h2 id="v2-tx-history-title">Lịch sử giao dịch</h2>
        </div>
        <span className="v2-tx-count" role="status">
          {total} giao dịch
        </span>
      </div>

      {loadError ? (
        <p className="v2-notice v2-notice-warn" role="alert">
          Chưa xác nhận được lịch sử. Tải lại sổ trước khi tiếp tục để biết giao dịch nào đã được ghi.
        </p>
      ) : null}

      {!loadError && total === 0 ? (
        <EmptyState
          title="Danh mục chưa có giao dịch"
          body="Nạp tiền hoặc ghi giao dịch đầu tiên để bắt đầu xem số dư và vị thế."
          action={<button type="button" className="v2-button" onClick={onAdd}>Thêm giao dịch</button>}
        />
      ) : null}

      {total > 0 ? (
        <>
          <div className="v2-table-wrap">
            <table className="v2-table" aria-label="Lịch sử giao dịch">
              <thead>
                <tr>
                  <th scope="col">Ngày</th>
                  <th scope="col">Thứ tự</th>
                  <th scope="col">Loại</th>
                  <th scope="col">Mã / Sàn</th>
                  <th scope="col">Tiền</th>
                  <th scope="col">Số tiền hoặc chi tiết</th>
                  <th scope="col">Phí</th>
                  <th scope="col">Thuế</th>
                  <th scope="col">Ghi chú</th>
                </tr>
              </thead>
              <tbody>
                {transactions.map((transaction) => {
                  const afterCutoff = holdings !== null && !isTransactionIncludedAtCutoff(transaction, holdings.as_of);
                  const affected = transactionIssueMatches(transaction, affectedIssue);
                  return (
                    <tr key={transaction.id} className={affected ? "v2-tx-row-affected" : undefined}>
                      <td>
                        <span>{transaction.trade_date}</span>
                        {afterCutoff ? <small className="v2-tx-row-flag">Sau ngày chốt</small> : null}
                        {affected ? <small className="v2-tx-row-flag">Bị ảnh hưởng</small> : null}
                      </td>
                      <td>#{transaction.sequence}</td>
                      <td><span className="v2-tx-type-tag">{transactionTypeLabels[transaction.type]}</span></td>
                      <td>
                        {transaction.symbol ?? "—"}
                        {transaction.exchange_mic ? <small className="v2-tx-row-flag"> · {transaction.exchange_mic}</small> : null}
                      </td>
                      <td>{transaction.currency ?? (transaction.type === "fx_exchange" ? transaction.fx_from ?? "—" : currency)}</td>
                      <td>{amountOrDetailLabel(transaction, currency)}</td>
                      <td>{formatMoney(transaction.fee, transaction.currency ?? currency) ?? "—"}</td>
                      <td>{formatMoney(transaction.tax ?? "0", transaction.currency ?? currency) ?? "—"}</td>
                      <td>{describeTransaction(transaction)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <nav className="v2-tx-pagination" aria-label="Phân trang lịch sử giao dịch">
            <span className="v2-muted">
              {pager.rangeStart}–{pager.rangeEnd} / {total} · Trang {pager.currentPage + 1}/{pager.totalPages}
            </span>
            <div className="v2-tx-pagination-actions">
              <button type="button" className="v2-button v2-button-quiet" onClick={onPrev} disabled={!pager.hasPrev || busy}>
                Trang trước
              </button>
              <button type="button" className="v2-button v2-button-quiet" onClick={onNext} disabled={!pager.hasNext || busy}>
                Trang sau
              </button>
            </div>
          </nav>
        </>
      ) : null}

      <p className="v2-muted">
        Giao dịch xếp tăng dần theo ngày, sau đó theo thứ tự ghi. Mọi khoản tiền dùng {currency}; ngày giao dịch theo YYYY-MM-DD.
      </p>
    </section>
  );
}
