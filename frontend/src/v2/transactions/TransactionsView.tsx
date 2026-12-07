import { useEffect, useRef, useState } from "react";
import { ApiError, messageWithRequestId, type ApiErrorDetail } from "../../api/client";
import { createTransaction } from "../../api/resources";
import type { Currency, Holdings } from "../../api/types";
import { formatShortfall, type TransactionSubmission } from "../../features/transactions/transaction-model";
import { ErrorState, HttpStatusState, Skeleton } from "../components/States";
import { HoldingsSection } from "../portfolio/sections";
import { isSharedStatus } from "../status";
import { TransactionForm } from "./TransactionForm";
import { TransactionHistory } from "./History";
import { HISTORY_PAGE_SIZE, lastPageIndex, loadLedgerPage, type LedgerSnapshot } from "./ledger";
import "./transactions.css";

export interface TransactionsViewProps {
  portfolioId: string;
  currency: Currency;
  csrfToken: string | null;
  /** Gọi sau khi ghi thành công để màn Danh mục (số giao dịch) tải lại. */
  onWritten?: () => void;
}

interface PendingWrite {
  sequence: number;
  replayed: boolean;
}

/** Lát L4: nạp, mua, bán, rút tiền và lịch sử sổ thật, theo cùng quy tắc ghi sổ và gửi lại của v1. */
export function TransactionsView({ portfolioId, currency, csrfToken, onWritten }: TransactionsViewProps) {
  const [page, setPage] = useState(0);
  const [refreshKey, setRefreshKey] = useState(0);
  const [ledger, setLedger] = useState<LedgerSnapshot | null>(null);
  const [holdings, setHoldings] = useState<Holdings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [notFound, setNotFound] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [affectedIssue, setAffectedIssue] = useState<ApiErrorDetail | null>(null);
  const pendingWrite = useRef<PendingWrite | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setLoading(true);
    loadLedgerPage(portfolioId, page, controller.signal).then(
      (snapshot) => {
        if (!active || controller.signal.aborted) return;
        setLedger(snapshot);
        setHoldings(snapshot.holdings);
        setError(null);
        setNotFound(false);
        setLoading(false);
        const pending = pendingWrite.current;
        if (pending) {
          pendingWrite.current = null;
          setSavedNotice(
            pending.replayed
              ? "API xác nhận đây là giao dịch đã ghi trước đó; không tạo dòng trùng. Lịch sử và số dư đã được tải lại."
              : "Giao dịch đã được ghi. Lịch sử và số dư đã được tải lại.",
          );
        }
      },
      (cause: unknown) => {
        if (!active || controller.signal.aborted) return;
        setLoading(false);
        if (cause instanceof ApiError && cause.status === 404) {
          setNotFound(true);
          setLedger(null);
          setHoldings(null);
        } else {
          setError(cause);
        }
        const pending = pendingWrite.current;
        if (pending) {
          pendingWrite.current = null;
          setSavedNotice(
            pending.replayed
              ? "API xác nhận giao dịch đã tồn tại; chưa tải lại được lịch sử hoặc số dư. Hãy thử tải lại."
              : "Giao dịch đã được API xác nhận, nhưng chưa tải lại được lịch sử hoặc số dư. Hãy thử tải lại.",
          );
        }
      },
    );
    return () => {
      active = false;
      controller.abort();
    };
  }, [portfolioId, page, refreshKey]);

  const reload = () => setRefreshKey((value) => value + 1);

  /** Tải lại sổ và trả kết quả để form xác nhận trước khi gửi lại (nhánh mất phản hồi). */
  const checkLedger = async (): Promise<boolean> => {
    try {
      const snapshot = await loadLedgerPage(portfolioId, page, undefined);
      setLedger(snapshot);
      setHoldings(snapshot.holdings);
      setError(null);
      setNotFound(false);
      return true;
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 404) {
        setNotFound(true);
        setLedger(null);
        setHoldings(null);
      } else {
        setError(cause);
      }
      return false;
    }
  };

  const save = async (submission: TransactionSubmission): Promise<void> => {
    if (!csrfToken) {
      throw new Error("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trang trước khi ghi giao dịch.");
    }
    const { transaction, replayed } = await createTransaction(
      portfolioId,
      submission.payload,
      csrfToken,
      submission.idempotencyKey,
    );
    setFormOpen(false);
    setAffectedIssue(null);
    setSavedNotice(
      replayed
        ? `Giao dịch số ${transaction.sequence} đã được ghi trước đó. Đang đối chiếu lại sổ và số dư.`
        : `Đã ghi giao dịch số ${transaction.sequence}. Đang tải lại sổ và số dư.`,
    );
    pendingWrite.current = { sequence: transaction.sequence, replayed };
    const oldTotal = ledger?.total ?? 0;
    const target = replayed ? page : lastPageIndex(oldTotal + 1);
    if (target !== page) {
      setPage(target);
    } else {
      setRefreshKey((value) => value + 1);
    }
    onWritten?.();
  };

  const currentOffset = ledger?.offset ?? 0;
  const currentLimit = ledger?.limit ?? HISTORY_PAGE_SIZE;
  const currentPage = Math.floor(currentOffset / (currentLimit > 0 ? currentLimit : HISTORY_PAGE_SIZE));

  if (loading && ledger === null) {
    return (
      <div className="v2-page">
        <h1>Giao dịch</h1>
        <Skeleton label="Đang tải sổ giao dịch và số dư" />
      </div>
    );
  }

  if (notFound) {
    return (
      <div className="v2-page">
        <h1>Giao dịch</h1>
        <ErrorState
          title="Không thể mở dữ liệu danh mục"
          body="Không tìm thấy danh mục hoặc bạn không có quyền truy cập."
        />
      </div>
    );
  }

  if (error !== null && ledger === null) {
    return (
      <div className="v2-page">
        <h1>Giao dịch</h1>
        {error instanceof ApiError && isSharedStatus(error.status) ? (
          <HttpStatusState
            status={error.status}
            retryAfter={error.retryAfterSeconds === undefined ? null : String(error.retryAfterSeconds)}
            onRetry={reload}
          />
        ) : (
          <ErrorState
            title="Không tải được sổ giao dịch"
            body={messageWithRequestId(error, "Không tải được sổ giao dịch và số dư. Thử lại sau ít phút.")}
            onRetry={reload}
          />
        )}
      </div>
    );
  }

  return (
    <div className="v2-page">
      <section className="v2-tx-area" aria-label="Giao dịch và nắm giữ">
        <header className="v2-page-head">
          <p className="v2-eyebrow">SỔ GIAO DỊCH CHỈ THÊM · {currency}</p>
          <h1>Giao dịch</h1>
          <p className="v2-muted">
            Giao dịch đã ghi được giữ nguyên. Mỗi lần nạp, rút, mua hoặc bán sẽ được thêm vào sổ.
          </p>
          <div className="v2-tx-heading-actions">
            <button type="button" className="v2-button v2-button-quiet" onClick={reload} disabled={loading}>
              Tải lại
            </button>
            {!formOpen ? (
              <button
                type="button"
                className="v2-button"
                onClick={() => {
                  setSavedNotice(null);
                  setFormOpen(true);
                }}
              >
                ＋ Thêm giao dịch
              </button>
            ) : null}
          </div>
        </header>

        {savedNotice ? <p className="v2-notice v2-notice-ok" role="status">{savedNotice}</p> : null}

        {error !== null && ledger !== null ? (
          <div className="v2-notice v2-notice-warn" role="alert">
            <span>{messageWithRequestId(error, "Không tải lại được sổ giao dịch.")}</span>{" "}
            <button type="button" className="v2-link-button" onClick={reload}>Tải lại sổ</button>
          </div>
        ) : null}

        {affectedIssue ? (
          <div className="v2-notice v2-notice-warn" role="status">
            <strong>API báo ảnh hưởng tới sổ tại ngày {affectedIssue.trade_date ?? "không nêu ngày"}</strong>
            {affectedIssue.sequence !== null && affectedIssue.sequence !== undefined ? (
              <p>Thứ tự giao dịch: #{affectedIssue.sequence}</p>
            ) : null}
            {affectedIssue.transaction_id ? <p>Mã giao dịch: {affectedIssue.transaction_id}</p> : null}
            {formatShortfall(affectedIssue) ? <p>Còn thiếu: {formatShortfall(affectedIssue)}</p> : null}
            {affectedIssue.transaction_id || (affectedIssue.sequence !== null && affectedIssue.sequence !== undefined) ? (
              <p>Dòng tương ứng trong lịch sử được đánh dấu bên dưới.</p>
            ) : (
              <p>Lỗi phát sinh từ giao dịch đang nhập; API không chỉ ra dòng cũ nào.</p>
            )}
          </div>
        ) : null}

        {formOpen ? (
          <TransactionForm
            portfolioCurrency={currency}
            csrfToken={csrfToken}
            onCancel={() => setFormOpen(false)}
            onSubmit={save}
            onAffectedIssue={setAffectedIssue}
            onCheckLedger={checkLedger}
          />
        ) : null}

        {holdings !== null ? <HoldingsSection holdings={holdings} /> : null}

        <TransactionHistory
          transactions={ledger?.transactions ?? []}
          total={ledger?.total ?? 0}
          limit={currentLimit}
          offset={currentOffset}
          currency={currency}
          holdings={holdings}
          affectedIssue={affectedIssue}
          loadError={error !== null}
          busy={loading}
          onAdd={() => {
            setSavedNotice(null);
            setFormOpen(true);
          }}
          onPrev={() => setPage(Math.max(0, currentPage - 1))}
          onNext={() => setPage(currentPage + 1)}
        />
      </section>
    </div>
  );
}
