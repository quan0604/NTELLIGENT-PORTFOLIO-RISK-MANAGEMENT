import { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "../../design/icons";
import { TOOLGROUPS, groupToolsFlat, type ToolGroup, type ToolItem } from "./tools";
import type { ToolId } from "./types";

export interface ToolFlyoutProps {
  openGroup: ToolGroup["id"] | null;
  anchorRect: { left: number; right: number; top: number } | null;
  onSelectTool: (id: ToolId) => void;
  onClose: () => void;
}

export function ToolFlyout({ openGroup, anchorRect, onSelectTool, onClose }: ToolFlyoutProps) {
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const group = useMemo(
    () => (openGroup ? TOOLGROUPS.find((g) => g.id === openGroup) ?? null : null),
    [openGroup],
  );

  useEffect(() => {
    setQuery("");
  }, [openGroup]);

  useEffect(() => {
    if (!group) return;
    const timer = window.setTimeout(() => inputRef.current?.focus(), 20);

    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest(".ws-tools [data-group]")) return;
      if (rootRef.current && !rootRef.current.contains(target)) {
        onClose();
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        onClose();
      }
    };

    window.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown, true);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown, true);
    };
  }, [group, onClose]);

  if (!group) return null;

  const q = query.trim().toLowerCase();
  const filterTools = (items: readonly ToolItem[]) =>
    q ? items.filter((t) => t.label.toLowerCase().includes(q)) : items;

  const mainTools = filterTools(group.tools);
  const subSections = group.sub
    .map((s) => ({ label: s.label, tools: filterTools(s.tools) }))
    .filter((s) => s.tools.length > 0);
  const totalCount = groupToolsFlat(group).length;

  const left = anchorRect
    ? Math.min(anchorRect.right + 8, Math.max(8, (typeof window !== "undefined" ? window.innerWidth : 1280) - 270))
    : 72;
  const top = anchorRect
    ? Math.max(8, Math.min(anchorRect.top - 6, (typeof window !== "undefined" ? window.innerHeight : 800) - 380))
    : 110;

  let itemOrder = 0;
  const renderItems = (items: readonly ToolItem[]) =>
    items.map((t) => {
      const idx = Math.min(itemOrder++, 12);
      return (
        <button
          key={t.id}
          type="button"
          role="menuitem"
          className="item rise"
          data-pick={t.id}
          style={{ "--i": idx } as React.CSSProperties}
          onClick={() => {
            onSelectTool(t.id);
            onClose();
          }}
        >
          <span className="ti">
            <Icon name={group.icon} size={15} />
          </span>
          <span>{t.label}</span>
          {t.shortcut ? (
            <span style={{ marginLeft: "auto", display: "flex", gap: 3 }}>
              {t.shortcut.split(" ").map((k) => (
                <kbd key={k}>{k}</kbd>
              ))}
            </span>
          ) : null}
        </button>
      );
    });

  return (
    <div ref={rootRef} className="pop flyout open" id="flyout" style={{ left: `${left}px`, top: `${top}px` }}>
      <div className="search">
        <Icon name="search" size={15} />
        <input
          ref={inputRef}
          id="flyq"
          placeholder="Tìm công cụ…"
          aria-label="Tìm công cụ"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      <div className="list scroll" role="menu" aria-label={group.label}>
        {mainTools.length > 0 ? (
          <>
            <div className="gh">
              {group.label}
              <em>{mainTools.length}</em>
            </div>
            {renderItems(mainTools)}
          </>
        ) : null}
        {subSections.map((sub) => (
          <div key={sub.label}>
            <div className="gh">
              {sub.label}
              <em>{sub.tools.length}</em>
            </div>
            {renderItems(sub.tools)}
          </div>
        ))}
      </div>
      <div className="foot">{totalCount} công cụ</div>
    </div>
  );
}
