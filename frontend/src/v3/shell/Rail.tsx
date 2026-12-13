import type { RouteId } from "../router";
import { Icon, type IconName } from "../design/icons";

const NAV: readonly { route: RouteId; label: string; icon: IconName }[] = [
  { route: "tong-quan", label: "Tổng quan", icon: "grid" },
  { route: "bieu-do", label: "Bàn biểu đồ", icon: "chart" },
  { route: "phan-tich", label: "Phân tích mã", icon: "ind" },
  { route: "danh-muc", label: "Danh mục", icon: "wallet" },
  { route: "giao-dich", label: "Giao dịch", icon: "list" },
  { route: "rui-ro", label: "Rủi ro", icon: "shield" },
  { route: "canh-bao", label: "Cảnh báo", icon: "bell" },
  { route: "bao-cao", label: "Báo cáo", icon: "file" },
];

export function Rail({
  route,
  role,
  theme,
  onNavigate,
  onThemeToggle,
  onProfile,
}: {
  route: RouteId;
  role: "user" | "admin" | null;
  theme: "dark" | "light";
  onNavigate: (route: RouteId) => void;
  onThemeToggle: () => void;
  onProfile?: () => void;
}) {
  return (
    <nav className="rail" aria-label="Điều hướng chính">
      <div className="logo" aria-label="IPRM">IP</div>
      {NAV.map((item) => (
        <button
          className="rail-btn"
          type="button"
          key={item.route}
          aria-label={item.label}
          aria-current={route === item.route ? "page" : undefined}
          onClick={() => onNavigate(item.route)}
        >
          <Icon name={item.icon} />
          <span className="tip">{item.label}</span>
          {route === item.route ? <i className="ind" aria-hidden="true" /> : null}
        </button>
      ))}
      <div className="rail-sep" />
      <div className="rail-spacer" />
      <button
        className="rail-btn opt"
        type="button"
        aria-label={theme === "dark" ? "Đổi sang nền sáng" : "Đổi sang nền tối"}
        onClick={onThemeToggle}
      >
        <Icon name={theme === "dark" ? "sun" : "moon"} />
        <span className="tip">{theme === "dark" ? "Đổi sang nền sáng" : "Đổi sang nền tối"}</span>
      </button>
      <button
        className="rail-btn opt"
        type="button"
        aria-label="Hồ sơ và cài đặt"
        aria-current={route === "ho-so" ? "page" : undefined}
        onClick={() => (onProfile ? onProfile() : onNavigate("ho-so"))}
      >
        <Icon name="user" />
        <span className="tip">Hồ sơ và cài đặt</span>
      </button>
      {role === "admin" ? <span className="sr">Quản trị trong bảng lệnh</span> : null}
    </nav>
  );
}
