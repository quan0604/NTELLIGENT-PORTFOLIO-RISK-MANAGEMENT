import type { Ref } from "react";
import type { AiHealthStatus } from "../../api/aiChat";
import { Icon } from "../design/icons";
import type { RouteId } from "../router";
import { StatusBadge, type FeedBadgeStatus } from "./StatusBadge";

const AI_STATUS_LABEL: Record<AiHealthStatus, string> = {
  connected: "Đã kết nối",
  degraded: "LM Studio chưa sẵn sàng",
  offline: "Mất kết nối AI server",
  unconfigured: "Chưa cấu hình AI ở server",
  checking: "Đang kiểm tra kết nối",
};

const TITLES: Record<RouteId, string> = {
  "dang-nhap": "Đăng nhập", "xac-thuc-email": "Xác thực email", "dat-lai-mat-khau": "Đặt lại mật khẩu", "tong-quan": "Tổng quan", "bieu-do": "Bàn biểu đồ", "phan-tich": "Phân tích mã",
  "danh-muc": "Danh mục", "giao-dich": "Giao dịch", "rui-ro": "Rủi ro", "canh-bao": "Cảnh báo",
  "bao-cao": "Báo cáo", "ho-so": "Hồ sơ và cài đặt", "nhom-giay": "Nhóm giấy", "lenh-giay": "Lệnh giấy",
  "bo-loc": "Bộ lọc", "nhap-sao-ke": "Nhập sao kê", "so-sanh-chi-so": "So sánh chỉ số", "quan-tri": "Quản trị",
};

export function routeTitle(route: RouteId): string { return TITLES[route]; }

export function Topbar({
  route,
  crumb,
  status,
  unread,
  displayName,
  onSearch,
  onAI,
  onBell,
  onProfile,
  searchRef,
  aiOpen = false,
  aiStatus = "unconfigured",
}: {
  route: RouteId;
  crumb?: string;
  status: FeedBadgeStatus;
  unread: number;
  displayName: string;
  onSearch: () => void;
  onAI: () => void;
  onBell: () => void;
  onProfile: () => void;
  searchRef?: Ref<HTMLButtonElement>;
  aiOpen?: boolean;
  aiStatus?: AiHealthStatus;
}) {
  const aiStatusText = AI_STATUS_LABEL[aiStatus];
  const aiLabel = `Trợ lý AI Ctrl J — ${aiStatusText}`;
  const initials = displayName.trim().split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]?.toLocaleUpperCase("vi-VN") ?? "").join("") || "IP";
  return (
    <header className="topbar">
      <h1>{routeTitle(route)}</h1>
      {crumb ? <span className="crumb">{crumb}</span> : null}
      <div className="grow" />
      <button ref={searchRef} className="kbar" type="button" aria-label="Tìm mã, màn hình, lệnh Ctrl K" onClick={onSearch}>
        <Icon name="search" size={16} />
        <span className="lbl">Tìm mã, màn hình hoặc lệnh</span>
        <kbd>Ctrl K</kbd>
      </button>
      <button
        className="ai-btn"
        type="button"
        aria-label={aiLabel}
        title={aiLabel}
        aria-expanded={aiOpen}
        onClick={onAI}
      >
        <Icon name="spark" size={16} />
        <i className={`ai-status-dot is-${aiStatus}`} aria-hidden="true" />
        <span className="lbl">Trợ lý AI</span>
        <kbd>Ctrl J</kbd>
      </button>
      <StatusBadge status={status} />
      <button className="icon-btn" type="button" aria-label={unread > 0 ? `Thông báo, ${unread} chưa đọc` : "Thông báo"} onClick={onBell}>
        <Icon name="bell" />{unread > 0 ? <i className="dot" aria-label={`${unread} thông báo chưa đọc`} /> : null}
      </button>
      <button className="avatar" type="button" aria-label={`Tài khoản ${displayName || "IPRM"}`} title={displayName} onClick={onProfile}>{initials}</button>
    </header>
  );
}
