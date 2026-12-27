import { isValidElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ChartFloatingControls } from "./ChartFloatingControls";
import { ChartDrawingQuickBar } from "./ChartDrawingQuickBar";
import type { Drawing } from "./drawing/types";

function collectButtons(node: ReactNode, out: ReactElement<Record<string, unknown>>[] = []): ReactElement<Record<string, unknown>>[] {
  if (!node) return out;
  if (Array.isArray(node)) {
    for (const child of node) collectButtons(child, out);
    return out;
  }
  if (isValidElement(node)) {
    const props = node.props as Record<string, unknown>;
    if (node.type === "button") {
      out.push(node as ReactElement<Record<string, unknown>>);
    }
    if (props.children) collectButtons(props.children as ReactNode, out);
  }
  return out;
}

const sampleDrawing: Drawing = {
  id: "d-1",
  tool: "trend",
  points: [
    { t: 1_000, p: 100 },
    { t: 2_000, p: 110 },
  ],
  style: { color: "#2BC4A4", width: 1.5, dash: false },
  locked: false,
  hidden: false,
};

describe("ChartFloatingControls", () => {
  it("renders 4 rounded floating buttons with expected selectors and stops propagation on click", () => {
    const onZoomOut = vi.fn();
    const onZoomIn = vi.fn();
    const onResetView = vi.fn();
    const onScrollToLatest = vi.fn();

    const html = renderToStaticMarkup(
      <ChartFloatingControls
        onZoomOut={onZoomOut}
        onZoomIn={onZoomIn}
        onResetView={onResetView}
        onScrollToLatest={onScrollToLatest}
      />,
    );

    expect(html).toContain('data-chart-floating-controls=""');
    expect(html).toContain('aria-label="Thu nhỏ biểu đồ"');
    expect(html).toContain('aria-label="Phóng to biểu đồ"');
    expect(html).toContain('aria-label="Đặt lại góc nhìn"');
    expect(html).toContain('aria-label="Về nến mới nhất"');

    const tree = ChartFloatingControls({ onZoomOut, onZoomIn, onResetView, onScrollToLatest });
    const buttons = collectButtons(tree);
    expect(buttons).toHaveLength(4);

    for (const btn of buttons) {
      const stopPropagation = vi.fn();
      (btn.props.onClick as (e: { stopPropagation: () => void }) => void)({ stopPropagation });
      expect(stopPropagation).toHaveBeenCalledTimes(1);
    }

    expect(onZoomOut).toHaveBeenCalledTimes(1);
    expect(onZoomIn).toHaveBeenCalledTimes(1);
    expect(onResetView).toHaveBeenCalledTimes(1);
    expect(onScrollToLatest).toHaveBeenCalledTimes(1);
  });
});

describe("ChartDrawingQuickBar", () => {
  it("stays hidden when activeTool is cursor/null and no drawing is selected", () => {
    expect(
      renderToStaticMarkup(
        <ChartDrawingQuickBar
          activeTool="cursor"
          selectedDrawing={null}
          onChangeColor={vi.fn()}
          onDeleteSelected={vi.fn()}
          onCancel={vi.fn()}
        />,
      ),
    ).toBe("");

    expect(
      renderToStaticMarkup(
        <ChartDrawingQuickBar
          activeTool={null}
          selectedDrawing={null}
          onChangeColor={vi.fn()}
          onDeleteSelected={vi.fn()}
          onCancel={vi.fn()}
        />,
      ),
    ).toBe("");
  });

  it("shows active tool label and Hủy (Esc) when a drawing tool is active", () => {
    const onCancel = vi.fn();
    const html = renderToStaticMarkup(
      <ChartDrawingQuickBar
        activeTool="trend"
        selectedDrawing={null}
        onChangeColor={vi.fn()}
        onDeleteSelected={vi.fn()}
        onCancel={onCancel}
      />,
    );

    expect(html).toContain('data-drawing-quickbar=""');
    expect(html).toContain("Đường xu hướng");
    expect(html).toContain("Hủy (Esc)");
    expect(html).not.toContain('data-drawing-act="delete"');

    const tree = ChartDrawingQuickBar({
      activeTool: "trend",
      selectedDrawing: null,
      onChangeColor: vi.fn(),
      onDeleteSelected: vi.fn(),
      onCancel,
    });
    const cancelBtn = collectButtons(tree).find((b) => b.props["data-drawing-act"] === "cancel");
    expect(cancelBtn).toBeDefined();
    const stopPropagation = vi.fn();
    (cancelBtn!.props.onClick as (e: { stopPropagation: () => void }) => void)({ stopPropagation });
    expect(stopPropagation).toHaveBeenCalledTimes(1);
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("shows color swatches and delete button when a drawing is selected and triggers callbacks", () => {
    const onChangeColor = vi.fn();
    const onDeleteSelected = vi.fn();
    const onCancel = vi.fn();

    const html = renderToStaticMarkup(
      <ChartDrawingQuickBar
        activeTool={null}
        selectedDrawing={sampleDrawing}
        onChangeColor={onChangeColor}
        onDeleteSelected={onDeleteSelected}
        onCancel={onCancel}
      />,
    );

    expect(html).toContain('data-drawing-quickbar=""');
    expect(html).toContain('data-drawing-color="#EF4444"');
    expect(html).toContain('data-drawing-act="delete"');
    expect(html).toContain("Xóa");

    const tree = ChartDrawingQuickBar({
      activeTool: null,
      selectedDrawing: sampleDrawing,
      onChangeColor,
      onDeleteSelected,
      onCancel,
    });
    const buttons = collectButtons(tree);
    const redBtn = buttons.find((b) => b.props["data-drawing-color"] === "#EF4444");
    const delBtn = buttons.find((b) => b.props["data-drawing-act"] === "delete");
    expect(redBtn).toBeDefined();
    expect(delBtn).toBeDefined();

    const stop1 = vi.fn();
    (redBtn!.props.onClick as (e: { stopPropagation: () => void }) => void)({ stopPropagation: stop1 });
    expect(stop1).toHaveBeenCalledTimes(1);
    expect(onChangeColor).toHaveBeenCalledWith("#EF4444");

    const stop2 = vi.fn();
    (delBtn!.props.onClick as (e: { stopPropagation: () => void }) => void)({ stopPropagation: stop2 });
    expect(stop2).toHaveBeenCalledTimes(1);
    expect(onDeleteSelected).toHaveBeenCalledTimes(1);
  });
});
