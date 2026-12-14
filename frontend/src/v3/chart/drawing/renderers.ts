import { nf } from "../../design/format";
import { fibExtension, fibLevels, gannBox, gannFanAngles, normalizeRect, parallelOffset, pitchfork, regressionChannel } from "./geometry";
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
  bars?: readonly { t: number; c: number }[];
  colors: {
    acc: string;
    accInk: string;
    warn: string;
    mono: string;
  };
}

export interface CanvasSegment {
  ax: number;
  ay: number;
  bx: number;
  by: number;
}

export function computeRegressionChannel(
  a: Point,
  b: Point,
  bars?: readonly { t: number; c: number }[],
  k = 2,
): ReturnType<typeof regressionChannel> {
  const tMin = Math.min(a.t, b.t);
  const tMax = Math.max(a.t, b.t);
  const sample: Point[] = [];
  if (bars && bars.length > 0) {
    for (const bar of bars) {
      if (bar.t >= tMin && bar.t <= tMax && Number.isFinite(bar.c)) {
        sample.push({ t: bar.t, p: bar.c });
      }
    }
  }
  return regressionChannel(sample.length >= 2 ? sample : [a, b], k);
}

function raySegment(a: { x: number; y: number }, b: { x: number; y: number }, pw: number): CanvasSegment {
  const dx = b.x - a.x;
  const slope = Math.abs(dx) < 1e-6 ? 0 : (b.y - a.y) / dx;
  const ex = dx >= 0 ? pw : 0;
  return { ax: a.x, ay: a.y, bx: ex, by: a.y + slope * (ex - a.x) };
}

function extendedSegment(
  a: { x: number; y: number },
  b: { x: number; y: number },
  pw: number,
  ph: number,
): CanvasSegment {
  const dx = b.x - a.x;
  if (Math.abs(dx) < 1e-6) {
    return { ax: a.x, ay: 0, bx: a.x, by: ph };
  }
  const slope = (b.y - a.y) / dx;
  return { ax: 0, ay: a.y - slope * a.x, bx: pw, by: a.y + slope * (pw - a.x) };
}

export function getDrawingHitSegments(
  tool: ToolId,
  points: readonly Point[],
  toCanvas: (pt: Point) => { x: number; y: number },
  pw: number,
  ph: number,
  bars?: readonly { t: number; c: number }[],
): CanvasSegment[] {
  if (points.length === 0) return [];
  const canvasPts = points.map(toCanvas);
  const a = canvasPts[0];

  if (tool === "horizontal") {
    return [{ ax: 0, ay: a.y, bx: pw, by: a.y }];
  }
  if (tool === "vertical") {
    return [{ ax: a.x, ay: 0, bx: a.x, by: ph }];
  }
  if (canvasPts.length < 2) return [];
  const b = canvasPts[1];

  if (tool === "trend") {
    return [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
  }
  if (tool === "ray") {
    return [raySegment(a, b, pw)];
  }
  if (tool === "extended") {
    return [extendedSegment(a, b, pw, ph)];
  }
  if (tool === "regression-channel") {
    const ch = computeRegressionChannel(points[0], points[1], bars, 2);
    const [m0, m1] = ch.mid.map(toCanvas);
    const [u0, u1] = ch.upper.map(toCanvas);
    const [l0, l1] = ch.lower.map(toCanvas);
    return [
      { ax: u0.x, ay: u0.y, bx: u1.x, by: u1.y },
      { ax: l0.x, ay: l0.y, bx: l1.x, by: l1.y },
      { ax: m0.x, ay: m0.y, bx: m1.x, by: m1.y },
    ];
  }
  if (tool === "parallel-channel") {
    const segs: CanvasSegment[] = [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
    if (points.length >= 3) {
      const [c0, c1] = parallelOffset(points[0], points[1], points[2]).map(toCanvas);
      segs.push({ ax: c0.x, ay: c0.y, bx: c1.x, by: c1.y });
    }
    return segs;
  }
  if (tool === "pitchfork" || tool === "schiff-pitchfork") {
    if (points.length < 3) {
      return [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
    }
    const fork = pitchfork(points[0], points[1], points[2], tool === "schiff-pitchfork" ? "schiff" : "andrews");
    const [m0, m1] = fork.median.map(toCanvas);
    const [u0, u1] = fork.upper.map(toCanvas);
    const [l0, l1] = fork.lower.map(toCanvas);
    return [
      { ax: m0.x, ay: m0.y, bx: m1.x, by: m1.y },
      { ax: u0.x, ay: u0.y, bx: u1.x, by: u1.y },
      { ax: l0.x, ay: l0.y, bx: l1.x, by: l1.y },
      { ax: b.x, ay: b.y, bx: canvasPts[2].x, by: canvasPts[2].y },
    ];
  }
  if (tool === "fib-retracement") {
    const levels = fibLevels(points[0], points[1], FIB_RETRACE_LEVELS);
    const x0 = Math.min(a.x, b.x);
    const rightX = Math.min(pw, Math.max(a.x, b.x) + 120);
    const segs: CanvasSegment[] = levels.map((lv) => {
      const y = toCanvas({ t: points[0].t, p: lv.p }).y;
      return { ax: x0, ay: y, bx: rightX, by: y };
    });
    segs.push({ ax: a.x, ay: a.y, bx: b.x, by: b.y });
    return segs;
  }
  if (tool === "fib-extension") {
    const segs: CanvasSegment[] = [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
    if (points.length >= 3) {
      const cPt = canvasPts[2];
      segs.push({ ax: b.x, ay: b.y, bx: cPt.x, by: cPt.y });
      const levels = fibExtension(points[0], points[1], points[2], FIB_EXT_LEVELS);
      const x0 = Math.min(a.x, b.x, cPt.x);
      const rightX = Math.min(pw, Math.max(a.x, b.x, cPt.x) + 120);
      for (const lv of levels) {
        const y = toCanvas({ t: points[2].t, p: lv.p }).y;
        segs.push({ ax: x0, ay: y, bx: rightX, by: y });
      }
    }
    return segs;
  }
  if (tool === "fib-fan") {
    const segs: CanvasSegment[] = [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
    const levels = fibLevels(points[0], points[1], FIB_FAN_LEVELS);
    for (const lv of levels) {
      const target = toCanvas({ t: points[1].t, p: lv.p });
      segs.push(raySegment(a, target, pw));
    }
    return segs;
  }
  if (tool === "gann-fan") {
    const segs: CanvasSegment[] = [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
    for (const g of gannFanAngles(points[0], points[1])) {
      const target = toCanvas(g.to);
      segs.push(raySegment(a, target, pw));
    }
    return segs;
  }
  if (tool === "gann-box") {
    const box = gannBox(points[0], points[1]);
    const ys = box.h.map((h) => toCanvas({ t: points[0].t, p: h.p }).y);
    const xs = box.v.map((v) => toCanvas({ t: v.t, p: points[0].p }).x);
    const x0 = Math.min(...xs);
    const x1 = Math.max(...xs);
    const y0 = Math.min(...ys);
    const y1 = Math.max(...ys);
    const segs: CanvasSegment[] = [];
    for (const y of ys) segs.push({ ax: x0, ay: y, bx: x1, by: y });
    for (const x of xs) segs.push({ ax: x, ay: y0, bx: x, by: y1 });
    return segs;
  }
  if (tool === "rectangle") {
    const r = normalizeRect(a, b);
    return [
      { ax: r.x, ay: r.y, bx: r.x + r.w, by: r.y },
      { ax: r.x + r.w, ay: r.y, bx: r.x + r.w, by: r.y + r.h },
      { ax: r.x + r.w, ay: r.y + r.h, bx: r.x, by: r.y + r.h },
      { ax: r.x, ay: r.y + r.h, bx: r.x, by: r.y },
    ];
  }
  if (tool === "ellipse") {
    const r = normalizeRect(a, b);
    const cx = r.x + r.w / 2;
    const cy = r.y + r.h / 2;
    const rx = r.w / 2;
    const ry = r.h / 2;
    const segs: CanvasSegment[] = [];
    const steps = 16;
    for (let i = 0; i < steps; i += 1) {
      const t0 = (i / steps) * Math.PI * 2;
      const t1 = ((i + 1) / steps) * Math.PI * 2;
      segs.push({
        ax: cx + Math.cos(t0) * rx,
        ay: cy + Math.sin(t0) * ry,
        bx: cx + Math.cos(t1) * rx,
        by: cy + Math.sin(t1) * ry,
      });
    }
    return segs;
  }
  if (tool === "triangle") {
    const segs: CanvasSegment[] = [{ ax: a.x, ay: a.y, bx: b.x, by: b.y }];
    if (points.length >= 3) {
      const cPt = canvasPts[2];
      segs.push({ ax: b.x, ay: b.y, bx: cPt.x, by: cPt.y });
      segs.push({ ax: cPt.x, ay: cPt.y, bx: a.x, by: a.y });
    }
    return segs;
  }
  return [];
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
  textValue?: string,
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

  if (tool === "text") {
    const label = textValue?.trim();
    if (!label) return;
    c.font = `600 12px ${colors.mono}`;
    const w = Math.max(24, c.measureText(label).width + 16);
    const h = 24;
    c.fillStyle = colors.acc;
    c.globalAlpha = 0.14;
    c.fillRect(a.x, a.y - h / 2, w, h);
    c.globalAlpha = 1;
    c.strokeRect(a.x, a.y - h / 2, w, h);
    c.fillStyle = color;
    c.textBaseline = "middle";
    c.fillText(label, a.x + 8, a.y + 0.5);
    c.textBaseline = "alphabetic";
    c.setLineDash([]);
    if (isSelected) drawAnchorDot(c, a.x, a.y, color, true);
    return;
  }

  if (tool === "flag") {
    c.strokeStyle = colors.warn;
    c.fillStyle = colors.warn;
    strokeSegment(c, a.x, a.y, a.x, a.y - 22);
    c.beginPath();
    c.moveTo(a.x, a.y - 22);
    c.lineTo(a.x + 15, a.y - 16);
    c.lineTo(a.x, a.y - 10);
    c.closePath();
    c.fill();
    c.setLineDash([]);
    if (isSelected) drawAnchorDot(c, a.x, a.y, colors.warn, true);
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
    const seg = raySegment(a, b, pw);
    strokeSegment(c, seg.ax, seg.ay, seg.bx, seg.by);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "extended") {
    const seg = extendedSegment(a, b, pw, ph);
    strokeSegment(c, seg.ax, seg.ay, seg.bx, seg.by);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "regression-channel") {
    const ch = computeRegressionChannel(points[0], points[1], opts.bars, 2);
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
      const seg = raySegment(a, target, pw);
      strokeSegment(c, seg.ax, seg.ay, seg.bx, seg.by);
      c.fillText(`${lv.level}`, target.x + 4, target.y - 4);
    }
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  if (tool === "gann-fan") {
    c.setLineDash([3, 3]);
    strokeSegment(c, a.x, a.y, b.x, b.y);
    c.setLineDash([]);
    c.font = `11px ${colors.mono}`;
    for (const g of gannFanAngles(points[0], points[1])) {
      const target = toCanvas(g.to);
      const seg = raySegment(a, target, pw);
      strokeSegment(c, seg.ax, seg.ay, seg.bx, seg.by);
      c.fillText(g.ratio, target.x + 4, target.y - 4);
    }
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  if (tool === "gann-box") {
    const box = gannBox(points[0], points[1]);
    const ys = box.h.map((h) => toCanvas({ t: points[0].t, p: h.p }).y);
    const xs = box.v.map((v) => toCanvas({ t: v.t, p: points[0].p }).x);
    const x0 = Math.min(...xs);
    const x1 = Math.max(...xs);
    const y0 = Math.min(...ys);
    const y1 = Math.max(...ys);
    c.globalAlpha = 0.06;
    c.fillRect(x0, y0, x1 - x0, y1 - y0);
    c.globalAlpha = 1;
    for (let i = 0; i < ys.length; i += 1) {
      c.setLineDash(i === 0 || i === ys.length - 1 ? [] : [3, 3]);
      strokeSegment(c, x0, ys[i], x1, ys[i]);
    }
    for (let i = 0; i < xs.length; i += 1) {
      c.setLineDash(i === 0 || i === xs.length - 1 ? [] : [3, 3]);
      strokeSegment(c, xs[i], y0, xs[i], y1);
    }
    c.setLineDash([]);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    return;
  }

  if (tool === "rectangle") {
    const r = normalizeRect(a, b);
    c.globalAlpha = 0.12;
    c.fillRect(r.x, r.y, r.w, r.h);
    c.globalAlpha = 1;
    c.strokeRect(r.x, r.y, r.w, r.h);
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "ellipse") {
    const r = normalizeRect(a, b);
    const cx = r.x + r.w / 2;
    const cy = r.y + r.h / 2;
    const rx = Math.max(0.5, r.w / 2);
    const ry = Math.max(0.5, r.h / 2);
    c.beginPath();
    c.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    c.globalAlpha = 0.12;
    c.fill();
    c.globalAlpha = 1;
    c.stroke();
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  if (tool === "triangle") {
    if (points.length < 3) {
      c.setLineDash([3, 3]);
      strokeSegment(c, a.x, a.y, b.x, b.y);
      c.setLineDash([]);
      drawAnchorDot(c, a.x, a.y, color, isSelected);
      drawAnchorDot(c, b.x, b.y, color, isSelected);
      return;
    }
    const cPt = canvasPts[2];
    c.beginPath();
    c.moveTo(a.x, a.y);
    c.lineTo(b.x, b.y);
    c.lineTo(cPt.x, cPt.y);
    c.closePath();
    c.globalAlpha = 0.12;
    c.fill();
    c.globalAlpha = 1;
    c.stroke();
    drawAnchorDot(c, a.x, a.y, color, isSelected);
    drawAnchorDot(c, b.x, b.y, color, isSelected);
    drawAnchorDot(c, cPt.x, cPt.y, color, isSelected);
    c.setLineDash([]);
    return;
  }

  c.setLineDash([]);
}

export function renderDrawings(c: CanvasRenderingContext2D, opts: RenderDrawingsOptions): void {
  for (const d of opts.drawings) {
    if (d.hidden) continue;
    drawSingleShape(c, d.tool, d.points, d.id === opts.selectedId, d.locked, opts, d.text);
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
