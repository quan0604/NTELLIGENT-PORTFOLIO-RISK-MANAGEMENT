import type { Asset, Currency, ExchangeSession, FeeSchedule } from "../../api/types";
import { currencyDecimals } from "../../features/transactions/transaction-model";

/** Sàn cũ ghi tên trong assets.exchange; hợp đồng v2 dùng MIC. */
const LEGACY_EXCHANGE_MIC: Record<string, string> = {
  NASDAQ: "XNAS",
  "NYSE Arca": "ARCX",
};

export function exchangeMicOf(value: string): string {
  return LEGACY_EXCHANGE_MIC[value] ?? value;
}

export function assetsForExchange(assets: Asset[], mic: string): Asset[] {
  if (!mic) return [];
  return assets.filter((asset) => exchangeMicOf(asset.exchange) === mic);
}

export function hasSession(sessions: ExchangeSession[], date: string): boolean {
  return sessions.some((session) => session.session_date === date);
}

/** Biểu phí hiệu lực muộn nhất không sau ngày giao dịch của đúng sàn. */
export function selectFeeSchedule(
  schedules: FeeSchedule[],
  mic: string,
  tradeDate: string,
): FeeSchedule | null {
  const candidates = schedules
    .filter((schedule) => schedule.exchange_mic === mic && schedule.effective_from <= tradeDate)
    .sort((left, right) => right.effective_from.localeCompare(left.effective_from));
  return candidates[0] ?? null;
}

export type FeePreviewStatus = "ok" | "missing_schedule" | "missing_input";

export interface FeePreview {
  status: FeePreviewStatus;
  currency: Currency;
  fee: string | null;
  tax: string | null;
  message: string | null;
}

function roundMoney(value: number, currency: Currency): string {
  return value.toFixed(currencyDecimals(currency));
}

function decimalOrNull(value: string): number | null {
  if (!/^\d+(?:\.\d+)?$/.test(value)) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

/** Phí mua/bán và thuế bán dự kiến theo biểu phí hiệu lực; không đoán khi thiếu biểu phí. */
export function previewFees({
  side,
  quantity,
  price,
  currency,
  schedule,
}: {
  side: "buy" | "sell";
  quantity: string;
  price: string;
  currency: Currency;
  schedule: FeeSchedule | null;
}): FeePreview {
  if (schedule === null) {
    return {
      status: "missing_schedule",
      currency,
      fee: null,
      tax: null,
      message: "Chưa có biểu phí hiệu lực cho sàn và ngày này; chưa tính được phí và thuế dự kiến.",
    };
  }
  const quantityValue = decimalOrNull(quantity);
  const priceValue = decimalOrNull(price);
  if (quantityValue === null || priceValue === null || quantityValue <= 0 || priceValue <= 0) {
    return {
      status: "missing_input",
      currency,
      fee: null,
      tax: null,
      message: "Nhập số lượng và đơn giá để xem phí/thuế dự kiến.",
    };
  }
  const gross = quantityValue * priceValue;
  const rate = Number(side === "buy" ? schedule.buy_fee_rate : schedule.sell_fee_rate);
  const minFee = Number(schedule.min_fee || "0");
  const fee = Math.max(gross * rate, minFee);
  const tax = side === "sell" ? gross * Number(schedule.sell_tax_rate) : 0;
  return {
    status: "ok",
    currency,
    fee: roundMoney(fee, currency),
    tax: roundMoney(tax, currency),
    message: null,
  };
}

/** Số tiền đích của fx_exchange theo chiều VND→USD chia, USD→VND nhân; một lần ROUND_HALF_UP. */
export function fxTargetAmount(
  amount: string,
  from: Currency,
  to: Currency,
  rate: string,
): string | null {
  const amountValue = decimalOrNull(amount);
  const rateValue = decimalOrNull(rate);
  if (amountValue === null || rateValue === null || rateValue <= 0) return null;
  if (from === to) return null;
  const target = from === "VND" ? amountValue / rateValue : amountValue * rateValue;
  return target.toFixed(currencyDecimals(to));
}

/** Tỷ giá tham chiếu gần nhất không sau ngày giao dịch (USD/VND). */
export function latestRateOnOrBefore(
  rates: { base: string; quote: string; rate_date: string; rate: string }[],
  date: string,
): { rate_date: string; rate: string } | null {
  const candidates = rates
    .filter((rate) => rate.base === "USD" && rate.quote === "VND" && rate.rate_date <= date)
    .sort((left, right) => right.rate_date.localeCompare(left.rate_date));
  return candidates[0] ?? null;
}

export function rateReferenceText(rate: { rate_date: string; rate: string } | null): string | null {
  if (rate === null) return null;
  const value = Number(rate.rate);
  if (!Number.isFinite(value)) return null;
  return `1 USD = ${value.toLocaleString("vi-VN", { maximumFractionDigits: 8 })} VND · ngày ${rate.rate_date}`;
}

/** Bỏ số 0 thừa của chuỗi Decimal API khi điền vào ô nhập (25400.00000000 → 25400). */
export function compactDecimal(value: string): string {
  if (!value.includes(".")) return value;
  return value.replace(/0+$/, "").replace(/\.$/, "");
}
