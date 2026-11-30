/**
 * Phân tích và định dạng số vi-VN cho mọi ô số của v2 (LĐ-UI-08, G-UI1-IMP-1).
 *
 * Quy ước: dấu chấm là dấu phân cách nhóm nghìn (đúng 3 chữ số sau mỗi dấu chấm),
 * dấu phẩy là dấu thập phân. Giới hạn chữ số lẻ theo từng trường (NumberRule).
 *
 * Hàm thuần, không phụ thuộc DOM: dùng chung cho ô nhập, dòng xem trước và kiểm đơn vị.
 * Giá trị `value` là chuỗi thập phân chuẩn (không dấu nhóm, không số 0 thừa). Dòng xem trước
 * và phí/thuế phải dùng cùng `value` này, nên hiển thị và tính toán không lệch nhau.
 */

export interface NumberRule {
  /** Tên trường dùng trong thông báo, ví dụ "Giá USD". */
  label: string;
  /** Số chữ số lẻ tối đa của trường. */
  maxDecimals: number;
  /** Số chữ số lẻ tối thiểu khi chuẩn hóa hiển thị, ví dụ tiền 2 chữ số. */
  minDecimals: number;
  /** Có chấp nhận 0 không. Giá và số lượng giao dịch thì không. */
  allowZero: boolean;
}

export type ParseResult =
  | { kind: "empty" }
  | { kind: "value"; value: string; display: string }
  | { kind: "error"; message: string };

/** Quy tắc theo trường dùng trong màn giao dịch và đổi tiền. */
export const NUMBER_RULES = {
  priceUsd: { label: "Giá USD", maxDecimals: 4, minDecimals: 2, allowZero: false },
  amountUsd: { label: "Số tiền USD", maxDecimals: 2, minDecimals: 2, allowZero: true },
  quantity: { label: "Số lượng", maxDecimals: 6, minDecimals: 0, allowZero: false },
} as const satisfies Record<string, NumberRule>;

/** Gợi ý chuẩn của LĐ-UI-08, hiện cạnh ô khi dấu chấm bị dùng sai. */
export const COMMA_HINT = "Dùng dấu phẩy cho phần thập phân, ví dụ 1,5";

const GROUP_PATTERN = /^\d{1,3}(\.\d{3})+$/;
const MAX_INTEGER_DIGITS = 12;

function error(message: string): ParseResult {
  return { kind: "error", message };
}

function groupMessage(rule: NumberRule): string {
  return `Sai định dạng nhóm nghìn: dấu chấm chỉ tách nhóm đúng 3 chữ số. ${COMMA_HINT}. ${rule.label} tối đa ${rule.maxDecimals} chữ số lẻ.`;
}

/** Nhóm nghìn cho phần nguyên đã chuẩn hóa (chỉ chữ số), ví dụ "1500000" -> "1.500.000". */
export function groupThousands(integerDigits: string): string {
  return integerDigits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

/**
 * Phân tích một chuỗi người dùng nhập theo quy ước vi-VN.
 * Rỗng trả về `empty` (không phải lỗi). Lỗi trả về thông báo tiếng Việt kèm gợi ý khi cần.
 */
export function parseViNumber(raw: string, rule: NumberRule): ParseResult {
  const text = raw.trim();
  if (text === "") return { kind: "empty" };
  if (/^[-−]/.test(text)) return error(`${rule.label} không được âm.`);
  if (!/^[0-9.,]+$/.test(text)) {
    return error(`${rule.label} chỉ gồm chữ số, dấu chấm nhóm nghìn và dấu phẩy thập phân.`);
  }

  const commaCount = text.split(",").length - 1;
  if (commaCount > 1) return error(`${rule.label} chỉ có một dấu phẩy thập phân, ví dụ 1,5.`);

  const [integerPart, decimalPart = ""] = text.split(",");
  if (commaCount === 1 && decimalPart === "") {
    return error(`${rule.label} thiếu chữ số sau dấu phẩy.`);
  }
  if (decimalPart.includes(".")) {
    return error(`${rule.label} không dùng dấu chấm cho phần thập phân. ${COMMA_HINT}.`);
  }
  if (integerPart.includes(".") && !GROUP_PATTERN.test(integerPart)) {
    return error(groupMessage(rule));
  }

  const integerDigits = integerPart.replace(/\./g, "");
  if (integerDigits === "") {
    return error(`${rule.label} cần chữ số trước dấu phẩy, ví dụ 0,5.`);
  }
  if (integerDigits.length > MAX_INTEGER_DIGITS) {
    return error(`${rule.label} tối đa ${MAX_INTEGER_DIGITS} chữ số phần nguyên.`);
  }
  if (decimalPart.length > rule.maxDecimals) {
    return error(`${rule.label} tối đa ${rule.maxDecimals} chữ số lẻ.`);
  }

  const normalizedInteger = integerDigits.replace(/^0+(?=\d)/, "");
  const normalizedDecimal = decimalPart.replace(/0+$/, "");
  const value = normalizedDecimal === "" ? normalizedInteger : `${normalizedInteger}.${normalizedDecimal}`;

  if (Number(value) === 0 && !rule.allowZero) {
    return error(`${rule.label} phải lớn hơn 0.`);
  }

  const displayDecimals = normalizedDecimal.padEnd(Math.max(rule.minDecimals, normalizedDecimal.length), "0");
  const display = displayDecimals === "" ? groupThousands(normalizedInteger) : `${groupThousands(normalizedInteger)},${displayDecimals}`;
  return { kind: "value", value, display };
}

/**
 * Chuẩn hóa khi rời ô: nếu hợp lệ thì trả về chuỗi hiển thị chuẩn, nếu lỗi thì giữ nguyên chữ người dùng gõ.
 */
export function normalizeOnBlur(raw: string, rule: NumberRule): { text: string; result: ParseResult } {
  const result = parseViNumber(raw, rule);
  if (result.kind === "value") return { text: result.display, result };
  if (result.kind === "empty") return { text: "", result };
  return { text: raw, result };
}
