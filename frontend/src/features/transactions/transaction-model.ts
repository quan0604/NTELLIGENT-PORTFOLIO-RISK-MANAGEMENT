import type { Transaction, TransactionCreate, TransactionType } from "../../api/types";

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

export function localDateInputValue(now = new Date()): string {
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function createEmptyTransactionDraft(now = new Date()): TransactionDraft {
  return {
    type: "deposit",
    tradeDate: localDateInputValue(now),
    symbol: "",
    amount: "",
    quantity: "",
    price: "",
    fee: "",
    note: "",
  };
}

export function isDecimalString(value: string): boolean {
  return /^\d+(\.\d+)?$/.test(value.trim());
}

export function isPositiveDecimalString(value: string): boolean {
  const trimmed = value.trim();
  return isDecimalString(trimmed) && /[1-9]/.test(trimmed);
}

export function isNonNegativeDecimalString(value: string): boolean {
  return isDecimalString(value.trim());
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

export function validateTransactionDraft(
  draft: TransactionDraft,
): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!isIsoDate(draft.tradeDate)) {
    errors.trade_date = "Chọn ngày giao dịch hợp lệ theo dạng YYYY-MM-DD.";
  }

  if (draft.type === "buy" || draft.type === "sell") {
    if (!draft.symbol) errors.symbol = "Chọn mã tài sản từ danh mục mã.";
    if (!isPositiveDecimalString(draft.quantity)) {
      errors.quantity = "Số lượng phải là số thập phân lớn hơn 0.";
    }
    if (!isPositiveDecimalString(draft.price)) {
      errors.price = "Đơn giá phải là số USD lớn hơn 0.";
    }
    if (draft.fee.trim() && !isNonNegativeDecimalString(draft.fee)) {
      errors.fee = "Phí phải là số USD từ 0 trở lên.";
    }
  } else {
    if (!isPositiveDecimalString(draft.amount)) {
      errors.amount = "Số tiền phải là số USD lớn hơn 0.";
    }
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
      quantity: draft.quantity.trim(),
      price: draft.price.trim(),
      ...(draft.fee.trim() ? { fee: draft.fee.trim() } : {}),
      ...withNote,
    };
  }

  if (draft.type === "dividend") {
    return {
      ...base,
      type: draft.type,
      amount: draft.amount.trim(),
      ...(draft.symbol ? { symbol: draft.symbol } : {}),
      ...withNote,
    };
  }

  return {
    ...base,
    type: draft.type,
    amount: draft.amount.trim(),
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

export function affectedDateFromMessages(messages: string[]): string | null {
  for (const message of messages) {
    const match = message.match(/\b\d{4}-\d{2}-\d{2}\b/);
    if (match) return match[0];
  }
  return null;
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
