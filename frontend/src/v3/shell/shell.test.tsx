import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const railPath = fileURLToPath(new URL("./Rail.tsx", import.meta.url));

describe("v3 shell", () => {
  it("marks the current page on the primary navigation", async () => {
    expect(existsSync(railPath), "implement the v3 rail").toBe(true);
    if (!existsSync(railPath)) return;
    const { Rail } = await vi.importActual<typeof import("./Rail")>("./Rail");
    const html = renderToStaticMarkup(
      <Rail route="danh-muc" role="user" theme="dark" onNavigate={vi.fn()} onThemeToggle={vi.fn()} />,
    );
    expect(html).toContain('aria-current="page"');
    expect(html).toContain('aria-label="Danh mục"');
    expect((html.match(/class="rail-btn/g) ?? []).length).toBeGreaterThanOrEqual(10);
  });

  it("renders every feed status with a status role", async () => {
    const path = fileURLToPath(new URL("./StatusBadge.tsx", import.meta.url));
    expect(existsSync(path), "implement the feed badge").toBe(true);
    if (!existsSync(path)) return;
    const { StatusBadge } = await vi.importActual<typeof import("./StatusBadge")>("./StatusBadge");
    for (const [status, label] of [["live", "Trực tiếp"], ["simulated", "Mô phỏng"], ["down", "Mất kết nối"]] as const) {
      const html = renderToStaticMarkup(<StatusBadge status={status} />);
      expect(html).toContain('role="status"');
      expect(html).toContain(label);
    }
  });

  it("keeps retained data wording in the error state", async () => {
    const path = fileURLToPath(new URL("./States.tsx", import.meta.url));
    expect(existsSync(path), "implement shared states").toBe(true);
    if (!existsSync(path)) return;
    const { ErrorBlock } = await vi.importActual<typeof import("./States")>("./States");
    const html = renderToStaticMarkup(<ErrorBlock title="Không tải được" requestId="req-123" onRetry={vi.fn()} />);
    expect(html).toContain('role="alert"');
    expect(html).toContain("Dữ liệu đã có vẫn được giữ. Kiểm tra kết nối rồi thử lại.");
    expect(html).toContain("req-123");
  });

  it("renders the shared drawer, popover and live toast containers", async () => {
    const drawerPath = fileURLToPath(new URL("./Drawer.tsx", import.meta.url));
    const popoverPath = fileURLToPath(new URL("./Popover.tsx", import.meta.url));
    const toastsPath = fileURLToPath(new URL("./Toasts.tsx", import.meta.url));
    expect([drawerPath, popoverPath, toastsPath].every(existsSync), "implement shared overlays").toBe(true);
    if (![drawerPath, popoverPath, toastsPath].every(existsSync)) return;
    const [{ Drawer }, { Popover }, { Toasts }] = await Promise.all([
      vi.importActual<typeof import("./Drawer")>("./Drawer"),
      vi.importActual<typeof import("./Popover")>("./Popover"),
      vi.importActual<typeof import("./Toasts")>("./Toasts"),
    ]);
    const drawer = renderToStaticMarkup(<Drawer open title="Thông tin" onClose={vi.fn()}><p>Nội dung</p></Drawer>);
    const popover = renderToStaticMarkup(<Popover open label="Màn hình khác"><button>Nhóm giấy</button></Popover>);
    const toasts = renderToStaticMarkup(<Toasts items={[{ id: "1", title: "Đã lưu", body: "Hoàn tất" }]} onDismiss={vi.fn()} />);
    expect(drawer).toContain('class="drawer open"');
    expect(drawer).toContain('role="dialog"');
    expect(popover).toContain('class="pop open"');
    expect(toasts).toContain('aria-live="polite"');
    expect(toasts).toContain("Đã lưu");
  });

  it("renders CommandPalette with inert and aria-hidden synchronized to open state", async () => {
    const { CommandPalette } = await vi.importActual<typeof import("./CommandPalette")>("./CommandPalette");
    const closedHtml = renderToStaticMarkup(
      <CommandPalette open={false} instruments={[]} role="user" onClose={vi.fn()} onNavigate={vi.fn()} onToggleFlag={vi.fn()} onAction={vi.fn()} />,
    );
    const openHtml = renderToStaticMarkup(
      <CommandPalette open instruments={[]} role="user" onClose={vi.fn()} onNavigate={vi.fn()} onToggleFlag={vi.fn()} onAction={vi.fn()} />,
    );
    expect(closedHtml).toContain('role="dialog"');
    expect(closedHtml).toContain('aria-modal="true"');
    expect(closedHtml).toContain('aria-hidden="true"');
    expect(closedHtml).toContain("inert");
    expect(openHtml).toContain('aria-hidden="false"');
    expect(openHtml).not.toContain("inert");
    expect(openHtml).toMatch(/<button class="scrim open"[^>]*tabindex="-1"/i);
  });

  it("wraps focus within CommandPalette focusable elements on Tab and Shift+Tab", async () => {
    const { nextTrapFocusTarget } = await vi.importActual<typeof import("./CommandPalette")>("./CommandPalette");
    const items = ["input", "tab-all", "flag-last"] as const;
    expect(nextTrapFocusTarget([], null, false)).toBeNull();
    expect(nextTrapFocusTarget(items, "input", true)).toBe("flag-last");
    expect(nextTrapFocusTarget(items, "flag-last", false)).toBe("input");
    expect(nextTrapFocusTarget(items, "tab-all", false)).toBeNull();
    expect(nextTrapFocusTarget(items, "tab-all", true)).toBeNull();
    expect(nextTrapFocusTarget(items, "outside" as (typeof items)[number], false)).toBe("input");
    expect(nextTrapFocusTarget(items, "outside" as (typeof items)[number], true)).toBe("flag-last");
  });

  it("uses correct Vietnamese favorite toggle aria-label in CommandPalette", async () => {
    const { CommandPalette } = await vi.importActual<typeof import("./CommandPalette")>("./CommandPalette");
    const html = renderToStaticMarkup(
      <CommandPalette
        open
        instruments={[
          {
            id: 1, symbol: "AAPL", name: "Apple Inc.", kind: "stock", source: "twelve_data",
            quote_currency: "USD", price_decimals: 2, sort_order: 1, asset_id: null,
            is_live: true, last: "210.00", day_change_pct: "1.2", flagged: false,
          },
          {
            id: 2, symbol: "BTCUSDT", name: "Bitcoin", kind: "crypto", source: "binance_spot",
            quote_currency: "USDT", price_decimals: 2, sort_order: 2, asset_id: null,
            is_live: true, last: "90000.00", day_change_pct: "-0.5", flagged: true,
          },
        ]}
        role="user"
        onClose={vi.fn()}
        onNavigate={vi.fn()}
        onToggleFlag={vi.fn()}
        onAction={vi.fn()}
      />,
    );
    expect(html).toContain('aria-label="Thêm AAPL vào yêu thích"');
    expect(html).not.toContain('aria-label="Thêm AAPL khỏi yêu thích"');
    expect(html).toContain('aria-label="Bỏ BTCUSDT khỏi yêu thích"');
  });

  it("constrains drawer max-width and gives .tz-popover a solid background in additions.css", () => {
    const css = readFileSync(fileURLToPath(new URL("../design/additions.css", import.meta.url)), "utf8");
    expect(css).toMatch(/\.drawer[\s\S]*?max-width:\s*calc\(100vw\s*-\s*16px\)/);
    expect(css).toMatch(/\.ai[\s\S]*?max-width:\s*calc\(100vw\s*-\s*16px\)/);
    expect(css).toMatch(/\.tz-popover\s*\{[^}]*background:\s*var\(--s2\)/);
  });
});
