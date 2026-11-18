import { FormEvent, useEffect, useRef, useState } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId, type ApiErrorDetail } from "../../api/client";
import { createTransaction, getAssets } from "../../api/resources";
import type { Asset, Holdings, Transaction, TransactionType } from "../../api/types";
import { focusFirstInvalid } from "../shared/forms";
import { loadPortfolioLedger } from "./portfolio-ledger";
import {
  buildTransactionPayload,
  createIdempotencyKey,
  createEmptyTransactionDraft,
  describeTransaction,
  formatShortfall,
  formatMoney,
  formatQuantity,
  formatSignedMoney,
  isTransactionIncludedAtCutoff,
  MIN_TRANSACTION_DATE,
  newYorkDateInputValue,
  snapshotTransactionSubmission,
  transactionAmountLabel,
  transactionTypeLabels,
  transactionIssueMatches,
  validateTransactionDraft,
  type TransactionDraft,
  type TransactionSubmission,
} from "./transaction-model";

interface PortfolioTransactionsProps {
  portfolioId: string;
  csrfToken: string | null;
  confirmedTransactionCount: number | null;
  onTransactionCountConfirmed: (count: number) => void;
}

type TransactionLoadResult = "loaded" | "not-found" | "failed";

export function PortfolioTransactions({
  portfolioId,
  csrfToken,
  confirmedTransactionCount,
  onTransactionCountConfirmed,
}: PortfolioTransactionsProps) {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [holdings, setHoldings] = useState<Holdings | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [affectedIssue, setAffectedIssue] = useState<ApiErrorDetail | null>(null);

  const reload = async (
    signal?: AbortSignal,
    showLoading = true,
  ): Promise<TransactionLoadResult> => {
    if (showLoading) setLoading(true);
    setLoadError(null);
    setNotFound(false);
    try {
      const snapshot = await loadPortfolioLedger(portfolioId, signal, onTransactionCountConfirmed);
      if (!snapshot) return "failed";
      setTransactions(snapshot.transactions);
      setHoldings(snapshot.holdings);
      return "loaded";
    } catch (error) {
      if (signal?.aborted) return "failed";
      if (error instanceof ApiError && error.status === 404) {
        setNotFound(true);
        setLoadError("Không tìm thấy danh mục hoặc bạn không có quyền truy cập.");
        setTransactions([]);
        setHoldings(null);
        return "not-found";
      }
      setLoadError(messageWithRequestId(error, "Không tải được sổ giao dịch và số dư."));
      setTransactions([]);
      setHoldings(null);
      return "failed";
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    void reload(controller.signal);
    return () => controller.abort();
    // The detail screen is keyed by portfolio ID and mounts with the current session.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [portfolioId]);

  const save = async (submission: TransactionSubmission) => {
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
    setSavedNotice(replayed
      ? `Giao dịch số ${transaction.sequence} đã được ghi trước đó. Đang đối chiếu lại sổ và số dư.`
      : `Đã ghi giao dịch số ${transaction.sequence}. Đang tải lại sổ và số dư.`);

    const result = await reload(undefined, true);
    if (result === "loaded") {
      setSavedNotice(replayed
        ? "API xác nhận đây là giao dịch đã ghi trước đó; không tạo dòng trùng. Lịch sử và số dư đã được tải lại."
        : "Giao dịch đã được ghi. Lịch sử và số dư đã được tải lại.");
    } else {
      setSavedNotice(replayed
        ? "API xác nhận giao dịch đã tồn tại; chưa tải lại được lịch sử hoặc số dư. Hãy thử tải lại."
        : "Giao dịch đã được API xác nhận, nhưng chưa tải lại được lịch sử hoặc số dư. Hãy thử tải lại.");
    }
  };

  if (loading) {
    return (
      <section className="transaction-area" aria-busy="true">
        <div className="page-card loading-card">
          <p role="status">Đang tải sổ giao dịch và số dư…</p>
        </div>
      </section>
    );
  }

  if (notFound) {
    return (
      <section className="page-card empty-state transaction-access-state">
        <div className="empty-icon" aria-hidden="true">⌕</div>
        <h2>Không thể mở dữ liệu danh mục</h2>
        <p className="muted">{loadError}</p>
      </section>
    );
  }

  return (
    <section className="transaction-area" aria-label="Giao dịch và nắm giữ">
      {savedNotice && <div className="notice notice-success" role="status">{savedNotice}</div>}

      {loadError && (
        <div className="notice notice-error transaction-load-error" role="alert">
          <span>{loadError}</span>
          <button className="button button-quiet" type="button" onClick={() => void reload(undefined, false)}>
            Tải lại sổ
          </button>
        </div>
      )}

      <div className="transaction-section-heading">
        <div>
          <p className="eyebrow">SỔ GIAO DỊCH CHỈ THÊM</p>
          <h2>Giao dịch và nắm giữ</h2>
          <p className="muted">Giao dịch đã ghi được giữ nguyên. Mỗi lần mua, bán hoặc thay đổi tiền mặt sẽ được thêm vào sổ.</p>
        </div>
        <div className="transaction-heading-actions">
          <button className="button button-secondary" type="button" onClick={() => void reload(undefined, false)}>
            Tải lại
          </button>
          {!formOpen && (
            <button className="button button-primary" type="button" onClick={() => { setSavedNotice(null); setFormOpen(true); }}>
              ＋ Thêm giao dịch
            </button>
          )}
        </div>
      </div>

      {formOpen && (
        <TransactionForm
          csrfToken={csrfToken}
          onCancel={() => setFormOpen(false)}
          onSubmit={save}
          onAffectedIssue={setAffectedIssue}
          onCheckLedger={async () => (await reload(undefined, false)) === "loaded"}
        />
      )}

      <HoldingsPanel holdings={holdings} loadError={loadError} />
      <TransactionHistory
        transactions={transactions}
        confirmedTransactionCount={confirmedTransactionCount}
        holdings={holdings}
        loadError={loadError}
        affectedIssue={affectedIssue}
        onAdd={() => setFormOpen(true)}
      />
    </section>
  );
}

function HoldingsPanel({ holdings, loadError }: { holdings: Holdings | null; loadError: string | null }) {
  if (!holdings) {
    return (
      <section className="page-card transaction-panel">
        <div className="transaction-panel-heading">
          <div><p className="eyebrow">USD</p><h3>Số dư và nắm giữ</h3></div>
        </div>
        <p className="muted">{loadError ? "Chưa tải được dữ liệu nắm giữ. Tải lại để xác nhận số dư." : "Chưa có dữ liệu nắm giữ để hiển thị."}</p>
      </section>
    );
  }

  return (
    <section className="page-card transaction-panel">
      <div className="transaction-panel-heading">
        <div>
          <p className="eyebrow">USD · NGÀY CHỐT {holdings.as_of}</p>
          <h3>Số dư và nắm giữ</h3>
        </div>
        <span className="currency-pill">{holdings.currency}</span>
      </div>

      <div className="transaction-summary-grid">
        <div className="transaction-summary-card">
          <span className="summary-label">Tiền mặt</span>
          <strong>{formatMoney(holdings.cash)}</strong>
          <span className="summary-caption">Tại ngày chốt {holdings.as_of}</span>
        </div>
        <div className="transaction-summary-card">
          <span className="summary-label">Lãi/lỗ đã thực hiện</span>
          <strong className={holdings.realized_pnl.startsWith("-") ? "value-negative" : "value-positive"}>
            {formatSignedMoney(holdings.realized_pnl)}
          </strong>
          <span className="summary-caption">Tổng từ các giao dịch đã tính đến ngày chốt</span>
        </div>
      </div>

      <div className="transaction-subheading">
        <div><h4>Vị thế đang nắm giữ</h4><p className="muted">Số lượng, giá vốn bình quân và tổng giá vốn</p></div>
        <span className="summary-caption">Ngày chốt: {holdings.as_of}</span>
      </div>

      {holdings.positions.length === 0 ? (
        <div className="transaction-empty-inline">
          <strong>Chưa có cổ phần đang nắm giữ</strong>
          <span className="muted">Số dư tiền mặt vẫn được hiển thị ở trên.</span>
        </div>
      ) : (
        <div className="transaction-table-wrap">
          <table className="transaction-table holdings-table">
            <thead>
              <tr>
                <th scope="col">Mã</th>
                <th scope="col">Số lượng</th>
                <th scope="col">Giá vốn bình quân</th>
                <th scope="col">Tổng giá vốn</th>
                <th scope="col">Lãi/lỗ đã thực hiện</th>
              </tr>
            </thead>
            <tbody>
              {holdings.positions.map((position) => (
                <tr key={position.symbol}>
                  <th scope="row"><span className="asset-symbol">{position.symbol}</span></th>
                  <td>{formatQuantity(position.quantity)}</td>
                  <td>{formatMoney(position.average_cost)} / cổ phần</td>
                  <td>{formatMoney(position.cost_basis)}</td>
                  <td className={position.realized_pnl.startsWith("-") ? "value-negative" : "value-positive"}>
                    {formatSignedMoney(position.realized_pnl)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="transaction-data-caption">
        Giá trị lấy từ API kế toán. Sổ chỉ có giao dịch; bảng này không bao gồm định giá thị trường hoặc lãi/lỗ chưa thực hiện.
      </p>
    </section>
  );
}

function TransactionHistory({
  transactions,
  confirmedTransactionCount,
  holdings,
  loadError,
  affectedIssue,
  onAdd,
}: {
  transactions: Transaction[];
  confirmedTransactionCount: number | null;
  holdings: Holdings | null;
  loadError: string | null;
  affectedIssue: ApiErrorDetail | null;
  onAdd: () => void;
}) {
  return (
    <section className="page-card transaction-panel">
      <div className="transaction-panel-heading">
        <div>
          <p className="eyebrow">THEO NGÀY GIAO DỊCH VÀ THỨ TỰ GHI</p>
          <h3>Lịch sử giao dịch</h3>
        </div>
        <span className="transaction-count">{confirmedTransactionCount === null ? "Chưa xác nhận" : `${confirmedTransactionCount} giao dịch`}</span>
      </div>

      {affectedIssue && (
        <div className="notice notice-warning transaction-affected-notice" role="status">
          <strong>API báo ảnh hưởng tới sổ tại ngày {affectedIssue.trade_date ?? "không nêu ngày"}</strong>
          {affectedIssue.sequence !== null && affectedIssue.sequence !== undefined && (
            <p>Thứ tự giao dịch: #{affectedIssue.sequence}</p>
          )}
          {affectedIssue.transaction_id && <p>Mã giao dịch: {affectedIssue.transaction_id}</p>}
          {formatShortfall(affectedIssue) && <p>Còn thiếu: {formatShortfall(affectedIssue)}</p>}
          {affectedIssue.transaction_id || affectedIssue.sequence !== null && affectedIssue.sequence !== undefined
            ? <p>Dòng tương ứng trong lịch sử được đánh dấu bên dưới.</p>
            : <p>Lỗi phát sinh từ giao dịch đang nhập; API không chỉ ra dòng cũ nào.</p>}
        </div>
      )}

      {transactions.length === 0 ? (
        <div className="transaction-empty-inline history-empty">
          <strong>{loadError ? "Chưa xác nhận được lịch sử" : "Danh mục chưa có giao dịch"}</strong>
          <span className="muted">{loadError ? "Tải lại lịch sử trước khi tiếp tục để biết giao dịch nào đã được ghi." : "Nạp tiền hoặc ghi giao dịch đầu tiên để bắt đầu xem số dư và vị thế."}</span>
          {!loadError && <button className="button button-primary" type="button" onClick={onAdd}>Thêm giao dịch</button>}
        </div>
      ) : (
        <div className="transaction-table-wrap history-table-wrap">
          <table className="transaction-table history-table">
            <thead>
              <tr>
                <th scope="col">Ngày</th>
                <th scope="col">Thứ tự</th>
                <th scope="col">Loại</th>
                <th scope="col">Mã</th>
                <th scope="col">Số tiền hoặc chi tiết</th>
                <th scope="col">Phí</th>
                <th scope="col">Ghi chú</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((transaction) => {
                const afterCutoff = holdings && !isTransactionIncludedAtCutoff(transaction, holdings.as_of);
                const affected = transactionIssueMatches(transaction, affectedIssue);
                return (
                  <tr key={transaction.id} className={affected ? "transaction-row-affected" : undefined}>
                    <td>
                      <span>{transaction.trade_date}</span>
                      {afterCutoff && <small className="cutoff-indicator">Sau ngày chốt</small>}
                      {affected && <small className="affected-row-indicator">Bị ảnh hưởng</small>}
                    </td>
                    <td>#{transaction.sequence}</td>
                    <td><span className="transaction-type-tag">{transactionTypeLabels[transaction.type]}</span></td>
                    <td>{transaction.symbol ?? "—"}</td>
                    <td>{transactionAmountLabel(transaction)}</td>
                    <td>{formatMoney(transaction.fee)}</td>
                    <td>{describeTransaction(transaction)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="transaction-data-caption">
        Giao dịch xếp tăng dần theo ngày, sau đó theo thứ tự ghi. Mọi khoản tiền dùng USD; ngày giao dịch theo YYYY-MM-DD.
      </p>
    </section>
  );
}

interface TransactionFormProps {
  csrfToken: string | null;
  onCancel: () => void;
  onSubmit: (submission: TransactionSubmission) => Promise<void>;
  onAffectedIssue: (issue: ApiErrorDetail | null) => void;
  onCheckLedger: () => Promise<boolean>;
}

function TransactionForm({
  csrfToken,
  onCancel,
  onSubmit,
  onAffectedIssue,
  onCheckLedger,
}: TransactionFormProps) {
  const [draft, setDraft] = useState<TransactionDraft>(() => createEmptyTransactionDraft());
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [alert, setAlert] = useState<TransactionAlert | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string | null>(null);
  const [pendingAttempt, setPendingAttempt] = useState<TransactionSubmission | null>(null);
  const [saving, setSaving] = useState(false);
  const [checkingLedger, setCheckingLedger] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [keyConflict, setKeyConflict] = useState(false);
  const [ledgerReloaded, setLedgerReloaded] = useState(false);
  const [ledgerChecked, setLedgerChecked] = useState(false);
  const [assetQuery, setAssetQuery] = useState("");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetsLoading, setAssetsLoading] = useState(true);
  const [assetsError, setAssetsError] = useState<string | null>(null);
  const [assetRetry, setAssetRetry] = useState(0);
  const submissionInFlight = useRef(false);

  const todayNewYork = newYorkDateInputValue();
  const locked = saving || uncertain || keyConflict;
  const hasAssetField = draft.type === "buy" || draft.type === "sell" || draft.type === "dividend";
  const requiresAsset = draft.type === "buy" || draft.type === "sell";

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setAssetsLoading(true);
      setAssetsError(null);
      getAssets(assetQuery, controller.signal).then(
        (result) => {
          if (!controller.signal.aborted) setAssets(result.items);
        },
        (error: unknown) => {
          if (!controller.signal.aborted) {
            setAssetsError(messageWithRequestId(error, "Không tải được danh mục mã tài sản."));
          }
        },
      ).finally(() => {
        if (!controller.signal.aborted) setAssetsLoading(false);
      });
    }, assetQuery ? 220 : 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [assetQuery, assetRetry]);

  const setField = <K extends keyof TransactionDraft>(key: K, value: TransactionDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [key === "tradeDate" ? "trade_date" : key]: "" }));
    setAlert(null);
  };

  const changeType = (type: TransactionType) => {
    setDraft((current) => ({ ...current, type, symbol: "" }));
    setFieldErrors({});
    setAlert(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submissionInFlight.current || keyConflict) return;
    setFieldErrors({});
    setAlert(null);

    if (!csrfToken) {
      setAlert({
        kind: "error",
        title: "Chưa thể gửi giao dịch",
        message: "Phiên chưa sẵn sàng mã bảo vệ. Tải lại trang trước khi ghi giao dịch.",
        detailMessages: [],
      });
      return;
    }

    let attempt = pendingAttempt;
    if (!attempt) {
      const errors = validateTransactionDraft(draft, todayNewYork);
      if (Object.keys(errors).length > 0) {
        setFieldErrors(errors);
        focusFirstInvalid();
        return;
      }
      try {
        const key = idempotencyKey ?? createIdempotencyKey();
        if (!idempotencyKey) setIdempotencyKey(key);
        attempt = snapshotTransactionSubmission(key, buildTransactionPayload(draft));
        setPendingAttempt(attempt);
      } catch (error) {
        setAlert({
          kind: "error",
          title: "Chưa thể gửi giao dịch",
          message: messageWithRequestId(error, "Không tạo được mã gửi an toàn."),
          detailMessages: [],
        });
        return;
      }
    }

    submissionInFlight.current = true;
    setSaving(true);
    setUncertain(false);
    setLedgerReloaded(false);
    setLedgerChecked(false);
    try {
      await onSubmit(attempt);
    } catch (error) {
      const serverErrors = fieldErrorsFrom(error);
      if (Object.keys(serverErrors).length > 0) setFieldErrors(serverErrors);

      if (error instanceof ApiError && error.code === "idempotency_key_reused") {
        setPendingAttempt(null);
        setUncertain(false);
        setKeyConflict(true);
        setLedgerReloaded(false);
        setLedgerChecked(false);
        setAlert({
          kind: "error",
          title: "Khóa gửi lại đã gắn với nội dung khác",
          message: "Không gửi lại bằng khóa này. Tải lại sổ và xác nhận nội dung trước đó rồi mới bắt đầu yêu cầu mới với khóa khác.",
          detailMessages: error.details.map((detail) => detail.message),
        });
      } else if (error instanceof ApiError && (error.code === "insufficient_cash" || error.code === "insufficient_quantity")) {
        setPendingAttempt(null);
        setUncertain(false);
        const issue = error.details.find((detail) => Boolean(detail.field)) ?? error.details[0] ?? null;
        onAffectedIssue(issue);
        const detailMessages = error.details.map((detail) => detail.message);
        setAlert({
          kind: "error",
          title: "Giao dịch bị từ chối",
          message: error.message,
          detailMessages,
          issue,
        });
        if (Object.keys(serverErrors).length > 0) focusFirstInvalid();
      } else if (!(error instanceof ApiError) || error.status >= 500) {
        setUncertain(true);
        setAlert({
          kind: "warning",
          title: "Chưa xác nhận được kết quả",
          message: "Kết nối bị gián đoạn sau khi gửi. Có thể giao dịch đã được ghi; khóa và toàn bộ nội dung đang được giữ nguyên.",
          detailMessages: ["Tải lại lịch sử và số dư, sau đó gửi lại đúng yêu cầu đang giữ. API có thể trả giao dịch cũ thay vì tạo dòng trùng."],
        });
      } else {
        setPendingAttempt(null);
        setUncertain(false);
        if (error instanceof ApiError && error.status === 422) onAffectedIssue(null);
        setAlert({
          kind: "error",
          title: "Không lưu được giao dịch",
          message: messageWithRequestId(error, "Vui lòng kiểm tra thông tin và thử lại."),
          detailMessages: error.details.map((detail) => detail.message),
          issue: error instanceof ApiError ? error.details.find((detail) => detail.trade_date || detail.shortfall) ?? null : null,
        });
        if (Object.keys(serverErrors).length > 0) focusFirstInvalid();
      }
    } finally {
      submissionInFlight.current = false;
      setSaving(false);
    }
  };

  const checkLedger = async () => {
    setCheckingLedger(true);
    try {
      const loaded = await onCheckLedger();
      if (loaded) {
        setLedgerReloaded(true);
        setLedgerChecked(false);
        setAlert({
          kind: "warning",
          title: "Sổ đã được tải lại",
          message: keyConflict
            ? "Rà lịch sử vừa tải lại. Chỉ bắt đầu yêu cầu mới nếu giao dịch bạn định ghi chưa có trong sổ."
            : "Rà lịch sử vừa tải lại. Nếu tiếp tục, nút gửi sẽ dùng lại nguyên khóa và nội dung của lần gửi chưa rõ kết quả.",
          detailMessages: [],
        });
      } else {
        setAlert({
          kind: "warning",
          title: "Chưa tải được sổ",
          message: "Chưa thể xác nhận trạng thái trước đó. Hãy thử tải lại trước khi gửi tiếp.",
          detailMessages: [],
        });
      }
    } finally {
      setCheckingLedger(false);
    }
  };

  const startNewRequestAfterConflict = () => {
    if (!keyConflict || !ledgerReloaded || !ledgerChecked) return;
    setIdempotencyKey(null);
    setPendingAttempt(null);
    setKeyConflict(false);
    setLedgerReloaded(false);
    setLedgerChecked(false);
    setFieldErrors({});
    setAlert({
      kind: "warning",
      title: "Sẵn sàng cho yêu cầu mới",
      message: "Lần lưu tiếp theo sẽ dùng khóa mới. Kiểm tra lại nội dung để tránh ghi trùng giao dịch đã có trong sổ.",
      detailMessages: [],
    });
  };

  return (
    <form className="page-card transaction-form" onSubmit={handleSubmit} noValidate>
      <div className="transaction-form-heading">
        <div><p className="eyebrow">GHI MỘT GIAO DỊCH MỚI</p><h3>Thông tin giao dịch</h3></div>
        <span className="currency-pill">USD</span>
      </div>

      {alert && <TransactionAlertView alert={alert} />}

      {(uncertain || keyConflict) && ledgerReloaded && (
        <label className="transaction-acknowledgement">
          <input type="checkbox" checked={ledgerChecked} onChange={(event) => setLedgerChecked(event.target.checked)} />
          <span>{keyConflict
            ? "Tôi đã rà lịch sử vừa tải lại và xác nhận cần tạo một giao dịch mới riêng."
            : "Tôi đã rà lịch sử vừa tải lại; nếu tiếp tục, tôi sẽ gửi lại cùng khóa và đúng nội dung cũ."}</span>
        </label>
      )}

      <div className="transaction-form-grid">
        <label className="field" htmlFor="transaction-type">
          <span>Loại giao dịch <span className="required-mark">*</span></span>
          <select id="transaction-type" value={draft.type} onChange={(event) => changeType(event.target.value as TransactionType)} disabled={locked}>
            {Object.entries(transactionTypeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <span className="field-hint">Sau khi ghi, giao dịch được giữ nguyên trong sổ chỉ thêm.</span>
        </label>

        <FieldInput
          id="transaction-date"
          name="trade_date"
          label="Ngày giao dịch"
          value={draft.tradeDate}
          type="date"
          required
          error={fieldErrors.trade_date}
          disabled={locked}
          min={MIN_TRANSACTION_DATE}
          max={todayNewYork}
          onChange={(value) => setField("tradeDate", value)}
          hint={`Ngày YYYY-MM-DD; từ ${MIN_TRANSACTION_DATE} đến hôm nay theo giờ New York. Lệnh mua/bán chỉ nhận ngày phiên XNYS.`}
        />

        {hasAssetField && (
          <div className="field transaction-asset-field">
            <label htmlFor="transaction-asset-search">Mã tài sản {requiresAsset ? <span className="required-mark">*</span> : <span className="optional-mark">· tùy chọn</span>}</label>
            <input
              id="transaction-asset-search"
              type="search"
              value={assetQuery}
              disabled={locked}
              placeholder="Tìm theo mã hoặc tên"
              aria-label="Tìm mã tài sản"
              onChange={(event) => {
                setAssetQuery(event.target.value);
                setDraft((current) => ({ ...current, symbol: "" }));
                setFieldErrors((current) => ({ ...current, symbol: "" }));
              }}
            />
            <select
              id="transaction-asset"
              value={draft.symbol}
              disabled={locked || assetsLoading || Boolean(assetsError)}
              aria-invalid={Boolean(fieldErrors.symbol)}
              aria-describedby={fieldErrors.symbol ? "transaction-symbol-error" : "transaction-symbol-hint"}
              onChange={(event) => setField("symbol", event.target.value)}
            >
              <option value="">{assetsLoading ? "Đang tải mã tài sản…" : "Chọn mã tài sản…"}</option>
              {assets.map((asset) => (
                <option key={asset.symbol} value={asset.symbol}>{asset.symbol} · {asset.name}</option>
              ))}
            </select>
            {fieldErrors.symbol && <span className="field-error" id="transaction-symbol-error">{fieldErrors.symbol}</span>}
            {!fieldErrors.symbol && <span className="field-hint" id="transaction-symbol-hint">{draft.type === "dividend" ? "Có thể bỏ trống nếu cổ tức không gắn với một mã cụ thể." : "Chỉ chọn mã đang có trong danh mục tài sản."}</span>}
            {assetsLoading && <span className="field-hint" role="status">Đang tải danh mục mã…</span>}
            {assetsError && <span className="field-error" role="alert">{assetsError} <button className="text-button" type="button" onClick={() => setAssetRetry((count) => count + 1)}>Thử tải lại</button></span>}
            {!assetsLoading && !assetsError && assets.length === 0 && <span className="field-hint">Không tìm thấy mã. Kiểm tra từ khóa hoặc xóa nội dung tìm kiếm.</span>}
          </div>
        )}

        {draft.type === "buy" || draft.type === "sell" ? (
          <>
            <FieldInput
              id="transaction-quantity"
              name="quantity"
              label="Số lượng cổ phần"
              value={draft.quantity}
              required
              inputMode="decimal"
              placeholder="Ví dụ: 5"
              error={fieldErrors.quantity}
              disabled={locked}
              onChange={(value) => setField("quantity", value)}
              hint="Chuỗi số thập phân; phần nguyên tối đa 12 chữ số, tối đa 6 chữ số thập phân."
            />
            <FieldInput
              id="transaction-price"
              name="price"
              label="Đơn giá (USD/cổ phần)"
              value={draft.price}
              required
              inputMode="decimal"
              placeholder="Ví dụ: 100.00"
              error={fieldErrors.price}
              disabled={locked}
              onChange={(value) => setField("price", value)}
              hint="USD/cổ phần; phần nguyên tối đa 12 chữ số, tối đa 4 chữ số thập phân."
            />
            <FieldInput
              id="transaction-fee"
              name="fee"
              label="Phí mua/bán (USD)"
              value={draft.fee}
              inputMode="decimal"
              placeholder="Để trống nếu không có phí"
              error={fieldErrors.fee}
              disabled={locked}
              onChange={(value) => setField("fee", value)}
              hint="USD; phần nguyên tối đa 12 chữ số, tối đa 2 chữ số thập phân. Có thể để trống."
            />
          </>
        ) : (
          <FieldInput
            id="transaction-amount"
            name="amount"
            label={draft.type === "dividend" ? "Số tiền cổ tức (USD)" : draft.type === "fee" ? "Số tiền phí (USD)" : "Số tiền (USD)"}
            value={draft.amount}
            required
            inputMode="decimal"
            placeholder="Ví dụ: 1000.00"
            error={fieldErrors.amount}
            disabled={locked}
            onChange={(value) => setField("amount", value)}
            hint={draft.type === "withdrawal"
              ? "USD; tối đa 12 chữ số nguyên và 2 chữ số thập phân. Số tiền rút không được vượt tiền mặt tại ngày bị ảnh hưởng."
              : "USD; tối đa 12 chữ số nguyên và 2 chữ số thập phân."}
          />
        )}

        <FieldInput
          id="transaction-note"
          name="note"
          label="Ghi chú"
          value={draft.note}
          maxLength={255}
          error={fieldErrors.note}
          disabled={locked}
          onChange={(value) => setField("note", value)}
          hint="Tùy chọn, tối đa 255 ký tự."
        />
      </div>

      <div className="transaction-form-footer">
        <p className="form-note">Ngày và các số tiền/số lượng được gửi đúng định dạng hợp đồng API.</p>
        <div className="inline-actions">
          <button className="button button-quiet" type="button" onClick={onCancel} disabled={locked}>Hủy</button>
          <button
            className="button button-primary"
            type="submit"
            disabled={saving || (uncertain && !ledgerChecked) || keyConflict || (requiresAsset && (assetsLoading || Boolean(assetsError)))}
          >
            {saving ? "Đang lưu…" : uncertain ? (ledgerChecked ? "Gửi lại cùng yêu cầu" : "Tải lại sổ trước khi gửi lại") : "Lưu giao dịch"}
          </button>
        </div>
      </div>
      {(uncertain || keyConflict) && !ledgerReloaded && (
        <button className="button button-secondary transaction-ledger-check" type="button" onClick={() => void checkLedger()} disabled={checkingLedger}>
          {checkingLedger ? "Đang tải lại sổ…" : "Tải lại lịch sử và số dư trước khi gửi lại"}
        </button>
      )}
      {keyConflict && ledgerReloaded && (
        <button
          className="button button-secondary transaction-ledger-check"
          type="button"
          onClick={startNewRequestAfterConflict}
          disabled={!ledgerChecked}
        >
          Bắt đầu yêu cầu mới với khóa mới
        </button>
      )}
    </form>
  );
}

interface TransactionAlert {
  kind: "error" | "warning";
  title: string;
  message: string;
  detailMessages: string[];
  issue?: ApiErrorDetail | null;
}

function TransactionAlertView({ alert }: { alert: TransactionAlert }) {
  return (
    <div className={`notice ${alert.kind === "warning" ? "notice-warning" : "notice-error"} transaction-alert`} role="alert">
      <div>
        <strong>{alert.title}</strong>
        <p>{alert.message}</p>
        {alert.issue?.trade_date && <p><strong>Ngày phiên bị ảnh hưởng:</strong> {alert.issue.trade_date}</p>}
        {alert.issue?.sequence !== null && alert.issue?.sequence !== undefined && (
          <p><strong>Thứ tự giao dịch:</strong> #{alert.issue.sequence}</p>
        )}
        {alert.issue?.transaction_id && <p><strong>Mã giao dịch:</strong> {alert.issue.transaction_id}</p>}
        {alert.issue && formatShortfall(alert.issue) && (
          <p><strong>Còn thiếu:</strong> {formatShortfall(alert.issue)}</p>
        )}
        {alert.detailMessages.map((message, index) => <p key={`${index}-${message}`}>{message}</p>)}
      </div>
    </div>
  );
}

function FieldInput({
  id,
  name,
  label,
  value,
  type = "text",
  inputMode,
  placeholder,
  required = false,
  maxLength,
  min,
  max,
  error,
  disabled,
  hint,
  onChange,
}: {
  id: string;
  name: string;
  label: string;
  value: string;
  type?: "text" | "date";
  inputMode?: "decimal";
  placeholder?: string;
  required?: boolean;
  maxLength?: number;
  min?: string;
  max?: string;
  error?: string;
  disabled: boolean;
  hint?: string;
  onChange: (value: string) => void;
}) {
  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;
  return (
    <label className="field" htmlFor={id}>
      <span>{label}{required && <> <span className="required-mark">*</span></>}</span>
      <input
        id={id}
        name={name}
        type={type}
        inputMode={inputMode}
        placeholder={placeholder}
        value={value}
        required={required}
        maxLength={maxLength}
        min={min}
        max={max}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : hint ? hintId : undefined}
        onChange={(event) => onChange(event.target.value)}
      />
      {error && <span className="field-error" id={errorId}>{error}</span>}
      {!error && hint && <span className="field-hint" id={hintId}>{hint}</span>}
    </label>
  );
}
