import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

/**
 * Tích hợp lớp vỏ (T14-IMP-7): điều hướng và chọn tuyến của App sau khi ghép
 * giao dịch/dashboard (T07/T10) với trang quản trị (T14).
 *
 * Môi trường test là node (SSR, không có DOM), nên thay AuthProvider bằng một
 * useAuth giả và cấp `window` tối thiểu để App đọc được `window.location.pathname`.
 * Không dùng effect: mọi trang đều có nội dung khung ngay khi render tĩnh.
 */

const authState = vi.hoisted(() => ({
  current: null as null | {
    status: "signed-in";
    user: { id: string; email: string; display_name: string; role: "user" | "admin" };
    csrfToken: string;
    notice: null;
    setSession: () => void;
    clearNotice: () => void;
    signOut: () => Promise<void>;
  },
}));

vi.mock("./features/auth/AuthProvider", () => ({
  AuthProvider: ({ children }: { children: ReactNode }) => children,
  useAuth: () => authState.current,
}));

import { App } from "./App";

const originalWindow = (globalThis as { window?: Window }).window;

afterEach(() => {
  if (originalWindow === undefined) {
    delete (globalThis as { window?: Window }).window;
  } else {
    (globalThis as { window?: Window }).window = originalWindow;
  }
  authState.current = null;
});

function signIn(role: "user" | "admin"): void {
  authState.current = {
    status: "signed-in",
    user: { id: "user-1", email: "an.nguyen@example.com", display_name: "An Nguyễn", role },
    csrfToken: "csrf-test",
    notice: null,
    setSession: () => undefined,
    clearNotice: () => undefined,
    signOut: async () => undefined,
  };
}

function renderAt(pathname: string): string {
  (globalThis as { window?: unknown }).window = {
    location: { pathname },
    history: { pushState: () => undefined, replaceState: () => undefined },
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    scrollTo: () => undefined,
  };
  return renderToStaticMarkup(<App />);
}

function primaryNav(html: string): string {
  const start = html.indexOf('aria-label="Điều hướng chính"');
  expect(start).toBeGreaterThanOrEqual(0);
  const end = html.indexOf("</nav>", start);
  return html.slice(start, end);
}

describe("lớp vỏ sau khi ghép T07/T10 với T14", () => {
  it("vai trò admin: có mục Quản trị và các mục cũ, /admin hiện trang quản trị", () => {
    signIn("admin");
    const html = renderAt("/admin");
    const nav = primaryNav(html);

    expect(nav).toContain("Danh mục");
    expect(nav).toContain("Hồ sơ rủi ro");
    expect(nav).toContain("Quản trị");
    expect(html).toContain("<h1>Quản trị</h1>");
    expect(html).toContain("Tài khoản");
  });

  it("vai trò admin: tuyến dashboard của T07/T10 vẫn hiện nội dung", () => {
    signIn("admin");
    const html = renderAt("/portfolios/p-1/dashboard");

    expect(primaryNav(html)).toContain("Quản trị");
    expect(html).toContain("Hiệu suất danh mục");
  });

  it("vai trò admin: tuyến danh mục của T07/T10 vẫn hiện nội dung", () => {
    signIn("admin");
    const html = renderAt("/portfolios");

    expect(html).toContain("Danh mục của bạn");
  });

  it("tuyến rủi ro riêng biệt với Dashboard và hồ sơ rủi ro", () => {
    signIn("user");
    const html = renderAt("/portfolios/p-1/risk");
    expect(html).toContain("Rủi ro danh mục");
    expect(html).toContain("Xem Dashboard");
  });

  it("vai trò thường: không có mục Quản trị, /admin báo không có quyền", () => {
    signIn("user");
    const html = renderAt("/admin");

    expect(primaryNav(html)).not.toContain("Quản trị");
    expect(html).toContain("Không có quyền truy cập");
    expect(html).not.toContain("QUẢN TRỊ HỆ THỐNG");
  });
});
