import { describe, expect, it } from "vitest";
import {
  averageOnVisible,
  chartLegend,
  dayOfYear,
  eventTimeText,
  importanceText,
  indicatorMeaning,
  justReleased,
  needleAngle,
  MAX_SEASON_INTERVALS,
  seasonEnough,
  seasonPath,
  seasonRange,
  seasonTicks,
  surpriseText,
  upcomingEventId,
  voteText,
} from "./analysis-model";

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

describe("tab Mùa vụ", () => {
  it("ngày trong năm", () => {
    expect(dayOfYear("2026-01-01")).toBe(1);
    expect(dayOfYear("2024-12-31")).toBe(366);
  });
  it("biên trục chứa 0 và tròn chục", () => {
    expect(seasonRange([{ points: [{ date: "2026-01-01", percent: "-3.5" }, { date: "2026-02-01", percent: "12" }] }])).toEqual([-10, 20]);
    expect(seasonRange([])).toEqual([-10, 10]);
  });
  it("đường vẽ", () => expect(seasonPath([{ date: "2026-01-01", percent: "0" }], [-10, 10], 365, 100)).toBe("M0.0 50.0"));
  it("vạch trục: biên thường giữ bước 10 và chứa mốc 0", () => {
    expect(seasonTicks(-10, 20)).toEqual([-10, 0, 10, 20]);
  });
  it("vạch trục: biên 0 đến 99999900 không quá số vạch tối đa", () => {
    // Hồi quy: vòng lặp bước 10 cũ tạo 9.999.991 vạch cho biên này.
    expect(seasonTicks(0, 99999900)).toEqual([0, 1e7, 2e7, 3e7, 4e7, 5e7, 6e7, 7e7, 8e7, 9e7]);
  });
  it("vạch trục: biên cỡ 1e18 hữu hạn, tăng dần, không trùng, chứa mốc 0", () => {
    // Hồi quy: vòng lặp bước 10 cũ bị kẹt khi biên cỡ 1e18 vì value + 10 bằng chính value.
    const ticks = seasonTicks(-1e18, 1e18);
    expect(ticks.length).toBeLessThanOrEqual(MAX_SEASON_INTERVALS + 1);
    expect(ticks.every(Number.isFinite)).toBe(true);
    expect(ticks).toContain(0);
    expect(ticks.every((value, i) => i === 0 || value > ticks[i - 1])).toBe(true);
  });
  it("hai phiên chưa đủ để vẽ, ba phiên thì đủ", () => {
    const point = (date: string) => ({ date, percent: "0" });
    expect(seasonEnough([{ points: [point("2026-01-05"), point("2026-01-06")] }])).toBe(false);
    expect(seasonEnough([{ points: [point("2026-01-05"), point("2026-01-06"), point("2026-01-07")] }])).toBe(true);
  });
});

describe("lịch kinh tế và tin tức", () => {
  it("chữ so với dự báo", () => {
    expect(surpriseText("above")).toBe("▲ cao hơn dự báo");
    expect(surpriseText("below")).toBe("▼ thấp hơn dự báo");
    expect(surpriseText("inline")).toBe("● đúng dự báo");
    expect(surpriseText(null)).toBe("");
  });

  it("giờ Việt Nam: 13:30 UTC là 20:30 cùng ngày", () => {
    expect(eventTimeText("2026-12-11T13:30:00Z")).toBe("11/12 20:30");
  });

  it("mức quan trọng có nhãn đọc được", () => {
    expect(importanceText(1)).toBe("Quan trọng thấp");
    expect(importanceText(2)).toBe("Quan trọng vừa");
    expect(importanceText(3)).toBe("Quan trọng cao");
  });

  it("tô nổi sự kiện công bố trong 10 phút vừa qua", () => {
    const now = Date.parse("2026-12-11T13:30:00Z");
    expect(justReleased("2026-12-11T13:25:00Z", now)).toBe(true);
    expect(justReleased("2026-12-11T13:20:00Z", now)).toBe(false);
    expect(justReleased("2026-12-11T13:31:00Z", now)).toBe(false);
  });

  it("“Sắp công bố” là sự kiện chưa công bố đầu tiên, không phải mọi sự kiện chưa công bố", () => {
    const events = [
      { id: "1", released: true },
      { id: "2", released: false },
      { id: "3", released: false },
    ];
    expect(upcomingEventId(events)).toBe("2");
    expect(upcomingEventId([{ id: "1", released: true }])).toBeNull();
  });
});
