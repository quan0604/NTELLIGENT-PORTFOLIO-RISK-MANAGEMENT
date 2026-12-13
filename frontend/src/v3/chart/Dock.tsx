import type { ReactNode } from "react";
import { Icon } from "../design/icons";

export type DockTab = "ed" | "bt";

export interface DockProps {
  open: boolean;
  tab: DockTab;
  onSelectTab: (tab: DockTab) => void;
  onToggleOpen: () => void;
  children: ReactNode;
}

export function Dock({ open, tab, onSelectTab, onToggleOpen, children }: DockProps) {
  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, current: DockTab) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      const next: DockTab = current === "ed" ? "bt" : "ed";
      onSelectTab(next);
    }
  };

  return (
    <section className="dock" data-open={open} aria-label="Script và kiểm thử">
      <div className="dock-h">
        <div className="tabs" role="tablist" aria-label="Bảng dưới biểu đồ">
          <button
            type="button"
            role="tab"
            data-dtab="ed"
            aria-selected={tab === "ed"}
            onClick={() => onSelectTab("ed")}
            onKeyDown={(e) => handleTabKeyDown(e, "ed")}
          >
            <Icon name="text" size={14} /> Trình soạn script
          </button>
          <button
            type="button"
            role="tab"
            data-dtab="bt"
            aria-selected={tab === "bt"}
            onClick={() => onSelectTab("bt")}
            onKeyDown={(e) => handleTabKeyDown(e, "bt")}
          >
            <Icon name="ind" size={14} /> Kiểm thử chiến lược
          </button>
          <i className="tab-ind" aria-hidden="true" />
        </div>
        <span className="grow" />
        <button
          type="button"
          className="icon-btn"
          data-dock-toggle=""
          aria-expanded={open}
          aria-label="Thu gọn hoặc mở bảng dưới"
          onClick={onToggleOpen}
        >
          <Icon name="chev" size={16} />
        </button>
      </div>
      <div className="dock-b" id="dockBody">
        <div>{children}</div>
      </div>
    </section>
  );
}
