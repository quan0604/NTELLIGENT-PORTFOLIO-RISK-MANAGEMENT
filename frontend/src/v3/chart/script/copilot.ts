import {
  extractPineCodeBlock,
  streamAiChat,
  type AiChatMeta,
  type AiScriptContext,
  type SuggestedAction,
} from "../../../api/aiChat";
import { compileScript, type CompileError, type CompiledProgram } from "./compile";
import type { ScriptStats } from "./run";

/**
 * Bộ điều khiển AI Copilot trong ScriptEditor: gửi yêu cầu qua backend proxy
 * (kênh `script` riêng khỏi khung chat chính), tự kiểm tra biên dịch cục bộ bằng
 * `compileScript`, và tự sửa lỗi tối đa 2 vòng trước khi trả đề xuất để xem diff.
 * Không bao giờ tự áp dụng hay lưu script — việc đó thuộc về Diff Preview.
 */

export const MAX_AUTO_FIX_ROUNDS = 2;

export type CopilotPhase = "requesting" | "checking" | "fixing" | "done" | "error" | "aborted" | "assistant_disabled";

export interface CopilotPhaseInfo {
  phase: CopilotPhase;
  /** Vòng tự sửa đang chạy (0 = lần gọi đầu, 1..2 = các vòng sửa lỗi). */
  round: number;
}

export interface DiffLine {
  kind: "same" | "add" | "del";
  text: string;
  oldLine?: number;
  newLine?: number;
}

export interface CopilotProposal {
  kind: "indicator" | "strategy";
  name: string;
  code: string;
  summary: string;
  compiled: CompiledProgram;
  autoFixRounds: number;
}

export type CopilotOutcome =
  | { status: "ready"; proposal: CopilotProposal }
  | { status: "compile_failed"; code: string; error: CompileError; autoFixRounds: number }
  | { status: "assistant_disabled" }
  | { status: "aborted" }
  | { status: "error"; message: string };

export interface RunScriptCopilotParams {
  mode: "create" | "fix" | "optimize";
  prompt: string;
  currentCode: string;
  compileError: CompileError | null;
  backtestStats: ScriptStats | null;
  symbol: string | null;
  interval: string;
  csrfToken: string;
  signal: AbortSignal;
  onPhase: (phase: CopilotPhaseInfo) => void;
  streamFn?: typeof streamAiChat;
}

/** Diff theo dòng bằng LCS (script tối đa 300 dòng nên bảng quy hoạch động rất rẻ). */
export function computeLineDiff(before: string, after: string): DiffLine[] {
  const a = before.split(/\r?\n/);
  const b = after.split(/\r?\n/);
  const rows = a.length + 1;
  const cols = b.length + 1;
  const lcs: number[][] = Array.from({ length: rows }, () => new Array<number>(cols).fill(0));
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
    }
  }

  const diff: DiffLine[] = [];
  let i = 0;
  let j = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      diff.push({ kind: "same", text: a[i], oldLine: i + 1, newLine: j + 1 });
      i += 1;
      j += 1;
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
      diff.push({ kind: "del", text: a[i], oldLine: i + 1 });
      i += 1;
    } else {
      diff.push({ kind: "add", text: b[j], newLine: j + 1 });
      j += 1;
    }
  }
  while (i < a.length) {
    diff.push({ kind: "del", text: a[i], oldLine: i + 1 });
    i += 1;
  }
  while (j < b.length) {
    diff.push({ kind: "add", text: b[j], newLine: j + 1 });
    j += 1;
  }
  return diff;
}

function toBacktestStats(stats: ScriptStats): AiScriptContext["backtest_stats"] {
  return {
    net_pct: stats.netPct,
    closed_trades: stats.closedTrades,
    win_rate_pct: stats.winRatePct,
    profit_factor: stats.profitFactor,
    max_drawdown_pct: stats.maxDrawdownPct,
  };
}

function defaultMessage(mode: RunScriptCopilotParams["mode"], compileError: CompileError | null): string {
  if (mode === "fix") {
    return compileError
      ? `Sửa lỗi biên dịch ở dòng ${compileError.line}: ${compileError.message}. Hãy trả lại toàn bộ mã Pine đã sửa.`
      : "Hãy sửa lỗi biên dịch trong mã hiện tại và trả lại toàn bộ mã Pine đã sửa.";
  }
  if (mode === "optimize") {
    return "Phân tích và tối ưu chiến lược hiện tại dựa trên mã nguồn và chỉ số backtest đi kèm. Hãy trả lại toàn bộ mã Pine đã cải tiến.";
  }
  return "Hãy viết script Pine theo yêu cầu và trả lại toàn bộ mã hoàn chỉnh.";
}

interface StreamRoundResult {
  fullText: string;
  meta: AiChatMeta | null;
  errorMessage: string | null;
}

async function runStreamRound(
  streamFn: typeof streamAiChat,
  params: RunScriptCopilotParams,
  message: string,
  scriptContext: AiScriptContext,
): Promise<StreamRoundResult> {
  let fullText = "";
  let meta: AiChatMeta | null = null;
  let errorMessage: string | null = null;

  const handlers = {
    onDelta: (chunk: string) => {
      fullText += chunk;
    },
    onReplace: (text: string) => {
      fullText = text;
    },
    onMeta: (m: AiChatMeta) => {
      meta = m;
    },
    onError: (messageText: string) => {
      errorMessage = messageText;
    },
    onDone: () => {},
  };

  await streamFn(
    {
      channel: "script",
      message,
      user_context: {
        current_page: "bieu-do",
        script_context: scriptContext,
      },
    },
    handlers,
    { csrfToken: params.csrfToken, signal: params.signal },
  );

  return { fullText, meta, errorMessage };
}

function scriptProposeAction(meta: AiChatMeta | null): Extract<SuggestedAction, { type: "script_propose" }> | null {
  const action = meta?.suggested_action;
  return action && action.type === "script_propose" ? action : null;
}

const OSCILLATOR_CALL_RE = /\bta\.(?:rsi|macd|stoch|atr)\s*\(/i;
const PRICE_OVERLAY_CALL_RE = /\bta\.(?:sma|ema|bb|vwap|highest|lowest)\s*\(/i;

/**
 * Chuẩn hóa `overlay=false` cho chỉ báo dao động thuần (RSI/MACD/Stoch/ATR) nếu AI lỡ sinh
 * `overlay=true`, tránh vẽ đường 0–100 đè lên trục giá nến. Giữ nguyên `strategy(...)` và
 * các chỉ báo có đường trên giá (SMA/EMA/BB/VWAP).
 */
export function normalizeOscillatorOverlay(code: string): string {
  if (!/\bindicator\s*\(/i.test(code)) return code;
  if (!OSCILLATOR_CALL_RE.test(code) || PRICE_OVERLAY_CALL_RE.test(code)) return code;
  return code.replace(
    /(\bindicator\s*\([^)]*\boverlay\s*=\s*)true\b/i,
    "$1false",
  );
}

/**
 * Chuẩn hóa cú pháp Pine v4/v5 phổ biến mà LLM thường sinh nhưng tập con IPRM cần dạng chuẩn:
 * - Chuyển `strategy.entry(..., when=COND)` và `strategy.close(..., when=COND)` sang khối `if COND`.
 * - Nâng `indicator(...)` lên `strategy(...)` nếu trong mã có lệnh `strategy.entry/close/exit`.
 * - Bổ sung dòng khai báo `strategy(...)` / `indicator(...)` nếu AI lỡ bỏ sót dòng đầu.
 */
export function normalizeAiPineSyntax(code: string): string {
  const rawLines = code.split(/\r?\n/);
  const outLines: string[] = [];

  for (const line of rawLines) {
    const entryWhen = line.match(/^(\s*)(strategy\.(?:entry|close|close_all)\s*\()(.+),\s*when\s*=\s*(.+)\)\s*$/);
    if (entryWhen) {
      const [, indent, callHead, argsBeforeWhen, cond] = entryWhen;
      outLines.push(`${indent}if ${cond.trim()}`);
      outLines.push(`${indent}    ${callHead}${argsBeforeWhen.trim()})`);
      continue;
    }
    outLines.push(line);
  }

  let result = outLines.join("\n");
  const hasStrategyCmd = /\bstrategy\.(?:entry|close|close_all|exit)\s*\(/i.test(result);
  const hasHeader = /^\s*(?:indicator|strategy)\s*\(/m.test(result);

  if (hasStrategyCmd && /^\s*indicator\s*\(/m.test(result)) {
    result = result.replace(/^(\s*)indicator(\s*\()/m, "$1strategy$2");
  } else if (!hasHeader) {
    const header = hasStrategyCmd
      ? 'strategy("Chiến lược AI", overlay=true)'
      : 'indicator("Chỉ báo AI", overlay=true)';
    if (/^\s*\/\/\s*@version\s*=\s*5/m.test(result)) {
      result = result.replace(/^(\s*\/\/\s*@version\s*=\s*5[^\n]*)/m, `$1\n${header}`);
    } else {
      result = `//@version=5\n${header}\n${result}`;
    }
  }

  return normalizeOscillatorOverlay(result);
}

export async function runScriptCopilot(params: RunScriptCopilotParams): Promise<CopilotOutcome> {
  const streamFn = params.streamFn ?? streamAiChat;
  const { onPhase, signal } = params;

  let roundsUsed = 0;
  let formatRetried = false;
  let attemptMode = params.mode;
  let attemptCode = params.currentCode;
  let attemptError: CompileError | null = params.compileError;
  let message = params.prompt.trim() || defaultMessage(params.mode, params.compileError);

  for (;;) {
    if (signal.aborted) {
      onPhase({ phase: "aborted", round: roundsUsed });
      return { status: "aborted" };
    }

    onPhase({ phase: "requesting", round: roundsUsed });

    const scriptContext: AiScriptContext = {
      mode: attemptMode,
      code: attemptMode !== "create" && attemptCode.trim() ? attemptCode : undefined,
      compile_error: attemptError ? { line: attemptError.line, message: attemptError.message } : undefined,
      backtest_stats: params.backtestStats ? toBacktestStats(params.backtestStats) : undefined,
      symbol: params.symbol ?? undefined,
      interval: params.interval || undefined,
    };

    const round = await runStreamRound(streamFn, params, message, scriptContext);

    if (signal.aborted) {
      onPhase({ phase: "aborted", round: roundsUsed });
      return { status: "aborted" };
    }

    if (round.errorMessage) {
      if (/chưa bật trợ lý/i.test(round.errorMessage)) {
        onPhase({ phase: "assistant_disabled", round: roundsUsed });
        return { status: "assistant_disabled" };
      }
      onPhase({ phase: "error", round: roundsUsed });
      return { status: "error", message: round.errorMessage };
    }

    const propose = scriptProposeAction(round.meta);
    const rawCode = propose?.params.code?.trim() ? propose.params.code : extractPineCodeBlock(round.fullText);
    const code = rawCode ? normalizeAiPineSyntax(rawCode) : null;
    if (!code && round.meta?.guard_blocked) {
      onPhase({ phase: "error", round: roundsUsed });
      return {
        status: "error",
        message:
          "Yêu cầu bị bộ lọc an toàn của AI từ chối. Hãy diễn đạt lại ngắn gọn hơn (ví dụ: Tạo chỉ báo SMA 10 hoặc RSI 14).",
      };
    }
    if (!code) {
      if (!formatRetried && round.fullText.trim()) {
        formatRetried = true;
        message = `${params.prompt.trim() || defaultMessage(params.mode, params.compileError)}. Hãy chỉ trả lại một khối mã \`\`\`pine ... \`\`\` hoàn chỉnh, không giải thích dài.`;
        continue;
      }
      onPhase({ phase: "error", round: roundsUsed });
      return {
        status: "error",
        message: "AI không trả về mã script nào. Hãy mô tả lại yêu cầu hoặc thử lại.",
      };
    }

    onPhase({ phase: "checking", round: roundsUsed });
    const compiledRes = compileScript(code);
    if (compiledRes.ok) {
      onPhase({ phase: "done", round: roundsUsed });
      const program = compiledRes.program;
      return {
        status: "ready",
        proposal: {
          kind: propose?.params.kind ?? (program.isStrategy ? "strategy" : "indicator"),
          name: propose?.params.name?.trim() ? propose.params.name : program.name,
          code,
          summary: propose?.params.summary ?? "",
          compiled: program,
          autoFixRounds: roundsUsed,
        },
      };
    }

    if (roundsUsed >= MAX_AUTO_FIX_ROUNDS) {
      onPhase({ phase: "error", round: roundsUsed });
      return { status: "compile_failed", code, error: compiledRes.error, autoFixRounds: roundsUsed };
    }

    roundsUsed += 1;
    onPhase({ phase: "fixing", round: roundsUsed });
    attemptMode = "fix";
    attemptCode = code;
    attemptError = compiledRes.error;
    message =
      `Mã ở lần trả trước chưa biên dịch được trong IPRM (dòng ${compiledRes.error.line}: ${compiledRes.error.message}). ` +
      "Hãy sửa đúng lỗi này và trả lại toàn bộ mã Pine hoàn chỉnh, chỉ dùng tập con Pine v5 được hỗ trợ.";
  }
}
