import { useEffect, useState } from "react";
import { Icon, type IconName } from "./components/icons";
import { FoundationPage } from "./pages/FoundationPage";
import { PendingPage } from "./pages/PendingPage";
import { THEME_LABELS, THEME_PREFERENCES, type ThemePreference } from "./theme";
import { ThemeProvider, useTheme } from "./ThemeProvider";

export interface NavItem {
  id: string;
  label: string;
  icon: IconName;
  /** Lát G-UI1 phụ trách nội dung. "L1" là khung hiện tại. */
  slice: "L1" | "L3" | "L4" | "L5" | "L6";
}

export const NAV_ITEMS: readonly NavItem[] = [
  { id: "khung", label: "Khung và trạng thái", icon: "system", slice: "L1" },
  { id: "danh-muc", label: "Danh mục", icon: "portfolio", slice: "L3" },
  { id: "giao-dich", label: "Giao dịch", icon: "trade", slice: "L4" },
  { id: "rui-ro", label: "Rủi ro", icon: "risk", slice: "L5" },
  { id: "ho-so-rui-ro", label: "Hồ sơ rủi ro", icon: "profile", slice: "L5" },
  { id: "quan-tri", label: "Quản trị", icon: "admin", slice: "L6" },
];

const DEFAULT_PAGE = "khung";

/** Đọc trang từ hash (#/danh-muc). Hash không khớp thì về trang khung. */
export function pageFromHash(hash: string): string {
  const id = hash.replace(/^#\/?/, "");
  return NAV_ITEMS.some((item) => item.id === id) ? id : DEFAULT_PAGE;
}

const NEXT_PREFERENCE: Record<ThemePreference, ThemePreference> = { system: "light", light: "dark", dark: "system" };

function ThemeMenu() {
  const { preference, remembered, setPreference } = useTheme();
  return (
    <details className="v2-menu">
      <summary className="v2-icon-button" aria-label={`Chủ đề: ${THEME_LABELS[preference]}`}>
        <Icon name={preference === "dark" ? "moon" : preference === "light" ? "sun" : "system"} />
        <span className="v2-visually-hidden">Chủ đề</span>
      </summary>
      <div className="v2-menu-panel" role="radiogroup" aria-label="Chọn chủ đề">
        {THEME_PREFERENCES.map((option) => (
          <label key={option} className="v2-radio">
            <input
              type="radio"
              name="v2-theme"
              value={option}
              checked={preference === option}
              onChange={() => setPreference(option)}
            />
            {THEME_LABELS[option]}
          </label>
        ))}
        {!remembered ? (
          <p className="v2-field-help" role="status">
            Trình duyệt không cho lưu lựa chọn. Chủ đề vẫn áp dụng cho phiên này.
          </p>
        ) : null}
        <button type="button" className="v2-button v2-button-quiet" onClick={() => setPreference(NEXT_PREFERENCE[preference])}>
          Đổi vòng tiếp theo
        </button>
      </div>
    </details>
  );
}

function Topbar() {
  return (
    <header className="v2-topbar">
      <a className="v2-brand" href="#/khung">
        <span className="v2-brand-mark" aria-hidden="true">IP</span>
        <span className="v2-brand-text">
          <strong>IPRM</strong>
          <small>Không gian đầu tư</small>
        </span>
      </a>
      <form className="v2-search" role="search" onSubmit={(event) => event.preventDefault()}>
        <Icon name="search" size={16} />
        <input type="search" aria-label="Tìm mã nhanh" placeholder="Tìm mã, ví dụ AAPL" className="v2-input" />
      </form>
      <label className="v2-visually-hidden" htmlFor="v2-portfolio">
        Chọn danh mục
      </label>
      <select id="v2-portfolio" className="v2-select" disabled aria-describedby="v2-portfolio-help">
        <option>Chưa tải danh mục</option>
      </select>
      <span id="v2-portfolio-help" className="v2-visually-hidden">
        Danh sách danh mục sẽ nối vào ở lát L3.
      </span>
      <button type="button" className="v2-icon-button" aria-label="Thông báo, chưa có thông báo mới">
        <Icon name="bell" />
      </button>
      <ThemeMenu />
      <button type="button" className="v2-icon-button" aria-label="Tài khoản">
        <Icon name="account" />
      </button>
    </header>
  );
}

function SidebarNav({ page, collapsed }: { page: string; collapsed: boolean }) {
  return (
    <nav className="v2-sidebar-nav" aria-label="Điều hướng chính">
      {NAV_ITEMS.map((item) => (
        <a
          key={item.id}
          href={`#/${item.id}`}
          className={item.id === page ? "v2-nav-link is-active" : "v2-nav-link"}
          aria-current={item.id === page ? "page" : undefined}
          title={collapsed ? item.label : undefined}
        >
          <Icon name={item.icon} />
          <span className={collapsed ? "v2-visually-hidden" : undefined}>{item.label}</span>
        </a>
      ))}
    </nav>
  );
}

function BottomNav({ page }: { page: string }) {
  return (
    <nav className="v2-bottom-nav" aria-label="Điều hướng dưới">
      {NAV_ITEMS.slice(0, 4).map((item) => (
        <a
          key={item.id}
          href={`#/${item.id}`}
          className={item.id === page ? "v2-bottom-link is-active" : "v2-bottom-link"}
          aria-current={item.id === page ? "page" : undefined}
        >
          <Icon name={item.icon} size={20} />
          <span>{item.label}</span>
        </a>
      ))}
    </nav>
  );
}

function Shell() {
  const [page, setPage] = useState(() => (typeof window === "undefined" ? DEFAULT_PAGE : pageFromHash(window.location.hash)));
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    const onHash = () => setPage(pageFromHash(window.location.hash));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const current = NAV_ITEMS.find((item) => item.id === page) ?? NAV_ITEMS[0];

  return (
    <div className="v2-app">
      <a className="v2-skip-link" href="#v2-main">
        Chuyển tới nội dung chính
      </a>
      <Topbar />
      <div className={collapsed ? "v2-body is-collapsed" : "v2-body"}>
        <aside className="v2-sidebar" aria-label="Menu">
          <button
            type="button"
            className="v2-collapse"
            aria-expanded={!collapsed}
            aria-controls="v2-sidebar-nav"
            onClick={() => setCollapsed((value) => !value)}
          >
            <Icon name="collapse" size={16} />
            <span className={collapsed ? "v2-visually-hidden" : undefined}>{collapsed ? "Mở menu" : "Thu gọn menu"}</span>
          </button>
          <div id="v2-sidebar-nav">
            <SidebarNav page={page} collapsed={collapsed} />
          </div>
        </aside>
        <main id="v2-main" className="v2-main" tabIndex={-1}>
          {current.id === "khung" ? <FoundationPage /> : <PendingPage title={current.label} slice={current.slice} />}
        </main>
      </div>
      <BottomNav page={page} />
    </div>
  );
}

/** Lớp vỏ v2. Chỉ được gắn khi cờ VITE_UI_V2 bật; cờ tắt thì v1 chạy như cũ. */
export function V2App() {
  return (
    <ThemeProvider>
      <Shell />
    </ThemeProvider>
  );
}
