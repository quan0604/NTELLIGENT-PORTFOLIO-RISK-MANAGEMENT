import type { Currency, Transaction, TransactionType } from "../../api/types";
import { nf } from "../design/format";

export type SortKey = "s" | "q" | "cost" | "px" | "val" | "pnl" | "w";
export type SortDir = 1 | -1;

export interface PositionRow {
  s: string;
  exchange?: string;
  quoteCurrency: Currency;
  name: string;
  sector: string;
  color: string;
  q: number;
  cost: number;
  px: number | null;
  val: number | null;
  pnl: number | null;
  pp: number | null;
  w: number | null;
}

export function sortPositions<T extends { s: string } & Record<SortKey, string | number | null>>(
  rows: readonly T[],
  key: SortKey,
  dir: SortDir,
): T[] {
  return rows.slice().sort((a, b) => {
    if (key === "s") {
      return a.s.localeCompare(b.s, "vi-VN") * dir;
    }
    const av = a[key];
    const bv = b[key];
    if (av === null && bv === null) return a.s.localeCompare(b.s, "vi-VN");
    if (av === null) return 1;
    if (bv === null) return -1;
    const diff = (Number(av) - Number(bv)) * dir;
    return diff !== 0 ? diff : a.s.localeCompare(b.s, "vi-VN");
  });
}

export function concentration<T extends { s: string; w: number | null }>(
  rows: readonly T[],
  limit: number,
): T | null {
  let top: T | null = null;
  for (const row of rows) {
    if (row.w !== null && row.w > limit && (top === null || (top.w !== null && row.w > top.w))) {
      top = row;
    }
  }
  return top;
}

export function orderPreview(
  qty: number,
  price: number,
  feeRate: number,
  cash: number,
  side: "buy" | "sell",
): { gross: number; fee: number; cashAfter: number } {
  const safeQty = Number.isFinite(qty) && qty > 0 ? qty : 0;
  const safePrice = Number.isFinite(price) && price > 0 ? price : 0;
  const safeRate = Number.isFinite(feeRate) && feeRate > 0 ? feeRate : 0;
  const gross = safeQty * safePrice;
  const fee = gross * safeRate;
  const cashAfter = side === "buy" ? cash - gross - fee : cash + gross - fee;
  return { gross, fee, cashAfter };
}

export type TxFilterTab = "all" | "buy" | "sell" | "cash" | "dividend";

export const TX_FILTER_TABS: readonly { id: TxFilterTab; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "buy", label: "Mua" },
  { id: "sell", label: "Bán" },
  { id: "cash", label: "Tiền" },
  { id: "dividend", label: "Cổ tức" },
];

export function filterTransactions(
  items: readonly Transaction[],
  tab: TxFilterTab,
  query: string,
): Transaction[] {
  const needle = query.trim().toLocaleLowerCase("vi-VN");
  return items.filter((tx) => {
    if (tab === "buy" && tx.type !== "buy") return false;
    if (tab === "sell" && tx.type !== "sell") return false;
    if (tab === "cash" && !["deposit", "withdrawal", "fee", "fx_exchange"].includes(tx.type)) return false;
    if (tab === "dividend" && !["dividend", "stock_dividend"].includes(tx.type)) return false;
    if (!needle) return true;
    return (tx.symbol ?? "").toLocaleLowerCase("vi-VN").includes(needle);
  });
}

export function transactionTypeLabel(type: TransactionType): string {
  switch (type) {
    case "buy": return "Mua";
    case "sell": return "Bán";
    case "deposit": return "Nạp tiền";
    case "withdrawal": return "Rút tiền";
    case "fee": return "Phí";
    case "dividend": return "Cổ tức";
    case "stock_dividend": return "Cổ tức CP";
    case "fx_exchange": return "Đổi tiền";
  }
}

export function transactionTypeTone(type: TransactionType): "up" | "dn" | "" {
  if (type === "buy") return "up";
  if (type === "sell") return "dn";
  return "";
}

export function formatIsoToDdMmYyyy(iso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso.trim());
  if (!match) return iso;
  return `${match[3]}/${match[2]}/${match[1]}`;
}

export function parseDdMmYyyyToIso(raw: string): string | null {
  const text = raw.trim();
  const isoMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
  if (isoMatch) return text;
  const vnMatch = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text);
  if (!vnMatch) return null;
  const day = Number(vnMatch[1]);
  const month = Number(vnMatch[2]);
  const year = Number(vnMatch[3]);
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  const probe = new Date(Date.UTC(year, month - 1, day));
  if (
    probe.getUTCFullYear() !== year
    || probe.getUTCMonth() !== month - 1
    || probe.getUTCDate() !== day
  ) {
    return null;
  }
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

const MAX_QTY_INTEGER_DIGITS = 12;
const MAX_QTY_DECIMALS = 6;

export function parseQuantityInput(raw: string): { value: number; text: string } | { error: string } {
  const text = raw.trim();
  if (!text) return { error: "Nhập số lượng." };
  if ((text.includes(".") && text.includes(",")) || /[^0-9.,]/.test(text)) {
    return { error: "Số lượng không đúng định dạng." };
  }
  const normalized = text.replace(",", ".");
  const match = /^(\d+)(?:\.(\d+))?$/.exec(normalized);
  if (!match) return { error: "Số lượng không đúng định dạng." };
  const intPart = match[1] ?? "";
  const fracPart = match[2] ?? "";
  if (intPart.length > MAX_QTY_INTEGER_DIGITS) {
    return { error: `Số lượng tối đa ${MAX_QTY_INTEGER_DIGITS} chữ số phần nguyên.` };
  }
  if (fracPart.length > MAX_QTY_DECIMALS) {
    return { error: `Số lượng tối đa ${MAX_QTY_DECIMALS} chữ số thập phân.` };
  }
  const value = Number(normalized);
  if (!Number.isFinite(value) || value <= 0) {
    return { error: "Số lượng phải lớn hơn 0." };
  }
  return { value, text: normalized };
}

export function parseViInputNumber(raw: string): number | null {
  const text = raw.trim();
  if (!text) return null;
  // Hỗ trợ cả "131.200" / "1.000,5" và "131200" / "100.5" (nếu phần sau dấu chấm không phải 3 chữ số)
  const normalized = /^\d{1,3}(\.\d{3})+(,\d+)?$/.test(text)
    ? text.replace(/\./g, "").replace(",", ".")
    : text.replace(",", ".");
  const value = Number(normalized);
  return Number.isFinite(value) ? value : null;
}

export function formatPositionQty(q: number): string {
  return Number.isInteger(q)
    ? nf(q, 0)
    : new Intl.NumberFormat("vi-VN", { maximumFractionDigits: MAX_QTY_DECIMALS }).format(q);
}

export function formatPositionPrice(value: number, quoteCurrency: Currency, baseCurrency: Currency): string {
  if (quoteCurrency === "USD") return `$${nf(value, 2)}`;
  return quoteCurrency !== baseCurrency ? `${nf(value, 0)} ${quoteCurrency}` : nf(value, 0);
}

export function formatPortfolioMoney(value: number, currency: Currency): string {
  const abs = Math.abs(value);
  if (currency === "VND") {
    if (abs >= 1e9) return `${nf(abs / 1e9, 2)} tỷ`;
    if (abs >= 1e6) return `${nf(abs / 1e6, 1)} tr`;
    return nf(abs, 0);
  }
  if (abs >= 1e9) return `$${nf(abs / 1e9, 2)} tỷ`;
  if (abs >= 1e6) return `$${nf(abs / 1e6, 2)} tr`;
  return `$${nf(abs, 2)}`;
}
