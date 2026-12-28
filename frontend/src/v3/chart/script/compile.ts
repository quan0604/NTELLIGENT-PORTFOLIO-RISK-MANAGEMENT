import {
  MAX_EXPR_DEPTH,
  MAX_LOOKBACK,
  MAX_PLOTS,
  MAX_RULES,
  MAX_SCRIPT_BYTES,
  MAX_SCRIPT_LINES,
  MAX_VARS,
  type BinaryOperator,
  type CompiledProgram,
  type ExprNode,
  type HLineSpec,
  type PriceSourceName,
  type ScriptRule,
  type StatementNode,
  type StrategyExitSpec,
  type TaFunctionName,
} from "./ast";
import { LexicalError, tokenizeLine, type Token } from "./lex";
import { PCOL } from "./templates";

export {
  MAX_EXPR_DEPTH,
  MAX_LOOKBACK,
  MAX_PLOTS,
  MAX_RULES,
  MAX_SCRIPT_BYTES,
  MAX_SCRIPT_LINES,
  MAX_VARS,
} from "./ast";
export type {
  CompiledProgram,
  ExprNode,
  HLineSpec,
  ScriptPlot,
  ScriptRule,
  ScriptVar,
  StatementNode,
  StrategyExitSpec,
} from "./ast";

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

const SOURCE_NAMES: readonly PriceSourceName[] = [
  "close",
  "open",
  "high",
  "low",
  "volume",
  "hlc3",
  "hl2",
  "ohlc4",
];

const TA_FUNCTIONS: readonly TaFunctionName[] = [
  "sma",
  "ema",
  "rsi",
  "macd",
  "bb",
  "stdev",
  "atr",
  "stoch",
  "highest",
  "lowest",
  "vwap",
  "crossover",
  "crossunder",
];

const COLOR_KEYS = Object.keys(PCOL).join(", ");
const utf8Encoder = new TextEncoder();

const IF_BLOCK_MESSAGE =
  'Trong khối if chỉ hỗ trợ strategy.entry("tên", strategy.long|strategy.short), strategy.close("tên"), strategy.close_all() hoặc strategy.exit(...).';

function exprDepth(expr: ExprNode): number {
  switch (expr.kind) {
    case "const":
    case "input":
    case "source":
    case "var":
      return 1;
    case "unary":
      return 1 + exprDepth(expr.expr);
    case "binary":
      return 1 + Math.max(exprDepth(expr.left), exprDepth(expr.right));
    case "call":
      return 1 + (expr.args.length > 0 ? Math.max(...expr.args.map(exprDepth)) : 0);
    case "index":
      return 1 + exprDepth(expr.expr);
  }
}

function constValue(expr: ExprNode, constVars?: ReadonlyMap<string, number>): number | undefined {
  if (expr.kind === "const" || expr.kind === "input") return expr.value;
  if (expr.kind === "var" && constVars?.has(expr.name)) return constVars.get(expr.name);
  if (expr.kind === "unary" && expr.op === "-") {
    const inner = constValue(expr.expr, constVars);
    return inner === undefined ? undefined : -inner;
  }
  return undefined;
}

function plainRefName(expr: ExprNode): string | undefined {
  return expr.kind === "source" || expr.kind === "var" ? expr.name : undefined;
}

class LineParser {
  private pos = 0;

  constructor(
    private readonly tokens: Token[],
    readonly line: number,
    private readonly trimmedLine: string,
    private readonly declaredVars: ReadonlySet<string>,
    private readonly constVars: ReadonlyMap<string, number> = new Map(),
  ) {}

  fail(message: string): never {
    throw new ScriptSyntaxError(this.line, message);
  }

  failUnknownStatement(): never {
    return this.fail(`Không hiểu câu lệnh "${this.trimmedLine.slice(0, 40)}".`);
  }

  peek(offset = 0): Token | undefined {
    return this.tokens[this.pos + offset];
  }

  next(): Token | undefined {
    const tok = this.tokens[this.pos];
    this.pos += 1;
    return tok;
  }

  atEnd(): boolean {
    return this.pos >= this.tokens.length;
  }

  expectEnd(): void {
    if (!this.atEnd()) this.failUnknownStatement();
  }

  isSymbol(symbol: string, offset = 0): boolean {
    const tok = this.peek(offset);
    return tok?.kind === "symbol" && tok.symbol === symbol;
  }

  isIdent(name: string, offset = 0): boolean {
    const tok = this.peek(offset);
    return tok?.kind === "ident" && tok.name === name;
  }

  matchSymbol(symbol: string): boolean {
    if (!this.isSymbol(symbol)) return false;
    this.pos += 1;
    return true;
  }

  matchIdent(name: string): boolean {
    if (!this.isIdent(name)) return false;
    this.pos += 1;
    return true;
  }

  expectSymbol(symbol: string, what?: string): void {
    if (!this.matchSymbol(symbol)) {
      this.fail(what ?? `Thiếu "${symbol}" trong câu lệnh.`);
    }
  }

  expectIdent(what = "Thiếu tên biến."): string {
    const tok = this.next();
    if (tok?.kind !== "ident") this.fail(what);
    return (tok as { kind: "ident"; name: string }).name;
  }

  expectString(what = "Thiếu chuỗi trong ngoặc kép."): string {
    const tok = this.next();
    if (tok?.kind !== "string") this.fail(what);
    return (tok as { kind: "string"; value: string }).value;
  }

  /** Quét token cấm dùng trong tập con trước khi phân tích câu lệnh. */
  rejectForbiddenSymbols(): void {
    for (const tok of this.tokens) {
      if (tok.kind !== "symbol") continue;
      if (tok.symbol === ":=") {
        this.fail('Toán tử ":=" không được hỗ trợ trong tập con Pine của IPRM. Dùng "=" để khai báo biến.');
      }
      if (tok.symbol === "=>") {
        this.fail('Hàm người dùng tự định nghĩa ("=>") không được hỗ trợ trong tập con Pine của IPRM.');
      }
      if (tok.symbol === "?") {
        this.fail('Toán tử điều kiện "?:" không được hỗ trợ. Hãy dùng if cùng and/or/not thay cho ?:.');
      }
    }
  }

  parseExpr(): ExprNode {
    return this.parseOr();
  }

  private parseOr(): ExprNode {
    let left = this.parseAnd();
    while (this.matchIdent("or")) {
      const right = this.parseAnd();
      left = { kind: "binary", op: "or", left, right };
    }
    return left;
  }

  private parseAnd(): ExprNode {
    let left = this.parseNot();
    while (this.matchIdent("and")) {
      const right = this.parseNot();
      left = { kind: "binary", op: "and", left, right };
    }
    return left;
  }

  private parseNot(): ExprNode {
    if (this.matchIdent("not")) {
      return { kind: "unary", op: "not", expr: this.parseNot() };
    }
    return this.parseComparison();
  }

  private parseComparison(): ExprNode {
    let left = this.parseAdditive();
    for (;;) {
      const tok = this.peek();
      if (tok?.kind !== "symbol") return left;
      const op = tok.symbol;
      if (op !== "<" && op !== "<=" && op !== ">" && op !== ">=" && op !== "==" && op !== "!=") return left;
      this.next();
      const right = this.parseAdditive();
      left = { kind: "binary", op: op as BinaryOperator, left, right };
    }
  }

  private parseAdditive(): ExprNode {
    let left = this.parseMultiplicative();
    for (;;) {
      if (this.matchSymbol("+")) {
        left = { kind: "binary", op: "+", left, right: this.parseMultiplicative() };
      } else if (this.matchSymbol("-")) {
        left = { kind: "binary", op: "-", left, right: this.parseMultiplicative() };
      } else {
        return left;
      }
    }
  }

  private parseMultiplicative(): ExprNode {
    let left = this.parseUnary();
    for (;;) {
      if (this.matchSymbol("*")) {
        left = { kind: "binary", op: "*", left, right: this.parseUnary() };
      } else if (this.matchSymbol("/")) {
        left = { kind: "binary", op: "/", left, right: this.parseUnary() };
      } else {
        return left;
      }
    }
  }

  private parseUnary(): ExprNode {
    if (this.matchSymbol("-")) {
      return { kind: "unary", op: "-", expr: this.parseUnary() };
    }
    return this.parsePostfix();
  }

  private parsePostfix(): ExprNode {
    let expr = this.parsePrimary();
    while (this.matchSymbol("[")) {
      let negative = false;
      if (this.matchSymbol("-")) negative = true;
      const numTok = this.next();
      if (numTok?.kind !== "number") {
        this.fail("Chỉ số lịch sử [k] phải là hằng số nguyên, ví dụ close[1].");
      }
      const raw = numTok as { kind: "number"; value: number; text: string };
      const offset = negative ? -raw.value : raw.value;
      this.expectSymbol("]", 'Thiếu "]" sau chỉ số lịch sử.');
      if (!Number.isInteger(offset) || offset < 0 || offset > MAX_LOOKBACK) {
        this.fail(`Chỉ số lịch sử [${offset}] không hợp lệ. Giới hạn 0 <= k <= ${MAX_LOOKBACK} và k phải là số nguyên.`);
      }
      if (expr.kind !== "source" && expr.kind !== "var" && expr.kind !== "index") {
        this.fail("Chỉ số lịch sử [k] chỉ áp dụng cho nguồn giá hoặc biến đã khai báo.");
      }
      expr = { kind: "index", expr, offset };
    }
    return expr;
  }

  private parsePrimary(): ExprNode {
    const tok = this.next();
    if (!tok) this.fail("Biểu thức bị thiếu ở cuối dòng.");

    if (tok.kind === "number") return { kind: "const", value: tok.value };

    if (tok.kind === "string") {
      this.fail("Chuỗi chỉ được dùng làm tên chỉ báo/chiến lược, nhãn lệnh hoặc tựa đề plot.");
    }

    if (tok.kind === "symbol" && tok.symbol === "(") {
      const inner = this.parseExpr();
      this.expectSymbol(")", 'Thiếu ")" đóng ngoặc đơn.');
      return inner;
    }

    if (tok.kind === "ident") {
      const name = tok.name;
      if (name === "true" || name === "false") {
        this.fail("Giá trị true/false chỉ dùng trong overlay=(true|false).");
      }
      if (name === "and" || name === "or" || name === "not") {
        this.fail(`Không hiểu từ khóa "${name}" ở vị trí này.`);
      }
      if (name === "input" && this.isSymbol(".")) {
        return this.parseInputCall();
      }
      if (name === "ta" && this.isSymbol(".")) {
        return this.parseTaCall();
      }
      if (this.isSymbol(".")) {
        const qualified = this.peek(1);
        const member = qualified?.kind === "ident" ? qualified.name : "";
        this.fail(
          `Cách gọi "${name}.${member}(...)" chưa được hỗ trợ. Dùng: ${TA_FUNCTIONS.map((f) => `ta.${f}`).join(", ")}, input.int(...), input.float(...).`,
        );
      }
      if (this.isSymbol("(")) {
        this.fail(`Hàm "${name}(...)" chưa được hỗ trợ trong tập con Pine của IPRM.`);
      }
      if ((SOURCE_NAMES as readonly string[]).includes(name)) {
        return { kind: "source", name: name as PriceSourceName };
      }
      if (this.declaredVars.has(name)) {
        return { kind: "var", name };
      }
      this.fail(`Biến "${name}" chưa được khai báo.`);
    }

    this.failUnknownStatement();
  }

  private parseInputCall(): ExprNode {
    this.expectSymbol(".");
    const fnTok = this.next();
    if (fnTok?.kind !== "ident" || (fnTok.name !== "int" && fnTok.name !== "float")) {
      this.fail("Chỉ hỗ trợ input.int(...) và input.float(...).");
    }
    const fnName = (fnTok as { kind: "ident"; name: string }).name;
    this.expectSymbol("(", `Thiếu "(" sau input.${fnName}.`);
    let negative = false;
    if (this.matchSymbol("-")) negative = true;
    const valueTok = this.next();
    if (valueTok?.kind !== "number") {
      this.fail(`input.${fnName} cần giá trị mặc định là số ở đối số đầu tiên.`);
    }
    const raw = valueTok as { kind: "number"; value: number };
    const value = negative ? -raw.value : raw.value;
    // Bỏ qua các đối số còn lại (tựa đề, tùy chọn...) tới dấu ")" đóng khớp.
    let depth = 1;
    while (!this.atEnd() && depth > 0) {
      const tok = this.next();
      if (tok?.kind === "symbol" && tok.symbol === "(") depth += 1;
      else if (tok?.kind === "symbol" && tok.symbol === ")") depth -= 1;
    }
    if (depth !== 0) this.fail(`Thiếu ")" đóng input.${fnName}(...).`);
    return { kind: "input", value };
  }

  private constIntInRange(expr: ExprNode, min: number, max: number): number | undefined {
    const value = constValue(expr, this.constVars);
    if (value === undefined || !Number.isFinite(value) || !Number.isInteger(value) || value < min || value > max) {
      return undefined;
    }
    return value;
  }

  private requireSeriesArg(expr: ExprNode, message: string): void {
    if (expr.kind === "const" || expr.kind === "input") this.fail(message);
  }

  private parseTaCall(): ExprNode {
    this.expectSymbol(".");
    const fnTok = this.next();
    if (fnTok?.kind !== "ident") this.fail('Thiếu tên hàm sau "ta.".');
    const fn = (fnTok as { kind: "ident"; name: string }).name;
    if (!(TA_FUNCTIONS as readonly string[]).includes(fn)) {
      this.fail(
        `Bản này chưa hỗ trợ hàm "ta.${fn}". Hỗ trợ: ${TA_FUNCTIONS.map((f) => `ta.${f}`).join(", ")}.`,
      );
    }
    const taFn = fn as TaFunctionName;

    // ta.vwap có thể viết không ngoặc, mặc định nguồn hlc3.
    if (taFn === "vwap" && !this.isSymbol("(")) {
      return { kind: "call", fn: taFn, args: [] };
    }

    this.expectSymbol("(", `Thiếu "(" sau ta.${fn}.`);
    const args: ExprNode[] = [];
    if (!this.isSymbol(")")) {
      for (;;) {
        args.push(this.parseExpr());
        if (!this.matchSymbol(",")) break;
      }
    }
    this.expectSymbol(")", `Thiếu ")" đóng ta.${fn}(...).`);

    const lenMsg = "Độ dài phải là số nguyên từ 2 đến 500.";
    switch (taFn) {
      case "sma":
      case "ema":
      case "rsi": {
        if (args.length !== 2) this.fail(`ta.${fn} cần 2 đối số: nguồn và độ dài.`);
        this.requireSeriesArg(args[0], `Đối số đầu của ta.${fn} phải là nguồn giá hoặc biến.`);
        const len = this.constIntInRange(args[1], 2, 500);
        if (len === undefined) this.fail(lenMsg);
        if (args[1].kind === "var") args[1] = { kind: "const", value: len };
        break;
      }
      case "macd": {
        if (args.length !== 4) this.fail("ta.macd cần 4 đối số: nguồn, fast, slow, signal.");
        this.requireSeriesArg(args[0], "Đối số đầu của ta.macd phải là nguồn giá hoặc biến.");
        for (let idx = 1; idx < 4; idx += 1) {
          const len = this.constIntInRange(args[idx], 1, 500);
          if (len === undefined) {
            this.fail("Tham số độ dài của ta.macd phải là số nguyên từ 1 đến 500.");
          }
          if (args[idx].kind === "var") args[idx] = { kind: "const", value: len };
        }
        break;
      }
      case "bb": {
        if (args.length !== 3) this.fail("ta.bb cần 3 đối số: nguồn, độ dài, hệ số nhân.");
        this.requireSeriesArg(args[0], "Đối số đầu của ta.bb phải là nguồn giá hoặc biến.");
        const len = this.constIntInRange(args[1], 2, 500);
        if (len === undefined) this.fail(lenMsg);
        if (args[1].kind === "var") args[1] = { kind: "const", value: len };
        const mult = constValue(args[2], this.constVars);
        if (mult === undefined || !Number.isFinite(mult) || mult <= 0) {
          this.fail("Hệ số nhân của ta.bb phải là số dương.");
        }
        if (args[2].kind === "var") args[2] = { kind: "const", value: mult };
        break;
      }
      case "atr": {
        if (args.length !== 1) this.fail("ta.atr cần 1 đối số: độ dài.");
        const len = this.constIntInRange(args[0], 1, 500);
        if (len === undefined) {
          this.fail("Độ dài của ta.atr phải là số nguyên từ 1 đến 500.");
        }
        if (args[0].kind === "var") args[0] = { kind: "const", value: len };
        break;
      }
      case "stoch": {
        if (args.length !== 4) this.fail("ta.stoch cần 4 đối số: close, high, low, độ dài.");
        const len = this.constIntInRange(args[3], 1, 500);
        if (len === undefined) {
          this.fail("Độ dài của ta.stoch phải là số nguyên từ 1 đến 500.");
        }
        if (args[3].kind === "var") args[3] = { kind: "const", value: len };
        break;
      }
      case "stdev":
      case "highest":
      case "lowest": {
        if (args.length !== 2) this.fail(`ta.${fn} cần 2 đối số: nguồn và độ dài.`);
        this.requireSeriesArg(args[0], `Đối số đầu của ta.${fn} phải là nguồn giá hoặc biến.`);
        const len = this.constIntInRange(args[1], 1, 500);
        if (len === undefined) {
          this.fail(`Độ dài của ta.${fn} phải là số nguyên từ 1 đến 500.`);
        }
        if (args[1].kind === "var") args[1] = { kind: "const", value: len };
        break;
      }
      case "vwap": {
        if (args.length > 1) this.fail("ta.vwap nhận tối đa 1 đối số nguồn.");
        if (args.length === 1) {
          this.requireSeriesArg(args[0], "Đối số của ta.vwap phải là nguồn giá hoặc biến.");
        }
        break;
      }
      case "crossover":
      case "crossunder": {
        if (args.length !== 2) this.fail(`ta.${fn} cần 2 đối số.`);
        break;
      }
    }

    return { kind: "call", fn: taFn, args };
  }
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
    commissionValuePct: 0,
    slippageBps: 0,
    hlines: [],
    statements: [],
  };

  const declared = new Set<string>();
  const constVars = new Map<string, number>();
  let varCount = 0;
  let displayCount = 0;
  let ruleCount = 0;

  let pendingIf: { cond: ExprNode; line: number; body: StatementNode[] } | null = null;

  const failAt = (line: number, message: string): never => {
    throw new ScriptSyntaxError(line, message);
  };

  const checkDepth = (expr: ExprNode, line: number): void => {
    if (exprDepth(expr) > MAX_EXPR_DEPTH) {
      failAt(line, `Biểu thức lồng quá sâu (giới hạn ${MAX_EXPR_DEPTH} cấp). Hãy tách thành các biến trung gian.`);
    }
  };

  const declareVar = (name: string, line: number): void => {
    if ((SOURCE_NAMES as readonly string[]).includes(name)) {
      failAt(line, `"${name}" là tên có sẵn, hãy đặt tên khác.`);
    }
    varCount += 1;
    if (varCount > MAX_VARS) {
      failAt(line, `Vượt quá giới hạn ${MAX_VARS} biến đã khai báo.`);
    }
    declared.add(name);
  };

  const countRule = (line: number): void => {
    ruleCount += 1;
    if (ruleCount > MAX_RULES) {
      failAt(line, `Vượt quá giới hạn ${MAX_RULES} khối if/lệnh strategy.`);
    }
  };

  const noteEntryLabel = (id: string): void => {
    out.entryLabel = id;
  };

  const flushPendingIf = (): void => {
    if (!pendingIf) return;
    if (pendingIf.body.length === 0) {
      failAt(pendingIf.line, "Khối if cần một dòng lệnh thụt vào ngay bên dưới.");
    }
    const ifNode: StatementNode = {
      kind: "if",
      cond: pendingIf.cond,
      body: pendingIf.body,
      line: pendingIf.line,
    };
    out.statements.push(ifNode);

    // Chiếu sang rule cũ khi mẫu đúng dạng if ta.crossover/crossunder(a, b) thuần + entry/close.
    const cond = pendingIf.cond;
    if (
      cond.kind === "call" &&
      (cond.fn === "crossover" || cond.fn === "crossunder") &&
      cond.args.length === 2
    ) {
      const a = plainRefName(cond.args[0]);
      const b = plainRefName(cond.args[1]);
      if (a !== undefined && b !== undefined) {
        for (const stmt of pendingIf.body) {
          if (stmt.kind === "strategyEntry" && stmt.side === "long") {
            const rule: ScriptRule = { fn: cond.fn, a, b, act: "entry", line: pendingIf.line - 1 };
            out.rules.push(rule);
          } else if (stmt.kind === "strategyClose") {
            const rule: ScriptRule = { fn: cond.fn, a, b, act: "close", line: pendingIf.line - 1 };
            out.rules.push(rule);
          }
        }
      }
    }
    pendingIf = null;
  };

  const parseStrategyCommand = (parser: LineParser, line: number): StatementNode | null => {
    if (!(parser.isIdent("strategy") && parser.isSymbol(".", 1))) return null;
    const memberTok = parser.peek(2);
    if (memberTok?.kind !== "ident") return null;
    const member = memberTok.name;
    if (member !== "entry" && member !== "close" && member !== "close_all" && member !== "exit") return null;

    parser.next();
    parser.next();
    parser.next();

    if (member === "entry") {
      parser.expectSymbol("(", 'Thiếu "(" sau strategy.entry.');
      const id = parser.expectString('strategy.entry cần nhãn lệnh trong ngoặc kép, ví dụ strategy.entry("Mua", strategy.long).');
      parser.expectSymbol(",", 'strategy.entry cần đối số thứ hai, ví dụ strategy.long.');
      const sideFn = parser.expectIdent("strategy.entry cần strategy.long hoặc strategy.short.");
      if (sideFn !== "strategy") parser.fail("strategy.entry cần strategy.long hoặc strategy.short.");
      parser.expectSymbol(".");
      const side = parser.expectIdent("strategy.entry cần strategy.long hoặc strategy.short.");
      if (side !== "long" && side !== "short") parser.fail("strategy.entry cần strategy.long hoặc strategy.short.");
      parser.expectSymbol(")", 'Thiếu ")" đóng strategy.entry(...).');
      parser.expectEnd();
      noteEntryLabel(id);
      return { kind: "strategyEntry", id, side, line };
    }

    if (member === "close") {
      parser.expectSymbol("(", 'Thiếu "(" sau strategy.close.');
      const id = parser.expectString('strategy.close cần nhãn lệnh trong ngoặc kép, ví dụ strategy.close("Mua").');
      parser.expectSymbol(")", 'Thiếu ")" đóng strategy.close(...).');
      parser.expectEnd();
      return { kind: "strategyClose", id, line };
    }

    if (member === "close_all") {
      parser.expectSymbol("(", 'Thiếu "(" sau strategy.close_all.');
      parser.expectSymbol(")", 'Thiếu ")" đóng strategy.close_all().');
      parser.expectEnd();
      return { kind: "strategyCloseAll", line };
    }

    // strategy.exit("id" [, "from_entry"] [, stop=..., limit=..., loss_pct=..., profit_pct=...])
    parser.expectSymbol("(", 'Thiếu "(" sau strategy.exit.');
    const exitId = parser.expectString('strategy.exit cần nhãn đặt lệnh trong ngoặc kép.');
    const spec: StrategyExitSpec = { id: exitId };
    if (parser.matchSymbol(",")) {
      if (parser.peek()?.kind === "string") {
        spec.fromEntry = parser.expectString();
      } else if (!parser.isIdent("stop") && !parser.isIdent("limit") && !parser.isIdent("loss_pct") && !parser.isIdent("profit_pct")) {
        parser.fail('Đối số thứ hai của strategy.exit phải là nhãn entry (chuỗi) hoặc tham số stop/limit/loss_pct/profit_pct.');
      } else {
        // Tham số có tên ngay sau dấu phẩy đầu: quay lại xử lý ở vòng dưới bằng cách không tiêu thụ thêm.
        // Vòng lặp bên dưới giả định dấu phẩy đã được xử lý, nên xử lý tham số đầu tiên trực tiếp tại đây.
        parseExitNamedArg(parser, spec, line);
      }
    }
    while (parser.matchSymbol(",")) {
      parseExitNamedArg(parser, spec, line);
    }
    parser.expectSymbol(")", 'Thiếu ")" đóng strategy.exit(...).');
    parser.expectEnd();
    return { kind: "strategyExit", spec, line };
  };

  const parseExitNamedArg = (parser: LineParser, spec: StrategyExitSpec, line: number): void => {
    const name = parser.expectIdent('strategy.exit cần tham số dạng stop=..., limit=..., loss_pct=... hoặc profit_pct=....');
    parser.expectSymbol("=", `Tham số "${name}" của strategy.exit cần dấu "=".`);
    if (name === "stop" || name === "limit") {
      const value = parser.parseExpr();
      checkDepth(value, line);
      if (name === "stop") spec.stop = value;
      else spec.limit = value;
      return;
    }
    if (name === "loss_pct" || name === "profit_pct") {
      const value = constValue(parser.parseExpr());
      if (value === undefined || !Number.isFinite(value)) {
        parser.fail(`Tham số "${name}" của strategy.exit phải là hằng số.`);
      }
      if (name === "loss_pct") spec.lossPct = value;
      else spec.profitPct = value;
      return;
    }
    parser.fail(`strategy.exit chưa hỗ trợ tham số "${name}". Hỗ trợ: stop, limit, loss_pct, profit_pct.`);
  };

  try {
    for (let i = 0; i < lines.length; i += 1) {
      const lineNo = i + 1;
      const rawLine = lines[i];
      const indent = /^\s+/.test(rawLine);
      const trimmed = rawLine.trim();

      let tokens: Token[];
      try {
        tokens = tokenizeLine(rawLine, lineNo);
      } catch (err) {
        if (err instanceof LexicalError) failAt(err.line, err.message);
        throw err;
      }
      if (tokens.length === 0) continue;

      const parser = new LineParser(tokens, lineNo, trimmed, declared, constVars);
      parser.rejectForbiddenSymbols();

      if (pendingIf && indent) {
        const stmt = parseStrategyCommand(parser, lineNo);
        if (!stmt) failAt(lineNo, IF_BLOCK_MESSAGE);
        pendingIf.body.push(stmt as StatementNode);
        continue;
      }

      if (pendingIf) flushPendingIf();

      if (indent) {
        failAt(lineNo, "Dòng thụt vào chỉ dùng bên trong khối if.");
      }

      const first = tokens[0];

      // Khai báo biến theo bộ: [a, b, c] = ta.macd(...) / ta.bb(...)
      if (first.kind === "symbol" && first.symbol === "[") {
        parser.next();
        const names: string[] = [];
        for (;;) {
          names.push(parser.expectIdent('Danh sách biến theo bộ cần tên biến, ví dụ [ma, signal, hist].'));
          if (!parser.matchSymbol(",")) break;
        }
        parser.expectSymbol("]", 'Thiếu "]" đóng danh sách biến theo bộ.');
        parser.expectSymbol("=", 'Khai báo theo bộ cần dấu "=", ví dụ [ma, signal, hist] = ta.macd(...).');
        const expr = parser.parseExpr();
        parser.expectEnd();
        checkDepth(expr, lineNo);
        if (expr.kind !== "call" || (expr.fn !== "macd" && expr.fn !== "bb")) {
          failAt(lineNo, "Khai báo theo bộ [a, b, c] chỉ hỗ trợ gán từ ta.macd(...) hoặc ta.bb(...).");
        }
        const tupleExpr = expr as Extract<ExprNode, { kind: "call" }>;
        if (names.length !== 3) {
          failAt(
            lineNo,
            tupleExpr.fn === "macd"
              ? "ta.macd trả về đúng 3 giá trị [ma, signal, hist]."
              : "ta.bb trả về đúng 3 giá trị [mid, upper, lower].",
          );
        }
        for (const name of names) declareVar(name, lineNo);
        out.statements.push({ kind: "tupleDecl", names, expr: tupleExpr, line: lineNo });
        continue;
      }

      if (first.kind !== "ident") parser.failUnknownStatement();

      const head = (first as { kind: "ident"; name: string }).name;

      if (head === "for") {
        failAt(lineNo, 'Vòng lặp "for" không được hỗ trợ trong tập con Pine của IPRM. Hãy viết biểu thức trên toàn bộ chuỗi nến thay vì lặp.');
      }
      if (head === "while") {
        failAt(lineNo, 'Vòng lặp "while" không được hỗ trợ trong tập con Pine của IPRM. Hãy viết biểu thức trên toàn bộ chuỗi nến thay vì lặp.');
      }
      if (head === "var") {
        failAt(lineNo, 'Từ khóa "var" không được hỗ trợ. Hãy khai báo trực tiếp bằng "<tên> = <biểu thức>".');
      }
      if (head === "request") {
        failAt(lineNo, "request.security không được hỗ trợ trong tập con Pine của IPRM (không truy vấn đa khung thời gian).");
      }

      if ((head === "indicator" || head === "strategy") && parser.isSymbol("(", 1)) {
        parser.next();
        parser.expectSymbol("(");
        if (parser.isIdent("title") && parser.isSymbol("=", 1)) {
          parser.next();
          parser.expectSymbol("=");
        }
        const title = parser.expectString('Tên chỉ báo/chiến lược phải là chuỗi trong ngoặc kép, ví dụ indicator("RSI").');
        let overlay = true;
        let commission = 0;
        let slippage = 0;
        while (parser.matchSymbol(",")) {
          const argName = parser.expectIdent("Thiếu tên tham số trong khai báo indicator/strategy.");
          parser.expectSymbol("=", `Tham số "${argName}" cần dấu "=".`);
          if (argName === "overlay") {
            const valueTok = parser.next();
            if (valueTok?.kind !== "ident" || (valueTok.name !== "true" && valueTok.name !== "false")) {
              failAt(lineNo, "overlay chỉ nhận true hoặc false.");
            }
            overlay = (valueTok as { kind: "ident"; name: string }).name === "true";
          } else if (argName === "commission_value" || argName === "slippage") {
            const value = constValue(parser.parseExpr(), constVars);
            if (value === undefined || !Number.isFinite(value)) {
              failAt(lineNo, `${argName} phải là hằng số.`);
            }
            if (argName === "commission_value") commission = value as number;
            else slippage = value as number;
          } else if (parser.peek()?.kind === "string") {
            parser.next();
          } else if (parser.isIdent("true") || parser.isIdent("false")) {
            parser.next();
          } else if (parser.peek()?.kind === "ident" && parser.isSymbol(".", 1)) {
            parser.next();
            parser.next();
            if (parser.peek()?.kind === "ident") parser.next();
          } else {
            parser.parseExpr();
          }
        }
        parser.expectSymbol(")", `Thiếu ")" đóng ${head}(...).`);
        parser.expectEnd();
        out.name = title;
        out.isStrategy = head === "strategy";
        out.overlay = overlay;
        out.header = true;
        out.commissionValuePct = commission;
        out.slippageBps = slippage;
        continue;
      }

      if (head === "plot" && parser.isSymbol("(", 1)) {
        parser.next();
        parser.expectSymbol("(");
        if (parser.isSymbol(")")) parser.fail("plot(...) cần tên một biến.");
        const expr = parser.parseExpr();
        checkDepth(expr, lineNo);
        if (expr.kind === "const" || expr.kind === "input") {
          parser.fail("plot(...) cần tên một biến.");
        }
        let color = PCOL.orange;
        let title: string | undefined;
        while (parser.matchSymbol(",")) {
          const argName = parser.expectIdent('plot(...) cần tham số dạng color=color.<màu> hoặc title="...".');
          parser.expectSymbol("=", `Tham số "${argName}" của plot cần dấu "=".`);
          if (argName === "color") {
            const ns = parser.expectIdent('Giá trị color phải có dạng color.<màu>, ví dụ color=orange.');
            if (ns !== "color") parser.fail('Giá trị color phải có dạng color.<màu>, ví dụ color=orange.');
            parser.expectSymbol(".");
            const key = parser.expectIdent('Giá trị color phải có dạng color.<màu>, ví dụ color=orange.');
            if (!PCOL[key]) parser.fail(`Màu "color.${key}" chưa hỗ trợ. Dùng: ${COLOR_KEYS}.`);
            color = PCOL[key];
          } else if (argName === "title") {
            title = parser.expectString('title của plot phải là chuỗi trong ngoặc kép.');
          } else if (parser.peek()?.kind === "string") {
            parser.next();
          } else if (parser.isIdent("true") || parser.isIdent("false")) {
            parser.next();
          } else if (parser.peek()?.kind === "ident" && parser.isSymbol(".", 1)) {
            // Bỏ qua hằng kiểu hiển thị Pine như style=plot.style_line, linestyle=...
            parser.next();
            parser.next();
            if (parser.peek()?.kind === "ident") parser.next();
          } else {
            parser.parseExpr();
          }
        }
        parser.expectSymbol(")", 'Thiếu ")" đóng plot(...).');
        parser.expectEnd();
        displayCount += 1;
        if (displayCount > MAX_PLOTS) {
          failAt(lineNo, `Vượt quá giới hạn ${MAX_PLOTS} lệnh plot/hline.`);
        }
        out.statements.push({ kind: "plot", expr, color, title, line: lineNo });
        const ref = plainRefName(expr);
        if (ref !== undefined) out.plots.push({ ref, color });
        continue;
      }

      if (head === "hline" && parser.isSymbol("(", 1)) {
        parser.next();
        parser.expectSymbol("(");
        if (parser.isSymbol(")")) parser.fail("hline(...) cần một mức giá.");
        const level = parser.parseExpr();
        checkDepth(level, lineNo);
        let color = PCOL.gray;
        while (parser.matchSymbol(",")) {
          const argName = parser.expectIdent('hline(...) cần tham số dạng color=color.<màu>.');
          parser.expectSymbol("=", `Tham số "${argName}" của hline cần dấu "=".`);
          if (argName === "color") {
            const ns = parser.expectIdent('Giá trị color phải có dạng color.<màu>, ví dụ color=gray.');
            if (ns !== "color") parser.fail('Giá trị color phải có dạng color.<màu>, ví dụ color=gray.');
            parser.expectSymbol(".");
            const key = parser.expectIdent('Giá trị color phải có dạng color.<màu>, ví dụ color=gray.');
            if (!PCOL[key]) parser.fail(`Màu "color.${key}" chưa hỗ trợ. Dùng: ${COLOR_KEYS}.`);
            color = PCOL[key];
          } else if (parser.peek()?.kind === "string") {
            parser.next();
          } else if (parser.isIdent("true") || parser.isIdent("false")) {
            parser.next();
          } else if (parser.peek()?.kind === "ident" && parser.isSymbol(".", 1)) {
            parser.next();
            parser.next();
            if (parser.peek()?.kind === "ident") parser.next();
          } else {
            parser.parseExpr();
          }
        }
        parser.expectSymbol(")", 'Thiếu ")" đóng hline(...).');
        parser.expectEnd();
        displayCount += 1;
        if (displayCount > MAX_PLOTS) {
          failAt(lineNo, `Vượt quá giới hạn ${MAX_PLOTS} lệnh plot/hline.`);
        }
        const spec: HLineSpec = { level, color };
        out.hlines.push(spec);
        out.statements.push({ kind: "hline", level, color, line: lineNo });
        continue;
      }

      if (head === "if" && !parser.isSymbol("=", 1)) {
        parser.next();
        if (parser.atEnd()) parser.fail("Khối if cần điều kiện, ví dụ if ta.crossover(a, b).");
        const cond = parser.parseExpr();
        parser.expectEnd();
        checkDepth(cond, lineNo);
        countRule(lineNo);
        pendingIf = { cond, line: lineNo, body: [] };
        continue;
      }

      if (head === "strategy" && parser.isSymbol(".", 1)) {
        const stmt = parseStrategyCommand(parser, lineNo);
        if (stmt) {
          countRule(lineNo);
          out.statements.push(stmt);
          continue;
        }
      }

      if (parser.isSymbol("=", 1)) {
        const name = head;
        if ((SOURCE_NAMES as readonly string[]).includes(name)) {
          failAt(lineNo, `"${name}" là tên có sẵn, hãy đặt tên khác.`);
        }
        parser.next();
        parser.expectSymbol("=");
        const expr = parser.parseExpr();
        parser.expectEnd();
        checkDepth(expr, lineNo);
        if (expr.kind === "call" && (expr.fn === "macd" || expr.fn === "bb")) {
          failAt(
            lineNo,
            expr.fn === "macd"
              ? "ta.macd trả về bộ 3 giá trị; hãy khai báo dạng [ma, signal, hist] = ta.macd(...)."
              : "ta.bb trả về bộ 3 giá trị; hãy khai báo dạng [mid, upper, lower] = ta.bb(...).",
          );
        }
        declareVar(name, lineNo);
        const numericConst = constValue(expr, constVars);
        if (numericConst !== undefined && Number.isFinite(numericConst)) {
          constVars.set(name, numericConst);
        }
        out.statements.push({ kind: "varDecl", name, expr, line: lineNo });

        // Chiếu sang biến dạng cũ cho các khai báo đơn giản mà run.ts hiện tại hiểu.
        if (expr.kind === "call" && (expr.fn === "sma" || expr.fn === "ema" || expr.fn === "rsi")) {
          const srcRef = expr.args.length === 2 ? plainRefName(expr.args[0]) : undefined;
          const len = expr.args.length === 2 ? constValue(expr.args[1], constVars) : undefined;
          if (srcRef !== undefined && len !== undefined) {
            out.vars.push({ id: name, fn: expr.fn, src: srcRef, len });
          }
        } else if (expr.kind === "const" || expr.kind === "input") {
          out.vars.push({ id: name, fn: "const", len: expr.value });
        } else {
          const ref = plainRefName(expr);
          if (ref !== undefined) out.vars.push({ id: name, fn: "ref", src: ref });
        }
        continue;
      }

      parser.failUnknownStatement();
    }

    flushPendingIf();

    if (!out.header) {
      failAt(1, 'Script cần dòng indicator("tên") hoặc strategy("tên").');
    }

    const hasStrategyCommand = (stmts: StatementNode[]): boolean =>
      stmts.some(
        (s) =>
          s.kind === "strategyEntry" ||
          s.kind === "strategyClose" ||
          s.kind === "strategyCloseAll" ||
          s.kind === "strategyExit" ||
          (s.kind === "if" && hasStrategyCommand(s.body)),
      );
    if (hasStrategyCommand(out.statements) && !out.isStrategy) {
      failAt(1, "Script có strategy.entry nhưng khai báo indicator(...). Đổi thành strategy(...).");
    }

    const hasDisplay = out.statements.some((s) => s.kind === "plot" || s.kind === "hline");
    const hasEntryOrExit = (stmts: StatementNode[]): boolean =>
      stmts.some(
        (s) =>
          s.kind === "strategyEntry" ||
          s.kind === "strategyExit" ||
          (s.kind === "if" && hasEntryOrExit(s.body)),
      );
    if (!hasDisplay && !hasEntryOrExit(out.statements)) {
      failAt(Math.max(1, lines.length), "Script chưa vẽ gì. Thêm plot(tên_biến).");
    }

    return { ok: true, program: out };
  } catch (err) {
    if (err instanceof ScriptSyntaxError) {
      return { ok: false, error: { line: err.line, message: err.message } };
    }
    throw err;
  }
}
