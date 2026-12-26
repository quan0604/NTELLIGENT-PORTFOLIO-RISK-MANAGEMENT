import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const glassCssPath = fileURLToPath(new URL("./liquid-glass.css", import.meta.url));
const entryPath = fileURLToPath(new URL("../entry.tsx", import.meta.url));

describe("v3 Liquid Glass stylesheet contract", () => {
  it("exists and is imported after additions.css in entry.tsx", () => {
    expect(existsSync(glassCssPath)).toBe(true);
    const entry = readFileSync(entryPath, "utf8");
    const addIdx = entry.indexOf("./design/additions.css");
    const glassIdx = entry.indexOf("./design/liquid-glass.css");
    expect(addIdx).toBeGreaterThan(-1);
    expect(glassIdx).toBeGreaterThan(addIdx);
  });

  it("defines dark and light glass tokens, profile grid classes, and reduced-motion rules without blurring canvas", () => {
    const css = readFileSync(glassCssPath, "utf8");
    const stripped = css.replace(/\/\*[\s\S]*?\*\//g, "");
    expect(stripped).toContain("[data-theme=dark]");
    expect(stripped).toContain("[data-theme=light]");
    expect(stripped).toContain("--glass-bg:");
    expect(stripped).toContain("--glass-highlight:");
    expect(stripped).toContain("backdrop-filter:");
    expect(stripped).toContain(".profile-shell");
    expect(stripped).toContain(".profile-grid");
    expect(stripped).toContain("@media (prefers-reduced-motion: reduce)");
    expect(stripped).not.toMatch(/(\.ws-canvas|\bcanvas\b)[^{]*\{[^}]*backdrop-filter/i);
  });

  it("never forces closed .flyout/.menu popups to opacity:1 via unconditional glassPop and prevents .wl-row horizontal overflow", () => {
    const css = readFileSync(glassCssPath, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    // glassPop must only target open popups (.pop.open...), never bare .flyout/.menu
    expect(css).not.toMatch(/(^|[,}\s])\.(flyout|menu)\s*(,|\{)[^}]*animation:\s*glassPop/i);
    expect(css).toContain(".pop.open");
    // .wl-row with horizontal margin must constrain width to prevent 100%+12px overflow
    expect(css).toMatch(/\.wl-row\s*\{[^}]*width:\s*calc\(100%\s*-\s*12px\)/i);
  });
});
