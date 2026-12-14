import { Icon } from "../../design/icons";
import { TOOLGROUPS, groupOfTool, type ToolGroup } from "./tools";
import type { ToolId } from "./types";

export interface ToolbarProps {
  activeTool: ToolId | null;
  openGroup: ToolGroup["id"] | null;
  selectedLocked: boolean;
  allHidden: boolean;
  priceActionOpen?: boolean;
  priceActionActive?: boolean;
  onSelectCursor: () => void;
  onToggleGroup: (groupId: ToolGroup["id"], rect: { left: number; right: number; top: number }) => void;
  onDeleteSelected: () => void;
  onToggleLockSelected: () => void;
  onToggleHiddenAll: () => void;
  onTogglePriceAction: (rect: { left: number; right: number; top: number }) => void;
}

export function Toolbar({
  activeTool,
  openGroup,
  selectedLocked,
  allHidden,
  onSelectCursor,
  onToggleGroup,
  onDeleteSelected,
  onToggleLockSelected,
  onToggleHiddenAll,
  priceActionOpen = false,
  priceActionActive = false,
  onTogglePriceAction,
}: ToolbarProps) {
  const activeGroup = groupOfTool(activeTool);

  return (
    <div className="ws-tools" role="toolbar" aria-label="Công cụ vẽ" aria-orientation="vertical">
      <button
        type="button"
        className="tool"
        aria-pressed={activeTool === null && openGroup === null}
        aria-label="Con trỏ"
        onClick={onSelectCursor}
      >
        <Icon name="cursor" />
      </button>

      {TOOLGROUPS.map((group) => (
        <button
          key={group.id}
          type="button"
          className="tool"
          data-group={group.id}
          aria-haspopup="menu"
          aria-label={group.label}
          aria-expanded={openGroup === group.id}
          aria-pressed={activeGroup === group.id || openGroup === group.id}
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            onToggleGroup(group.id, { left: rect.left, right: rect.right, top: rect.top });
          }}
        >
          <Icon name={group.icon} />
          <span className="corner" />
        </button>
      ))}

      <div className="rail-sep" style={{ width: 22 }} />

      <button
        type="button"
        className="tool"
        aria-label="Lớp price action tự phát hiện"
        aria-haspopup="dialog"
        aria-expanded={priceActionOpen}
        aria-pressed={priceActionActive || priceActionOpen}
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          onTogglePriceAction({ left: rect.left, right: rect.right, top: rect.top });
        }}
      >
        <Icon name="pa" />
      </button>
      <button
        type="button"
        className="tool"
        aria-label="Xóa nét vẽ đang chọn"
        onClick={onDeleteSelected}
      >
        <Icon name="eraser" />
      </button>
      <button
        type="button"
        className="tool"
        aria-label="Khóa nét vẽ"
        aria-pressed={selectedLocked}
        onClick={onToggleLockSelected}
      >
        <Icon name="lock" />
      </button>
      <button
        type="button"
        className="tool"
        aria-label="Ẩn tất cả nét vẽ"
        aria-pressed={allHidden}
        onClick={onToggleHiddenAll}
      >
        <Icon name="eye" />
      </button>
    </div>
  );
}
