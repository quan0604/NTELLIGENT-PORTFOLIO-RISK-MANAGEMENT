import { findTool } from "./drawing/tools";
import type { Drawing, ToolId } from "./drawing/types";

export const QUICK_DRAWING_COLORS = [
  { value: "#2BC4A4", label: "Xanh ngọc" },
  { value: "#3B82F6", label: "Xanh dương" },
  { value: "#F59E0B", label: "Vàng hổ phách" },
  { value: "#EF4444", label: "Đỏ" },
  { value: "#E2E8F0", label: "Trắng xám" },
] as const;

export interface ChartDrawingQuickBarProps {
  activeTool: ToolId | "cursor" | null;
  selectedDrawing: Drawing | null;
  onChangeColor: (color: string) => void;
  onDeleteSelected: () => void;
  onCancel: () => void;
}

export function ChartDrawingQuickBar({
  activeTool,
  selectedDrawing,
  onChangeColor,
  onDeleteSelected,
  onCancel,
}: ChartDrawingQuickBarProps) {
  const effectiveTool = activeTool && activeTool !== "cursor" ? activeTool : null;
  if (!effectiveTool && !selectedDrawing) return null;

  const toolLabel =
    findTool(effectiveTool)?.label
    ?? (selectedDrawing ? findTool(selectedDrawing.tool)?.label : null)
    ?? "Công cụ vẽ";

  return (
    <div
      className="chart-drawing-quickbar"
      data-drawing-quickbar=""
      role="toolbar"
      aria-label="Thanh thao tác vẽ nhanh"
      onPointerDown={(e) => e.stopPropagation()}
      onDoubleClick={(e) => e.stopPropagation()}
    >
      <span className="chart-drawing-label">{toolLabel}</span>
      {selectedDrawing ? (
        <>
          <span className="chart-floating-sep" aria-hidden="true" />
          <div className="chart-drawing-colors" role="group" aria-label="Đổi màu hình vẽ">
            {QUICK_DRAWING_COLORS.map((swatch) => {
              const active = selectedDrawing.style.color.toUpperCase() === swatch.value.toUpperCase();
              return (
                <button
                  key={swatch.value}
                  type="button"
                  className={`chart-color-dot${active ? " active" : ""}`}
                  data-drawing-color={swatch.value}
                  aria-label={`Đổi màu ${swatch.label}`}
                  aria-pressed={active}
                  title={swatch.label}
                  style={{ background: swatch.value }}
                  onClick={(e) => {
                    e.stopPropagation();
                    onChangeColor(swatch.value);
                  }}
                />
              );
            })}
          </div>
          <span className="chart-floating-sep" aria-hidden="true" />
          <button
            type="button"
            className="chart-drawing-btn danger"
            data-drawing-act="delete"
            aria-label="Xóa hình vẽ"
            onClick={(e) => {
              e.stopPropagation();
              onDeleteSelected();
            }}
          >
            Xóa
          </button>
        </>
      ) : null}
      <button
        type="button"
        className="chart-drawing-btn"
        data-drawing-act="cancel"
        aria-label="Hủy công cụ vẽ"
        onClick={(e) => {
          e.stopPropagation();
          onCancel();
        }}
      >
        Hủy (Esc)
      </button>
    </div>
  );
}
