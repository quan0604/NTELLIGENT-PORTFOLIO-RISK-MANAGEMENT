import type { Bar } from "../engine/scales";
import { ema, sma, type ComputedSeries, type ComputedSubPane } from "../indicators";
import type { CompiledProgram, ExprNode, StatementNode, StrategyExitSpec } from "./ast";
import {
  atrSeries,
  bbSeries,
  highestSeries,
  lowestSeries,
  macdSeries,
  rsiNullable,
  stdevSeries,
  stochSeries,
  vwapSeries,
  type Series,
} from "./ta";

export { rsiNullable } from "./ta";

export type ScriptExitReason = "signal" | "tp" | "sl" | "reverse" | "liquidation" | "open";

export interface ScriptTrade {
  ei: number;
  ep: number;
  xi: number | null;
  xp: number;
  eq: number;
  pnl: number;
  open?: boolean;
  side: "long" | "short";
  exitReason: ScriptExitReason;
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
  commissionValuePct: number;
  slippageBps: number;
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

type Side = "long" | "short";

interface Position {
  id: string;
  side: Side;
  ei: number;
  ep: number;
  eq: number;
  stop?: number;
  limit?: number;
}

function finiteOrNull(value: number): number | null {
  return Number.isFinite(value) ? value : null;
}

function isFiniteNumber(value: number | null | undefined): value is number {
  return value !== null && value !== undefined && Number.isFinite(value);
}

function constValueOf(expr: ExprNode): number | undefined {
  if (expr.kind === "const" || expr.kind === "input") return expr.value;
  if (expr.kind === "unary" && expr.op === "-") {
    const inner = constValueOf(expr.expr);
    return inner === undefined ? undefined : -inner;
  }
  return undefined;
}

function lenOf(expr: ExprNode | undefined, fallback: number): number {
  const value = expr ? constValueOf(expr) : undefined;
  return value !== undefined && Number.isFinite(value) && value > 0 ? Math.trunc(value) : fallback;
}

export function runScript(bars: readonly Bar[], program: CompiledProgram): RunResult {
  const n = bars.length;
  const env = new Map<string, Series>();
  const nullSeriesArray: (number | null)[] = new Array<number | null>(n).fill(null);

  env.set("open", bars.map((b) => finiteOrNull(b.o)));
  env.set("high", bars.map((b) => finiteOrNull(b.h)));
  env.set("low", bars.map((b) => finiteOrNull(b.l)));
  env.set("close", bars.map((b) => finiteOrNull(b.c)));
  env.set("volume", bars.map((b) => finiteOrNull(b.v)));
  env.set(
    "hlc3",
    bars.map((b) =>
      Number.isFinite(b.h) && Number.isFinite(b.l) && Number.isFinite(b.c)
        ? finiteOrNull((b.h + b.l + b.c) / 3)
        : null,
    ),
  );
  env.set(
    "hl2",
    bars.map((b) => (Number.isFinite(b.h) && Number.isFinite(b.l) ? finiteOrNull((b.h + b.l) / 2) : null)),
  );
  env.set(
    "ohlc4",
    bars.map((b) =>
      Number.isFinite(b.o) && Number.isFinite(b.h) && Number.isFinite(b.l) && Number.isFinite(b.c)
        ? finiteOrNull((b.o + b.h + b.l + b.c) / 4)
        : null,
    ),
  );

  const seriesCache = new Map<ExprNode, Series>();
  const evalExpr = (expr: ExprNode): Series => {
    const cached = seriesCache.get(expr);
    if (cached) return cached;
    const result = evalExprUncached(expr);
    seriesCache.set(expr, result);
    return result;
  };

  const evalExprUncached = (expr: ExprNode): Series => {
    switch (expr.kind) {
      case "const":
      case "input":
        return new Array<number | null>(n).fill(expr.value);
      case "source":
      case "var":
        return env.get(expr.name) ?? nullSeriesArray;
      case "unary": {
        const inner = evalExpr(expr.expr);
        if (expr.op === "-") {
          return inner.map((v) => (isFiniteNumber(v) ? -v : null));
        }
        return inner.map((v) => (isFiniteNumber(v) ? (v === 0 ? 1 : 0) : null));
      }
      case "binary": {
        const a = evalExpr(expr.left);
        const b = evalExpr(expr.right);
        const out = new Array<number | null>(n).fill(null);
        for (let i = 0; i < n; i += 1) {
          const av = a[i];
          const bv = b[i];
          if (expr.op === "and") {
            if (av === 0 || bv === 0) out[i] = 0;
            else if (isFiniteNumber(av) && isFiniteNumber(bv)) out[i] = 1;
            continue;
          }
          if (expr.op === "or") {
            if ((isFiniteNumber(av) && av !== 0) || (isFiniteNumber(bv) && bv !== 0)) out[i] = 1;
            else if (isFiniteNumber(av) && isFiniteNumber(bv)) out[i] = 0;
            continue;
          }
          if (!isFiniteNumber(av) || !isFiniteNumber(bv)) continue;
          switch (expr.op) {
            case "+":
              out[i] = finiteOrNull(av + bv);
              break;
            case "-":
              out[i] = finiteOrNull(av - bv);
              break;
            case "*":
              out[i] = finiteOrNull(av * bv);
              break;
            case "/":
              // Chia cho 0 cho Infinity/NaN -> null, tuyệt đối không lọt số không hữu hạn.
              out[i] = finiteOrNull(av / bv);
              break;
            case "<":
              out[i] = av < bv ? 1 : 0;
              break;
            case "<=":
              out[i] = av <= bv ? 1 : 0;
              break;
            case ">":
              out[i] = av > bv ? 1 : 0;
              break;
            case ">=":
              out[i] = av >= bv ? 1 : 0;
              break;
            case "==":
              out[i] = av === bv ? 1 : 0;
              break;
            case "!=":
              out[i] = av !== bv ? 1 : 0;
              break;
          }
        }
        return out;
      }
      case "call": {
        const argSeries = expr.args.map((arg) => evalExpr(arg));
        switch (expr.fn) {
          case "sma":
            return sma(argSeries[0] ?? nullSeriesArray, lenOf(expr.args[1], 14));
          case "ema":
            return ema(argSeries[0] ?? nullSeriesArray, lenOf(expr.args[1], 14));
          case "rsi":
            return rsiNullable(argSeries[0] ?? nullSeriesArray, lenOf(expr.args[1], 14));
          case "stdev":
            return stdevSeries(argSeries[0] ?? nullSeriesArray, lenOf(expr.args[1], 20));
          case "atr":
            return atrSeries(
              env.get("high") ?? nullSeriesArray,
              env.get("low") ?? nullSeriesArray,
              env.get("close") ?? nullSeriesArray,
              lenOf(expr.args[0], 14),
            );
          case "stoch":
            return stochSeries(
              argSeries[0] ?? nullSeriesArray,
              argSeries[1] ?? nullSeriesArray,
              argSeries[2] ?? nullSeriesArray,
              lenOf(expr.args[3], 14),
            );
          case "highest":
            return highestSeries(argSeries[0] ?? nullSeriesArray, lenOf(expr.args[1], 14));
          case "lowest":
            return lowestSeries(argSeries[0] ?? nullSeriesArray, lenOf(expr.args[1], 14));
          case "vwap": {
            const prices = expr.args.length > 0 ? argSeries[0] : (env.get("hlc3") ?? nullSeriesArray);
            return vwapSeries(prices, env.get("volume") ?? nullSeriesArray);
          }
          case "crossover":
          case "crossunder": {
            const a = argSeries[0] ?? nullSeriesArray;
            const b = argSeries[1] ?? nullSeriesArray;
            const out = new Array<number | null>(n).fill(0);
            for (let i = 1; i < n; i += 1) {
              const a0 = a[i - 1];
              const a1 = a[i];
              const b0 = b[i - 1];
              const b1 = b[i];
              if (!isFiniteNumber(a0) || !isFiniteNumber(a1) || !isFiniteNumber(b0) || !isFiniteNumber(b1)) continue;
              out[i] = expr.fn === "crossover" ? (a0 <= b0 && a1 > b1 ? 1 : 0) : a0 >= b0 && a1 < b1 ? 1 : 0;
            }
            return out;
          }
          case "macd":
          case "bb":
            // Bộ ba giá trị chỉ xuất hiện qua tupleDecl; dùng trong biểu thức đơn lẻ -> null.
            return nullSeriesArray;
        }
        return nullSeriesArray;
      }
      case "index": {
        const base = evalExpr(expr.expr);
        const out = new Array<number | null>(n).fill(null);
        for (let i = expr.offset; i < n; i += 1) {
          const v = base[i - expr.offset];
          out[i] = isFiniteNumber(v) ? v : null;
        }
        return out;
      }
    }
  };

  const plotLines: { values: (number | null)[]; color: string }[] = [];
  const hlineLevels: number[] = [];

  for (const stmt of program.statements) {
    switch (stmt.kind) {
      case "varDecl":
        env.set(stmt.name, evalExpr(stmt.expr));
        break;
      case "tupleDecl": {
        const expr = stmt.expr;
        if (expr.kind === "call" && expr.fn === "macd") {
          const src = evalExpr(expr.args[0]);
          const parts = macdSeries(src, lenOf(expr.args[1], 12), lenOf(expr.args[2], 26), lenOf(expr.args[3], 9));
          env.set(stmt.names[0], parts.macd);
          env.set(stmt.names[1], parts.signal);
          env.set(stmt.names[2], parts.histogram);
        } else if (expr.kind === "call" && expr.fn === "bb") {
          const src = evalExpr(expr.args[0]);
          const mult = constValueOf(expr.args[2]) ?? 2;
          const parts = bbSeries(src, lenOf(expr.args[1], 20), mult);
          env.set(stmt.names[0], parts.mid);
          env.set(stmt.names[1], parts.upper);
          env.set(stmt.names[2], parts.lower);
        } else {
          for (const name of stmt.names) env.set(name, nullSeriesArray);
        }
        break;
      }
      case "plot":
        plotLines.push({ values: [...evalExpr(stmt.expr)], color: stmt.color });
        break;
      case "hline": {
        const series = evalExpr(stmt.level);
        for (let i = series.length - 1; i >= 0; i -= 1) {
          if (isFiniteNumber(series[i])) {
            hlineLevels.push(series[i] as number);
            break;
          }
        }
        break;
      }
      default:
        break;
    }
  }

  const series: ComputedSeries[] = plotLines.map((p) => ({ vals: p.values, color: p.color }));

  const isRsi =
    program.plots.length === 1 &&
    program.vars.find((v) => v.id === program.plots[0].ref)?.fn === "rsi";

  const over: ComputedSeries[] = program.overlay ? series : [];
  const guides = hlineLevels.length > 0 ? hlineLevels : isRsi ? [30, 70] : undefined;
  const sub: ComputedSubPane | null =
    !program.overlay && series.length > 0
      ? {
          id: "script",
          name: program.name,
          series,
          min: isRsi ? 0 : undefined,
          max: isRsi ? 100 : undefined,
          guides,
        }
      : null;

  const lines = series.map((s) => ({ values: s.vals, color: s.color }));
  const pane: "price" | "sub" = program.overlay ? "price" : "sub";
  const trades: ScriptTrade[] = [];
  const equity: number[] = [];

  const commissionValuePct = program.commissionValuePct ?? 0;
  const slippageBps = program.slippageBps ?? 0;
  const comm = commissionValuePct / 100;
  const slip = slippageBps / 10_000;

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
        commissionValuePct,
        slippageBps,
      },
    };
  }

  // Các lệnh exit đặt ở top-level: mức SL/TP khóa cố định tại thời điểm vào lệnh.
  const topLevelExits: StrategyExitSpec[] = program.statements.flatMap((s) =>
    s.kind === "strategyExit" ? [s.spec] : [],
  );

  const state: { pos: Position | null; eq: number; liquidated: boolean } = {
    pos: null,
    eq: INITIAL_EQUITY,
    liquidated: false,
  };

  const entryFill = (raw: number, side: Side): number => (side === "long" ? raw * (1 + slip) : raw * (1 - slip));
  const exitFill = (raw: number, side: Side): number => (side === "long" ? raw * (1 - slip) : raw * (1 + slip));
  const grossPnl = (p: Position, rawExit: number): number => {
    const ef = exitFill(rawExit, p.side);
    if (!Number.isFinite(ef) || p.ep <= 0) return -1;
    return p.side === "long" ? ef / p.ep - 1 : 1 - ef / p.ep;
  };
  const eqAfterFees = (p: Position, rawExit: number): number =>
    Math.max(0, p.eq * (1 - comm) * (1 + grossPnl(p, rawExit)) * (1 - comm));

  const valueAt = (expr: ExprNode | undefined, i: number): number | undefined => {
    if (!expr) return undefined;
    const v = evalExpr(expr)[i];
    return isFiniteNumber(v) ? v : undefined;
  };

  const levelsFromSpec = (
    spec: StrategyExitSpec,
    p: Position,
    i: number,
  ): { stop?: number; limit?: number } => {
    const levels: { stop?: number; limit?: number } = {};
    if (spec.stop) levels.stop = valueAt(spec.stop, i);
    if (spec.limit) levels.limit = valueAt(spec.limit, i);
    if (spec.lossPct !== undefined) {
      levels.stop = p.side === "long" ? p.ep * (1 - spec.lossPct / 100) : p.ep * (1 + spec.lossPct / 100);
    }
    if (spec.profitPct !== undefined) {
      levels.limit = p.side === "long" ? p.ep * (1 + spec.profitPct / 100) : p.ep * (1 - spec.profitPct / 100);
    }
    return levels;
  };

  const closePosition = (i: number, rawPrice: number, reason: ScriptExitReason): void => {
    if (!state.pos) return;
    const current = state.pos;
    const eqExit = eqAfterFees(current, rawPrice);
    trades.push({
      ei: current.ei,
      ep: current.ep,
      xi: i,
      xp: rawPrice,
      eq: current.eq,
      pnl: current.eq > 0 ? eqExit / current.eq - 1 : 0,
      side: current.side,
      exitReason: reason,
    });
    state.eq = eqExit;
    state.pos = null;
  };

  const openPosition = (id: string, side: Side, i: number): void => {
    if (state.liquidated || state.pos) return;
    const raw = bars[i].c;
    if (!Number.isFinite(raw) || raw <= 0) return;
    const opened: Position = { id, side, ei: i, ep: entryFill(raw, side), eq: state.eq };
    for (const spec of topLevelExits) {
      if (spec.fromEntry !== undefined && spec.fromEntry !== id) continue;
      const levels = levelsFromSpec(spec, opened, i);
      if (opened.stop === undefined && levels.stop !== undefined) opened.stop = levels.stop;
      if (opened.limit === undefined && levels.limit !== undefined) opened.limit = levels.limit;
    }
    state.pos = opened;
  };

  const execEntry = (id: string, side: Side, i: number): void => {
    if (state.pos && state.pos.side !== side) {
      closePosition(i, bars[i].c, "reverse");
    }
    if (!state.pos) openPosition(id, side, i);
    // Trùng chiều với vị thế đang mở: bỏ qua (không pyramiding).
  };

  const execCommand = (stmt: StatementNode, i: number): void => {
    switch (stmt.kind) {
      case "strategyEntry":
        execEntry(stmt.id, stmt.side, i);
        break;
      case "strategyClose":
        if (state.pos && state.pos.id === stmt.id) closePosition(i, bars[i].c, "signal");
        break;
      case "strategyCloseAll":
        if (state.pos) closePosition(i, bars[i].c, "signal");
        break;
      case "strategyExit": {
        // Exit ở top-level đã khóa mức khi vào lệnh; tại đây chỉ áp dụng exit trong khối if.
        if (!state.pos) return;
        const spec = stmt.spec;
        if (spec.fromEntry !== undefined && spec.fromEntry !== state.pos.id) return;
        const levels = levelsFromSpec(spec, state.pos, i);
        if (levels.stop !== undefined) state.pos.stop = levels.stop;
        if (levels.limit !== undefined) state.pos.limit = levels.limit;
        break;
      }
      default:
        break;
    }
  };

  equity.push(INITIAL_EQUITY);
  for (let i = 1; i < bars.length; i += 1) {
    const bar = bars[i];

    // Bước 1: kiểm tra chạm SL/TP trong nến (cùng nến chạm cả hai -> SL trước), rồi thanh lý Short.
    if (state.pos) {
      const p = state.pos;
      const hitStop =
        p.stop !== undefined && (p.side === "long" ? bar.l <= p.stop : bar.h >= p.stop);
      const hitLimit =
        p.limit !== undefined && (p.side === "long" ? bar.h >= p.limit : bar.l <= p.limit);
      if (hitStop) {
        closePosition(i, p.stop as number, "sl");
      } else if (hitLimit) {
        closePosition(i, p.limit as number, "tp");
      } else if (p.side === "short" && exitFill(bar.h, "short") >= 2 * p.ep) {
        closePosition(i, bar.h, "liquidation");
        state.liquidated = true;
      }
    }

    // Bước 2: đánh giá các khối if và lệnh strategy ở top-level theo đúng thứ tự khai báo.
    for (const stmt of program.statements) {
      if (stmt.kind === "if") {
        const condValue = evalExpr(stmt.cond)[i];
        if (isFiniteNumber(condValue) && condValue !== 0) {
          for (const inner of stmt.body) execCommand(inner, i);
        }
      } else if (
        stmt.kind === "strategyEntry" ||
        stmt.kind === "strategyClose" ||
        stmt.kind === "strategyCloseAll"
      ) {
        execCommand(stmt, i);
      }
      // strategy.exit ở top-level: đã khóa mức tại lúc vào lệnh (openPosition).
    }

    // Bước 3: ghi vốn tại mốc đóng cửa nến.
    if (state.pos) {
      const marked = state.pos.eq * (1 - comm) * (1 + grossPnl(state.pos, bar.c));
      equity.push(Math.max(0, marked));
    } else {
      equity.push(state.eq);
    }
  }

  const remainingPos = state.pos;
  if (remainingPos) {
    const lastIdx = bars.length - 1;
    const lastClose = bars[lastIdx].c;
    const ef = exitFill(lastClose, remainingPos.side);
    const pnl =
      remainingPos.ep > 0 && Number.isFinite(ef)
        ? remainingPos.side === "long"
          ? ef / remainingPos.ep - 1
          : 1 - ef / remainingPos.ep
        : 0;
    trades.push({
      ei: remainingPos.ei,
      ep: remainingPos.ep,
      xi: null,
      xp: lastClose,
      eq: remainingPos.eq,
      pnl,
      open: true,
      side: remainingPos.side,
      exitReason: "open",
    });
    state.pos = null;
  }

  const closed = trades.filter((t) => !t.open);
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
  const winRatePct = closed.length > 0 ? (closed.filter((t) => t.pnl > 0).length / closed.length) * 100 : 0;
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
      commissionValuePct,
      slippageBps,
    },
  };
}
