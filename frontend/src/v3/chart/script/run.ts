import type { Bar } from "../engine/scales";
import { ema, sma, type ComputedSeries, type ComputedSubPane } from "../indicators";
import type { CompiledProgram, ScriptRule } from "./compile";

export interface ScriptTrade {
  ei: number;
  ep: number;
  xi: number | null;
  xp: number;
  eq: number;
  pnl: number;
  open?: boolean;
}

export interface ScriptStats {
  net: number;
  n: number;
  win: number;
  pf: number | null;
  mdd: number;
  open: boolean;
  netPct: number;
  closedTrades: number;
  winRatePct: number;
  profitFactor: number | null;
  maxDrawdownPct: number;
}

export interface RunResult {
  over: ComputedSeries[];
  sub: ComputedSubPane | null;
  lines: { values: (number | null)[]; color: string }[];
  pane: "price" | "sub";
  trades: ScriptTrade[];
  equity: number[];
  stats: ScriptStats | null;
}

const INITIAL_EQUITY = 10_000;

/**
 * RSI làm mượt Wilder hỗ trợ chuỗi có `null` ở đầu (warm-up) hoặc khoảng trống ở giữa.
 * Khi gặp `null` / non-finite, bộ làm mượt đặt lại và chỉ phát giá trị mới sau khi có đủ
 * `n` biến động liên tiếp hợp lệ (`n + 1` giá trị hợp lệ liên tiếp), giữ nguyên chỉ số thời gian.
 */
export function rsiNullable(values: readonly (number | null)[], n = 14): (number | null)[] {
  const out = new Array<number | null>(values.length).fill(null);
  if (n <= 0 || values.length <= n) return out;

  let hasPrev = false;
  let prevVal = 0;
  let diffCount = 0;
  let gain = 0;
  let loss = 0;

  for (let i = 0; i < values.length; i += 1) {
    const val = values[i];
    if (val === null || !Number.isFinite(val)) {
      hasPrev = false;
      diffCount = 0;
      gain = 0;
      loss = 0;
      continue;
    }
    if (!hasPrev) {
      hasPrev = true;
      prevVal = val;
      continue;
    }
    const ch = val - prevVal;
    prevVal = val;
    const up = Math.max(ch, 0);
    const dn = Math.max(-ch, 0);
    diffCount += 1;
    if (diffCount < n) {
      gain += up;
      loss += dn;
    } else if (diffCount === n) {
      gain = (gain + up) / n;
      loss = (loss + dn) / n;
      out[i] = loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss);
    } else {
      gain = (gain * (n - 1) + up) / n;
      loss = (loss * (n - 1) + dn) / n;
      out[i] = loss === 0 ? (gain > 0 ? 100 : 50) : 100 - 100 / (1 + gain / loss);
    }
  }
  return out;
}

export function runScript(bars: readonly Bar[], program: CompiledProgram): RunResult {
  const vars: Record<string, (number | null)[]> = {
    close: bars.map((b) => b.c),
    open: bars.map((b) => b.o),
    high: bars.map((b) => b.h),
    low: bars.map((b) => b.l),
  };

  for (const v of program.vars) {
    if (v.fn === "const") {
      vars[v.id] = bars.map(() => v.len ?? 0);
    } else if (v.fn === "ref") {
      const srcSeries = v.src ? vars[v.src] : undefined;
      vars[v.id] = srcSeries ? srcSeries.slice() : bars.map(() => null);
    } else {
      const srcSeries = v.src ? vars[v.src] : undefined;
      const len = v.len ?? 14;
      if (!srcSeries) {
        vars[v.id] = bars.map(() => null);
      } else if (v.fn === "sma") {
        vars[v.id] = sma(srcSeries, len);
      } else if (v.fn === "ema") {
        vars[v.id] = ema(srcSeries, len);
      } else {
        vars[v.id] = rsiNullable(srcSeries, len);
      }
    }
  }

  const series: ComputedSeries[] = program.plots.map((p) => ({
    vals: vars[p.ref] ?? bars.map(() => null),
    color: p.color,
  }));

  const isRsi =
    program.plots.length === 1
    && program.vars.find((v) => v.id === program.plots[0].ref)?.fn === "rsi";

  const over: ComputedSeries[] = program.overlay ? series : [];
  const sub: ComputedSubPane | null =
    !program.overlay && series.length > 0
      ? {
          id: "script",
          name: program.name,
          series,
          min: isRsi ? 0 : undefined,
          max: isRsi ? 100 : undefined,
          guides: isRsi ? [30, 70] : undefined,
        }
      : null;

  const lines = series.map((s) => ({ values: s.vals, color: s.color }));
  const pane: "price" | "sub" = program.overlay ? "price" : "sub";
  const trades: ScriptTrade[] = [];
  const equity: number[] = [];

  if (!program.isStrategy) {
    return { over, sub, lines, pane, trades, equity, stats: null };
  }

  if (bars.length === 0) {
    return {
      over,
      sub,
      lines,
      pane,
      trades,
      equity,
      stats: {
        net: 0,
        n: 0,
        win: 0,
        pf: null,
        mdd: 0,
        open: false,
        netPct: 0,
        closedTrades: 0,
        winRatePct: 0,
        profitFactor: null,
        maxDrawdownPct: 0,
      },
    };
  }

  let pos: { ei: number; ep: number; eq: number } | null = null;
  let eq = INITIAL_EQUITY;

  const crossed = (rule: ScriptRule, i: number): boolean => {
    const a = vars[rule.a];
    const b = vars[rule.b];
    if (!a || !b) return false;
    const a0 = a[i - 1];
    const a1 = a[i];
    const b0 = b[i - 1];
    const b1 = b[i];
    if (
      a0 === null || a0 === undefined
      || a1 === null || a1 === undefined
      || b0 === null || b0 === undefined
      || b1 === null || b1 === undefined
    ) {
      return false;
    }
    return rule.fn === "crossover" ? a0 <= b0 && a1 > b1 : a0 >= b0 && a1 < b1;
  };

  equity.push(INITIAL_EQUITY);
  for (let i = 1; i < bars.length; i += 1) {
    for (const rule of program.rules) {
      if (!crossed(rule, i)) continue;
      if (rule.act === "entry" && !pos) {
        pos = { ei: i, ep: bars[i].c, eq };
      } else if (rule.act === "close" && pos) {
        const pnl = pos.ep > 0 ? bars[i].c / pos.ep - 1 : 0;
        eq = pos.eq * (1 + pnl);
        trades.push({ ei: pos.ei, ep: pos.ep, xi: i, xp: bars[i].c, eq: pos.eq, pnl });
        pos = null;
      }
    }
    equity.push(pos && pos.ep > 0 ? pos.eq * (bars[i].c / pos.ep) : eq);
  }

  if (pos) {
    const lastIdx = bars.length - 1;
    const lastClose = bars[lastIdx].c;
    const pnl = pos.ep > 0 ? lastClose / pos.ep - 1 : 0;
    trades.push({
      ei: pos.ei,
      ep: pos.ep,
      xi: null,
      xp: lastClose,
      eq: pos.eq,
      pnl,
      open: true,
    });
  }

  const closed = trades.filter((t) => !t.open);
  // Khác biệt prototype được Chủ dự án duyệt: tính profitFactor theo tiền lãi/lỗ thực tế (vốn lúc vào × tỷ suất),
  // không cộng trực tiếp các tỷ suất phần trăm; loại lệnh còn mở.
  let grossWin = 0;
  let grossLoss = 0;
  for (const t of closed) {
    const amount = t.eq * t.pnl;
    if (amount > 0) grossWin += amount;
    else if (amount < 0) grossLoss += -amount;
  }

  let peak = -Infinity;
  let mdd = 0;
  for (const e of equity) {
    if (e > peak) peak = e;
    if (peak > 0) {
      const dd = (peak - e) / peak;
      if (dd > mdd) mdd = dd;
    }
  }

  const lastEq = equity[equity.length - 1] ?? INITIAL_EQUITY;
  const netPct = (lastEq / INITIAL_EQUITY - 1) * 100;
  const winRatePct = closed.length > 0
    ? (closed.filter((t) => t.pnl > 0).length / closed.length) * 100
    : 0;
  const profitFactor = grossLoss > 0 ? grossWin / grossLoss : null;
  const maxDrawdownPct = mdd * 100;
  const hasOpen = trades.some((t) => Boolean(t.open));

  return {
    over,
    sub,
    lines,
    pane,
    trades,
    equity,
    stats: {
      net: netPct,
      n: closed.length,
      win: winRatePct,
      pf: profitFactor,
      mdd: maxDrawdownPct,
      open: hasOpen,
      netPct,
      closedTrades: closed.length,
      winRatePct,
      profitFactor,
      maxDrawdownPct,
    },
  };
}
