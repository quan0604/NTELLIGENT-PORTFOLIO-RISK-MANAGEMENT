export interface WhatIfSnapshot {
  nav: string | null;
  cash: string | null;
  asset_weight: string | null;
  sector_weight: string | null;
  volatility: string | null;
}

const NUMBER = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const MISSING = "Chưa đủ dữ liệu";

const percent = (text: string | null) => (text === null ? MISSING : `${NUMBER.format(Number(text))}%`);
const money = (text: string | null, currency: string) => (text === null ? MISSING : `${NUMBER.format(Number(text))} ${currency}`);

/**
 * Dòng giá và phí của thẻ. Giá và phí đều theo đồng tiền của mã (`price_currency`), theo hợp đồng:
 * `estimated_fee` tính theo đồng tiền của mã. Không dùng tiền cơ sở của danh mục.
 */
export function whatIfPriceLine(result: { price_currency: string; price_used: string; estimated_fee: string }) {
  return {
    price: `${NUMBER.format(Number(result.price_used))} ${result.price_currency}`,
    fee: `${NUMBER.format(Number(result.estimated_fee))} ${result.price_currency}`,
  };
}

/** Bốn dòng của thẻ thử trước khi mua, theo đúng thứ tự thiết kế. Thiếu số thì ghi rõ, không đoán. */
export function whatIfRows(result: { currency: string; before: WhatIfSnapshot; after: WhatIfSnapshot }) {
  const { before, after, currency } = result;
  return [
    { label: "Tỷ trọng mã", before: percent(before.asset_weight), after: percent(after.asset_weight) },
    { label: "Tỷ trọng ngành", before: percent(before.sector_weight), after: percent(after.sector_weight) },
    { label: "Tiền mặt", before: money(before.cash, currency), after: money(after.cash, currency) },
    { label: "Độ biến động (năm)", before: percent(before.volatility), after: percent(after.volatility) },
  ];
}
