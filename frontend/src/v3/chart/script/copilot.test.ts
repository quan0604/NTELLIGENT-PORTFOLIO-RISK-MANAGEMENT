import { describe, expect, it, vi } from "vitest";
import type { AiChatMeta, StreamHandlers } from "../../../api/aiChat";
import {
  computeLineDiff,
  MAX_AUTO_FIX_ROUNDS,
  normalizeAiPineSyntax,
  normalizeOscillatorOverlay,
  runScriptCopilot,
  type CopilotProposal,
} from "./copilot";
import { compileScript } from "./compile";

const VALID_CODE = 'indicator("RSI")\nr = ta.rsi(close, 14)\nplot(r)';
const BROKEN_CODE = 'indicator("RSI")\nfor i = 0 to 3\nplot(r)';

function scriptProposeMeta(code: string, kind: "indicator" | "strategy" = "indicator", name = "RSI"): AiChatMeta {
  return {
    session_id: "u-test-script",
    sources: [],
    suggested_action: {
      type: "script_propose",
      label: name,
      params: { kind, name, code, summary: "Tóm tắt" },
      confirm_required: true,
    },
    disclaimer: null,
    guard_blocked: false,
  };
}

type ScriptedResponse = {
  text?: string;
  meta?: AiChatMeta;
  error?: string;
  onMetaHook?: () => void;
};

function makeStreamFn(responses: ScriptedResponse[]) {
  const calls: Array<{ body: unknown; csrfToken: string }> = [];
  const streamFn = vi.fn(async (body: unknown, handlers: StreamHandlers, options: { csrfToken: string }) => {
    calls.push({ body, csrfToken: options.csrfToken });
    const response = responses[Math.min(calls.length - 1, responses.length - 1)];
    if (response.error) {
      handlers.onError(response.error);
      return;
    }
    if (response.text) handlers.onDelta(response.text);
    if (response.meta) {
      handlers.onMeta(response.meta);
      response.onMetaHook?.();
    }
    handlers.onDone();
  });
  return { streamFn, calls };
}

function baseParams(overrides: Record<string, unknown> = {}) {
  const controller = new AbortController();
  return {
    mode: "create" as const,
    prompt: "Tạo RSI 14",
    currentCode: "",
    compileError: null,
    backtestStats: null,
    symbol: "VNM",
    interval: "1h",
    csrfToken: "csrf-test",
    signal: controller.signal,
    onPhase: vi.fn(),
    ...overrides,
  };
}

describe("computeLineDiff", () => {
  it("marks added, deleted, and unchanged lines with line numbers", () => {
    const diff = computeLineDiff("a\nb\nc", "a\nx\nc\nd");
    expect(diff.map((d) => d.kind)).toEqual(["same", "del", "add", "same", "add"]);
    expect(diff.map((d) => d.text)).toEqual(["a", "b", "x", "c", "d"]);
    expect(diff[0]).toMatchObject({ oldLine: 1, newLine: 1 });
    expect(diff[1]).toMatchObject({ oldLine: 2 });
    expect(diff[2]).toMatchObject({ newLine: 2 });
    expect(diff[4]).toMatchObject({ newLine: 4 });
  });

  it("returns all-same for identical code", () => {
    const diff = computeLineDiff(VALID_CODE, VALID_CODE);
    expect(diff.every((d) => d.kind === "same")).toBe(true);
    expect(diff).toHaveLength(3);
  });
});

describe("runScriptCopilot", () => {
  it("resolves ready on first valid script_propose meta without retries", async () => {
    const { streamFn, calls } = makeStreamFn([{ meta: scriptProposeMeta(VALID_CODE) }]);
    const params = baseParams({ streamFn: streamFn as never });
    const outcome = await runScriptCopilot(params as never);

    expect(outcome.status).toBe("ready");
    if (outcome.status !== "ready") return;
    expect(outcome.proposal.autoFixRounds).toBe(0);
    expect(outcome.proposal.kind).toBe("indicator");
    expect(outcome.proposal.code).toBe(VALID_CODE);
    expect(outcome.proposal.compiled.isStrategy).toBe(false);
    expect(outcome.proposal.compiled.plots).toHaveLength(1);
    expect(calls).toHaveLength(1);
    const body = calls[0].body as { channel: string; user_context: { script_context: { mode: string } } };
    expect(body.channel).toBe("script");
    expect(body.user_context.script_context.mode).toBe("create");
    expect(calls[0].csrfToken).toBe("csrf-test");
  });

  it("auto-fixes broken code once, sending exact compile error in fix mode", async () => {
    const { streamFn, calls } = makeStreamFn([
      { meta: scriptProposeMeta(BROKEN_CODE) },
      { meta: scriptProposeMeta(VALID_CODE) },
    ]);
    const phases: Array<{ phase: string; round: number }> = [];
    const params = baseParams({
      streamFn: streamFn as never,
      onPhase: (p: { phase: string; round: number }) => phases.push(p),
    });
    const outcome = await runScriptCopilot(params as never);

    expect(outcome.status).toBe("ready");
    if (outcome.status !== "ready") return;
    expect(outcome.proposal.autoFixRounds).toBe(1);
    expect(calls).toHaveLength(2);
    expect(phases).toContainEqual(expect.objectContaining({ phase: "fixing", round: 1 }));

    const secondBody = calls[1].body as {
      user_context: { script_context: { mode: string; code?: string; compile_error?: { line: number; message: string } } };
    };
    expect(secondBody.user_context.script_context.mode).toBe("fix");
    expect(secondBody.user_context.script_context.code).toBe(BROKEN_CODE);
    expect(secondBody.user_context.script_context.compile_error?.line).toBe(2);
    expect(secondBody.user_context.script_context.compile_error?.message).toContain("for");
  });

  it("stops after MAX_AUTO_FIX_ROUNDS retries and reports compile_failed with last code", async () => {
    const { streamFn, calls } = makeStreamFn([{ meta: scriptProposeMeta(BROKEN_CODE) }]);
    const outcome = await runScriptCopilot(baseParams({ streamFn: streamFn as never }) as never);

    expect(outcome.status).toBe("compile_failed");
    if (outcome.status !== "compile_failed") return;
    expect(outcome.autoFixRounds).toBe(MAX_AUTO_FIX_ROUNDS);
    expect(outcome.code).toBe(BROKEN_CODE);
    expect(outcome.error.line).toBe(2);
    expect(calls).toHaveLength(1 + MAX_AUTO_FIX_ROUNDS);
  });

  it("falls back to extracting a pine fence from plain text when meta has no action", async () => {
    const { streamFn } = makeStreamFn([
      { text: `Đây là chỉ báo của bạn:\n\`\`\`pine\n${VALID_CODE}\n\`\`\`\nXong.` },
    ]);
    const outcome = await runScriptCopilot(baseParams({ streamFn: streamFn as never }) as never);
    expect(outcome.status).toBe("ready");
    if (outcome.status !== "ready") return;
    expect(outcome.proposal.code).toBe(VALID_CODE);
    expect(outcome.proposal.kind).toBe("indicator");
  });

  it("aborts mid-repair without issuing another stream call", async () => {
    const controller = new AbortController();
    const { streamFn, calls } = makeStreamFn([
      { meta: scriptProposeMeta(BROKEN_CODE), onMetaHook: () => controller.abort() },
      { meta: scriptProposeMeta(VALID_CODE) },
    ]);
    const outcome = await runScriptCopilot(
      baseParams({ streamFn: streamFn as never, signal: controller.signal }) as never,
    );
    expect(outcome.status).toBe("aborted");
    expect(calls).toHaveLength(1);
  });

  it("maps assistant_disabled errors to the dedicated outcome", async () => {
    const { streamFn, calls } = makeStreamFn([
      { error: "Bạn chưa bật trợ lý AI. Hãy mở trang Hồ sơ để bật trợ lý AI rồi thử lại." },
    ]);
    const outcome = await runScriptCopilot(baseParams({ streamFn: streamFn as never }) as never);
    expect(outcome.status).toBe("assistant_disabled");
    expect(calls).toHaveLength(1);
  });

  it("sends optimize context with backtest stats and current code", async () => {
    const { streamFn, calls } = makeStreamFn([{ meta: scriptProposeMeta(VALID_CODE, "indicator", "RSI mới") }]);
    const outcome = await runScriptCopilot(
      baseParams({
        streamFn: streamFn as never,
        mode: "optimize",
        prompt: "Tối ưu chiến lược này",
        currentCode: VALID_CODE,
        backtestStats: {
          net: 12.5, n: 7, win: 4, pf: 1.8, mdd: 6.2, open: false,
          netPct: 12.5, closedTrades: 7, winRatePct: 57.1, profitFactor: 1.8, maxDrawdownPct: 6.2,
          commissionValuePct: 0, slippageBps: 0,
        },
      }) as never,
    );
    expect(outcome.status).toBe("ready");
    const body = calls[0].body as {
      user_context: { script_context: { mode: string; backtest_stats?: { net_pct: number; closed_trades: number } } };
    };
    expect(body.user_context.script_context.mode).toBe("optimize");
    expect(body.user_context.script_context.backtest_stats).toMatchObject({ net_pct: 12.5, closed_trades: 7 });
    const proposal: CopilotProposal | null = outcome.status === "ready" ? outcome.proposal : null;
    expect(proposal?.summary).toBe("Tóm tắt");
  });

  it("surfaces a clear Vietnamese error when upstream guard blocks the request", async () => {
    const { streamFn } = makeStreamFn([
      {
        text: "Yêu cầu không được phép.",
        meta: {
          session_id: "u-test-script",
          sources: [],
          suggested_action: null,
          disclaimer: null,
          guard_blocked: true,
        },
      },
    ]);
    const outcome = await runScriptCopilot(baseParams({ streamFn: streamFn as never }) as never);
    expect(outcome.status).toBe("error");
    if (outcome.status === "error") {
      expect(outcome.message).toMatch(/bộ lọc an toàn/i);
    }
  });

  it("omits existing editor code from script_context in create mode", async () => {
    const { streamFn, calls } = makeStreamFn([{ meta: scriptProposeMeta(VALID_CODE) }]);
    const outcome = await runScriptCopilot(
      baseParams({
        streamFn: streamFn as never,
        mode: "create",
        currentCode: '//@version=5\nstrategy("Cắt MA 20/50", overlay=true)',
      }) as never,
    );
    expect(outcome.status).toBe("ready");
    const body = calls[0].body as { user_context: { script_context: { code?: string } } };
    expect(body.user_context.script_context.code).toBeUndefined();
  });

  it("forces overlay=false for pure oscillator indicators like RSI 14 while preserving SMA overlay=true", () => {
    const rsiCode = '//@version=5\nindicator("RSI 14", overlay=true)\nr = ta.rsi(close, 14)\nplot(r, color=color.orange)';
    expect(normalizeOscillatorOverlay(rsiCode)).toContain('indicator("RSI 14", overlay=false)');

    const smaCode = '//@version=5\nindicator("SMA 10", overlay=true)\ns = ta.sma(close, 10)\nplot(s, color=color.yellow)';
    expect(normalizeOscillatorOverlay(smaCode)).toContain('indicator("SMA 10", overlay=true)');
  });

  it("retries once when AI returns prose without a pine code block on the first round", async () => {
    const { streamFn, calls } = makeStreamFn([
      { text: "Bạn có thể dùng hàm ta.rsi(close, 14) để tính RSI." },
      { text: '```\n//@version=5\nindicator("RSI 14", overlay=false)\nr = ta.rsi(close, 14)\nplot(r)\n```' },
    ]);
    const outcome = await runScriptCopilot(baseParams({ streamFn: streamFn as never }) as never);
    expect(outcome.status).toBe("ready");
    expect(calls).toHaveLength(2);
  });

  it("normalizes and compiles all 3 real AI strategies (EMA, RSI, BB) from QA screenshot", () => {
    const emaAi = [
      'strategy("Cắt EMA 9 và EMA 21", overlay=true)',
      "ema9 = ta.ema(close, 9)",
      "ema21 = ta.ema(close, 21)",
      "buy_signal = ta.crossover(ema9, ema21)",
      "sell_signal = ta.crossunder(ema9, ema21)",
      'strategy.entry("Buy", strategy.long, when=buy_signal)',
      'strategy.close("Buy", when=sell_signal)',
    ].join("\n");
    const emaRes = compileScript(normalizeAiPineSyntax(emaAi));
    expect(emaRes.ok).toBe(true);

    const rsiAi = [
      "r = ta.rsi(close, 14)",
      "buyCondition = ta.crossover(r, 30)",
      "sellCondition = ta.crossunder(r, 70)",
      'plot(r, color=color.purple, title="RSI", overlay=false)',
      "hline(30, color=color.gray, linestyle=hline.style_dashed)",
      "hline(70, color=color.gray, linestyle=hline.style_dashed)",
      'strategy.entry("Buy", strategy.long, when=buyCondition)',
      'strategy.close("Buy", when=sellCondition)',
    ].join("\n");
    const rsiRes = compileScript(normalizeAiPineSyntax(rsiAi));
    expect(rsiRes.ok).toBe(true);

    const bbAi = [
      'indicator(title="Bollinger Bands Strategy", overlay=true)',
      'len = input.int(20, title="Period")',
      'dev = input.float(2.0, title="Std Deviation")',
      "src = close",
      "mid = ta.sma(src, len)",
      "dev_std = ta.stdev(src, len) * dev",
      "upper = mid + dev_std",
      "lower = mid - dev_std",
      'plot(mid, color=color.orange, title="Midline", style=plot.style_line)',
      'plot(upper, color=color.red, title="Upper Band", style=plot.style_line)',
      'plot(lower, color=color.green, title="Lower Band", style=plot.style_line)',
      'strategy.entry("Long", strategy.long, when=ta.crossover(close, lower))',
      'strategy.close("Long", when=ta.crossunder(close, upper))',
    ].join("\n");
    const bbRes = compileScript(normalizeAiPineSyntax(bbAi));
    expect(bbRes.ok).toBe(true);
    if (bbRes.ok) {
      expect(bbRes.program.isStrategy).toBe(true);
    }
  });
});
