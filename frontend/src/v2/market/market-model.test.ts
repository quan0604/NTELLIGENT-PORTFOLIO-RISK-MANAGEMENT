import { describe, expect, it } from "vitest";
import { averageCost, marketHash, movingAverage, parseMarketHash, snapToBars, toChartSeries, tradeMarkers } from "./market-model";

const aapl = { id: "1", symbol: "AAPL", exchange: "XNAS" };
const v2Buy = { type: "buy", asset_id: "1", symbol: "AAPL", trade_date: "2026-10-13", quantity: "10", price: "100" };
const v1Sell = { type: "sell", symbol: "AAPL", trade_date: "2026-10-12", quantity: "2", price: "101" };
const otherAsset = { type: "buy", asset_id: "9", symbol: "AAPL", trade_date: "2026-10-13", quantity: "1", price: "1" };
const deposit = { type: "deposit", symbol: null, trade_date: "2026-10-13", quantity: null, price: null };

describe("market-model", () => {
  it("vẽ nến phẳng khi chỉ có giá đóng", () => {
    const series = toChartSeries([{ date: "2026-10-13", open: null, high: null, low: null, close: "100", volume: null }]);
    expect(series.candles[0]).toEqual({ time: "2026-10-13", open: 100, high: 100, low: 100, close: 100 });
    expect(series.volumes).toEqual([]);
  });
  it("MA chưa đủ phiên thì null", () => expect(movingAverage([1, 2, 3], 2)).toEqual([null, 1.5, 2.5]));
  it("đánh dấu cả giao dịch kiểu cũ và kiểu mới, đúng mã", () => {
    expect(tradeMarkers([v2Buy, v1Sell, otherAsset, deposit], aapl).map((m) => [m.time, m.side])).toEqual([
      ["2026-10-12", "sell"],
      ["2026-10-13", "buy"],
    ]);
  });
  it("khi thiếu asset_id thì so sàn theo exchange_mic", () => {
    const otherExchange = { type: "buy", symbol: "AAPL", exchange_mic: "XNYS", trade_date: "2026-10-14", quantity: "1", price: "2" };
    const sameExchange = { type: "buy", symbol: "AAPL", exchange_mic: "XNAS", trade_date: "2026-10-15", quantity: "1", price: "2" };
    expect(tradeMarkers([otherExchange, sameExchange], aapl).map((m) => m.time)).toEqual(["2026-10-15"]);
  });
  it("dời dấu về nến kế tiếp, bỏ dấu ngoài khoảng xem", () => {
    const markers = tradeMarkers([v2Buy], aapl);
    expect(snapToBars(markers, ["2026-10-09", "2026-10-16"])[0].time).toBe("2026-10-16");
    expect(snapToBars(markers, ["2026-11-01"])).toEqual([]);
  });
  it("giá vốn lấy từ vị thế của đúng mã", () => {
    expect(averageCost([{ symbol: "AAPL", average_cost: "99.5" }], aapl)).toBe(99.5);
    expect(averageCost([], aapl)).toBeNull();
  });
  it("giá vốn bỏ qua vị thế của mã khác khi có nhiều vị thế", () => {
    const positions = [
      { symbol: "MSFT", exchange: "XNAS", average_cost: "300" },
      { symbol: "AAPL", exchange: "XNAS", average_cost: "99.5" },
    ];
    expect(averageCost(positions, aapl)).toBe(99.5);
    expect(averageCost([{ symbol: "AAPL", exchange: "XNYS", average_cost: "50" }], aapl)).toBeNull();
  });
  it("đọc và ghi địa chỉ trang", () => {
    expect(parseMarketHash("#/ma?a=3")).toEqual({ assetId: "3", tab: "tong-quan" });
    expect(parseMarketHash("#/ma")).toEqual({ assetId: null, tab: "tong-quan" });
    expect(marketHash("3", "abc")).toBe("#/ma?a=3&tab=tong-quan&p=abc");
  });
});
