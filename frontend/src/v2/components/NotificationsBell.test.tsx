/// <reference types="node" />
import { readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { NOTIFICATIONS_CHANGED_EVENT, NotificationsBell, nextBellState, notifyNotificationsChanged } from "./NotificationsBell";

/** Đọc trực tiếp tệp CSS: vitest không nạp CSS nên không dùng được ?raw. */
const shellCss = readFileSync(new URL("../v2.css", import.meta.url), "utf8");

describe("chuông thông báo (L1)", () => {
  it("mặc định đóng: nút báo aria-expanded=false và hộp có thuộc tính hidden", () => {
    const html = renderToStaticMarkup(<NotificationsBell csrfToken="csrf-test" />);
    expect(html).toContain('aria-expanded="false"');
    expect(html).toContain('aria-controls="v2-notifications"');
    expect(html).toMatch(/<div id="v2-notifications" class="v2-menu-panel" hidden=""/);
  });

  it("bật/tắt bằng chuông", () => {
    expect(nextBellState(false, { kind: "toggle" })).toEqual({ open: true, focusButton: false });
    expect(nextBellState(true, { kind: "toggle" })).toEqual({ open: false, focusButton: false });
  });

  it("Esc khi đang mở thì đóng và đưa focus về chuông nếu focus đang ở trong hộp", () => {
    expect(nextBellState(true, { kind: "escape", focusInside: true })).toEqual({ open: false, focusButton: true });
  });

  it("Esc khi focus ở ngoài hộp thì đóng nhưng không cướp focus", () => {
    expect(nextBellState(true, { kind: "escape", focusInside: false })).toEqual({ open: false, focusButton: false });
  });

  it("Esc khi đang đóng không làm gì và không đưa focus", () => {
    expect(nextBellState(false, { kind: "escape", focusInside: true })).toEqual({ open: false, focusButton: false });
  });

  it("bấm ra ngoài thì đóng mà không đổi focus", () => {
    expect(nextBellState(true, { kind: "outside" })).toEqual({ open: false, focusButton: false });
  });

  it("thuộc tính hidden của hộp không bị thuộc tính display của .v2-menu-panel ghi đè", () => {
    // .v2-menu-panel khai báo display: grid; nếu không có quy tắc [hidden] riêng thì hộp luôn hiện.
    expect(shellCss).toMatch(/\.v2-menu-panel\s*\{[^}]*display:\s*grid/);
    expect(shellCss).toMatch(/\.v2-menu-panel\[hidden\]\s*\{\s*display:\s*none;?\s*\}/);
  });

  it("làm mới chuông: tên sự kiện cố định và phát đi đúng một lần khi có window", () => {
    expect(NOTIFICATIONS_CHANGED_EVENT).toBe("iprm:notifications-changed");
    const target = new EventTarget();
    vi.stubGlobal("window", target);
    try {
      const received: string[] = [];
      target.addEventListener(NOTIFICATIONS_CHANGED_EVENT, () => received.push(NOTIFICATIONS_CHANGED_EVENT));
      notifyNotificationsChanged();
      expect(received).toEqual([NOTIFICATIONS_CHANGED_EVENT]);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("không có window (kết xuất phía máy chủ) thì làm mới chuông không làm gì và không ném lỗi", () => {
    expect(() => notifyNotificationsChanged()).not.toThrow();
  });
});
