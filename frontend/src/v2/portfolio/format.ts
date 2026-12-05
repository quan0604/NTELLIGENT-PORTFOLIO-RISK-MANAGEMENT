import { groupThousands } from "../format/vi-number";

const DECIMAL = /^(-?)(\d+)(?:\.(\d+))?$/;

/**
 * Định dạng số thập phân chuỗi của API theo vi-VN: nhóm nghìn bằng dấu chấm, thập phân bằng dấu phẩy.
 * `null`, rỗng hoặc sai định dạng trả về `null` để giao diện hiện "—". Số 0 thực vẫn trả về chuỗi có số 0.
 */
function formatDecimalText(value: string | null | undefined, unit: "USD" | "%" | "", signed: boolean): string | null {
  if (value === null || value === undefined) return null;
  const match = DECIMAL.exec(value.trim());
  if (!match) return null;
  const [, minus, integer, fraction = "00"] = match;
  const sign = minus ? "-" : signed && Number(value) > 0 ? "+" : "";
  const body = `${sign}${groupThousands(integer)},${fraction}`;
  if (unit === "") return body;
  return unit === "USD" ? `${body} USD` : `${body} %`;
}

/** Tiền USD, ví dụ "1018.00" -> "1.018,00 USD". */
export function formatUsd(value: string | null | undefined, signed = false): string | null {
  return formatDecimalText(value, "USD", signed);
}

/** Phần trăm đã nhân sẵn, ví dụ "1.80" -> "1,80 %". */
export function formatPercent(value: string | null | undefined, signed = false): string | null {
  return formatDecimalText(value, "%", signed);
}

/** Số không đơn vị, ví dụ số lượng cổ phiếu "12.500000" -> "12.500,000000". */
export function formatQuantity(value: string | null | undefined): string | null {
  return formatDecimalText(value, "", false);
}
