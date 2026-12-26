import { useRef, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";
import { Icon } from "../design/icons";
import {
  DEFAULT_DOCK_HEIGHT,
  MIN_DOCK_HEIGHT,
  clampDockHeight,
  resolveDockDrag,
} from "./layout-resize";

export type DockTab = "ed" | "bt";

export interface DockProps {
  open: boolean;
  tab: DockTab;
  height?: number;
  maximized?: boolean;
  resizing?: boolean;
  onSelectTab: (tab: DockTab) => void;
  onToggleOpen: () => void;
  onHeightChange?: (next: number) => void;
  onDragCollapse?: () => void;
  onResizingChange?: (active: boolean) => void;
  onToggleMaximize?: () => void;
  onResetHeight?: () => void;
  children: ReactNode;
}

const KEY_RESIZE_STEP = 24;
const OPEN_DRAG_THRESHOLD = 16;

interface DragSession {
  pointerId: number;
  startY: number;
  startHeight: number;
  startOpen: boolean;
  openedDuringDrag: boolean;
}

function getContainerHeight(el: EventTarget | null): number {
  const node = el as { closest?: (sel: string) => { getBoundingClientRect: () => { height: number } } | null } | null;
  const centerHeight = node?.closest?.(".ws-center")?.getBoundingClientRect?.().height;
  if (typeof centerHeight === "number" && Number.isFinite(centerHeight) && centerHeight > 0) {
    return centerHeight;
  }
  if (typeof window !== "undefined" && Number.isFinite(window.innerHeight) && window.innerHeight > 0) {
    return window.innerHeight;
  }
  return 800;
}

export function Dock({
  open,
  tab,
  height = DEFAULT_DOCK_HEIGHT,
  maximized = false,
  resizing = false,
  onSelectTab,
  onToggleOpen,
  onHeightChange,
  onDragCollapse,
  onResizingChange,
  onToggleMaximize,
  onResetHeight,
  children,
}: DockProps) {
  const dragRef = useRef<DragSession | null>(null);

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, current: DockTab) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      const next: DockTab = current === "ed" ? "bt" : "ed";
      onSelectTab(next);
    }
  };

  const finishDrag = (pointerId: number, target: HTMLElement | null) => {
    if (dragRef.current?.pointerId !== pointerId) return;
    dragRef.current = null;
    try {
      if (target?.hasPointerCapture?.(pointerId)) {
        target.releasePointerCapture(pointerId);
      }
    } catch {
      // Ignore release errors if pointer capture was already dropped.
    }
    onResizingChange?.(false);
  };

  const handlePointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    try {
      e.currentTarget?.setPointerCapture?.(e.pointerId);
    } catch {
      // Ignore environments without pointer capture.
    }
    dragRef.current = {
      pointerId: e.pointerId,
      startY: e.clientY,
      startHeight: open ? height : 0,
      startOpen: open,
      openedDuringDrag: false,
    };
    onResizingChange?.(true);
  };

  const handlePointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    const session = dragRef.current;
    if (!session || session.pointerId !== e.pointerId) return;
    const deltaY = e.clientY - session.startY;
    const containerHeight = getContainerHeight(e.currentTarget);

    if (!session.startOpen && !session.openedDuringDrag) {
      if (deltaY <= -OPEN_DRAG_THRESHOLD) {
        session.openedDuringDrag = true;
        onToggleOpen();
        const nextH = clampDockHeight(Math.max(MIN_DOCK_HEIGHT, -deltaY), containerHeight);
        onHeightChange?.(nextH);
      }
      return;
    }

    const baseHeight = session.openedDuringDrag ? MIN_DOCK_HEIGHT : session.startHeight;
    const effectiveDelta = session.openedDuringDrag ? deltaY + OPEN_DRAG_THRESHOLD : deltaY;
    const resolved = resolveDockDrag(baseHeight, effectiveDelta, containerHeight);
    if (resolved.collapsed) {
      onDragCollapse?.();
    } else {
      onHeightChange?.(resolved.height);
    }
  };

  const handlePointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    finishDrag(e.pointerId, e.currentTarget);
  };

  const handlePointerCancel = (e: ReactPointerEvent<HTMLDivElement>) => {
    finishDrag(e.pointerId, e.currentTarget);
  };

  const handleResizerKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) {
        onToggleOpen();
      }
      const nextH = clampDockHeight(height + KEY_RESIZE_STEP, getContainerHeight(e.currentTarget));
      onHeightChange?.(nextH);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      const nextH = clampDockHeight(height - KEY_RESIZE_STEP, getContainerHeight(e.currentTarget));
      onHeightChange?.(nextH);
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onResetHeight?.();
    }
  };

  return (
    <section
      className="dock"
      data-open={open}
      data-resizing={resizing ? "true" : undefined}
      style={{ ["--dock-h" as string]: `${height}px` }}
      aria-label="Script và kiểm thử"
    >
      <div
        className="dock-resizer"
        role="separator"
        aria-orientation="horizontal"
        aria-label="Kéo để thay đổi chiều cao bảng dưới"
        data-dock-resizer=""
        tabIndex={0}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
        onDoubleClick={() => onResetHeight?.()}
        onKeyDown={handleResizerKeyDown}
      />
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
        {onToggleMaximize ? (
          <button
            type="button"
            className="icon-btn"
            data-dock-maximize=""
            aria-pressed={maximized}
            aria-label={maximized ? "Khôi phục chiều cao bảng dưới" : "Phóng to bảng dưới"}
            title={maximized ? "Khôi phục" : "Phóng to"}
            onClick={onToggleMaximize}
          >
            <svg
              width={14}
              height={14}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.8}
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              {maximized ? (
                <>
                  <path d="M9 9H5a1 1 0 0 1-1-1V4" />
                  <path d="M15 9h4a1 1 0 0 0 1-1V4" />
                  <path d="M9 15H5a1 1 0 0 0-1 1v4" />
                  <path d="M15 15h4a1 1 0 0 1 1 1v4" />
                </>
              ) : (
                <>
                  <path d="M15 4h5v5" />
                  <path d="M9 20H4v-5" />
                  <path d="M20 4l-6 6" />
                  <path d="M4 20l6-6" />
                </>
              )}
            </svg>
          </button>
        ) : null}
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
