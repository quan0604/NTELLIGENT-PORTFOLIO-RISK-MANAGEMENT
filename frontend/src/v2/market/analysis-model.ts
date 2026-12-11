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

export interface SeasonPoint {
  date: string;
  percent: string;
}

/** Thứ tự ngày trong năm (1 đến 366), tính bằng UTC để không lệch múi giờ. */
export function dayOfYear(iso: string): number {
  const [year, month, day] = iso.split("-").map(Number);
  return Math.round((Date.UTC(year, month - 1, day) - Date.UTC(year, 0, 1)) / 86_400_000) + 1;
}

/** Biên trục dọc, làm tròn ra bội số của 10 và luôn chứa mốc 0. */
export function seasonRange(years: readonly { points: readonly SeasonPoint[] }[]): [number, number] {
  const values = years.flatMap((year) => year.points.map((point) => Number(point.percent)));
  const low = Math.floor(Math.min(0, ...values) / 10) * 10;
  const high = Math.ceil(Math.max(0, ...values) / 10) * 10;
  return low === high ? [low - 10, high + 10] : [low, high];
}

/** Số khoảng tối đa giữa hai vạch trên trục. Biên rộng hơn thì bước lớn hơn, nên số vạch luôn bị chặn. */
export const MAX_SEASON_INTERVALS = 12;

// Dãy bước 10, 20, 50, 100, 200, 500, ... (mỗi cấp 10 lần) để bước luôn là số tròn dễ đọc.
const SEASON_STEPS: readonly number[] = (() => {
  const steps: number[] = [];
  for (let power = 10; power <= 1e300; power *= 10) steps.push(power, 2 * power, 5 * power);
  return steps;
})();

/**
 * Vạch dọc của trục trong [low, high]. Bước nhỏ nhất trong dãy để không quá MAX_SEASON_INTERVALS khoảng,
 * nên biên thường giữ bước 10 và biên rất lớn không tạo hàng triệu vạch. Vạch là `first + i * step`,
 * không cộng dồn, nên không bị kẹt khi giá trị lớn. Mốc 0 luôn nằm trong danh sách vì 0 là bội của mọi bước.
 */
export function seasonTicks(low: number, high: number): number[] {
  const span = high - low;
  if (!Number.isFinite(span) || span < 0) return [];
  const step = SEASON_STEPS.find((candidate) => span / candidate <= MAX_SEASON_INTERVALS) ?? SEASON_STEPS[SEASON_STEPS.length - 1];
  const first = Math.ceil(low / step) * step + 0; // + 0 đổi -0 thành 0
  const last = Math.floor(high / step) * step;
  const count = Math.max(0, Math.round((last - first) / step) + 1);
  return Array.from({ length: count }, (_, i) => first + i * step);
}

export function seasonPath(points: readonly SeasonPoint[], range: [number, number], width: number, height: number): string {
  const [low, high] = range;
  return points
    .map((point, i) => {
      const x = ((dayOfYear(point.date) - 1) / 365) * width;
      const y = ((high - Number(point.percent)) / (high - low)) * height;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join("");
}

/** Ngưỡng hiển thị: chỉ vẽ khi có ít nhất một năm có ba điểm giá trở lên. Dưới ngưỡng, giao diện ghi "Chưa đủ dữ liệu". */
export function seasonEnough(years: readonly { points: readonly SeasonPoint[] }[]): boolean {
  return years.some((year) => year.points.length >= 3);
}

export function indicatorMeaning(key: string, vote: Vote | null): string {
  if (vote === null) return "Chưa đủ dữ liệu";
  const group = key === "rsi14" || key === "stoch14" ? "band" : key === "macd" || key === "momentum10" ? key : "average";
  return MEANINGS[group][vote];
}

/** Chữ so với dự báo. Chỉ có khi sự kiện đã công bố đủ số liệu; chưa có thì chuỗi rỗng. */
export type Surprise = "above" | "below" | "inline" | null;

export function surpriseText(surprise: Surprise): string {
  if (surprise === "above") return "▲ cao hơn dự báo";
  if (surprise === "below") return "▼ thấp hơn dự báo";
  return surprise === "inline" ? "● đúng dự báo" : "";
}

const EVENT_TIME = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit",
  month: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Ho_Chi_Minh",
});

/** "dd/mm hh:mm" theo giờ Việt Nam. */
export function eventTimeText(iso: string): string {
  const parts = Object.fromEntries(EVENT_TIME.formatToParts(new Date(iso)).map((p) => [p.type, p.value]));
  return `${parts.day}/${parts.month} ${parts.hour}:${parts.minute}`;
}

/** Nhãn đọc được cho mức quan trọng 1 đến 3 (vạch trên lịch). */
export function importanceText(level: number): string {
  if (level >= 3) return "Quan trọng cao";
  return level === 2 ? "Quan trọng vừa" : "Quan trọng thấp";
}

const RECENT_RELEASE_MS = 10 * 60 * 1000;

/** Sự kiện công bố trong 10 phút vừa qua theo đồng hồ của trình duyệt. Mốc chưa tới thì không tô nổi. */
export function justReleased(releaseAt: string, nowMs: number): boolean {
  const at = Date.parse(releaseAt);
  return at <= nowMs && nowMs - at < RECENT_RELEASE_MS;
}

/** Sự kiện chưa công bố đầu tiên (danh sách sắp theo giờ). Chỉ dòng này hiện "Sắp công bố". */
export function upcomingEventId(events: readonly { id: string; released: boolean }[]): string | null {
  return events.find((event) => !event.released)?.id ?? null;
}
