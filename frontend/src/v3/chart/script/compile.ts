import { PCOL } from "./templates";

export const MAX_SCRIPT_LINES = 300;
export const MAX_SCRIPT_BYTES = 32 * 1024;

export interface ScriptVar {
  id: string;
  fn: "sma" | "ema" | "rsi" | "const" | "ref";
  src?: string;
  len?: number;
}

export interface ScriptPlot {
  ref: string;
  color: string;
}

export interface ScriptRule {
  fn: "crossover" | "crossunder";
  a: string;
  b: string;
  act: "entry" | "close";
  line: number;
}

export interface CompiledProgram {
  name: string;
  overlay: boolean;
  isStrategy: boolean;
  header: boolean;
  entryLabel?: string;
  vars: ScriptVar[];
  plots: ScriptPlot[];
  rules: ScriptRule[];
}

export interface CompileError {
  line: number;
  message: string;
}

export type CompileResult =
  | { ok: true; program: CompiledProgram }
  | { ok: false; error: CompileError };

class ScriptSyntaxError extends Error {
  readonly line: number;

  constructor(line: number, message: string) {
    super(message);
    this.line = line;
  }
}

const SRC = ["close", "open", "high", "low"] as const;
const COLOR_KEYS = Object.keys(PCOL).join(", ");
const utf8Encoder = new TextEncoder();

function splitArgs(raw: string): string[] {
  const args: string[] = [];
  let depth = 0;
  let cur = "";
  for (const ch of raw) {
    if (ch === "(") depth += 1;
    if (ch === ")") depth -= 1;
    if (ch === "," && depth === 0) {
      args.push(cur);
      cur = "";
    } else {
      cur += ch;
    }
  }
  if (cur.trim()) args.push(cur);
  return args;
}

export function compileScript(code: string): CompileResult {
  const lines = code.split(/\r?\n/);
  if (lines.length > MAX_SCRIPT_LINES || utf8Encoder.encode(code).length > MAX_SCRIPT_BYTES) {
    return {
      ok: false,
      error: { line: 1, message: "Script dài quá giới hạn 300 dòng hoặc 32 KB." },
    };
  }

  const out: CompiledProgram = {
    name: "Script",
    overlay: true,
    isStrategy: false,
    header: false,
    vars: [],
    plots: [],
    rules: [],
  };

  let pendingIf: {
    fn: "crossover" | "crossunder";
    a: string;
    b: string;
    used: boolean;
    line: number;
  } | null = null;

  const fail = (lineIdx0: number, message: string): never => {
    throw new ScriptSyntaxError(lineIdx0 + 1, message);
  };

  const isKnown = (id: string) =>
    (SRC as readonly string[]).includes(id) || out.vars.some((v) => v.id === id);

  const parseArg = (
    raw: string,
    lineIdx0: number,
  ): { num?: number; ref?: string } => {
    const s = raw.trim();
    const inputMatch = s.match(/^input\.(?:int|float)\(\s*([\d.]+)/);
    if (inputMatch) return { num: Number(inputMatch[1]) };
    if (/^\d+(\.\d+)?$/.test(s)) return { num: Number(s) };
    if (isKnown(s)) return { ref: s };
    return fail(
      lineIdx0,
      `Không hiểu "${s}". Dùng số, input.int(...), close/open/high/low hoặc tên biến đã khai báo ở trên.`,
    );
  };

  try {
    for (let i = 0; i < lines.length; i += 1) {
      const rawLine = lines[i];
      const noComment = rawLine.replace(/\/\/.*$/, "");
      if (!noComment.trim()) continue;
      const indent = /^\s+/.test(noComment);
      const t = noComment.trim();

      if (pendingIf && indent) {
        const entryMatch = t.match(/^strategy\.entry\(\s*"([^"]*)"\s*,\s*strategy\.long\s*\)$/);
        if (entryMatch) {
          out.entryLabel = entryMatch[1];
          out.rules.push({
            fn: pendingIf.fn,
            a: pendingIf.a,
            b: pendingIf.b,
            act: "entry",
            line: pendingIf.line,
          });
          pendingIf.used = true;
          continue;
        }
        const closeMatch = t.match(/^strategy\.close\(\s*"([^"]*)"\s*\)$/);
        if (closeMatch) {
          out.rules.push({
            fn: pendingIf.fn,
            a: pendingIf.a,
            b: pendingIf.b,
            act: "close",
            line: pendingIf.line,
          });
          pendingIf.used = true;
          continue;
        }
        fail(
          i,
          'Trong khối if chỉ hỗ trợ strategy.entry("tên", strategy.long) hoặc strategy.close("tên").',
        );
      }

      if (pendingIf && !pendingIf.used) {
        fail(pendingIf.line, "Khối if cần một dòng lệnh thụt vào ngay bên dưới.");
      }
      pendingIf = null;

      if (indent) {
        fail(i, "Dòng thụt vào chỉ dùng bên trong khối if.");
      }

      const headerMatch = t.match(/^(indicator|strategy)\(\s*"([^"]*)"(.*)\)$/);
      if (headerMatch) {
        out.name = headerMatch[2];
        out.isStrategy = headerMatch[1] === "strategy";
        out.overlay = !/overlay\s*=\s*false/.test(headerMatch[3]);
        out.header = true;
        continue;
      }

      const assignMatch = t.match(/^([A-Za-z_]\w*)\s*=\s*(.+)$/);
      if (assignMatch) {
        const id = assignMatch[1];
        const expr = assignMatch[2].trim();
        if ((SRC as readonly string[]).includes(id)) {
          fail(i, `"${id}" là tên có sẵn, hãy đặt tên khác.`);
        }
        const taSupported = expr.match(/^ta\.(sma|ema|rsi)\((.*)\)$/);
        if (taSupported) {
          const fn = taSupported[1] as "sma" | "ema" | "rsi";
          const args = splitArgs(taSupported[2]);
          if (args.length < 2) {
            fail(i, `ta.${fn} cần 2 đối số: nguồn và độ dài.`);
          }
          const src = parseArg(args[0], i);
          const len = parseArg(args[1], i);
          if (!src.ref) {
            fail(i, `Đối số đầu của ta.${fn} phải là nguồn giá hoặc biến.`);
          }
          if (
            len.num === undefined
            || !Number.isFinite(len.num)
            || !Number.isInteger(len.num)
            || len.num < 2
            || len.num > 500
          ) {
            fail(i, "Độ dài phải là số nguyên từ 2 đến 500.");
          }
          out.vars.push({ id, fn, src: src.ref, len: len.num });
          continue;
        }
        const taOther = expr.match(/^ta\.(\w+)/);
        if (taOther) {
          fail(
            i,
            `Bản này chưa hỗ trợ hàm "ta.${taOther[1]}". Hỗ trợ: ta.sma, ta.ema, ta.rsi, ta.crossover, ta.crossunder.`,
          );
        }
        const val = parseArg(expr, i);
        out.vars.push({
          id,
          fn: val.num !== undefined ? "const" : "ref",
          src: val.ref,
          len: val.num,
        });
        continue;
      }

      const plotMatch = t.match(/^plot\((.*)\)$/);
      if (plotMatch) {
        const args = splitArgs(plotMatch[1]);
        const target = parseArg(args[0] ?? "", i);
        if (!target.ref) {
          fail(i, "plot(...) cần tên một biến.");
        }
        const colorArg = args.find((a) => /color\s*=/.test(a)) ?? "";
        const colorMatch = colorArg.match(/color\.(\w+)/);
        if (colorMatch && !PCOL[colorMatch[1]]) {
          fail(i, `Màu "color.${colorMatch[1]}" chưa hỗ trợ. Dùng: ${COLOR_KEYS}.`);
        }
        const color = PCOL[colorMatch ? colorMatch[1] : "orange"];
        out.plots.push({ ref: target.ref!, color });
        continue;
      }

      const ifCrossMatch = t.match(/^if\s+ta\.(crossover|crossunder)\(\s*(\w+)\s*,\s*(\w+)\s*\)$/);
      if (ifCrossMatch) {
        const fn = ifCrossMatch[1] as "crossover" | "crossunder";
        const a = ifCrossMatch[2];
        const b = ifCrossMatch[3];
        for (const r of [a, b]) {
          if (!isKnown(r)) {
            fail(i, `Biến "${r}" chưa được khai báo.`);
          }
        }
        pendingIf = { fn, a, b, used: false, line: i };
        continue;
      }

      if (/^if\b/.test(t)) {
        fail(i, "Điều kiện if chỉ hỗ trợ ta.crossover(a, b) hoặc ta.crossunder(a, b).");
      }

      fail(i, `Không hiểu câu lệnh "${t.slice(0, 40)}".`);
    }

    if (pendingIf && !pendingIf.used) {
      fail(pendingIf.line, "Khối if cần một dòng lệnh thụt vào ngay bên dưới.");
    }
    if (!out.header) {
      fail(0, 'Script cần dòng indicator("tên") hoặc strategy("tên").');
    }
    if (out.rules.length > 0 && !out.isStrategy) {
      fail(0, "Script có strategy.entry nhưng khai báo indicator(...). Đổi thành strategy(...).");
    }
    if (out.plots.length === 0 && out.rules.length === 0) {
      fail(Math.max(0, lines.length - 1), "Script chưa vẽ gì. Thêm plot(tên_biến).");
    }
    return { ok: true, program: out };
  } catch (err) {
    if (err instanceof ScriptSyntaxError) {
      return { ok: false, error: { line: err.line, message: err.message } };
    }
    throw err;
  }
}
