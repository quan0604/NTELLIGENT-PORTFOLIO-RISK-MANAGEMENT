import { nf } from "../../design/format";
import { fibExtension, fibLevels, parallelOffset, pitchfork, regressionChannel } from "./geometry";
import type { Drawing, Point, ToolId } from "./types";

const FIB_RETRACE_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1] as const;
const FIB_EXT_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.272, 1.618] as const;
const FIB_FAN_LEVELS = [0.382, 0.5, 0.618] as const;

export interface RenderDrawingsOptions {
  drawings: readonly Drawing[];
  pending: { tool: ToolId; points: Point[] } | null;
  previewPoint: Point | null;
  selectedId: string | null;
  toCanvas: (pt: Point) => { x: number; y: number };
  pw: number;
  ph: number;
  priceDigits: number;
  colors: {
    acc: string;
    accInk: string;
    warn: string;
    mono: string;
  };
}

function drawAnchorDot(c: CanvasRenderingContext2D, x: number, y: number, color: string, selected: boolean): void {
  c.beginPath();
  c.arc(x, y, selected ? 4.5 : 3.5, 0, Math.PI * 2);
  c.fillStyle = color;
  c.fill();
}

function drawAxisPriceTag(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  bg: string,
  fg: string,
  mono: string,
): void {
  c.font = `600 11px ${mono}`;
  const w = c.measureText(text).width + 12;
  c.fillStyle = bg;
  c.beginPath();
  c.moveTo(x + 6, y - 9);
  c.arcTo(x + 2 + w, y - 9, x + 2 + w, y + 9, 4);
  c.arcTo(x + 2 + w, y + 9, x + 2, y + 9, 4);
  c.arcTo(x + 2, y + 9, x + 2, y - 9, 4);
  c.arcTo(x + 2, y - 9, x + 2 + w, y - 9, 4);
  c.closePath();
  c.fill();
  c.fillStyle = fg;
  c.textBaseline = "middle";
  c.fillText(text, x + 8, y + 0.5);
  c.font = `11px ${mono}`;
}

function strokeSegment(
  c: CanvasRenderingContext2D,
  ax: number,
  ay: number,
  bx: number,
  by: number,
): void {
  c.beginPath();
  c.moveTo(ax, ay);
  c.lineTo(bx, by);
  c.stroke();
}

function drawFibBandLevels(
  c: CanvasRenderingContext2D,
  levels: readonly { level: number; p: number }[],
  anchorT: number,
  x0: number,
  x1: number,
  opts: RenderDrawingsOptions,
): void {
  const rightX = Math.min(opts.pw, x1 + 120);
  c.font = `11px ${opts.colors.mono}`;
  for (let i = 0; i < levels.length; i += 1) {
    const lv = levels[i];
    const y = opts.toCanvas({ t: anchorT, p: lv.p }).y;
    if (i < levels.length - 1) {
      const yNext = opts.toCanvas({ t: anchorT, p: levels[i + 1].p }).y;
      c.globalAlpha = 0.08;
      c.fillRect(x0, Math.min(y, yNext), rightX - x0, Math.abs(yNext - y));
      c.globalAlpha = 1;
    }
    strokeSegment(c, x0, y, rightX, y);
    c.fillText(`${lv.level} (${nf(lv.p, opts.priceDigits)})`, x0 + 4, y - 4);
  }
}

function drawSingleShape(
  c: CanvasRenderingContext2D,
  tool: ToolId,
  points: readonly Point[],
  isSelected: boolean,
  isLocked: boolean,
  opts: RenderDrawingsOptions,
): void {
  if (points.length === 0) return;
  const { toCanvas, pw, ph, priceDigits, colors } = opts;
  const color = colors.acc;
  c.strokeStyle = color;
  c.fillStyle = color;
  c.lineWidth = isSelected ? 2.2 : 1.6;
  c.setLineDash(isLocked ? [4, 3] : []);

  const canvasPts = points.map(toCanvas);
  const [a] = canvasPts;

  if (tool === "horizontal") {
    strokeSegment(c, 0, a.y, pw, a.y);
    c.setLineDash([]);
    drawAxisPriceTag(c, pw, a.y, nf(points[0].p, priceDigits), color, colors.accInk, colors.mono);
    return;
  }

  if (tool === "vertical") {
    strokeSegment(c, a.x, 0, a.x, ph);
    c.setLineDash([]);
    if (isSelected) drawAnchorDot(c, a.x, ph / 2, color, true);
    return;
  }

  if (canvasPts.length < 2) {
    drawAnchorDot(c, a.x, a.y, color, true);
    c.setLineDash([]);
    return;
  }

  const b = canvasPts[1];
  if (tool === "trend") {
    strokeSegment(c, a.x, a.y, b.x, b.y);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "ray") {
    const dx = b.x - a.x;
    const slope = Math.abs(dx) < 1e-6 ? 0 : (b.y - a.y) / dx;
    const ex = dx >= 0 ? pw : 0;
    strokeSegment(c, a.x, a.y, ex, a.y + slope * (ex - a.x));
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "extended") {
    const dx = b.x - a.x;
    if (Math.abs(dx) < 1e-6) {
      strokeSegment(c, a.x, 0, a.x, ph);
    } else {
      const slope = (b.y - a.y) / dx;
      strokeSegment(c, 0, a.y - slope * a.x, pw, a.y + slope * (pw - a.x));
    }
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "regression-channel") {
    const ch = regressionChannel([...points], 2);
    const mid0 = toCanvas(ch.mid[0]);
    const mid1 = toCanvas(ch.mid[1]);
    const up0 = toCanvas(ch.upper[0]);
    const up1 = toCanvas(ch.upper[1]);
    const lo0 = toCanvas(ch.lower[0]);
    const lo1 = toCanvas(ch.lower[1]);
    strokeSegment(c, up0.x, up0.y, up1.x, up1.y);
    strokeSegment(c, lo0.x, lo0.y, lo1.x, lo1.y);
    c.setLineDash([4, 3]);
    strokeSegment(c, mid0.x, mid0.y, mid1.x, mid1.y);
    c.setLineDash([]);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  if (tool === "parallel-channel") {
    strokeSegment(c, a.x, a.y, b.x, b.y);
    if (points.length >= 3) {
      const [c0, c1] = parallelOffset(points[0], points[1], points[2]).map(toCanvas);
      strokeSegment(c, c0.x, c0.y, c1.x, c1.y);
      c.globalAlpha = 0.08;
      c.beginPath();
      c.moveTo(a.x, a.y);
      c.lineTo(b.x, b.y);
      c.lineTo(c1.x, c1.y);
      c.lineTo(c0.x, c0.y);
      c.closePath();
      c.fill();
      c.globalAlpha = 1;
      drawAnchorDot(c, canvasPts[2].x, canvasPts[2].y, color, isSelected);
    }
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "pitchfork" || tool === "schiff-pitchfork") {
    if (points.length < 3) {
      c.setLineDash([3, 3]);
      strokeSegment(c, a.x, a.y, b.x, b.y);
      c.setLineDash([]);
      drawAnchorDot(c, a.x, a.y, color, isSelected);
      drawAnchorDot(c, b.x, b.y, color, isSelected);
      return;
    }
    const fork = pitchfork(points[0], points[1], points[2], tool === "schiff-pitchfork" ? "schiff" : "andrews");
    const [m0, m1] = fork.median.map(toCanvas);
    const [u0, u1] = fork.upper.map(toCanvas);
    const [l0, l1] = fork.lower.map(toCanvas);
    strokeSegment(c, m0.x, m0.y, m1.x, m1.y);
    strokeSegment(c, u0.x, u0.y, u1.x, u1.y);
    strokeSegment(c, l0.x, l0.y, l1.x, l1.y);
    c.setLineDash([3, 3]);
    strokeSegment(c, b.x, b.y, canvasPts[2].x, canvasPts[2].y);
    c.setLineDash([]);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    drawAnchorDot(c, canvasPts[2].x, canvasPts[2].y, color, isSelected);
    return;
  }

  if (tool === "fib-retracement") {
    const levels = fibLevels(points[0], points[1], FIB_RETRACE_LEVELS);
    const x0 = Math.min(a.x, b.x);
    const x1 = Math.max(a.x, b.x);
    drawFibBandLevels(c, levels, points[0].t, x0, x1, opts);
    c.setLineDash([3, 3]);
    strokeSegment(c, a.x, a.y, b.x, b.y);
    c.setLineDash([]);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  if (tool === "fib-extension") {
    c.setLineDash([3, 3]);
    strokeSegment(c, a.x, a.y, b.x, b.y);
    if (points.length >= 3) {
      strokeSegment(c, b.x, b.y, canvasPts[2].x, canvasPts[2].y);
      c.setLineDash([]);
      const levels = fibExtension(points[0], points[1], points[2], FIB_EXT_LEVELS);
      const x0 = Math.min(a.x, b.x, canvasPts[2].x);
      const x1 = Math.max(a.x, b.x, canvasPts[2].x);
      drawFibBandLevels(c, levels, points[2].t, x0, x1, opts);
      drawAnchorDot(c, canvasPts[2].x, canvasPts[2].y, color, isSelected);
    }
    c.setLineDash([]);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  if (tool === "fib-fan") {
    c.setLineDash([3, 3]);
    strokeSegment(c, a.x, a.y, b.x, b.y);
    c.setLineDash([]);
    const levels = fibLevels(points[0], points[1], FIB_FAN_LEVELS);
    c.font = `11px ${colors.mono}`;
    for (const lv of levels) {
      const target = toCanvas({ t: points[1].t, p: lv.p });
      const dx = target.x - a.x;
      const slope = Math.abs(dx) < 1e-6 ? 0 : (target.y - a.y) / dx;
      const ex = dx >= 0 ? pw : 0;
      const ey = a.y + slope * (ex - a.x);
      strokeSegment(c, a.x, a.y, ex, ey);
      c.fillText(`${lv.level}`, target.x + 4, target.y - 4);
    }
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  c.setLineDash([]);
}

export function renderDrawings(c: CanvasRenderingContext2D, opts: RenderDrawingsOptions): void {
  for (const d of opts.drawings) {
    if (d.hidden) continue;
    drawSingleShape(c, d.tool, d.points, d.id === opts.selectedId, d.locked, opts);
  }
  if (opts.pending) {
    const previewPts = opts.previewPoint
      ? [...opts.pending.points, opts.previewPoint]
      : opts.pending.points;
    drawSingleShape(c, opts.pending.tool, previewPts, true, false, opts);
  }
  c.lineWidth = 1;
  c.setLineDash([]);
}
