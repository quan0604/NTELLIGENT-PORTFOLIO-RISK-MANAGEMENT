export interface CandleBar {
  date: string;
  open: string | null;
  high: string | null;
  low: string | null;
  close: string;
  volume: number | null;
}

/** Dòng thiếu giá mở/cao/thấp vẽ thành nến phẳng tại giá đóng; thiếu khối lượng thì không vẽ cột. */
export function toChartSeries(bars: readonly CandleBar[]) {
  const candles = bars.map((bar) => {
    const close = Number(bar.close);
    const value = (text: string | null) => (text === null ? close : Number(text));
    return { time: bar.date, open: value(bar.open), high: value(bar.high), low: value(bar.low), close };
  });
  const volumes = bars.flatMap((bar, i) =>
    bar.volume === null ? [] : [{ time: bar.date, value: bar.volume, up: candles[i].close >= candles[i].open }],
  );
  return { candles, volumes };
}

export function movingAverage(values: readonly number[], n: number): (number | null)[] {
  let sum = 0;
  return values.map((value, i) => {
    sum += value;
    if (i >= n) sum -= values[i - n];
    return i >= n - 1 ? sum / n : null;
  });
}

export interface MarketAsset {
  id: string;
  symbol: string;
  exchange: string;
}

/** Danh mục kiểu cũ trả giao dịch chỉ có `symbol`; danh mục v2 có thêm `asset_id` và `exchange_mic`. */
export interface TradeRow {
  type: string;
  trade_date: string;
  quantity: string | null;
  price: string | null;
  symbol?: string | null;
  asset_id?: string | null;
  exchange_mic?: string | null;
}

export interface TradeMarker {
  time: string;
  side: "buy" | "sell";
  quantity: string;
  price: string;
}

export function isSameAsset(row: TradeRow, asset: MarketAsset): boolean {
  if (row.asset_id) return row.asset_id === asset.id;
  if (row.symbol !== asset.symbol) return false;
  return !row.exchange_mic || row.exchange_mic === asset.exchange;
}

export function tradeMarkers(rows: readonly TradeRow[], asset: MarketAsset): TradeMarker[] {
  return rows
    .flatMap((row): TradeMarker[] =>
      (row.type === "buy" || row.type === "sell") && row.quantity !== null && row.price !== null && isSameAsset(row, asset)
        ? [{ time: row.trade_date, side: row.type, quantity: row.quantity, price: row.price }]
        : [],
    )
    .sort((a, b) => a.time.localeCompare(b.time));
}

/** Dời dấu về nến đầu tiên có ngày >= ngày giao dịch (nghỉ lễ, nến tuần). Ngoài khoảng đang xem thì bỏ. */
export function snapToBars(markers: readonly TradeMarker[], barDates: readonly string[]): TradeMarker[] {
  return markers.flatMap((marker) => {
    if (barDates.length === 0 || marker.time < barDates[0]) return [];
    const time = barDates.find((day) => day >= marker.time);
    return time === undefined ? [] : [{ ...marker, time }];
  });
}

export function averageCost(
  positions: readonly { symbol: string; exchange?: string; average_cost: string }[],
  asset: MarketAsset,
): number | null {
  const found = positions.find((p) => p.symbol === asset.symbol && (!p.exchange || p.exchange === asset.exchange));
  return found ? Number(found.average_cost) : null;
}

export const MARKET_TABS = ["tong-quan", "tin-tuc", "ky-thuat", "mua-vu", "lich"] as const;
export type MarketTab = (typeof MARKET_TABS)[number];

export function parseMarketHash(hash: string): { assetId: string | null; tab: MarketTab } {
  const query = new URLSearchParams(hash.split("?")[1] ?? "");
  const tab = MARKET_TABS.find((item) => item === query.get("tab")) ?? "tong-quan";
  return { assetId: query.get("a"), tab };
}

export function marketHash(assetId: string, portfolioId: string | null, tab: MarketTab = "tong-quan"): string {
  const query = new URLSearchParams({ a: assetId, tab });
  if (portfolioId !== null) query.set("p", portfolioId);
  return `#/ma?${query.toString()}`;
}
