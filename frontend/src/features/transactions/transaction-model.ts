import type { Currency, Transaction, TransactionInput, TransactionType } from "../../api/types";
import type { ApiErrorDetail } from "../../api/client";

export const MIN_TRANSACTION_DATE = "2015-01-01";

export interface TransactionSubmission {
  idempotencyKey: string;
  payload: TransactionInput;
}

export interface TransactionDraft {
  type: TransactionType;
  tradeDate: string;
  exchange: string;
  assetId: string;
  symbol: string;
  amount: string;
  quantity: string;
  price: string;
  fee: string;
  fxFrom: Currency;
  fxTo: Currency;
  fxRate: string;
  note: string;
}

export const transactionTypeLabels: Record<TransactionType, string> = {
  deposit: "Nạp tiền",
  withdrawal: "Rút tiền",
  buy: "Mua",
  sell: "Bán",
  fee: "Phí riêng",
  dividend: "Cổ tức tiền mặt",
  stock_dividend: "Cổ tức cổ phiếu",
  fx_exchange: "Đổi ngoại tệ",
};

export function currencyDecimals(currency: Currency): number {
  return currency === "VND" ? 0 : 2;
}

export function newYorkDateInputValue(now = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find((item) => item.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}-${part("day")}`;
}

export function createEmptyTransactionDraft(now = new Date()): TransactionDraft {
  return {
    type: "deposit",
    tradeDate: newYorkDateInputValue(now),
    exchange: "",
    assetId: "",
    symbol: "",
    amount: "",
    quantity: "",
    price: "",
    fee: "",
    fxFrom: "VND",
    fxTo: "USD",
    fxRate: "",
    note: "",
  };
}

export function isDecimalString(value: string, maxFractionDigits = 12): boolean {
  const pattern = new RegExp(`^\\d{1,12}(?:\\.\\d{1,${maxFractionDigits}})?$`);
  return pattern.test(value);
}

export function isPositiveDecimalString(value: string, maxFractionDigits = 12): boolean {
  return isDecimalString(value, maxFractionDigits) && /[1-9]/.test(value);
}

export function isNonNegativeDecimalString(value: string, maxFractionDigits = 12): boolean {
  return isDecimalString(value, maxFractionDigits);
}

export function isIsoDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
  );
}

function decimalError(
  value: string,
  label: string,
  maxFractionDigits: number,
  positive: boolean,
): string | null {
  if (!value) return `${label} là bắt buộc.`;
  if (!/^\d+(?:\.\d+)?$/.test(value)) return `${label} phải là chuỗi số thập phân hợp lệ.`;
  const [integer, fraction] = value.split(".");
  if (integer.length > 12) return `${label}: phần nguyên tối đa 12 chữ số.`;
  if ((fraction?.length ?? 0) > maxFractionDigits) {
    return `${label} tối đa ${maxFractionDigits} chữ số sau dấu thập phân.`;
  }
  if (positive && !/[1-9]/.test(value)) return `${label} phải lớn hơn 0.`;
  return null;
}

export function validateTransactionDraft(
  draft: TransactionDraft,
  todayNewYork = newYorkDateInputValue(),
  portfolioCurrency: Currency = "USD",
  requireExchange = false,
): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!isIsoDate(draft.tradeDate)) {
    errors.trade_date = "Chọn ngày giao dịch hợp lệ theo dạng YYYY-MM-DD.";
  } else if (draft.tradeDate < MIN_TRANSACTION_DATE) {
    errors.trade_date = `Ngày giao dịch không được trước ${MIN_TRANSACTION_DATE}.`;
  } else if (draft.tradeDate > todayNewYork) {
    errors.trade_date = "Ngày giao dịch không được sau hôm nay theo giờ New York.";
  }

  const assetTypes: TransactionType[] = ["buy", "sell", "stock_dividend"];
  if (assetTypes.includes(draft.type)) {
    if (requireExchange && !draft.exchange) errors.exchange = "Chọn sàn giao dịch.";
    if (!draft.symbol) errors.symbol = "Chọn mã tài sản theo sàn đã chọn.";
    const quantityError = decimalError(draft.quantity, "Số lượng", 6, true);
    if (quantityError) errors.quantity = quantityError;
  }
  if (draft.type === "buy" || draft.type === "sell") {
    const priceError = decimalError(draft.price, "Đơn giá", 4, true);
    if (priceError) errors.price = priceError;
    if (draft.fee !== "") {
      const feeError = decimalError(draft.fee, "Phí", 2, false);
      if (feeError) errors.fee = feeError;
    }
  } else if (draft.type === "stock_dividend") {
    // Chỉ số lượng; không có tiền, giá hay phí.
  } else if (draft.type === "fx_exchange") {
    if (draft.fxFrom === draft.fxTo) errors.fx_to = "Tiền nguồn và tiền đích phải khác nhau.";
    const sourceDecimals = currencyDecimals(draft.fxFrom);
    const amountError = decimalError(draft.amount, "Số tiền nguồn", sourceDecimals, true);
    if (amountError) errors.amount = amountError;
    if (draft.fee !== "") {
      const feeError = decimalError(draft.fee, "Phí", sourceDecimals, false);
      if (feeError) errors.fee = feeError;
    }
    const rateError = decimalError(draft.fxRate, "Tỷ giá VND/USD", 8, true);
    if (rateError) errors.fx_rate = rateError;
  } else {
    const amountError = decimalError(draft.amount, "Số tiền", currencyDecimals(portfolioCurrency), true);
    if (amountError) errors.amount = amountError;
  }

  if (draft.note.length > 255) errors.note = "Ghi chú tối đa 255 ký tự.";
  return errors;
}

/**
 * Trả payload v2 khi có `asset_id` (hoặc loại chỉ có ở v2); còn lại giữ payload v1 tương thích.
 * Với danh mục VND không có asset_id, ném lỗi thay vì gửi payload v1 (v1 được hiểu là USD).
 */
export function buildTransactionPayload(
  draft: TransactionDraft,
  portfolioCurrency: Currency = "USD",
  assetCurrency: Currency = "USD",
): TransactionInput {
  const base = { trade_date: draft.tradeDate };
  const note = draft.note.trim();
  const withNote = note ? { note } : {};

  if (draft.type === "buy" || draft.type === "sell") {
    const common = {
      ...base,
      type: draft.type,
      quantity: draft.quantity,
      price: draft.price,
      ...(draft.fee !== "" ? { fee: draft.fee } : {}),
      ...withNote,
    };
    if (draft.assetId) return { ...common, asset_id: draft.assetId };
    if (portfolioCurrency !== "USD" || assetCurrency !== "USD") {
      throw new Error("API chưa trả asset_id cho tài sản. Chưa thể ghi lệnh mua/bán này qua đường v1.");
    }
    return { ...common, symbol: draft.symbol };
  }

  if (draft.type === "stock_dividend") {
    if (!draft.assetId) {
      throw new Error("API chưa trả asset_id cho tài sản. Chưa thể ghi cổ tức cổ phiếu.");
    }
    return {
      ...base,
      type: "stock_dividend",
      asset_id: draft.assetId,
      quantity: draft.quantity,
      ...withNote,
    };
  }

  if (draft.type === "dividend") {
    if (portfolioCurrency === "VND") {
      return { ...base, type: "dividend", amount: draft.amount, currency: "VND", ...withNote };
    }
    return {
      ...base,
      type: "dividend",
      amount: draft.amount,
      ...(draft.symbol ? { symbol: draft.symbol } : {}),
      ...withNote,
    };
  }

  if (draft.type === "fx_exchange") {
    return {
      ...base,
      type: "fx_exchange",
      fx_from: draft.fxFrom,
      fx_to: draft.fxTo,
      amount: draft.amount,
      fx_rate: draft.fxRate,
      ...(draft.fee !== "" ? { fee: draft.fee } : {}),
      ...withNote,
    };
  }

  const cashBase = {
    ...base,
    type: draft.type,
    amount: draft.amount,
    ...withNote,
  };
  if (portfolioCurrency === "VND") {
    return { ...cashBase, type: draft.type as "deposit" | "withdrawal" | "fee" | "dividend", currency: "VND" };
  }
  return cashBase as TransactionInput;
}

export function sortTransactions(items: Transaction[]): Transaction[] {
  return [...items].sort((left, right) => {
    const dateOrder = left.trade_date.localeCompare(right.trade_date);
    return dateOrder !== 0 ? dateOrder : left.sequence - right.sequence;
  });
}

export function formatDecimal(value: string, minimumFractionDigits = 0): string {
  const match = value.match(/^(-?)(\d+)(?:\.(\d+))?$/);
  if (!match) return value;

  const [, sign, integer, rawFraction = ""] = match;
  const fraction = rawFraction.padEnd(minimumFractionDigits, "0");
  const groupedInteger = new Intl.NumberFormat("vi-VN", {
    maximumFractionDigits: 0,
  }).format(BigInt(integer));

  return `${sign ? "−" : ""}${groupedInteger}${fraction ? `,${fraction}` : ""}`;
}

export function formatMoney(value: string, currency: Currency = "USD"): string {
  return `${formatDecimal(value, currencyDecimals(currency))} ${currency}`;
}

export function formatSignedMoney(value: string, currency: Currency = "USD"): string {
  const isNegative = value.startsWith("-");
  const absoluteValue = isNegative ? value.slice(1) : value;
  const isZero = !/[1-9]/.test(absoluteValue);
  const sign = isNegative ? "−" : isZero ? "" : "+";
  return `${sign}${formatMoney(absoluteValue, currency)}`;
}

export function formatQuantity(value: string): string {
  return `${formatDecimal(value)} cổ phần`;
}

export function createIdempotencyKey(): string {
  const cryptoApi = globalThis.crypto;
  if (cryptoApi?.randomUUID) return cryptoApi.randomUUID();
  if (!cryptoApi?.getRandomValues) {
    throw new Error("Không tạo được mã gửi an toàn. Hãy tải lại trang rồi thử lại.");
  }
  const bytes = cryptoApi.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export function snapshotTransactionSubmission(
  idempotencyKey: string,
  payload: TransactionInput,
): TransactionSubmission {
  return Object.freeze({
    idempotencyKey,
    payload: Object.freeze({ ...payload }) as TransactionInput,
  });
}

export function transactionIssueMatches(
  transaction: Transaction,
  issue: ApiErrorDetail | null,
): boolean {
  if (!issue) return false;
  const matchesTransactionId = Boolean(issue.transaction_id && transaction.id === issue.transaction_id);
  const matchesDateAndSequence = issue.sequence !== null && issue.sequence !== undefined && issue.trade_date !== undefined &&
    transaction.sequence === issue.sequence && transaction.trade_date === issue.trade_date;
  return matchesTransactionId || matchesDateAndSequence;
}

export function formatShortfall(issue: ApiErrorDetail): string | null {
  if (!issue.shortfall) return null;
  if (issue.code === "insufficient_cash") {
    const currency = issue.currency === "VND" ? "VND" : "USD";
    return formatMoney(issue.shortfall, currency);
  }
  if (issue.code === "insufficient_quantity") {
    return `${formatQuantity(issue.shortfall)}${issue.symbol ? ` · ${issue.symbol}` : ""}`;
  }
  return issue.shortfall;
}

export function transactionAmountLabel(transaction: Transaction, currency: Currency = "USD"): string {
  if (transaction.type === "buy" || transaction.type === "sell") {
    const quantity = transaction.quantity ?? "—";
    const price = transaction.price ? formatMoney(transaction.price, transaction.currency ?? currency) : "—";
    return `${transaction.quantity === null ? quantity : formatDecimal(quantity, 2)} × ${price}/cổ phần`;
  }
  if (transaction.type === "stock_dividend") {
    return transaction.quantity === null ? "—" : `${formatDecimal(transaction.quantity, 2)} cổ tức cổ phiếu`;
  }
  if (transaction.type === "fx_exchange") {
    const source = transaction.amount === null
      ? "—"
      : formatMoney(transaction.amount, transaction.fx_from ?? transaction.currency ?? currency);
    const target = transaction.fx_to_amount === null || transaction.fx_to_amount === undefined
      ? "—"
      : formatMoney(transaction.fx_to_amount, transaction.fx_to ?? "USD");
    return `${source} → ${target}`;
  }
  return transaction.amount === null ? "—" : formatMoney(transaction.amount, transaction.currency ?? currency);
}

export function describeTransaction(transaction: Transaction): string {
  if (transaction.note) return transaction.note;
  if (transaction.type === "deposit") return "Nạp vào tiền mặt";
  if (transaction.type === "withdrawal") return "Rút khỏi tiền mặt";
  if (transaction.type === "fee") return "Phí trừ tiền mặt";
  if (transaction.type === "dividend") return "Cổ tức tiền mặt";
  if (transaction.type === "stock_dividend") return "Cổ tức cổ phiếu";
  if (transaction.type === "fx_exchange") {
    return `Đổi ${transaction.fx_from ?? transaction.currency ?? "?"} sang ${transaction.fx_to ?? "?"}`;
  }
  return transaction.type === "buy" ? "Mua tài sản" : "Bán tài sản";
}

export function isTransactionIncludedAtCutoff(
  transaction: Transaction,
  holdingsAsOf: string,
): boolean {
  return transaction.trade_date <= holdingsAsOf;
}
