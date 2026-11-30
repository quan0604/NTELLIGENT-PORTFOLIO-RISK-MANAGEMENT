import { describe, expect, it } from "vitest";
import { COMMA_HINT, NUMBER_RULES, normalizeOnBlur, parseViNumber, type NumberRule } from "./vi-number";

const price = NUMBER_RULES.priceUsd;
const amount = NUMBER_RULES.amountUsd;
const quantity = NUMBER_RULES.quantity;

function value(raw: string, rule: NumberRule = price) {
  const result = parseViNumber(raw, rule);
  if (result.kind !== "value") throw new Error(`Kỳ vọng giá trị cho "${raw}", nhận ${result.kind}`);
  return result.value;
}

function errorOf(raw: string, rule: NumberRule = price): string {
  const result = parseViNumber(raw, rule);
  if (result.kind !== "error") throw new Error(`Kỳ vọng lỗi cho "${raw}", nhận ${result.kind}`);
  return result.message;
}

describe("LĐ-UI-08 · 9 ca nhập trong phiếu #48", () => {
  it("1.500 → 1500", () => expect(value("1.500")).toBe("1500"));
  it("1.500,00 → 1500", () => expect(value("1.500,00")).toBe("1500"));
  it("1,5 → 1.5 (một phẩy năm)", () => expect(value("1,5")).toBe("1.5"));
  it("1.5 → lỗi sai định dạng nhóm nghìn, kèm gợi ý dấu phẩy", () => {
    const message = errorOf("1.5");
    expect(message).toContain("Sai định dạng nhóm nghìn");
    expect(message).toContain(COMMA_HINT);
  });
  it("104.125 → 104125", () => expect(value("104.125")).toBe("104125"));
  it("104,125 → 104.125 (104 phẩy 125)", () => expect(value("104,125")).toBe("104.125"));
  it("104,12345 → lỗi vượt 4 chữ số lẻ của giá", () => {
    expect(errorOf("104,12345")).toBe("Giá USD tối đa 4 chữ số lẻ.");
  });
  it("1.500.000,25 → 1500000.25", () => expect(value("1.500.000,25")).toBe("1500000.25"));
  it("1,500 → 1.5 (ba chữ số lẻ, một phẩy năm)", () => expect(value("1,500")).toBe("1.5"));
});

describe("LĐ-UI-08 · ca bổ sung", () => {
  it("104.12345 → sai định dạng nhóm, hướng dẫn dấu phẩy, nêu tối đa 4 chữ số lẻ", () => {
    const message = errorOf("104.12345");
    expect(message).toContain("Sai định dạng nhóm nghìn");
    expect(message).toContain(COMMA_HINT);
    expect(message).toContain("Giá USD tối đa 4 chữ số lẻ");
  });
  it("rỗng không phải lỗi mà là trạng thái chưa nhập", () => {
    expect(parseViNumber("", price)).toEqual({ kind: "empty" });
    expect(parseViNumber("   ", price)).toEqual({ kind: "empty" });
  });
  it("số âm báo lỗi", () => {
    expect(errorOf("-1,5")).toBe("Giá USD không được âm.");
    expect(errorOf("−1,5")).toBe("Giá USD không được âm.");
  });
  it("nhiều dấu phẩy báo lỗi", () => {
    expect(errorOf("1,2,3")).toBe("Giá USD chỉ có một dấu phẩy thập phân, ví dụ 1,5.");
  });
  it("0 báo lỗi với giá và số lượng, nhưng là 0 hợp lệ với số tiền", () => {
    expect(errorOf("0")).toBe("Giá USD phải lớn hơn 0.");
    expect(errorOf("0,00", quantity)).toBe("Số lượng phải lớn hơn 0.");
    expect(value("0,00", amount)).toBe("0");
    expect(normalizeOnBlur("0", amount).text).toBe("0,00");
  });
  it("số lượng nhận tới 6 chữ số lẻ và từ chối chữ số lẻ thứ bảy", () => {
    expect(value("0,000001", quantity)).toBe("0.000001");
    expect(errorOf("0,0000001", quantity)).toBe("Số lượng tối đa 6 chữ số lẻ.");
  });
  it("số tiền USD tối đa 2 chữ số lẻ", () => {
    expect(value("50,00", amount)).toBe("50");
    expect(errorOf("50,001", amount)).toBe("Số tiền USD tối đa 2 chữ số lẻ.");
  });
  it("chữ cái và ký hiệu lạ báo lỗi", () => {
    expect(errorOf("1a5")).toBe("Giá USD chỉ gồm chữ số, dấu chấm nhóm nghìn và dấu phẩy thập phân.");
  });
  it("thiếu chữ số sau dấu phẩy hoặc trước dấu phẩy báo lỗi", () => {
    expect(errorOf("1,")).toBe("Giá USD thiếu chữ số sau dấu phẩy.");
    expect(errorOf(",5")).toBe("Giá USD cần chữ số trước dấu phẩy, ví dụ 0,5.");
  });
  it("số quá 12 chữ số phần nguyên báo lỗi", () => {
    expect(errorOf("1234567890123")).toBe("Giá USD tối đa 12 chữ số phần nguyên.");
  });
});

describe("chuẩn hóa khi rời ô", () => {
  it("1.500 hiển thị 1.500,00 và giữ giá trị 1500", () => {
    const { text, result } = normalizeOnBlur("1.500", price);
    expect(text).toBe("1.500,00");
    expect(result).toEqual({ kind: "value", value: "1500", display: "1.500,00" });
  });
  it("1,5 hiển thị 1,50", () => {
    expect(normalizeOnBlur("1,5", price).text).toBe("1,50");
  });
  it("104,125 giữ nguyên ba chữ số lẻ", () => {
    expect(normalizeOnBlur("104,125", price).text).toBe("104,125");
  });
  it("lỗi giữ nguyên chữ người dùng gõ để sửa", () => {
    expect(normalizeOnBlur("1.5", price).text).toBe("1.5");
  });
  it("giá trị hiển thị và giá trị dùng để tính là cùng một số", () => {
    const shown = normalizeOnBlur("1.500.000,25", price);
    expect(shown.result.kind).toBe("value");
    if (shown.result.kind === "value") {
      expect(shown.text).toBe("1.500.000,25");
      expect(shown.result.value).toBe("1500000.25");
    }
  });
});
