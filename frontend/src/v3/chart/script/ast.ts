/**
 * Kiểu AST của trình biên dịch Pine v5 tập con IPRM (Level 2) và các giới hạn tài nguyên cứng.
 *
 * `CompiledProgram` giữ nguyên các trường cũ (`vars`, `plots`, `rules`) để bộ thực thi
 * hiện tại (`run.ts`) tiếp tục chạy, đồng thời mang thêm `statements` (AST đầy đủ),
 * `hlines`, phí/trượt giá của chiến lược cho bộ thực thi Level 2.
 */

export const MAX_SCRIPT_LINES = 300;
export const MAX_SCRIPT_BYTES = 32 * 1024;
export const MAX_VARS = 64;
export const MAX_EXPR_DEPTH = 16;
export const MAX_PLOTS = 32;
export const MAX_RULES = 32;
export const MAX_LOOKBACK = 500;

export type PriceSourceName = "open" | "high" | "low" | "close" | "volume" | "hlc3" | "hl2" | "ohlc4";

export type TaFunctionName =
  | "sma"
  | "ema"
  | "rsi"
  | "macd"
  | "bb"
  | "stdev"
  | "atr"
  | "stoch"
  | "highest"
  | "lowest"
  | "vwap"
  | "crossover"
  | "crossunder";

export type BinaryOperator =
  | "+"
  | "-"
  | "*"
  | "/"
  | "<"
  | "<="
  | ">"
  | ">="
  | "=="
  | "!="
  | "and"
  | "or";

export type ExprNode =
  | { kind: "const"; value: number }
  | { kind: "input"; value: number }
  | { kind: "source"; name: PriceSourceName }
  | { kind: "var"; name: string }
  | { kind: "unary"; op: "-" | "not"; expr: ExprNode }
  | { kind: "binary"; op: BinaryOperator; left: ExprNode; right: ExprNode }
  | { kind: "call"; fn: TaFunctionName; args: ExprNode[] }
  | { kind: "index"; expr: ExprNode; offset: number };

export interface StrategyExitSpec {
  id: string;
  fromEntry?: string;
  stop?: ExprNode;
  limit?: ExprNode;
  lossPct?: number;
  profitPct?: number;
}

export interface HLineSpec {
  level: ExprNode;
  color: string;
}

export type StatementNode =
  | { kind: "varDecl"; name: string; expr: ExprNode; line: number }
  | { kind: "tupleDecl"; names: string[]; expr: ExprNode; line: number }
  | { kind: "plot"; expr: ExprNode; color: string; title?: string; line: number }
  | { kind: "hline"; level: ExprNode; color: string; line: number }
  | { kind: "if"; cond: ExprNode; body: StatementNode[]; line: number }
  | { kind: "strategyEntry"; id: string; side: "long" | "short"; line: number }
  | { kind: "strategyClose"; id: string; line: number }
  | { kind: "strategyCloseAll"; line: number }
  | { kind: "strategyExit"; spec: StrategyExitSpec; line: number };

/** Biến dạng cũ mà bộ thực thi hiện tại hiểu (chiếu từ các khai báo đơn giản). */
export interface ScriptVar {
  id: string;
  fn: "sma" | "ema" | "rsi" | "const" | "ref";
  src?: string;
  len?: number;
}

/** Plot dạng cũ (chỉ khi biểu thức plot là một tham chiếu thuần). */
export interface ScriptPlot {
  ref: string;
  color: string;
}

/** Rule dạng cũ cho mẫu `if ta.crossover/crossunder(a, b)` + entry/close. */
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
  commissionValuePct: number;
  slippageBps: number;
  hlines: HLineSpec[];
  statements: StatementNode[];
}
