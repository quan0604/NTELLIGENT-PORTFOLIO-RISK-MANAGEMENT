import type { PriceActionConfig } from "../chart/drawing/price-action";
import { getIndicatorDef, toggleIndicator, type ActiveIndicator, type IndicatorId } from "../chart/indicators";
import type { ChartCommandItem } from "./types";

export function applyIndicatorAction(
  current: readonly ActiveIndicator[],
  action: "enable" | "disable" | "toggle",
  indicators: readonly IndicatorId[],
): { next: ActiveIndicator[]; limitBlocked: IndicatorId[] } {
  let next: ActiveIndicator[] = [...current];
  const limitBlocked: IndicatorId[] = [];

  for (const id of indicators) {
    if (!getIndicatorDef(id)) continue;
    const isActive = next.some((item) => item.t === id);
    if (action === "enable") {
      if (isActive) continue;
      const result = toggleIndicator(next, id);
      if (result.action === "blocked") {
        limitBlocked.push(id);
      } else {
        next = result.next;
      }
    } else if (action === "disable") {
      if (!isActive) continue;
      const result = toggleIndicator(next, id);
      next = result.next;
    } else {
      const result = toggleIndicator(next, id);
      if (result.action === "blocked") {
        limitBlocked.push(id);
      } else {
        next = result.next;
      }
    }
  }

  return { next, limitBlocked };
}

export function applyPriceActionCommand(
  current: PriceActionConfig,
  action: "enable" | "disable" | "toggle",
  features: readonly ("fvg" | "orderBlock" | "liquidity")[],
): PriceActionConfig {
  const next: PriceActionConfig = { ...current };
  for (const feature of features) {
    if (action === "enable") next[feature] = true;
    else if (action === "disable") next[feature] = false;
    else next[feature] = !next[feature];
  }
  return next;
}

export function resolvePendingChartCommand(
  item: ChartCommandItem,
  state: {
    activeSymbol: string | null;
    chartReady: boolean;
    hasBars: boolean;
    chartError: boolean;
  },
): "run" | "wait" | "drop_error" {
  const { command } = item;

  if (command.kind === "draw_horizontal") {
    const target = command.targetSymbol?.trim().toLocaleUpperCase("en-US");
    const active = state.activeSymbol?.trim().toLocaleUpperCase("en-US");
    if (target && target !== active) return "wait";
    if (state.chartError) return "drop_error";
    if (!state.chartReady || !state.hasBars) return "wait";
    return "run";
  }

  if (command.kind === "open_replay") {
    const target = command.targetSymbol?.trim().toLocaleUpperCase("en-US");
    const active = state.activeSymbol?.trim().toLocaleUpperCase("en-US");
    if (target && target !== active) return "wait";
    if (state.chartError) return "drop_error";
    if (!state.chartReady) return "wait";
    return "run";
  }

  if (command.kind === "view" && command.reset_view) {
    const target = command.symbol?.trim().toLocaleUpperCase("en-US");
    const active = state.activeSymbol?.trim().toLocaleUpperCase("en-US");
    if (target && target !== active) return "wait";
    if (state.chartError) return "drop_error";
    if (!state.chartReady) return "wait";
    return "run";
  }

  return "run";
}
