import type { Transaction, TransactionCreate, TransactionType } from "../../api/types";
import type { ApiErrorDetail } from "../../api/client";

export const MIN_TRANSACTION_DATE = "2015-01-01";

export interface TransactionSubmission {
  idempotencyKey: string;
  payload: TransactionCreate;
}

export interface TransactionDraft {
  type: TransactionType;
  tradeDate: string;
  symbol: string;
  amount: string;
  quantity: string;
  price: string;
  fee: string;
  note: string;
}

export const transactionTypeLabels: Record<TransactionType, string> = {
  deposit: "Nạp tiền",
  withdrawal: "Rút tiền",
  buy: "Mua",
  sell: "Bán",
  fee: "Phí riêng",
  dividend: "Cổ tức tiền mặt",
};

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
    symbol: "",
    amount: "",
    quantity: "",
    price: "",
    fee: "",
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
): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!isIsoDate(draft.tradeDate)) {
    errors.trade_date = "Chọn ngày giao dịch hợp lệ theo dạng YYYY-MM-DD.";
  } else if (draft.tradeDate < MIN_TRANSACTION_DATE) {
    errors.trade_date = `Ngày giao dịch không được trước ${MIN_TRANSACTION_DATE}.`;
  } else if (draft.tradeDate > todayNewYork) {
    errors.trade_date = "Ngày giao dịch không được sau hôm nay theo giờ New York.";
  }

  if (draft.type === "buy" || draft.type === "sell") {
    if (!draft.symbol) errors.symbol = "Chọn mã tài sản từ danh mục mã.";
    const quantityError = decimalError(draft.quantity, "Số lượng", 6, true);
    if (quantityError) errors.quantity = quantityError;
    const priceError = decimalError(draft.price, "Đơn giá", 4, true);
    if (priceError) errors.price = priceError;
    if (draft.fee !== "") {
      const feeError = decimalError(draft.fee, "Phí", 2, false);
      if (feeError) errors.fee = feeError;
    }
  } else {
    const amountError = decimalError(draft.amount, "Số tiền", 2, true);
    if (amountError) errors.amount = amountError;
  }

  if (draft.note.length > 255) errors.note = "Ghi chú tối đa 255 ký tự.";
  return errors;
}

export function buildTransactionPayload(draft: TransactionDraft): TransactionCreate {
  const base = { trade_date: draft.tradeDate };
  const note = draft.note.trim();
  const withNote = note ? { note } : {};

  if (draft.type === "buy" || draft.type === "sell") {
    return {
      ...base,
      type: draft.type,
      symbol: draft.symbol,
      quantity: draft.quantity,
      price: draft.price,
      ...(draft.fee !== "" ? { fee: draft.fee } : {}),
      ...withNote,
    };
  }

  if (draft.type === "dividend") {
    return {
      ...base,
      type: draft.type,
      amount: draft.amount,
      ...(draft.symbol ? { symbol: draft.symbol } : {}),
      ...withNote,
    };
  }

  return {
    ...base,
    type: draft.type,
    amount: draft.amount,
    ...withNote,
  };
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

export function formatMoney(value: string): string {
  return `${formatDecimal(value, 2)} USD`;
}

export function formatSignedMoney(value: string): string {
  const isNegative = value.startsWith("-");
  const absoluteValue = isNegative ? value.slice(1) : value;
  const isZero = !/[1-9]/.test(absoluteValue);
  const sign = isNegative ? "−" : isZero ? "" : "+";
  return `${sign}${formatMoney(absoluteValue)}`;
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
  payload: TransactionCreate,
): TransactionSubmission {
  return Object.freeze({
    idempotencyKey,
    payload: Object.freeze({ ...payload }) as TransactionCreate,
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
  if (issue.code === "insufficient_cash") return formatMoney(issue.shortfall);
  if (issue.code === "insufficient_quantity") {
    return `${formatQuantity(issue.shortfall)}${issue.symbol ? ` · ${issue.symbol}` : ""}`;
  }
  return issue.shortfall;
}

export function transactionAmountLabel(transaction: Transaction): string {
  if (transaction.type === "buy" || transaction.type === "sell") {
    const quantity = transaction.quantity ?? "—";
    const price = transaction.price ? formatMoney(transaction.price) : "—";
    return `${formatQuantity(quantity)} × ${price}/cổ phần`;
  }
  return transaction.amount === null ? "—" : formatMoney(transaction.amount);
}

export function describeTransaction(transaction: Transaction): string {
  if (transaction.note) return transaction.note;
  if (transaction.type === "deposit") return "Nạp vào tiền mặt";
  if (transaction.type === "withdrawal") return "Rút khỏi tiền mặt";
  if (transaction.type === "fee") return "Phí trừ tiền mặt";
  if (transaction.type === "dividend") return "Cổ tức tiền mặt";
  return transaction.type === "buy" ? "Mua tài sản" : "Bán tài sản";
}

export function isTransactionIncludedAtCutoff(
  transaction: Transaction,
  holdingsAsOf: string,
): boolean {
  return transaction.trade_date <= holdingsAsOf;
}
