import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { CommandPalette } from "./CommandPalette";
import type { InstrumentRow } from "../../api/workspace";

const additionsCssPath = fileURLToPath(new URL("../design/additions.css", import.meta.url));

const sampleInstrument: InstrumentRow = {
  id: 1,
  symbol: "BTCUSDT",
  name: "Bitcoin Tether Perpetual Futures With A Very Long Name",
  kind: "crypto",
  source: "binance_spot",
  quote_currency: "USDT",
  price_decimals: 2,
  sort_order: 1,
  asset_id: 1,
  is_live: true,
  last: "96500.00",
  day_change_pct: "2.34",
  flagged: false,
};

describe("CommandPalette UI polish", () => {
  it("renders .pal-in, touch close button, category tabs, and ellipsis-safe .pal-name in .pal-row", () => {
    const html = renderToStaticMarkup(
      <CommandPalette
        open
        instruments={[sampleInstrument]}
        role="user"
        onClose={vi.fn()}
        onNavigate={vi.fn()}
        onToggleFlag={vi.fn()}
        onAction={vi.fn()}
      />,
    );

    expect(html).toContain('class="pal-in"');
    expect(html).toContain('data-pal-close=""');
    expect(html).toContain('aria-label="Đóng bảng lệnh"');
    expect(html).toContain('class="pal-tabs"');
    expect(html).toContain("Tất cả");
    expect(html).toContain("Crypto");
    expect(html).toContain("Hàng hóa");
    expect(html).toContain('class="pal-name"');
    expect(html).toContain('class="pal-list scroll"');
    expect(html).toContain('class="pal-foot"');
  });

  it("sets flex-shrink: 0 for palette chrome and 18px border-radius on .palette in additions.css", () => {
    const css = readFileSync(additionsCssPath, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

    expect(css).toMatch(/\.pal-in\b[^{}]*\{[^}]*flex-shrink:\s*0/s);
    expect(css).toMatch(/\.pal-tabs\b[^{}]*\{[^}]*flex-shrink:\s*0/s);
    expect(css).toMatch(/\.pal-foot\b[^{}]*\{[^}]*flex-shrink:\s*0/s);
    expect(css).toMatch(/\.pal-tabs\s+button\b[^{}]*\{[^}]*flex-shrink:\s*0/s);
    expect(css).toMatch(/\.pal-tabs\s+button\b[^{}]*\{[^}]*border-radius:\s*999px/s);
    expect(css).toMatch(/\.palette\b[^{}]*\{[^}]*border-radius:\s*18px/s);
    expect(css).toMatch(/@media\s*\(max-width:\s*640px\)/s);
    expect(css).toContain(".pal-close");
  });

  it("harmonizes rounded smooth polish tokens and respects prefers-reduced-motion", () => {
    const css = readFileSync(additionsCssPath, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

    expect(css).toContain("cubic-bezier(0.22, 1, 0.36, 1)");
    expect(css).toMatch(/border-radius:\s*14px/);
    expect(css).toMatch(/border-radius:\s*10px/);
    expect(css).toMatch(/border-radius:\s*999px/);
    expect(css).toContain("@media (prefers-reduced-motion: reduce)");
  });
});
