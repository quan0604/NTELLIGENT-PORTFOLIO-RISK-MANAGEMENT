import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { DEFAULT_DOCK_HEIGHT } from "./layout-resize";

vi.mock("react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react")>();
  return {
    ...actual,
    useRef: <T,>(init: T) => ({ current: init }),
  };
});

import { Dock } from "./Dock";

function findElement(
  node: unknown,
  predicate: (el: ReactElement<Record<string, unknown>>) => boolean,
): ReactElement<Record<string, unknown>> | null {
  if (!node || typeof node !== "object") return null;
  if (Array.isArray(node)) {
    for (const child of node) {
      const found = findElement(child, predicate);
      if (found) return found;
    }
    return null;
  }
  const el = node as ReactElement<Record<string, unknown>>;
  if (el.props && predicate(el)) return el;
  return findElement(el.props?.children, predicate);
}

describe("Dock resizable splitter", () => {
  it("renders accessible horizontal separator, --dock-h style, data-resizing, and maximize button", () => {
    const html = renderToStaticMarkup(
      <Dock
        open
        tab="ed"
        height={312}
        maximized={false}
        resizing
        onSelectTab={vi.fn()}
        onToggleOpen={vi.fn()}
        onToggleMaximize={vi.fn()}
      >
        <div>Editor content</div>
      </Dock>,
    );

    expect(html).toContain('class="dock"');
    expect(html).toContain('data-open="true"');
    expect(html).toContain('data-resizing="true"');
    expect(html).toContain("--dock-h:312px");
    expect(html).toContain('class="dock-resizer"');
    expect(html).toContain('role="separator"');
    expect(html).toContain('aria-orientation="horizontal"');
    expect(html).toContain("data-dock-resizer");
    expect(html).toContain("data-dock-maximize");
    expect(html).toContain("data-dock-toggle");
    expect(html).toContain('data-dtab="ed"');
    expect(html).toContain('data-dtab="bt"');
  });

  it("handles double-click reset, keyboard ArrowUp/ArrowDown by 24px, and maximize toggle", () => {
    const onHeightChange = vi.fn();
    const onResetHeight = vi.fn();
    const onToggleMaximize = vi.fn();

    const tree = Dock({
      open: true,
      tab: "ed",
      height: DEFAULT_DOCK_HEIGHT,
      maximized: false,
      onSelectTab: vi.fn(),
      onToggleOpen: vi.fn(),
      onHeightChange,
      onResetHeight,
      onToggleMaximize,
      children: null,
    });

    const resizer = findElement(tree, (el) => "data-dock-resizer" in el.props);
    expect(resizer).not.toBeNull();

    (resizer!.props.onDoubleClick as () => void)();
    expect(onResetHeight).toHaveBeenCalledTimes(1);

    const preventUp = vi.fn();
    (resizer!.props.onKeyDown as (e: unknown) => void)({ key: "ArrowUp", preventDefault: preventUp });
    expect(preventUp).toHaveBeenCalledTimes(1);
    expect(onHeightChange).toHaveBeenLastCalledWith(DEFAULT_DOCK_HEIGHT + 24);

    const preventDown = vi.fn();
    (resizer!.props.onKeyDown as (e: unknown) => void)({ key: "ArrowDown", preventDefault: preventDown });
    expect(preventDown).toHaveBeenCalledTimes(1);
    expect(onHeightChange).toHaveBeenLastCalledWith(DEFAULT_DOCK_HEIGHT - 24);

    const maxBtn = findElement(tree, (el) => "data-dock-maximize" in el.props);
    expect(maxBtn).not.toBeNull();
    (maxBtn!.props.onClick as () => void)();
    expect(onToggleMaximize).toHaveBeenCalledTimes(1);
  });

  it("handles pointer capture drag up/down, collapse below 84px, and pointercancel cleanup", () => {
    const onHeightChange = vi.fn();
    const onDragCollapse = vi.fn();
    const onResizingChange = vi.fn();
    const onToggleOpen = vi.fn();

    const tree = Dock({
      open: true,
      tab: "ed",
      height: 240,
      onSelectTab: vi.fn(),
      onToggleOpen,
      onHeightChange,
      onDragCollapse,
      onResizingChange,
      children: null,
    });

    const resizer = findElement(tree, (el) => "data-dock-resizer" in el.props);
    expect(resizer).not.toBeNull();

    const setPointerCapture = vi.fn();
    const releasePointerCapture = vi.fn();
    const target = {
      setPointerCapture,
      releasePointerCapture,
      hasPointerCapture: () => true,
      closest: () => ({ getBoundingClientRect: () => ({ height: 800 }) }),
    };

    // Start drag at y = 500
    (resizer!.props.onPointerDown as (e: unknown) => void)({
      button: 0,
      pointerId: 7,
      clientY: 500,
      currentTarget: target,
      preventDefault: vi.fn(),
    });
    expect(setPointerCapture).toHaveBeenCalledWith(7);
    expect(onResizingChange).toHaveBeenLastCalledWith(true);

    // Move upward by 100px -> height 340
    (resizer!.props.onPointerMove as (e: unknown) => void)({
      pointerId: 7,
      clientY: 400,
      currentTarget: target,
    });
    expect(onHeightChange).toHaveBeenLastCalledWith(340);

    // Move downward by 180px from start (y=680) -> height 60 < 84 -> collapse
    (resizer!.props.onPointerMove as (e: unknown) => void)({
      pointerId: 7,
      clientY: 680,
      currentTarget: target,
    });
    expect(onDragCollapse).toHaveBeenCalledTimes(1);

    // Cancel drag cleans up resizing state and releases pointer capture
    (resizer!.props.onPointerCancel as (e: unknown) => void)({
      pointerId: 7,
      currentTarget: target,
    });
    expect(releasePointerCapture).toHaveBeenCalledWith(7);
    expect(onResizingChange).toHaveBeenLastCalledWith(false);
  });
});
