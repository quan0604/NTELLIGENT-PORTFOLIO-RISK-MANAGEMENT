import { FormEvent, useEffect, useRef, useState } from "react";
import { ApiError, messageWithRequestId, type ApiErrorDetail } from "../../api/client";
import {
  getAssets,
  getExchangeSessions,
  getExchanges,
  getFeeSchedules,
  getFxRateRange,
} from "../../api/resources";
import type { Asset, Currency, Exchange, ExchangeSession, FeeSchedule, TransactionType } from "../../api/types";
import { focusFirstInvalid } from "../../features/shared/forms";
import {
  buildTransactionPayload,
  createIdempotencyKey,
  createEmptyTransactionDraft,
  formatMoney,
  formatShortfall,
  MIN_TRANSACTION_DATE,
  newYorkDateInputValue,
  snapshotTransactionSubmission,
  transactionTypeLabels,
  validateTransactionDraft,
  type TransactionDraft,
  type TransactionSubmission,
} from "../../features/transactions/transaction-model";
import { assetsForExchange, compactDecimal, fxTargetAmount, latestRateOnOrBefore, previewFees, rateReferenceText, selectFeeSchedule } from "./markets";
import { formFieldErrors, insufficientIssue } from "./errors";

/** Các loại giao dịch của B1/T27. */
export const TRANSACTION_TYPES: readonly TransactionType[] = [
  "deposit", "withdrawal", "buy", "sell", "dividend", "stock_dividend", "fx_exchange", "fee",
];

interface TransactionFormProps {
  portfolioCurrency: Currency;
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

export function TransactionForm({ portfolioCurrency, csrfToken, onCancel, onSubmit, onAffectedIssue, onCheckLedger }: TransactionFormProps) {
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
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [exchangesError, setExchangesError] = useState<string | null>(null);
  const [schedules, setSchedules] = useState<FeeSchedule[]>([]);
  const [sessions, setSessions] = useState<ExchangeSession[]>([]);
  const [fxRates, setFxRates] = useState<{ base: string; quote: string; rate_date: string; rate: string }[]>([]);
  const submissionInFlight = useRef(false);
  const suggestedRateDate = useRef<string | null>(null);

  const todayNewYork = newYorkDateInputValue();
  const locked = saving || uncertain || keyConflict;
  const requiresAsset = draft.type === "buy" || draft.type === "sell" || draft.type === "stock_dividend";
  const isFx = draft.type === "fx_exchange";
  const selectedAsset = assets.find((asset) => (asset.id ?? asset.symbol) === (draft.assetId || draft.symbol));
  const exchangeAssets = assetsForExchange(assets, draft.exchange);
  const schedule = selectFeeSchedule(schedules, draft.exchange, draft.tradeDate);
  const feePreview = draft.type === "buy" || draft.type === "sell"
    ? previewFees({
        side: draft.type,
        quantity: draft.quantity,
        price: draft.price,
        currency: selectedAsset?.currency ?? portfolioCurrency,
        schedule,
      })
    : null;
  const sessionKnown = draft.exchange !== "" && sessions.length > 0;
  const sessionMissing = sessionKnown && !sessions.some((session) => session.session_date === draft.tradeDate);
  const fxReference = isFx ? latestRateOnOrBefore(fxRates, draft.tradeDate) : null;
  const fxPreview = isFx ? fxTargetAmount(draft.amount, draft.fxFrom, draft.fxTo, draft.fxRate) : null;
  const fxDebit = isFx && /^\d+(?:\.\d+)?$/.test(draft.amount)
    ? (Number(draft.amount) + (draft.fee === "" ? 0 : Number(draft.fee) || 0)).toFixed(draft.fxFrom === "VND" ? 0 : 2)
    : null;

  useEffect(() => {
    const controller = new AbortController();
    getExchanges(controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setExchanges(result.items);
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setExchangesError(messageWithRequestId(error, "Không tải được danh sách sàn."));
      },
    );
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (draft.exchange === "") {
      setSchedules([]);
      return;
    }
    const controller = new AbortController();
    getFeeSchedules(draft.exchange, controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setSchedules(result.items);
      },
      () => {
        if (!controller.signal.aborted) setSchedules([]);
      },
    );
    return () => controller.abort();
  }, [draft.exchange]);

  useEffect(() => {
    if (draft.exchange === "" || !requiresAsset) {
      setSessions([]);
      return;
    }
    const controller = new AbortController();
    const to = new Date(`${draft.tradeDate}T00:00:00Z`);
    if (Number.isNaN(to.getTime())) return;
    const from = new Date(to);
    from.setUTCDate(from.getUTCDate() - 180);
    getExchangeSessions(draft.exchange, { from: from.toISOString().slice(0, 10), to: to.toISOString().slice(0, 10) }, controller.signal).then(
      (result) => {
        if (!controller.signal.aborted) setSessions(result.items);
      },
      () => {
        if (!controller.signal.aborted) setSessions([]);
      },
    );
    return () => controller.abort();
  }, [draft.exchange, draft.tradeDate, requiresAsset]);

  useEffect(() => {
    if (!isFx) {
      setFxRates([]);
      return;
    }
    const controller = new AbortController();
    const to = new Date(`${draft.tradeDate}T00:00:00Z`);
    if (Number.isNaN(to.getTime())) return;
    const from = new Date(to);
    from.setUTCDate(from.getUTCDate() - 10);
    getFxRateRange({ base: "USD", quote: "VND", from: from.toISOString().slice(0, 10), to: to.toISOString().slice(0, 10) }, controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setFxRates(result.items);
        const latest = latestRateOnOrBefore(result.items, draft.tradeDate);
        if (latest && suggestedRateDate.current !== draft.tradeDate) {
          suggestedRateDate.current = draft.tradeDate;
          setDraft((current) => (current.fxRate === "" ? { ...current, fxRate: compactDecimal(latest.rate) } : current));
        }
      },
      () => {
        if (!controller.signal.aborted) setFxRates([]);
      },
    );
    return () => controller.abort();
  }, [draft.tradeDate, isFx]);

  // Danh mục mã tài sản dùng chung với v1; chỉ tải khi cần chọn mã cho lệnh tài sản.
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

  const fieldKeyOf = (key: keyof TransactionDraft): string =>
    key === "tradeDate" ? "trade_date"
      : key === "assetId" ? "symbol"
        : key === "fxRate" ? "fx_rate"
          : key === "fxTo" ? "fx_to"
            : key;

  const setField = <K extends keyof TransactionDraft>(key: K, value: TransactionDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [fieldKeyOf(key)]: "" }));
    setAlert(null);
  };

  const changeType = (type: TransactionType) => {
    setDraft((current) => ({
      ...current,
      type,
      assetId: "",
      symbol: "",
      amount: "",
      quantity: "",
      price: "",
      fee: "",
      fxRate: "",
    }));
    setFieldErrors({});
    setAlert(null);
  };

  const changeExchange = (exchange: string) => {
    setDraft((current) => ({ ...current, exchange, assetId: "", symbol: "" }));
    setFieldErrors((current) => ({ ...current, exchange: "", symbol: "" }));
    setAlert(null);
  };

  const changeAsset = (value: string) => {
    const asset = assets.find((item) => (item.id ?? item.symbol) === value);
    setDraft((current) => ({
      ...current,
      assetId: asset?.id ?? "",
      symbol: asset?.symbol ?? "",
    }));
    setFieldErrors((current) => ({ ...current, symbol: "" }));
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
      const errors = validateTransactionDraft(draft, todayNewYork, portfolioCurrency, true);
      if (Object.keys(errors).length > 0) {
        setFieldErrors(errors);
        focusFirstInvalid();
        return;
      }
      try {
        const key = idempotencyKey ?? createIdempotencyKey();
        if (!idempotencyKey) setIdempotencyKey(key);
        attempt = snapshotTransactionSubmission(key, buildTransactionPayload(draft, portfolioCurrency, selectedAsset?.currency ?? portfolioCurrency));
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
            {TRANSACTION_TYPES.map((value) => (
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
          <>
            <label className="v2-field" htmlFor="transaction-exchange">
              <span className="v2-label">Sàn giao dịch <span className="v2-req" aria-hidden="true">*</span></span>
              <select
                id="transaction-exchange"
                className="v2-input"
                value={draft.exchange}
                disabled={locked}
                aria-invalid={Boolean(fieldErrors.exchange)}
                aria-describedby={fieldErrors.exchange ? "transaction-exchange-error" : undefined}
                onChange={(event) => changeExchange(event.currentTarget.value)}
              >
                <option value="">{exchanges.length === 0 ? "Đang tải sàn…" : "Chọn sàn…"}</option>
                {exchanges.map((exchange) => (
                  <option key={exchange.mic} value={exchange.mic}>
                    {exchange.mic} · {exchange.name} ({exchange.currency})
                  </option>
                ))}
              </select>
              {fieldErrors.exchange ? (
                <span className="v2-field-error" id="transaction-exchange-error" role="alert">{fieldErrors.exchange}</span>
              ) : (
                <span className="v2-field-help">Chọn sàn trước; danh sách mã bên dưới lọc theo sàn.</span>
              )}
              {exchangesError ? <span className="v2-field-error" role="alert">{exchangesError}</span> : null}
            </label>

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
                  changeAsset("");
                }}
              />
              <select
                id="transaction-asset"
                className="v2-input"
                value={draft.assetId || draft.symbol}
                disabled={locked || draft.exchange === "" || assetsLoading || Boolean(assetsError)}
                aria-invalid={Boolean(fieldErrors.symbol)}
                aria-describedby={fieldErrors.symbol ? "transaction-symbol-error" : "transaction-symbol-hint"}
                onChange={(event) => changeAsset(event.currentTarget.value)}
              >
                <option value="">{assetsLoading ? "Đang tải mã tài sản…" : "Chọn mã tài sản…"}</option>
                {exchangeAssets.map((asset) => (
                  <option key={asset.id ?? `${asset.symbol}:${asset.exchange}`} value={asset.id ?? asset.symbol}>
                    {asset.symbol} · {asset.name} · {asset.currency}
                  </option>
                ))}
              </select>
              {fieldErrors.symbol ? (
                <span className="v2-field-error" id="transaction-symbol-error" role="alert">{fieldErrors.symbol}</span>
              ) : (
                <span className="v2-field-help" id="transaction-symbol-hint">Chỉ chọn mã thuộc sàn đã chọn.</span>
              )}
              {assetsLoading ? <span className="v2-field-help" role="status">Đang tải danh mục mã…</span> : null}
              {assetsError ? (
                <span className="v2-field-error" role="alert">
                  {assetsError}{" "}
                  <button className="v2-link-button" type="button" onClick={() => setAssetRetry((count) => count + 1)}>Thử tải lại</button>
                </span>
              ) : null}
              {!assetsLoading && !assetsError && draft.exchange !== "" && exchangeAssets.length === 0 ? (
                <span className="v2-field-help">Sàn này chưa có mã phù hợp. Chọn sàn khác hoặc xóa từ khóa tìm kiếm.</span>
              ) : null}
              {selectedAsset ? (
                <span className="v2-field-help">
                  Sàn {selectedAsset.exchange} · tiền niêm yết {selectedAsset.currency}
                  {selectedAsset.id ? "" : " · API chưa trả asset_id cho mã này"}
                </span>
              ) : null}
            </div>

            {sessionMissing ? (
              <p className="v2-notice v2-notice-warn" role="status">
                Ngày {draft.tradeDate} không phải phiên của sàn {draft.exchange}. Kiểm tra lại ngày giao dịch.
              </p>
            ) : null}
          </>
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
              label={`Đơn giá (${selectedAsset?.currency ?? portfolioCurrency}/cổ phần)`}
              value={draft.price}
              required
              inputMode="decimal"
              placeholder="Ví dụ: 100.00"
              error={fieldErrors.price}
              disabled={locked}
              onChange={(value) => setField("price", value)}
              hint="Phần nguyên tối đa 12 chữ số, tối đa 4 chữ số thập phân."
            />
            <FieldInput
              id="transaction-fee"
              name="fee"
              label={`Phí mua/bán (${selectedAsset?.currency ?? portfolioCurrency})`}
              value={draft.fee}
              inputMode="decimal"
              placeholder="Để trống để máy chủ tính theo biểu phí"
              error={fieldErrors.fee}
              disabled={locked}
              onChange={(value) => setField("fee", value)}
              hint="Tối đa 12 chữ số nguyên; VND không có số lẻ, USD tối đa 2 chữ số."
            />
            {feePreview ? (
              feePreview.status === "ok" ? (
                <p className="v2-field-help" role="status">
                  Phí dự kiến {formatMoney(feePreview.fee ?? "0", feePreview.currency)}
                  {draft.type === "sell" ? ` · Thuế bán dự kiến ${formatMoney(feePreview.tax ?? "0", feePreview.currency)}` : ""}
                  {" "}· theo biểu phí {schedule?.broker_code ?? ""} hiệu lực {schedule?.effective_from ?? ""}.
                </p>
              ) : (
                <p className={feePreview.status === "missing_schedule" ? "v2-field-error" : "v2-field-help"} role="status">
                  {feePreview.message}
                </p>
              )
            ) : null}
          </>
        ) : draft.type === "stock_dividend" ? (
          <FieldInput
            id="transaction-quantity"
            name="quantity"
            label="Số cổ phiếu thưởng"
            value={draft.quantity}
            required
            inputMode="decimal"
            placeholder="Ví dụ: 250"
            error={fieldErrors.quantity}
            disabled={locked}
            onChange={(value) => setField("quantity", value)}
            hint="Số lượng nhận thêm; giá vốn tổng không đổi, không tạo dòng tiền."
          />
        ) : draft.type === "fx_exchange" ? (
          <>
            <label className="v2-field" htmlFor="transaction-fx-from">
              <span className="v2-label">Tiền nguồn <span className="v2-req" aria-hidden="true">*</span></span>
              <select
                id="transaction-fx-from"
                className="v2-input"
                value={draft.fxFrom}
                disabled={locked}
                onChange={(event) => {
                  const fxFrom = event.currentTarget.value as Currency;
                  setDraft((current) => ({
                    ...current,
                    fxFrom,
                    fxTo: current.fxTo === fxFrom ? (fxFrom === "USD" ? "VND" : "USD") : current.fxTo,
                  }));
                }}
              >
                <option value="VND">VND</option>
                <option value="USD">USD</option>
              </select>
            </label>
            <label className="v2-field" htmlFor="transaction-fx-to">
              <span className="v2-label">Tiền đích <span className="v2-req" aria-hidden="true">*</span></span>
              <select
                id="transaction-fx-to"
                className="v2-input"
                value={draft.fxTo}
                disabled={locked}
                aria-invalid={Boolean(fieldErrors.fx_to)}
                aria-describedby={fieldErrors.fx_to ? "transaction-fx-to-error" : undefined}
                onChange={(event) => {
                  const fxTo = event.currentTarget.value as Currency;
                  setDraft((current) => ({
                    ...current,
                    fxTo,
                    fxFrom: current.fxFrom === fxTo ? (fxTo === "USD" ? "VND" : "USD") : current.fxFrom,
                  }));
                }}
              >
                <option value="USD">USD</option>
                <option value="VND">VND</option>
              </select>
              {fieldErrors.fx_to ? (
                <span className="v2-field-error" id="transaction-fx-to-error" role="alert">{fieldErrors.fx_to}</span>
              ) : null}
            </label>
            <FieldInput
              id="transaction-amount"
              name="amount"
              label={`Số tiền nguồn (${draft.fxFrom})`}
              value={draft.amount}
              required
              inputMode="decimal"
              placeholder={draft.fxFrom === "VND" ? "Ví dụ: 25400000" : "Ví dụ: 1000.00"}
              error={fieldErrors.amount}
              disabled={locked}
              onChange={(value) => setField("amount", value)}
              hint={draft.fxFrom === "VND" ? "VND: số nguyên, không có chữ số lẻ." : "USD: tối đa 2 chữ số lẻ."}
            />
            <FieldInput
              id="transaction-fee"
              name="fee"
              label={`Phí đổi (${draft.fxFrom})`}
              value={draft.fee}
              inputMode="decimal"
              placeholder={draft.fxFrom === "VND" ? "Ví dụ: 0" : "Ví dụ: 0.00"}
              error={fieldErrors.fee}
              disabled={locked}
              onChange={(value) => setField("fee", value)}
              hint={`Phí tính theo tiền nguồn ${draft.fxFrom}; cộng vào số tiền nguồn bị ghi nợ.`}
            />
            <FieldInput
              id="transaction-fx-rate"
              name="fx_rate"
              label="Tỷ giá VND cho 1 USD"
              value={draft.fxRate}
              required
              inputMode="decimal"
              placeholder="Ví dụ: 25400"
              error={fieldErrors.fx_rate}
              disabled={locked}
              onChange={(value) => setField("fxRate", value)}
              hint="Dương, tối đa 8 chữ số thập phân. VND→USD chia; USD→VND nhân."
            />
            {fxReference ? (
              <p className="v2-field-help" role="status">
                Tỷ giá tham chiếu: {rateReferenceText(fxReference) ?? "—"}.
              </p>
            ) : (
              <p className="v2-field-help" role="status">
                Không có tỷ giá tham chiếu trong 5 ngày trước ngày giao dịch.
              </p>
            )}
            {fxPreview !== null && fxDebit !== null ? (
              <p className="v2-field-help" role="status">
                Ghi nợ {formatMoney(fxDebit, draft.fxFrom)} (gồm phí); nhận khoảng {formatMoney(fxPreview, draft.fxTo)}.
                Số tiền đích cuối cùng do API trả trong `fx_to_amount`.
              </p>
            ) : null}
          </>
        ) : (
          <FieldInput
            id="transaction-amount"
            name="amount"
            label={`Số tiền (${portfolioCurrency})`}
            value={draft.amount}
            required
            inputMode="decimal"
            placeholder={portfolioCurrency === "VND" ? "Ví dụ: 100000000" : "Ví dụ: 1000.00"}
            error={fieldErrors.amount}
            disabled={locked}
            onChange={(value) => setField("amount", value)}
            hint={draft.type === "withdrawal"
              ? `${portfolioCurrency}: tối đa 12 chữ số nguyên; số tiền rút không được vượt tiền mặt tại ngày bị ảnh hưởng.`
              : `${portfolioCurrency}: tối đa 12 chữ số nguyên${portfolioCurrency === "USD" ? " và 2 chữ số thập phân" : ", không có chữ số lẻ"}.`}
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
