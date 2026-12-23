import { existsSync } from "node:fs";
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

  it("renders Topbar AI connection status dot and expanded state", async () => {
    const { Topbar } = await vi.importActual<typeof import("./Topbar")>("./Topbar");
    const connected = renderToStaticMarkup(
      <Topbar
        route="tong-quan"
        status="idle"
        unread={0}
        displayName="An"
        aiOpen={true}
        aiStatus="connected"
        onSearch={vi.fn()}
        onAI={vi.fn()}
        onBell={vi.fn()}
        onProfile={vi.fn()}
      />,
    );
    expect(connected).toContain('aria-expanded="true"');
    expect(connected).toContain("ai-status-dot is-connected");
    expect(connected).toContain("Đã kết nối");

    const offline = renderToStaticMarkup(
      <Topbar
        route="tong-quan"
        status="idle"
        unread={0}
        displayName="An"
        aiStatus="offline"
        onSearch={vi.fn()}
        onAI={vi.fn()}
        onBell={vi.fn()}
        onProfile={vi.fn()}
      />,
    );
    expect(offline).toContain("ai-status-dot is-offline");
    expect(offline).toContain("Mất kết nối AI server");

    const unconfigured = renderToStaticMarkup(
      <Topbar
        route="tong-quan"
        status="idle"
        unread={0}
        displayName="An"
        aiStatus="unconfigured"
        onSearch={vi.fn()}
        onAI={vi.fn()}
        onBell={vi.fn()}
        onProfile={vi.fn()}
      />,
    );
    expect(unconfigured).toContain("ai-status-dot is-unconfigured");
  });
});
