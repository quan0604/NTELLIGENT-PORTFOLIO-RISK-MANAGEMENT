import type { AiChartSummary, AiFact, AiUserContext } from "../../api/aiChat";
import type { InstrumentRow, WsInterval } from "../../api/workspace";
import type { RouteId } from "../router";
import type { EconomicEvent } from "../../api/market";
import { routeTitle } from "../shell/Topbar";

export interface BuildUserContextInput {
  routeId: RouteId;
  activePortfolio?: { name?: string | null; base_currency?: string | null } | null;
  portfolioCount?: number;
  instrument?: InstrumentRow | null;
  interval?: WsInterval;
  livePrice?: number | null;
  dayChangePct?: number | null;
  chartSummary?: AiChartSummary | null;
  economicEvents?: readonly EconomicEvent[] | null;
  now?: Date;
}

function formatDateIso(date: Date): string {
  const y = date.getUTCFullYear();
  const m = String(date.getUTCMonth() + 1).padStart(2, "0");
  const d = String(date.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function computeChartSummary(
  symbol: string,
  interval: WsInterval,
  bars: readonly { close: string; high: string; low: string }[],
): AiChartSummary | null {
  if (!symbol || bars.length === 0) return null;
  const firstClose = Number(bars[0].close);
  const lastClose = Number(bars[bars.length - 1].close);
  let high = -Infinity;
  let low = Infinity;
  for (const bar of bars) {
    const h = Number(bar.high);
    const l = Number(bar.low);
    if (Number.isFinite(h) && h > high) high = h;
    if (Number.isFinite(l) && l < low) low = l;
  }
  return {
    id: "price_series",
    title: `Biểu đồ ${symbol} (${interval})`,
    symbol,
    interval,
    start_value: Number.isFinite(firstClose) ? firstClose : undefined,
    end_value: Number.isFinite(lastClose) ? lastClose : undefined,
    high: Number.isFinite(high) ? high : undefined,
    low: Number.isFinite(low) ? low : undefined,
    note: `${bars.length} nến đang được tổng hợp; giá đầu kỳ là giá đóng cửa của nến đầu tiên, giá cuối kỳ là giá đóng cửa của nến cuối cùng. Cao/thấp là cực trị trong tập nến này, không mặc định là giá cao/thấp trong ngày.`,
  };
}

export function buildUserContext(input: BuildUserContextInput): AiUserContext {
  const baseCurrency: "VND" | "USD" = input.activePortfolio?.base_currency === "USD" ? "USD" : "VND";
  const facts: AiFact[] = [];

  if (input.instrument && (input.routeId === "bieu-do" || input.routeId === "phan-tich")) {
    const rawLast = input.livePrice ?? (input.instrument.last !== null ? Number(input.instrument.last) : null);
    facts.push({
      id: "symbol",
      label: "Mã đang xem",
      value: input.instrument.symbol,
    });
    if (rawLast !== null && Number.isFinite(rawLast)) {
      facts.push({
        id: "last_price",
        label: `Giá ${input.instrument.symbol}`,
        value: rawLast,
        unit: input.instrument.quote_currency,
      });
    }
    const change = input.dayChangePct ?? (input.instrument.day_change_pct !== null ? Number(input.instrument.day_change_pct) : null);
    if (change !== null && Number.isFinite(change)) {
      facts.push({
        id: "day_change_pct",
        label: "Biến động ngày",
        value: Number(change.toFixed(2)),
        unit: "%",
      });
    }
  } else if (
    input.routeId === "tong-quan" ||
    input.routeId === "danh-muc" ||
    input.routeId === "rui-ro" ||
    input.routeId === "bao-cao"
  ) {
    if (input.activePortfolio?.name) {
      facts.push({
        id: "portfolio_name",
        label: "Danh mục đang mở",
        value: String(input.activePortfolio.name),
      });
    }
    if (typeof input.portfolioCount === "number" && input.portfolioCount >= 0) {
      facts.push({
        id: "portfolio_count",
        label: "Số danh mục",
        value: input.portfolioCount,
      });
    }
  }

  if (input.economicEvents) {
    for (const [index, event] of input.economicEvents.slice(0, 10).entries()) {
      const value = (v: string | null | undefined) => v == null || v === "" ? "không có" : v;
      facts.push({
        id: `economic_event_${index + 1}`,
        label: `Lịch kinh tế: ${event.title.slice(0, 160)}`,
        value: `Quốc gia ${event.country}; kỳ ${value(event.period)}; trạng thái ${value(event.status)}; thực tế ${event.released && (!event.status || event.status === "released") ? value(event.actual) : "chưa công bố"}; dự báo ${value(event.forecast)}; kỳ trước ${value(event.previous)}; đơn vị ${value(event.unit)}; ${event.is_simulated ? "dữ liệu mô phỏng" : "dữ liệu không mô phỏng"}. Ngày/kỳ dữ liệu không phải giờ công bố được xác minh.`,
      });
    }
  }

  const charts: AiChartSummary[] =
    input.routeId === "bieu-do" && input.chartSummary
      ? [
          {
            id: input.chartSummary.id,
            title: input.chartSummary.title,
            symbol: input.chartSummary.symbol,
            period: input.chartSummary.period,
            interval: input.chartSummary.interval,
            start_value: input.chartSummary.start_value,
            end_value: input.chartSummary.end_value,
            high: input.chartSummary.high,
            low: input.chartSummary.low,
            max_drawdown_pct: input.chartSummary.max_drawdown_pct,
            note: input.chartSummary.note,
          },
        ]
      : [];

  return {
    current_page: input.routeId,
    portfolio_label: input.activePortfolio?.name ? String(input.activePortfolio.name) : undefined,
    base_currency: baseCurrency,
    as_of: formatDateIso(input.now ?? new Date()),
    facts,
    charts,
  };
}

export function summarizeContextLabel(input: {
  routeId: RouteId;
  instrumentSymbol?: string | null;
  interval?: WsInterval;
  portfolioName?: string | null;
}): string {
  const title = routeTitle(input.routeId);
  if (input.routeId === "bieu-do" && input.instrumentSymbol) {
    return input.interval ? `${title} · ${input.instrumentSymbol} (${input.interval})` : `${title} · ${input.instrumentSymbol}`;
  }
  if (input.routeId === "phan-tich" && input.instrumentSymbol) {
    return `${title} · ${input.instrumentSymbol}`;
  }
  if (input.portfolioName) {
    return `${title} · ${input.portfolioName}`;
  }
  return title;
}
