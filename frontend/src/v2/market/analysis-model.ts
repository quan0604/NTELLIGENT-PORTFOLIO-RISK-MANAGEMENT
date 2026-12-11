import { movingAverage, type CandleBar, type TradeMarker } from "./market-model";

/** MA tính trên cả lịch sử rồi chỉ lấy các ngày đang hiển thị, để khung ngắn vẫn có đủ đường. */
export function averageOnVisible(history: readonly CandleBar[], visible: readonly CandleBar[], n: number) {
  const averages = movingAverage(history.map((bar) => Number(bar.close)), n);
  const byDate = new Map(history.map((bar, i) => [bar.date, averages[i]]));
  return visible.flatMap((bar) => {
    const value = byDate.get(bar.date);
    return value === undefined || value === null ? [] : [{ time: bar.date, value }];
  });
}

export function chartLegend(markers: readonly TradeMarker[], hasAverageCost: boolean): string {
  return [
    markers.some((m) => m.side === "buy") ? "▲ Mua" : null,
    markers.some((m) => m.side === "sell") ? "▼ Bán" : null,
    hasAverageCost ? "- - Giá vốn" : null,
  ]
    .filter((part) => part !== null)
    .join(" · ");
}
