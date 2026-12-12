import { describe, expect, it } from "vitest";
import { INTERVAL_OPTIONS, RANGE_PRESETS, parseWorkspaceHash, priceDigitsOf, workspaceHash } from "./workspace-model";

describe("hash và khung của Bàn biểu đồ", () => {
  it("đọc mã và khung từ hash", () => {
    expect(parseWorkspaceHash("#/bieu-do?s=BTCUSDT&i=1h")).toEqual({ symbol: "BTCUSDT", interval: "1h" });
  });

  it("hash thiếu mã hoặc khung không hợp lệ thì rơi về 5 phút và mã null", () => {
    expect(parseWorkspaceHash("#/bieu-do")).toEqual({ symbol: null, interval: "5m" });
    expect(parseWorkspaceHash("#/bieu-do?s=XAUUSD&i=7m")).toEqual({ symbol: "XAUUSD", interval: "5m" });
    expect(parseWorkspaceHash("#/bieu-do?s=%20%20&i=1d")).toEqual({ symbol: null, interval: "1d" });
  });

  it("mã trong hash được chuyển thành chữ hoa", () => {
    expect(parseWorkspaceHash("#/bieu-do?s=btcusdt")).toEqual({ symbol: "BTCUSDT", interval: "5m" });
  });

  it("workspaceHash tạo đúng chuỗi và đọc lại được", () => {
    expect(workspaceHash("XAUUSD", "5m")).toBe("#/bieu-do?s=XAUUSD&i=5m");
    expect(parseWorkspaceHash(workspaceHash("XAUUSD", "5m"))).toEqual({ symbol: "XAUUSD", interval: "5m" });
    expect(workspaceHash(null, "1d")).toBe("#/bieu-do?i=1d");
  });

  it("có đủ sáu khung giờ theo đúng thứ tự", () => {
    expect(INTERVAL_OPTIONS.map((option) => option.value)).toEqual(["1m", "5m", "15m", "1h", "4h", "1d"]);
  });

  it("RANGE_PRESETS 1D dùng khung 5 phút với 288 nến", () => {
    expect(RANGE_PRESETS["1D"].interval).toBe("5m");
    expect(RANGE_PRESETS["1D"].bars(new Date("2026-12-12T12:00:00Z"))).toBe(288);
  });

  it("RANGE_PRESETS YTD đếm từ đầu năm theo UTC; 5Y và ALL bị chặn ở 1500 nến", () => {
    const now = new Date("2026-12-12T12:00:00Z");
    expect(RANGE_PRESETS.YTD.bars(now)).toBe(346);
    expect(RANGE_PRESETS["5Y"].bars(now)).toBe(1500);
    expect(RANGE_PRESETS.ALL.bars(now)).toBe(1500);
  });

  it("priceDigitsOf lấy số chữ số thập phân của mã", () => {
    expect(priceDigitsOf({ price_decimals: 4 })).toBe(4);
    expect(priceDigitsOf({ price_decimals: 2 })).toBe(2);
  });
});
