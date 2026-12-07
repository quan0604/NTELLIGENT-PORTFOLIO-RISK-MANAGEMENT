import { FormEvent, useEffect, useRef, useState } from "react";
import { ApiError, messageWithRequestId, type ApiErrorDetail } from "../../api/client";
import { getAssets } from "../../api/resources";
import type { Asset, TransactionType } from "../../api/types";
import { focusFirstInvalid } from "../../features/shared/forms";
import {
  buildTransactionPayload,
  createIdempotencyKey,
  createEmptyTransactionDraft,
  formatShortfall,
  MIN_TRANSACTION_DATE,
  newYorkDateInputValue,
  snapshotTransactionSubmission,
  transactionTypeLabels,
  validateTransactionDraft,
  type TransactionDraft,
  type TransactionSubmission,
} from "../../features/transactions/transaction-model";
import { formFieldErrors, insufficientIssue } from "./errors";

/** Bốn loại giao dịch của lát L4. Chọn sàn nâng cao, cổ tức cổ phiếu và đổi ngoại tệ thuộc B1/T27. */
export const L4_TRANSACTION_TYPES: readonly TransactionType[] = ["deposit", "withdrawal", "buy", "sell"];

interface TransactionFormProps {
  csrfToken: string | null;
  onCancel: () => void;
  onSubmit: (submission: TransactionSubmission) => Promise<void>;
  onAffectedIssue: (issue: ApiErrorDetail | null) => void;
  onCheckLedger: () => Promise<boolean>;
}

interface FormAlert {
  kind: "error" | "warning";
  title: string;
  message: string;
  detailMessages: string[];
  issue?: ApiErrorDetail | null;
}

export function TransactionForm({ csrfToken, onCancel, onSubmit, onAffectedIssue, onCheckLedger }: TransactionFormProps) {
  const [draft, setDraft] = useState<TransactionDraft>(() => createEmptyTransactionDraft());
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [alert, setAlert] = useState<FormAlert | null>(null);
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
  const [assetsLoading, setAssetsLoading] = useState(false);
  const [assetsError, setAssetsError] = useState<string | null>(null);
  const [assetRetry, setAssetRetry] = useState(0);
  const submissionInFlight = useRef(false);

  const todayNewYork = newYorkDateInputValue();
  const locked = saving || uncertain || keyConflict;
  const requiresAsset = draft.type === "buy" || draft.type === "sell";

  // Danh mục mã tài sản dùng chung với v1; chỉ tải khi cần chọn mã cho lệnh mua/bán.
  useEffect(() => {
    if (!requiresAsset) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setAssetsLoading(true);
      setAssetsError(null);
      getAssets(assetQuery, controller.signal)
        .then(
          (result) => {
            if (!controller.signal.aborted) setAssets(result.items);
          },
          (error: unknown) => {
            if (!controller.signal.aborted) setAssetsError(messageWithRequestId(error, "Không tải được danh mục mã tài sản."));
          },
        )
        .finally(() => {
          if (!controller.signal.aborted) setAssetsLoading(false);
        });
    }, assetQuery ? 220 : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [assetQuery, assetRetry, requiresAsset]);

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
      const serverErrors = formFieldErrors(error);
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
      } else if (insufficientIssue(error)) {
        const issue = insufficientIssue(error)!;
        setPendingAttempt(null);
        setUncertain(false);
        onAffectedIssue(issue.detail);
        setAlert({
          kind: "error",
          title: "Giao dịch bị từ chối",
          message: issue.message,
          detailMessages: error instanceof ApiError ? error.details.map((detail) => detail.message) : [],
          issue: issue.detail,
        });
        focusFirstInvalid();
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

  const submitDisabled =
    saving ||
    (uncertain && !ledgerChecked) ||
    keyConflict ||
    (requiresAsset && (assetsLoading || Boolean(assetsError)));
  const submitLabel = saving
    ? "Đang lưu…"
    : uncertain
      ? ledgerChecked
        ? "Gửi lại cùng yêu cầu"
        : "Tải lại sổ trước khi gửi lại"
      : "Lưu giao dịch";

  return (
    <form className="v2-card v2-tx-form" onSubmit={handleSubmit} noValidate>
      <div className="v2-tx-form-head">
        <p className="v2-eyebrow">GHI MỘT GIAO DỊCH MỚI</p>
        <h2>Thông tin giao dịch</h2>
      </div>

      {alert ? <FormAlertView alert={alert} /> : null}

      {(uncertain || keyConflict) && ledgerReloaded ? (
        <label className="v2-tx-ack">
          <input type="checkbox" checked={ledgerChecked} onChange={(event) => setLedgerChecked(event.target.checked)} />
          <span>
            {keyConflict
              ? "Tôi đã rà lịch sử vừa tải lại và xác nhận cần tạo một giao dịch mới riêng."
              : "Tôi đã rà lịch sử vừa tải lại; nếu tiếp tục, tôi sẽ gửi lại cùng khóa và đúng nội dung cũ."}
          </span>
        </label>
      ) : null}

      <div className="v2-tx-form-grid">
        <label className="v2-field" htmlFor="transaction-type">
          <span className="v2-label">Loại giao dịch <span className="v2-req" aria-hidden="true">*</span></span>
          <select
            id="transaction-type"
            className="v2-input"
            value={draft.type}
            onChange={(event) => changeType(event.target.value as TransactionType)}
            disabled={locked}
          >
            {L4_TRANSACTION_TYPES.map((value) => (
              <option key={value} value={value}>{transactionTypeLabels[value]}</option>
            ))}
          </select>
          <span className="v2-field-help">Sau khi ghi, giao dịch được giữ nguyên trong sổ chỉ thêm.</span>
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

        {requiresAsset ? (
          <div className="v2-field v2-tx-asset-field">
            <label className="v2-label" htmlFor="transaction-asset-search">
              Mã tài sản <span className="v2-req" aria-hidden="true">*</span>
            </label>
            <input
              id="transaction-asset-search"
              type="search"
              className="v2-input"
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
              className="v2-input"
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
            {fieldErrors.symbol ? (
              <span className="v2-field-error" id="transaction-symbol-error" role="alert">{fieldErrors.symbol}</span>
            ) : (
              <span className="v2-field-help" id="transaction-symbol-hint">Chỉ chọn mã đang có trong danh mục tài sản.</span>
            )}
            {assetsLoading ? <span className="v2-field-help" role="status">Đang tải danh mục mã…</span> : null}
            {assetsError ? (
              <span className="v2-field-error" role="alert">
                {assetsError}{" "}
                <button className="v2-link-button" type="button" onClick={() => setAssetRetry((count) => count + 1)}>Thử tải lại</button>
              </span>
            ) : null}
            {!assetsLoading && !assetsError && assets.length === 0 ? (
              <span className="v2-field-help">Không tìm thấy mã. Kiểm tra từ khóa hoặc xóa nội dung tìm kiếm.</span>
            ) : null}
          </div>
        ) : null}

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
            label="Số tiền (USD)"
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

      <div className="v2-tx-form-footer">
        <p className="v2-muted">Ngày và các số tiền/số lượng được gửi đúng định dạng hợp đồng API.</p>
        <div className="v2-tx-inline-actions">
          <button className="v2-button v2-button-quiet" type="button" onClick={onCancel} disabled={locked}>Hủy</button>
          <button className="v2-button" type="submit" disabled={submitDisabled}>{submitLabel}</button>
        </div>
      </div>

      {(uncertain || keyConflict) && !ledgerReloaded ? (
        <button className="v2-button v2-button-quiet v2-tx-ledger-check" type="button" onClick={() => void checkLedger()} disabled={checkingLedger}>
          {checkingLedger ? "Đang tải lại sổ…" : "Tải lại lịch sử và số dư trước khi gửi lại"}
        </button>
      ) : null}
      {keyConflict && ledgerReloaded ? (
        <button
          className="v2-button v2-button-quiet v2-tx-ledger-check"
          type="button"
          onClick={startNewRequestAfterConflict}
          disabled={!ledgerChecked}
        >
          Bắt đầu yêu cầu mới với khóa mới
        </button>
      ) : null}
    </form>
  );
}

function FormAlertView({ alert }: { alert: FormAlert }) {
  return (
    <div className={`v2-notice ${alert.kind === "warning" ? "v2-notice-warn" : "v2-notice-error"}`} role="alert">
      <strong>{alert.title}</strong>
      <p>{alert.message}</p>
      {alert.issue?.trade_date ? <p><strong>Ngày phiên bị ảnh hưởng:</strong> {alert.issue.trade_date}</p> : null}
      {alert.issue?.sequence !== null && alert.issue?.sequence !== undefined ? (
        <p><strong>Thứ tự giao dịch:</strong> #{alert.issue.sequence}</p>
      ) : null}
      {alert.issue?.transaction_id ? <p><strong>Mã giao dịch:</strong> {alert.issue.transaction_id}</p> : null}
      {alert.issue && formatShortfall(alert.issue) ? <p><strong>Còn thiếu:</strong> {formatShortfall(alert.issue)}</p> : null}
      {alert.detailMessages.map((message, index) => <p key={`${index}-${message}`}>{message}</p>)}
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
    <label className="v2-field" htmlFor={id}>
      <span className="v2-label">
        {label}
        {required ? <> <span className="v2-req" aria-hidden="true">*</span></> : null}
      </span>
      <input
        id={id}
        name={name}
        className="v2-input"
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
      {error ? (
        <span className="v2-field-error" id={errorId} role="alert">{error}</span>
      ) : hint ? (
        <span className="v2-field-help" id={hintId}>{hint}</span>
      ) : null}
    </label>
  );
}
