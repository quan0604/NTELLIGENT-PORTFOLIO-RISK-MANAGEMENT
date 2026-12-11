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

export type Vote = "up" | "down" | "neutral";

export interface Gauge {
  up: number;
  neutral: number;
  down: number;
  label: string | null;
}

/** Góc kim: 0 là giảm hết, 90 là cân bằng, 180 là tăng hết. Chưa có nhãn thì không có kim. */
export function needleAngle(gauge: Gauge): number | null {
  const total = gauge.up + gauge.neutral + gauge.down;
  if (gauge.label === null || total === 0) return null;
  return 90 + (90 * (gauge.up - gauge.down)) / total;
}

export function voteText(vote: Vote | null): string {
  if (vote === "up") return "▲ Tăng";
  if (vote === "down") return "▼ Giảm";
  return vote === "neutral" ? "● Trung tính" : "—";
}

const MEANINGS: Record<string, Record<Vote, string>> = {
  band: { up: "Lực tăng đang trội", down: "Lực giảm đang trội", neutral: "Hai phía cân bằng" },
  macd: { up: "Đà tăng đang mạnh lên", down: "Đà tăng đang yếu đi", neutral: "Đà đi ngang" },
  momentum10: { up: "Cao hơn 10 phiên trước", down: "Thấp hơn 10 phiên trước", neutral: "Bằng 10 phiên trước" },
  average: { up: "Giá nằm trên đường", down: "Giá nằm dưới đường", neutral: "Giá chạm đường" },
};

export function indicatorMeaning(key: string, vote: Vote | null): string {
  if (vote === null) return "Chưa đủ dữ liệu";
  const group = key === "rsi14" || key === "stoch14" ? "band" : key === "macd" || key === "momentum10" ? key : "average";
  return MEANINGS[group][vote];
}
