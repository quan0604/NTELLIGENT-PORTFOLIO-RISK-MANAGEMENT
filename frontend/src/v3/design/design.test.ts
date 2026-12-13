import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const prototypePath = fileURLToPath(new URL("../../../../docs/superpowers/thiet-ke/iprm-v3-prototype.html", import.meta.url));
const cssPath = fileURLToPath(new URL("./prototype.css", import.meta.url));
const prototype = readFileSync(prototypePath, "utf8");
const sourceCss = prototype.match(/<style\b[^>]*>([\s\S]*?)<\/style>/i)?.[1] ?? "";

function cssSelectors(css: string): string[] {
  const withoutComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
  return [...withoutComments.matchAll(/([^{}]+)\{/g)]
    .flatMap((match) => match[1].trim().startsWith("@") ? [] : match[1].split(","))
    .map((selector) => selector.trim())
    .filter(Boolean);
}

function prototypeIcons(): Record<string, string> {
  const body = prototype.match(/const I=(\{[\s\S]*?\n\});/)?.[1] ?? "{}";
  return Function(`return (${body});`)() as Record<string, string>;
}

describe("v3 design foundation", () => {
  it("keeps every non-prototype selector and removes prototype-only selectors", () => {
    expect(existsSync(cssPath), "run npm run extract:css to generate prototype.css").toBe(true);
    if (!existsSync(cssPath)) return;
    const output = readFileSync(cssPath, "utf8");
    const outputSelectors = cssSelectors(output);
    const expected = cssSelectors(sourceCss).filter((selector) => !/\.proto(?![-\w])/.test(selector));
    expect(outputSelectors).toEqual(expected);
    expect(outputSelectors.some((selector) => /\.proto(?![-\w])/.test(selector))).toBe(false);
  });

  it("retains unrelated selectors in a media query that also contains prototype selectors", () => {
    expect(existsSync(cssPath), "run npm run extract:css to generate prototype.css").toBe(true);
    if (!existsSync(cssPath)) return;
    const output = readFileSync(cssPath, "utf8");
    expect(output).toMatch(/@media\s*\(max-width:640px\)/);
    expect(output).toContain(".kbar kbd{display:none}");
    expect(output).not.toMatch(/\.proto(?![-\w])/);
  });

  it("exports every icon key from the approved prototype", async () => {
    const path = fileURLToPath(new URL("./icons.ts", import.meta.url));
    expect(existsSync(path), "create the v3 icon module").toBe(true);
    if (!existsSync(path)) return;
    const { ICONS } = await vi.importActual<{ ICONS: Record<string, string> }>("./icons");
    expect(ICONS).toEqual(prototypeIcons());
  });

  it("renders the Google mark from the approved prototype SVG", async () => {
    const expected = prototype.match(/const G='(<svg[\s\S]*?<\/svg>)';/)?.[1];
    expect(expected).toBeDefined();
    const [{ GoogleMark }, { renderToStaticMarkup }] = await Promise.all([
      vi.importActual<typeof import("./icons")>("./icons"),
      vi.importActual<typeof import("react-dom/server")>("react-dom/server"),
    ]);
    expect(renderToStaticMarkup(GoogleMark())).toBe(expected);
  });

  it("formats values with the prototype Vietnamese number conventions", async () => {
    const path = fileURLToPath(new URL("./format.ts", import.meta.url));
    expect(existsSync(path), "create the v3 formatting module").toBe(true);
    if (!existsSync(path)) return;
    const { nf, pct, arrow } = await vi.importActual<{ nf: (value: number, digits?: number) => string; pct: (value: number) => string; arrow: (value: number) => string }>("./format");
    expect(nf(3733.18)).toBe("3.733,18");
    expect(pct(-0.5)).toBe("\u22120,50%");
    expect(arrow(1)).toBe("\u25B2");
    expect(arrow(-1)).toBe("\u25BC");
  });
});
