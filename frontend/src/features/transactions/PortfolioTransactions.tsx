import { FormEvent, useEffect, useState } from "react";
import { ApiError, fieldErrorsFrom, messageWithRequestId } from "../../api/client";
import {
  createTransaction,
  getAllTransactions,
  getAssets,
  getHoldings,
} from "../../api/resources";
import type {
  Asset,
  Holdings,
  Transaction,
  TransactionCreate,
  TransactionType,
} from "../../api/types";
import { focusFirstInvalid } from "../shared/forms";
import {
  affectedDateFromMessages,
  buildTransactionPayload,
  createEmptyTransactionDraft,
  describeTransaction,
  formatMoney,
  formatQuantity,
  formatSignedMoney,
  isTransactionIncludedAtCutoff,
  sortTransactions,
  transactionAmountLabel,
  transactionTypeLabels,
  validateTransactionDraft,
  type TransactionDraft,
} from "./transaction-model";

interface PortfolioTransactionsProps {
  portfolioId: string;
  csrfToken: string | null;
  onTransactionSaved: () => void;
}

type TransactionLoadResult = "loaded" | "not-found" | "failed";

export function PortfolioTransactions({
  portfolioId,
  csrfToken,
  onTransactionSaved,
}: PortfolioTransactionsProps) {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [holdings, setHoldings] = useState<Holdings | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const reload = async (
    signal?: AbortSignal,
    showLoading = true,
  ): Promise<TransactionLoadResult> => {
    if (showLoading) setLoading(true);
    setLoadError(null);
    setNotFound(false);
    try {
      const [transactionItems, currentHoldings] = await Promise.all([
        getAllTransactions(portfolioId, signal),
        getHoldings(portfolioId, signal),
      ]);
      if (signal?.aborted) return "failed";
      setTransactions(sortTransactions(transactionItems));
      setHoldings(currentHoldings);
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

  const save = async (input: TransactionCreate) => {
    if (!csrfToken) {
      throw new Error("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trang trước khi ghi giao dịch.");
    }
    const created = await createTransaction(portfolioId, input, csrfToken);
    onTransactionSaved();
    setFormOpen(false);
    setSavedNotice(`Đã ghi giao dịch số ${created.sequence}. Đang tải lại sổ và số dư.`);

    const result = await reload(undefined, true);
    if (result === "loaded") {
      setSavedNotice("Giao dịch đã được ghi. Lịch sử và số dư đã được tải lại.");
    } else {
      setSavedNotice("Giao dịch đã được API xác nhận, nhưng chưa tải lại được lịch sử hoặc số dư. Hãy thử tải lại.");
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
          onCheckLedger={async () => (await reload(undefined, false)) === "loaded"}
        />
      )}

      <HoldingsPanel holdings={holdings} loadError={loadError} />
      <TransactionHistory transactions={transactions} holdings={holdings} loadError={loadError} onAdd={() => setFormOpen(true)} />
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
  holdings,
  loadError,
  onAdd,
}: {
  transactions: Transaction[];
  holdings: Holdings | null;
  loadError: string | null;
  onAdd: () => void;
}) {
  return (
    <section className="page-card transaction-panel">
      <div className="transaction-panel-heading">
        <div>
          <p className="eyebrow">THEO NGÀY GIAO DỊCH VÀ THỨ TỰ GHI</p>
          <h3>Lịch sử giao dịch</h3>
        </div>
        <span className="transaction-count">{transactions.length} giao dịch</span>
      </div>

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
                return (
                  <tr key={transaction.id}>
                    <td>
                      <span>{transaction.trade_date}</span>
                      {afterCutoff && <small className="cutoff-indicator">Sau ngày chốt</small>}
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
  onSubmit: (input: TransactionCreate) => Promise<void>;
  onCheckLedger: () => Promise<boolean>;
}

function TransactionForm({
  csrfToken,
  onCancel,
  onSubmit,
  onCheckLedger,
}: TransactionFormProps) {
  const [draft, setDraft] = useState<TransactionDraft>(() => createEmptyTransactionDraft());
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [alert, setAlert] = useState<TransactionAlert | null>(null);
  const [saving, setSaving] = useState(false);
  const [checkingLedger, setCheckingLedger] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [ledgerReloaded, setLedgerReloaded] = useState(false);
  const [ledgerChecked, setLedgerChecked] = useState(false);
  const [assetQuery, setAssetQuery] = useState("");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetsLoading, setAssetsLoading] = useState(true);
  const [assetsError, setAssetsError] = useState<string | null>(null);
  const [assetRetry, setAssetRetry] = useState(0);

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
    setFieldErrors({});
    setAlert(null);

    const errors = validateTransactionDraft(draft);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      focusFirstInvalid();
      return;
    }

    setSaving(true);
    setUncertain(false);
    setLedgerReloaded(false);
    setLedgerChecked(false);
    try {
      await onSubmit(buildTransactionPayload(draft));
    } catch (error) {
      const serverErrors = fieldErrorsFrom(error);
      if (Object.keys(serverErrors).length > 0) setFieldErrors(serverErrors);

      if (error instanceof ApiError && (error.code === "insufficient_cash" || error.code === "insufficient_quantity")) {
        const detailMessages = error.details.map((detail) => detail.message);
        const affectedDate = affectedDateFromMessages(detailMessages);
        if (error.details[0]?.field) {
          setFieldErrors((current) => ({ ...current, [error.details[0].field!]: error.details[0].message }));
        }
        setAlert({
          kind: "error",
          title: "Giao dịch bị từ chối",
          message: error.message,
          detailMessages,
          affectedDate,
        });
        if (Object.keys(serverErrors).length > 0) focusFirstInvalid();
      } else if (!(error instanceof ApiError) || error.status >= 500) {
        setUncertain(true);
        setAlert({
          kind: "warning",
          title: "Chưa xác nhận được kết quả",
          message: "Kết nối bị gián đoạn sau khi gửi. Giao dịch có thể đã được ghi.",
          detailMessages: ["Tải lại sổ giao dịch và số dư trước khi quyết định gửi lại."],
        });
      } else {
        setAlert({
          kind: "error",
          title: "Không lưu được giao dịch",
          message: messageWithRequestId(error, "Vui lòng kiểm tra thông tin và thử lại."),
          detailMessages: error.details.map((detail) => detail.message),
        });
        if (Object.keys(serverErrors).length > 0) focusFirstInvalid();
      }
    } finally {
      setSaving(false);
    }
  };

  const checkLedger = async () => {
    setCheckingLedger(true);
    try {
      const loaded = await onCheckLedger();
      if (loaded) {
        setLedgerReloaded(true);
        setAlert({
          kind: "warning",
          title: "Sổ đã được tải lại",
          message: "Kiểm tra lịch sử phía dưới để xác nhận giao dịch có xuất hiện hay chưa trước khi gửi lại.",
          detailMessages: [],
        });
      }
    } finally {
      setCheckingLedger(false);
    }
  };

  return (
    <form className="page-card transaction-form" onSubmit={handleSubmit} noValidate>
      <div className="transaction-form-heading">
        <div><p className="eyebrow">GHI MỘT GIAO DỊCH MỚI</p><h3>Thông tin giao dịch</h3></div>
        <span className="currency-pill">USD</span>
      </div>

      {alert && <TransactionAlertView alert={alert} />}

      {uncertain && ledgerReloaded && (
        <label className="transaction-acknowledgement">
          <input type="checkbox" checked={ledgerChecked} onChange={(event) => setLedgerChecked(event.target.checked)} />
          <span>Tôi đã kiểm tra lịch sử vừa tải lại và xác nhận giao dịch này chưa có trong sổ.</span>
        </label>
      )}

      <div className="transaction-form-grid">
        <label className="field" htmlFor="transaction-type">
          <span>Loại giao dịch <span className="required-mark">*</span></span>
          <select id="transaction-type" value={draft.type} onChange={(event) => changeType(event.target.value as TransactionType)} disabled={saving}>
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
          disabled={saving}
          onChange={(value) => setField("tradeDate", value)}
          hint="Ngày theo lịch phiên, định dạng YYYY-MM-DD."
        />

        {hasAssetField && (
          <div className="field transaction-asset-field">
            <label htmlFor="transaction-asset-search">Mã tài sản {requiresAsset ? <span className="required-mark">*</span> : <span className="optional-mark">· tùy chọn</span>}</label>
            <input
              id="transaction-asset-search"
              type="search"
              value={assetQuery}
              disabled={saving}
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
              disabled={saving || assetsLoading || Boolean(assetsError)}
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
              disabled={saving}
              onChange={(value) => setField("quantity", value)}
              hint="Nhập dạng số thập phân, ví dụ 5 hoặc 0.5."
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
              disabled={saving}
              onChange={(value) => setField("price", value)}
            />
            <FieldInput
              id="transaction-fee"
              name="fee"
              label="Phí mua/bán (USD)"
              value={draft.fee}
              inputMode="decimal"
              placeholder="Để trống nếu không có phí"
              error={fieldErrors.fee}
              disabled={saving}
              onChange={(value) => setField("fee", value)}
              hint="Gửi dưới dạng chuỗi thập phân; có thể để trống."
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
            disabled={saving}
            onChange={(value) => setField("amount", value)}
            hint={draft.type === "withdrawal" ? "Số tiền rút không được vượt tiền mặt tại ngày bị ảnh hưởng." : "Nhập số tiền dưới dạng chuỗi thập phân USD."}
          />
        )}

        <FieldInput
          id="transaction-note"
          name="note"
          label="Ghi chú"
          value={draft.note}
          maxLength={255}
          error={fieldErrors.note}
          disabled={saving}
          onChange={(value) => setField("note", value)}
          hint="Tùy chọn, tối đa 255 ký tự."
        />
      </div>

      <div className="transaction-form-footer">
        <p className="form-note">Ngày và các số tiền/số lượng được gửi đúng định dạng hợp đồng API.</p>
        <div className="inline-actions">
          <button className="button button-quiet" type="button" onClick={onCancel} disabled={saving}>Hủy</button>
          <button
            className="button button-primary"
            type="submit"
            disabled={saving || (uncertain && !ledgerChecked) || (requiresAsset && (assetsLoading || Boolean(assetsError)))}
          >
            {saving ? "Đang lưu…" : uncertain && !ledgerChecked ? "Kiểm tra sổ trước khi gửi lại" : "Lưu giao dịch"}
          </button>
        </div>
      </div>
      {uncertain && !ledgerReloaded && (
        <button className="button button-secondary transaction-ledger-check" type="button" onClick={() => void checkLedger()} disabled={checkingLedger}>
          {checkingLedger ? "Đang tải lại sổ…" : "Tải lại lịch sử và số dư trước khi gửi lại"}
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
  affectedDate?: string | null;
}

function TransactionAlertView({ alert }: { alert: TransactionAlert }) {
  return (
    <div className={`notice ${alert.kind === "warning" ? "notice-warning" : "notice-error"} transaction-alert`} role="alert">
      <div>
        <strong>{alert.title}</strong>
        <p>{alert.message}</p>
        {alert.affectedDate && <p><strong>Ngày đầu bị ảnh hưởng:</strong> {alert.affectedDate}</p>}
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
