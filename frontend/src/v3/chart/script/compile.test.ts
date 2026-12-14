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
        message: 'Bản này chưa hỗ trợ hàm "ta.wma". Hỗ trợ: ta.sma, ta.ema, ta.rsi, ta.crossover, ta.crossunder.',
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
        message: 'Trong khối if chỉ hỗ trợ strategy.entry("tên", strategy.long) hoặc strategy.close("tên").',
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
    expect(compileScript('strategy("S")\nif close > 10\n    strategy.entry("M", strategy.long)')).toEqual({
      ok: false,
      error: { line: 2, message: "Điều kiện if chỉ hỗ trợ ta.crossover(a, b) hoặc ta.crossunder(a, b)." },
    });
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
