import { describe, expect, it } from "vitest";
import { compileScript } from "./compile";
import { highlightScript } from "./highlight";
import { PCOL, SCRIPT_TEMPLATES } from "./templates";

describe("v3 script compiler, templates, and highlighter", () => {
  it("compiles all three prototype SCRIPT_TEMPLATES cleanly", () => {
    expect(SCRIPT_TEMPLATES).toHaveLength(3);
    for (const tpl of SCRIPT_TEMPLATES) {
      const res = compileScript(tpl.code);
      expect(res.ok, `Template ${tpl.id} should compile`).toBe(true);
    }
  });

  it("reports exact line and Vietnamese error message for every error category including ta.wma", () => {
    // 1. Empty / missing indicator() or strategy()
    expect(compileScript("")).toEqual({
      ok: false,
      error: { line: 1, message: 'Script cần dòng indicator("tên") hoặc strategy("tên").' },
    });

    // 2. Unsupported ta.wma on line 5
    const wmaCode = SCRIPT_TEMPLATES[0].code.replace("ta.sma(close, input.int(20", "ta.wma(close, input.int(20");
    expect(compileScript(wmaCode)).toEqual({
      ok: false,
      error: {
        line: 4,
        message: 'Bản này chưa hỗ trợ hàm "ta.wma". Hỗ trợ: ta.sma, ta.ema, ta.rsi, ta.macd, ta.bb, ta.stdev, ta.atr, ta.stoch, ta.highest, ta.lowest, ta.vwap, ta.crossover, ta.crossunder.',
      },
    });

    // 3. Undeclared variable in if ta.crossover
    expect(
      compileScript('strategy("S")\nif ta.crossover(khong_co, close)\n    strategy.entry("M", strategy.long)'),
    ).toEqual({
      ok: false,
      error: { line: 2, message: 'Biến "khong_co" chưa được khai báo.' },
    });

    // 4. if block missing indented body
    expect(
      compileScript('strategy("S")\na = ta.sma(close, 5)\nif ta.crossover(a, close)\nplot(a)'),
    ).toEqual({
      ok: false,
      error: { line: 3, message: "Khối if cần một dòng lệnh thụt vào ngay bên dưới." },
    });

    // 5. Indented line outside if block
    expect(compileScript('indicator("I")\n    a = ta.sma(close, 5)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Dòng thụt vào chỉ dùng bên trong khối if." },
    });

    // 6. Invalid statement inside if block
    expect(
      compileScript('strategy("S")\na = ta.sma(close, 5)\nif ta.crossover(a, close)\n    plot(a)'),
    ).toEqual({
      ok: false,
      error: {
        line: 4,
        message: 'Trong khối if chỉ hỗ trợ strategy.entry("tên", strategy.long|strategy.short), strategy.close("tên"), strategy.close_all() hoặc strategy.exit(...).',
      },
    });

    // 7. Builtin name collision
    expect(compileScript('indicator("I")\nclose = 10\nplot(close)')).toEqual({
      ok: false,
      error: { line: 2, message: '"close" là tên có sẵn, hãy đặt tên khác.' },
    });

    // 8. Length out of [2, 500] or non-integer
    expect(compileScript('indicator("I")\na = ta.sma(close, 1)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Độ dài phải là số nguyên từ 2 đến 500." },
    });
    expect(compileScript('indicator("I")\na = ta.sma(close, 501)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Độ dài phải là số nguyên từ 2 đến 500." },
    });
    expect(compileScript('indicator("Test")\na = ta.sma(close, 2.5)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Độ dài phải là số nguyên từ 2 đến 500." },
    });
    expect(compileScript('indicator("Test")\na = ta.ema(close, 10.5)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Độ dài phải là số nguyên từ 2 đến 500." },
    });
    expect(compileScript('indicator("Test")\na = ta.rsi(close, 14.2)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Độ dài phải là số nguyên từ 2 đến 500." },
    });
    expect(compileScript('indicator("Test")\na = ta.sma(close, input.int(2.5, "MA"))\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Độ dài phải là số nguyên từ 2 đến 500." },
    });
    expect(compileScript('indicator("Bounds")\na = ta.sma(close, 2)\nb = ta.ema(close, 500)\nplot(a)\nplot(b)').ok).toBe(true);

    // 9. Unsupported color
    expect(compileScript('indicator("I")\na = ta.sma(close, 5)\nplot(a, color=color.pink)')).toEqual({
      ok: false,
      error: { line: 3, message: `Màu "color.pink" chưa hỗ trợ. Dùng: ${Object.keys(PCOL).join(", ")}.` },
    });

    // 10. strategy.entry inside indicator(...)
    expect(
      compileScript('indicator("I")\na = ta.sma(close, 5)\nif ta.crossover(a, close)\n    strategy.entry("M", strategy.long)'),
    ).toEqual({
      ok: false,
      error: {
        line: 1,
        message: "Script có strategy.entry nhưng khai báo indicator(...). Đổi thành strategy(...).",
      },
    });

    // 11. Nothing plotted and no rules
    expect(compileScript('indicator("I")\na = ta.sma(close, 5)')).toEqual({
      ok: false,
      error: { line: 2, message: "Script chưa vẽ gì. Thêm plot(tên_biến)." },
    });

    // 12. ta.sma missing args, non-ref first arg, plot non-ref, unsupported if condition, EOF if block
    expect(compileScript('indicator("I")\na = ta.sma(close)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "ta.sma cần 2 đối số: nguồn và độ dài." },
    });
    expect(compileScript('indicator("I")\na = ta.sma(100, 10)\nplot(a)')).toEqual({
      ok: false,
      error: { line: 2, message: "Đối số đầu của ta.sma phải là nguồn giá hoặc biến." },
    });
    expect(compileScript('indicator("I")\nplot(10)')).toEqual({
      ok: false,
      error: { line: 2, message: "plot(...) cần tên một biến." },
    });
    // Level 2: điều kiện if tổng quát (so sánh/logic) nay hợp lệ thay vì bị từ chối.
    expect(compileScript('strategy("S")\nif close > 10\n    strategy.entry("M", strategy.long)').ok).toBe(true);
    expect(compileScript('strategy("S")\na = ta.sma(close, 5)\nif ta.crossover(a, close)')).toEqual({
      ok: false,
      error: { line: 3, message: "Khối if cần một dòng lệnh thụt vào ngay bên dưới." },
    });
  });

  it("enforces 300-line and 32768-UTF-8-byte limits (including multi-byte characters)", () => {
    const valid300 = [
      'indicator("300 dòng")',
      ...Array.from({ length: 298 }, () => "// chú thích"),
      "plot(close)",
    ].join("\n");
    expect(valid300.split("\n")).toHaveLength(300);
    expect(compileScript(valid300).ok).toBe(true);

    const over301 = `${valid300}\n// thừa`;
    expect(over301.split("\n")).toHaveLength(301);
    expect(compileScript(over301)).toEqual({
      ok: false,
      error: { line: 1, message: "Script dài quá giới hạn 300 dòng hoặc 32 KB." },
    });

    // Multi-byte UTF-8 test: "á" is 1 char (2 UTF-8 bytes), "đ" is 1 char (2 bytes), "₫" is 1 char (3 bytes)
    const header = 'indicator("UTF8")\n// ';
    const footer = "\nplot(close)";
    const baseBytes = new TextEncoder().encode(header + footer).length;
    const fillerCount = Math.floor((32_768 - baseBytes) / 3);
    const padBytes = 32_768 - baseBytes - fillerCount * 3;
    const exact32KiB = header + "₫".repeat(fillerCount) + "a".repeat(padBytes) + footer;
    expect(exact32KiB.length).toBeLessThan(32_768);
    expect(new TextEncoder().encode(exact32KiB).length).toBe(32_768);
    expect(compileScript(exact32KiB).ok).toBe(true);

    const over32KiB = `${exact32KiB}a`;
    expect(new TextEncoder().encode(over32KiB).length).toBe(32_769);
    expect(compileScript(over32KiB)).toEqual({
      ok: false,
      error: { line: 1, message: "Script dài quá giới hạn 300 dòng hoặc 32 KB." },
    });
  });

  it("compiles Level-2 tuple destructuring for MACD and Bollinger Bands", () => {
    const macd = compileScript(
      'indicator("MACD")\n[m, s, h] = ta.macd(close, 12, 26, 9)\nplot(m, color=color.blue)\nplot(s, color=color.red)\nplot(h, color=color.green)',
    );
    expect(macd.ok).toBe(true);
    if (!macd.ok) return;
    const tuple = macd.program.statements.find((s) => s.kind === "tupleDecl");
    expect(tuple).toMatchObject({ kind: "tupleDecl", names: ["m", "s", "h"] });
    if (tuple?.kind === "tupleDecl") {
      expect(tuple.expr).toMatchObject({ kind: "call", fn: "macd" });
      if (tuple.expr.kind === "call") expect(tuple.expr.args).toHaveLength(4);
    }

    const bb = compileScript('indicator("BB")\n[mid, up, lo] = ta.bb(close, 20, 2.0)\nplot(mid, color=color.orange)');
    expect(bb.ok).toBe(true);
    if (!bb.ok) return;
    expect(bb.program.statements[0]).toMatchObject({ kind: "tupleDecl", names: ["mid", "up", "lo"] });

    const single = compileScript('indicator("MACD")\nx = ta.macd(close, 12, 26, 9)\nplot(x)');
    expect(single.ok).toBe(false);
    if (!single.ok) expect(single.error.line).toBe(2);
  });

  it("compiles Level-2 additional indicators and price sources", () => {
    const res = compileScript(
      [
        'indicator("I")',
        "a = ta.atr(14)",
        "st = ta.stoch(close, high, low, 14)",
        "hi = ta.highest(high, 20)",
        "lo = ta.lowest(low, 20)",
        "v = ta.vwap",
        "v2 = ta.vwap(hlc3)",
        "src = volume + hlc3 + hl2 + ohlc4",
        "plot(a)",
        "plot(st)",
        "plot(hi)",
        "plot(lo)",
        "plot(v)",
        "plot(v2)",
        "plot(src)",
      ].join("\n"),
    );
    expect(res.ok).toBe(true);
  });

  it("compiles arithmetic, comparison, logic, bounded lookback and not expressions", () => {
    const res = compileScript(
      [
        'strategy("S")',
        "r = ta.rsi(close, 14)",
        "e200 = ta.ema(close, 200)",
        "cond = r < 30 and close > e200 and close[1] <= e200[1]",
        "flag = not cond",
        "calc = close + open * 2 - volume / 100",
        "neg = -close[1]",
        "plot(calc, color=color.blue)",
        "if flag",
        '    strategy.entry("Mua", strategy.long)',
        "if cond",
        '    strategy.close("Mua")',
      ].join("\n"),
    );
    expect(res.ok).toBe(true);
    if (!res.ok) return;
    const ifs = res.program.statements.filter((s) => s.kind === "if");
    expect(ifs).toHaveLength(2);
    expect(ifs[0]).toMatchObject({ kind: "if", body: [{ kind: "strategyEntry", side: "long" }] });
    expect(ifs[1]).toMatchObject({ kind: "if", body: [{ kind: "strategyClose" }] });
    // Rules dạng cũ chỉ chiếu cho mẫu if ta.crossover/ta.crossunder thuần.
    expect(res.program.rules).toHaveLength(0);
  });

  it("parses strategy header commission/slippage and Level-2 strategy commands", () => {
    const res = compileScript(
      [
        'strategy("S", overlay=true, commission_value=0.1, slippage=2)',
        "a = ta.sma(close, 5)",
        "atr = ta.atr(14)",
        "plot(a)",
        "if close > a",
        '    strategy.entry("Short", strategy.short)',
        'strategy.exit("Out", "Short", loss_pct=2, profit_pct=4)',
        'strategy.exit("TP", "Short", limit=close + 3 * atr)',
        "if close < a",
        "    strategy.close_all()",
        '    strategy.exit("Trail", "Short", stop=close - 2 * atr)',
      ].join("\n"),
    );
    expect(res.ok).toBe(true);
    if (!res.ok) return;
    expect(res.program.commissionValuePct).toBe(0.1);
    expect(res.program.slippageBps).toBe(2);
    const collectExits = (stmts: typeof res.program.statements): unknown[] =>
      stmts.flatMap((s) =>
        s.kind === "strategyExit" ? [s] : s.kind === "if" ? collectExits(s.body) : [],
      );
    const exits = collectExits(res.program.statements) as Array<{
      kind: "strategyExit";
      spec: { id: string; fromEntry?: string; lossPct?: number; profitPct?: number; stop?: unknown };
    }>;
    expect(exits).toHaveLength(3);
    const pctExit = exits.find((s) => s.kind === "strategyExit" && s.spec.id === "Out");
    if (pctExit?.kind === "strategyExit") {
      expect(pctExit.spec).toMatchObject({ fromEntry: "Short", lossPct: 2, profitPct: 4 });
    }
    const trail = exits.find((s) => s.kind === "strategyExit" && s.spec.id === "Trail");
    if (trail?.kind === "strategyExit") {
      expect(trail.spec.stop).toMatchObject({ kind: "binary", op: "-" });
    }
  });

  it("records hline specs with const levels and colors", () => {
    const res = compileScript(
      'indicator("RSI", overlay=false)\nr = ta.rsi(close, 14)\nhline(30, color=color.gray)\nhline(70, color=color.gray)\nplot(r, color=color.purple)',
    );
    expect(res.ok).toBe(true);
    if (!res.ok) return;
    expect(res.program.hlines).toHaveLength(2);
    expect(res.program.hlines[0].level).toMatchObject({ kind: "const", value: 30 });
    expect(res.program.hlines[0].color).toBe(PCOL.gray);
  });

  it("rejects out-of-range lookback and forbidden constructs with exact lines", () => {
    const cases: Array<[string, string]> = [
      ['indicator("I")\nx = close[501]\nplot(x)', "501"],
      ['indicator("I")\nx = close[-1]\nplot(x)', "-1"],
      ['indicator("I")\nfor i = 0 to 10\n    plot(close)', "for"],
      ['indicator("I")\nwhile close > 1\n    plot(close)', "while"],
      ['indicator("I")\nvar x = close\nplot(x)', "var"],
      ['indicator("I")\nx := close\nplot(x)', ":="],
      ['indicator("I")\nf = (x) => x\nplot(close)', "=>"],
      ['indicator("I")\nx = close > open ? close : open\nplot(x)', "?:"],
      ['indicator("I")\nx = request.security(1, "D", close)\nplot(x)', "request.security"],
      ['indicator("I")\nx = ta.foo(close, 5)\nplot(x)', "ta.foo"],
    ];
    for (const [code, needle] of cases) {
      const res = compileScript(code);
      expect(res.ok, code).toBe(false);
      if (!res.ok) {
        expect(res.error.line, code).toBe(2);
        expect(res.error.message, code).toContain(needle);
      }
    }
  });

  it("enforces variable, plot, and expression-depth hard caps", () => {
    const manyVars = ['indicator("I")', ...Array.from({ length: 65 }, (_, i) => `v${i} = close`), "plot(v0)"].join("\n");
    const varRes = compileScript(manyVars);
    expect(varRes.ok).toBe(false);
    if (!varRes.ok) {
      expect(varRes.error.line).toBe(66);
      expect(varRes.error.message).toContain("64");
    }

    const manyPlots = ['indicator("I")', "a = ta.sma(close, 5)", ...Array.from({ length: 33 }, () => "plot(a)")].join("\n");
    const plotRes = compileScript(manyPlots);
    expect(plotRes.ok).toBe(false);
    if (!plotRes.ok) {
      expect(plotRes.error.line).toBe(35);
      expect(plotRes.error.message).toContain("32");
    }

    const deep = `close${"+close".repeat(19)}`;
    const deepRes = compileScript(`indicator("I")\nx = ${deep}\nplot(x)`);
    expect(deepRes.ok).toBe(false);
    if (!deepRes.ok) {
      expect(deepRes.error.line).toBe(2);
      expect(deepRes.error.message).toContain("16");
    }
  });

  it("escapes HTML in highlightScript so raw tags never appear", () => {
    const html = highlightScript('indicator("<img src=x onerror=alert(1)>")\n// <b>raw</b>');
    expect(html).not.toContain("<b>");
    expect(html).not.toContain("<img");
    expect(html).toContain("&lt;b&gt;");
    expect(html).toContain("&lt;img");
    expect(html).toContain('class="tk-c"');
    expect(html).toContain('class="tk-s"');
  });
});


describe("compileScript constant length variables", () => {
  it("accepts input.int and numeric constant variables as ta.sma and ta.rsi lengths", () => {
    const smaRes = compileScript(
      '//@version=5\nindicator("SMA 10", overlay=true)\nlength = input.int(10, "Length")\nsma10 = ta.sma(close, length)\nplot(sma10, color=color.yellow)',
    );
    expect(smaRes.ok).toBe(true);
    if (smaRes.ok) {
      expect(smaRes.program.vars).toContainEqual(expect.objectContaining({ id: "sma10", fn: "sma", len: 10 }));
    }

    const rsiRes = compileScript(
      '//@version=5\nindicator("RSI 14", overlay=false)\nlen = 14\nr = ta.rsi(close, len)\nplot(r, color=color.orange)',
    );
    expect(rsiRes.ok).toBe(true);
    if (rsiRes.ok) {
      expect(rsiRes.program.overlay).toBe(false);
      expect(rsiRes.program.vars).toContainEqual(expect.objectContaining({ id: "r", fn: "rsi", len: 14 }));
    }
  });
});
