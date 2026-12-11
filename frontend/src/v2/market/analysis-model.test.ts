import { describe, expect, it } from "vitest";
import { averageOnVisible, chartLegend, indicatorMeaning, needleAngle, voteText } from "./analysis-model";

const bar = (date: string, close: string) => ({ date, open: null, high: null, low: null, close, volume: null });
const history = [bar("2026-01-01", "1"), bar("2026-01-02", "2"), bar("2026-01-05", "3"), bar("2026-01-06", "4")];

describe("sửa điểm nhỏ giai đoạn 1", () => {
  it("MA lấy từ cả lịch sử cho các ngày đang xem", () =>
    expect(averageOnVisible(history, history.slice(2), 3)).toEqual([
      { time: "2026-01-05", value: 2 },
      { time: "2026-01-06", value: 3 },
    ]));
  it("chú thích chỉ nêu thứ đang có", () => {
    expect(chartLegend([{ time: "2026-01-02", side: "buy", quantity: "1", price: "1" }], true)).toBe("▲ Mua · - - Giá vốn");
    expect(chartLegend([], false)).toBe("");
  });
});

describe("tab Kỹ thuật", () => {
  it("góc kim", () => {
    expect(needleAngle({ up: 0, neutral: 14, down: 0, label: "Trung tính" })).toBe(90);
    expect(needleAngle({ up: 14, neutral: 0, down: 0, label: "Tăng mạnh" })).toBe(180);
    expect(needleAngle({ up: 0, neutral: 0, down: 0, label: null })).toBeNull();
  });
  it("chữ phiếu và ý nghĩa", () => {
    expect(voteText(null)).toBe("—");
    expect(indicatorMeaning("sma20", "up")).toBe("Giá nằm trên đường");
    expect(indicatorMeaning("rsi14", "down")).toBe("Lực giảm đang trội");
    expect(indicatorMeaning("macd", null)).toBe("Chưa đủ dữ liệu");
  });
});
