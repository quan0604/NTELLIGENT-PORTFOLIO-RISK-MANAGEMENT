import { indexToX, xToIndex, type Bar, type VisibleRange } from "../engine/scales";
import { getDrawingHitSegments } from "./renderers";
import { findTool } from "./tools";
import type { Drawing, Point, ToolId } from "./types";

const DEFAULT_DRAWING_COLOR = "#2BC4A4";

function nextDrawingId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `drw-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/** Quy đổi tọa độ x trên canvas sang mốc thời gian mili giây (có ngoại suy ngoài biên nến). */
export function xToTimeMs(
  x: number,
  bars: readonly Bar[],
  vis: VisibleRange,
  barWidth: number,
  intervalMs: number,
): number {
  if (bars.length === 0) return 0;
  const step = Math.max(1, intervalMs);
  const roundedIdx = Math.round(xToIndex(x, vis, barWidth));
  if (roundedIdx < 0) {
    return bars[0].t + roundedIdx * step;
  }
  if (roundedIdx >= bars.length) {
    return bars[bars.length - 1].t + (roundedIdx - (bars.length - 1)) * step;
  }
  return bars[roundedIdx].t;
}

/** Quy đổi mốc thời gian mili giây sang tọa độ x trên canvas (khớp ngoại suy ngoài biên nến). */
export function timeMsToX(
  t: number,
  bars: readonly Bar[],
  vis: VisibleRange,
  barWidth: number,
  intervalMs: number,
): number {
  if (bars.length === 0) return 0;
  const step = Math.max(1, intervalMs);
  const first = bars[0];
  const last = bars[bars.length - 1];
  let idx: number;
  if (t <= first.t) {
    idx = (t - first.t) / step;
  } else if (t >= last.t) {
    idx = bars.length - 1 + (t - last.t) / step;
  } else {
    let lo = 0;
    let hi = bars.length - 1;
    while (lo + 1 < hi) {
      const mid = (lo + hi) >> 1;
      if (bars[mid].t <= t) lo = mid;
      else hi = mid;
    }
    const dt = bars[hi].t - bars[lo].t;
    idx = dt > 0 ? lo + (t - bars[lo].t) / dt : lo;
  }
  return indexToX(idx, vis, barWidth);
}

function distToSegment(px: number, py: number, ax: number, ay: number, bx: number, by: number): number {
  const dx = bx - ax;
  const dy = by - ay;
  const lenSq = dx * dx + dy * dy;
  if (lenSq <= 1e-6) return Math.hypot(px - ax, py - ay);
  const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / lenSq));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

export function hitTestDrawings(
  drawings: readonly Drawing[],
  selectedId: string | null,
  x: number,
  y: number,
  toCanvas: (pt: Point) => { x: number; y: number },
  bounds: { pw: number; ph: number; bars?: readonly { t: number; c: number }[] },
): { drawingId: string; anchorIndex: number | null } | null {
  // Ưu tiên kiểm điểm neo của nét đang chọn trước, sau đó mới kiểm toàn bộ nét theo thứ tự trên cùng.
  const ordered = selectedId
    ? [...drawings.filter((d) => d.id === selectedId), ...drawings.filter((d) => d.id !== selectedId).reverse()]
    : [...drawings].reverse();

  for (const d of ordered) {
    if (d.hidden || d.points.length === 0) continue;
    const pts = d.points.map(toCanvas);
    for (let i = 0; i < pts.length; i += 1) {
      if (Math.hypot(x - pts[i].x, y - pts[i].y) <= 9) {
        return { drawingId: d.id, anchorIndex: i };
      }
    }
    if (d.tool === "horizontal" && Math.abs(y - pts[0].y) <= 7 && x >= 0 && x <= bounds.pw) {
      return { drawingId: d.id, anchorIndex: 0 };
    }
    if (d.tool === "vertical" && Math.abs(x - pts[0].x) <= 7 && y >= 0 && y <= bounds.ph) {
      return { drawingId: d.id, anchorIndex: 0 };
    }
    if (d.tool === "text") {
      const boxW = Math.max(48, (d.text?.trim().length ?? 0) * 7.5 + 16);
      if (x >= pts[0].x - 4 && x <= pts[0].x + boxW + 4 && Math.abs(y - pts[0].y) <= 14) {
        return { drawingId: d.id, anchorIndex: 0 };
      }
    }
    if (d.tool === "flag") {
      if (x >= pts[0].x - 6 && x <= pts[0].x + 20 && y >= pts[0].y - 26 && y <= pts[0].y + 6) {
        return { drawingId: d.id, anchorIndex: 0 };
      }
    }
    const segs = getDrawingHitSegments(d.tool, d.points, toCanvas, bounds.pw, bounds.ph, bounds.bars);
    for (const seg of segs) {
      if (distToSegment(x, y, seg.ax, seg.ay, seg.bx, seg.by) <= 7) {
        return { drawingId: d.id, anchorIndex: null };
      }
    }
  }
  return null;
}

export class DrawingInteraction {
  private tool: ToolId | null = null;
  private drawings: Drawing[] = [];
  private pending: { tool: ToolId; points: Point[] } | null = null;
  private selectedId: string | null = null;
  private draggingAnchor: { drawingId: string; anchorIndex: number; moved: boolean } | null = null;
  private onChange?: (drawings: Drawing[]) => void;
  private onRequestTextNote?: (pt: Point, x: number, y: number) => void;

  constructor(onChange?: (drawings: Drawing[]) => void) {
    this.onChange = onChange;
  }

  setOnChange(cb?: (drawings: Drawing[]) => void): void {
    this.onChange = cb;
  }

  setOnRequestTextNote(cb?: (pt: Point, x: number, y: number) => void): void {
    this.onRequestTextNote = cb;
  }

  commitTextNote(pt: Point, text: string): boolean {
    const trimmed = text.trim();
    this.tool = null;
    this.pending = null;
    if (!trimmed) return false;
    const created: Drawing = {
      id: nextDrawingId(),
      tool: "text",
      points: [{ ...pt }],
      style: { color: DEFAULT_DRAWING_COLOR, width: 1.6, dash: false },
      locked: false,
      hidden: false,
      text: trimmed,
    };
    this.drawings = [...this.drawings, created];
    this.selectedId = created.id;
    this.onChange?.(this.drawings);
    return true;
  }

  getTool(): ToolId | null {
    return this.tool;
  }

  setTool(tool: ToolId | null): void {
    this.tool = tool;
    this.pending = null;
    this.draggingAnchor = null;
  }

  getDrawings(): Drawing[] {
    return this.drawings;
  }

  setDrawings(list: readonly Drawing[]): void {
    this.drawings = list.map((d) => ({
      ...d,
      points: d.points.map((p) => ({ ...p })),
      style: { ...d.style },
    }));
    if (this.selectedId && !this.drawings.some((d) => d.id === this.selectedId)) {
      this.selectedId = null;
    }
  }

  getPending(): { tool: ToolId; points: Point[] } | null {
    return this.pending;
  }

  getSelectedId(): string | null {
    return this.selectedId;
  }

  select(id: string | null): void {
    this.selectedId = id;
  }

  isInteracting(): boolean {
    return this.tool !== null || this.draggingAnchor !== null;
  }

  handlePointerDown(
    x: number,
    y: number,
    toPoint: (cx: number, cy: number) => Point,
    toCanvas: (pt: Point) => { x: number; y: number },
    bounds: { pw: number; ph: number; bars?: readonly { t: number; c: number }[] },
  ): "consumed" | "ignored" {
    if (this.tool) {
      const meta = findTool(this.tool);
      const pt = toPoint(x, y);
      if (this.tool === "text" && this.onRequestTextNote) {
        this.onRequestTextNote(pt, x, y);
        return "consumed";
      }
      const needed = meta?.points ?? 2;
      if (!this.pending || this.pending.tool !== this.tool) {
        this.pending = { tool: this.tool, points: [pt] };
      } else {
        this.pending = { tool: this.tool, points: [...this.pending.points, pt] };
      }
      if (this.pending.points.length >= needed) {
        const created: Drawing = {
          id: nextDrawingId(),
          tool: this.pending.tool,
          points: this.pending.points,
          style: { color: DEFAULT_DRAWING_COLOR, width: 1.6, dash: false },
          locked: false,
          hidden: false,
        };
        this.drawings = [...this.drawings, created];
        this.selectedId = created.id;
        this.pending = null;
        this.tool = null;
        this.onChange?.(this.drawings);
      }
      return "consumed";
    }

    const hit = hitTestDrawings(this.drawings, this.selectedId, x, y, toCanvas, bounds);
    if (!hit) {
      if (this.selectedId !== null) {
        this.selectedId = null;
      }
      return "ignored";
    }

    this.selectedId = hit.drawingId;
    const target = this.drawings.find((d) => d.id === hit.drawingId);
    if (target && !target.locked && hit.anchorIndex !== null) {
      this.draggingAnchor = { drawingId: hit.drawingId, anchorIndex: hit.anchorIndex, moved: false };
    }
    return "consumed";
  }

  handlePointerMove(x: number, y: number, toPoint: (cx: number, cy: number) => Point): boolean {
    if (!this.draggingAnchor) return false;
    const { drawingId, anchorIndex } = this.draggingAnchor;
    const idx = this.drawings.findIndex((d) => d.id === drawingId);
    if (idx === -1) return false;
    const target = this.drawings[idx];
    if (target.locked || anchorIndex < 0 || anchorIndex >= target.points.length) return false;
    const nextPt = toPoint(x, y);
    const nextPoints = target.points.map((p, i) => (i === anchorIndex ? nextPt : p));
    this.drawings = this.drawings.map((d, i) => (i === idx ? { ...d, points: nextPoints } : d));
    this.draggingAnchor.moved = true;
    return true;
  }

  handlePointerUp(): boolean {
    if (!this.draggingAnchor) return false;
    const moved = this.draggingAnchor.moved;
    this.draggingAnchor = null;
    if (moved) {
      this.onChange?.(this.drawings);
    }
    return moved;
  }

  handleEscape(): boolean {
    if (this.pending) {
      this.pending = null;
      return true;
    }
    if (this.tool) {
      this.tool = null;
      return true;
    }
    if (this.selectedId) {
      this.selectedId = null;
      return true;
    }
    return false;
  }

  deleteSelected(): boolean {
    if (!this.selectedId) return false;
    const next = this.drawings.filter((d) => d.id !== this.selectedId);
    if (next.length === this.drawings.length) return false;
    this.drawings = next;
    this.selectedId = null;
    this.onChange?.(this.drawings);
    return true;
  }

  toggleLockSelected(): boolean {
    if (!this.selectedId) return false;
    let changed = false;
    this.drawings = this.drawings.map((d) => {
      if (d.id !== this.selectedId) return d;
      changed = true;
      return { ...d, locked: !d.locked };
    });
    if (changed) this.onChange?.(this.drawings);
    return changed;
  }

  areAllHidden(): boolean {
    return this.drawings.length > 0 && this.drawings.every((d) => d.hidden);
  }

  toggleHiddenAll(): boolean {
    if (this.drawings.length === 0) return false;
    const hideAll = !this.areAllHidden();
    this.drawings = this.drawings.map((d) => ({ ...d, hidden: hideAll }));
    this.onChange?.(this.drawings);
    return true;
  }
}
