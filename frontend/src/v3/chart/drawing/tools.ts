import type { ToolId } from "./types";

export interface ToolItem {
  id: ToolId;
  label: string;
  shortcut?: string;
  points: 1 | 2 | 3;
}

export interface ToolSubGroup {
  label: string;
  tools: readonly ToolItem[];
}

export interface ToolGroup {
  id: "lines" | "fib" | "shape";
  label: string;
  icon: "line" | "fib" | "shape";
  tools: readonly ToolItem[];
  sub: readonly ToolSubGroup[];
}

export const TOOLGROUPS: readonly ToolGroup[] = [
  {
    id: "lines",
    label: "Đường",
    icon: "line",
    tools: [
      { id: "trend", label: "Đường xu hướng", shortcut: "Alt T", points: 2 },
      { id: "horizontal", label: "Đường ngang", shortcut: "Alt H", points: 1 },
      { id: "ray", label: "Tia", points: 2 },
      { id: "extended", label: "Đường kéo dài", points: 2 },
      { id: "vertical", label: "Đường dọc", shortcut: "Alt V", points: 1 },
    ],
    sub: [
      {
        label: "Kênh",
        tools: [
          { id: "parallel-channel", label: "Kênh song song", points: 3 },
          { id: "regression-channel", label: "Kênh hồi quy tuyến tính", points: 2 },
        ],
      },
      {
        label: "Pitchfork",
        tools: [
          { id: "pitchfork", label: "Pitchfork", points: 3 },
          { id: "schiff-pitchfork", label: "Schiff Pitchfork", points: 3 },
        ],
      },
    ],
  },
  {
    id: "fib",
    label: "Fibonacci và Gann",
    icon: "fib",
    tools: [
      { id: "fib-retracement", label: "Fibonacci thoái lui", points: 2 },
      { id: "fib-extension", label: "Fibonacci mở rộng", points: 3 },
      { id: "fib-fan", label: "Quạt Fibonacci", points: 2 },
    ],
    sub: [
      {
        label: "Gann",
        tools: [
          { id: "gann-fan", label: "Quạt Gann", points: 2 },
          { id: "gann-box", label: "Hộp Gann", points: 2 },
        ],
      },
    ],
  },
  {
    id: "shape",
    label: "Hình học",
    icon: "shape",
    tools: [
      { id: "rectangle", label: "Hình chữ nhật", points: 2 },
      { id: "ellipse", label: "Hình elip", points: 2 },
      { id: "triangle", label: "Tam giác", points: 3 },
    ],
    sub: [
      {
        label: "Chú thích",
        tools: [
          { id: "text", label: "Ghi chú chữ", points: 1 },
          { id: "flag", label: "Cờ đánh dấu", points: 1 },
        ],
      },
    ],
  },
];

export function groupToolsFlat(group: ToolGroup): ToolItem[] {
  return [...group.tools, ...group.sub.flatMap((s) => [...s.tools])];
}

export function findTool(id: ToolId | null): ToolItem | null {
  if (!id) return null;
  for (const g of TOOLGROUPS) {
    const hit = groupToolsFlat(g).find((t) => t.id === id);
    if (hit) return hit;
  }
  return null;
}

export function groupOfTool(id: ToolId | null): ToolGroup["id"] | null {
  if (!id) return null;
  for (const g of TOOLGROUPS) {
    if (groupToolsFlat(g).some((t) => t.id === id)) return g.id;
  }
  return null;
}
