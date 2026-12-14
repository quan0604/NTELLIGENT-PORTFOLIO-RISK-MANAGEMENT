import type { Bar } from "../engine/scales";
import { atr } from "../indicators";

export interface Gap {
  startIndex: number;
  endIndex: number | null;
  top: number;
  bottom: number;
  kind: "up" | "down";
  filled: boolean;
}

export interface OrderBlock {
  index: number;
  top: number;
  bottom: number;
  kind: "up" | "down";
}

export interface LiquidityLevel {
  price: number;
  touches: number;
  side: "high" | "low";
}

export interface PriceActionConfig {
  fvg: boolean;
  orderBlock: boolean;
  liquidity: boolean;
}

export interface ComputedPriceAction {
  gaps: Gap[];
  orderBlocks: OrderBlock[];
  liquidity: LiquidityLevel[];
}

export function findFairValueGaps(bars: readonly Bar[]): Gap[] {
  const gaps: Gap[] = [];
  for (let i = 2; i < bars.length; i += 1) {
    const prev2 = bars[i - 2];
    const curr = bars[i];
    if (curr.l > prev2.h) {
      const bottom = prev2.h;
      const top = curr.l;
      let filled = false;
      let endIndex: number | null = null;
      for (let j = i + 1; j < bars.length; j += 1) {
        if (bars[j].c <= top) {
          filled = true;
          endIndex = j;
          break;
        }
      }
      gaps.push({ startIndex: i, endIndex, top, bottom, kind: "up", filled });
    } else if (curr.h < prev2.l) {
      const bottom = curr.h;
      const top = prev2.l;
      let filled = false;
      let endIndex: number | null = null;
      for (let j = i + 1; j < bars.length; j += 1) {
        if (bars[j].c >= bottom) {
          filled = true;
          endIndex = j;
          break;
        }
      }
      gaps.push({ startIndex: i, endIndex, top, bottom, kind: "down", filled });
    }
  }
  return gaps;
}

export function findOrderBlocks(bars: readonly Bar[], atrPeriod = 14, impulse = 1.5): OrderBlock[] {
  if (bars.length < 2) return [];
  const atrSeries = atr(bars, atrPeriod);
  const blocks: OrderBlock[] = [];
  for (let i = 1; i < bars.length; i += 1) {
    const atrVal = atrSeries[i];
    if (atrVal === null || !Number.isFinite(atrVal) || atrVal <= 0) continue;
    const candle = bars[i];
    const body = Math.abs(candle.c - candle.o);
    if (body <= impulse * atrVal) continue;
    const isBullishImpulse = candle.c > candle.o;
    for (let j = i - 1; j >= 0; j -= 1) {
      const prev = bars[j];
      const isOpposite = isBullishImpulse ? prev.c < prev.o : prev.c > prev.o;
      if (isOpposite) {
        blocks.push({
          index: j,
          bottom: prev.l,
          top: prev.h,
          kind: isBullishImpulse ? "up" : "down",
        });
        break;
      }
    }
  }
  return blocks;
}

export function findLiquidityLevels(bars: readonly Bar[], tolerance = 0.0005): LiquidityLevel[] {
  if (bars.length < 5) return [];
  const swingHighs: number[] = [];
  const swingLows: number[] = [];

  for (let i = 2; i <= bars.length - 3; i += 1) {
    const h = bars[i].h;
    const l = bars[i].l;
    if (h >= bars[i - 1].h && h >= bars[i - 2].h && h >= bars[i + 1].h && h >= bars[i + 2].h) {
      swingHighs.push(h);
    }
    if (l <= bars[i - 1].l && l <= bars[i - 2].l && l <= bars[i + 1].l && l <= bars[i + 2].l) {
      swingLows.push(l);
    }
  }

  const cluster = (prices: number[], side: "high" | "low"): LiquidityLevel[] => {
    const groups: { sum: number; anchor: number; touches: number }[] = [];
    for (const p of prices) {
      let matched = false;
      for (const g of groups) {
        const denom = Math.max(Math.abs(p), Math.abs(g.anchor), 1e-9);
        if (Math.abs(p - g.anchor) / denom <= tolerance) {
          g.sum += p;
          g.touches += 1;
          matched = true;
          break;
        }
      }
      if (!matched) {
        groups.push({ sum: p, anchor: p, touches: 1 });
      }
    }
    return groups
      .filter((g) => g.touches >= 2)
      .map((g) => ({ price: g.sum / g.touches, touches: g.touches, side }));
  };

  return [...cluster(swingHighs, "high"), ...cluster(swingLows, "low")];
}

export function computePriceAction(bars: readonly Bar[], config: PriceActionConfig): ComputedPriceAction {
  return {
    gaps: config.fvg ? findFairValueGaps(bars) : [],
    orderBlocks: config.orderBlock ? findOrderBlocks(bars) : [],
    liquidity: config.liquidity ? findLiquidityLevels(bars) : [],
  };
}
