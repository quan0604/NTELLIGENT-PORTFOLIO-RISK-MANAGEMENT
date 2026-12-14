import type { Point } from './types';

const finite = (n: number): number => Number.isFinite(n) ? n : 0;
const point = (t: number, p: number): Point => ({ t: finite(t), p: finite(p) });

export function extendLine(a: Point, b: Point, range: { t0: number; t1: number }): [Point, Point] {
  const [lo, hi] = [range.t0, range.t1].sort((x, y) => x - y);
  // Two anchors at the same time cannot define a price/time slope; use a horizontal fallback at A.p.
  const slope = b.t === a.t ? 0 : finite((b.p - a.p) / (b.t - a.t));
  return [point(lo, a.p + (lo - a.t) * slope), point(hi, a.p + (hi - a.t) * slope)];
}

export function parallelOffset(a: Point, b: Point, c: Point): [Point, Point] {
  const dt = b.t - a.t;
  // A vertical/zero-time source has no finite time-parametrized offset; return a stable point at C.
  if (dt === 0) return [point(c.t, c.p), point(c.t, c.p)];
  return [point(c.t, c.p), point(c.t + dt, c.p + (b.p - a.p))];
}

export function fibLevels(a: Point, b: Point, levels: readonly number[]): { level: number; p: number }[] {
  return levels.map(level => ({ level: finite(level), p: finite(b.p - (b.p - a.p) * level) }));
}

export function fibExtension(a: Point, b: Point, c: Point, levels: readonly number[]): { level: number; p: number }[] {
  return levels.map(level => ({ level: finite(level), p: finite(c.p + (b.p - a.p) * level) }));
}

export function pitchfork(a: Point, b: Point, c: Point, variant: 'andrews' | 'schiff'): { median: [Point, Point]; upper: [Point, Point]; lower: [Point, Point] } {
  const origin = variant === 'andrews' ? a : point((a.t + b.t) / 2, (a.p + b.p) / 2);
  const mid = point((b.t + c.t) / 2, (b.p + c.p) / 2);
  const dt = mid.t - origin.t;
  // If the median has no time span, use a horizontal fork through its origin.
  const slope = dt === 0 ? 0 : finite((mid.p - origin.p) / dt);
  const endT = Math.max(a.t, b.t, c.t, origin.t) + Math.max(1, Math.abs(b.t - a.t), Math.abs(c.t - a.t));
  const line = (start: Point): [Point, Point] => [point(start.t, start.p), point(endT, start.p + (endT - start.t) * slope)];
  return { median: line(origin), upper: line(b), lower: line(c) };
}

export function gannFanAngles(a: Point, b: Point): { ratio: string; to: Point }[] {
  const base = b.t === a.t ? 0 : finite((b.p - a.p) / (b.t - a.t));
  const ratios: [string, number][] = [['1x1', 1], ['1x2', 0.5], ['2x1', 2], ['1x3', 1 / 3], ['3x1', 3], ['1x4', 0.25], ['4x1', 4]];
  return ratios.map(([ratio, scale]) => ({ ratio, to: point(b.t, a.p + (b.t - a.t) * base * scale) }));
}

const GANN_BOX_RATIOS = [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1] as const;

export function gannBox(a: Point, b: Point): { h: { ratio: number; p: number }[]; v: { ratio: number; t: number }[] } {
  const pMin = Math.min(finite(a.p), finite(b.p));
  const pMax = Math.max(finite(a.p), finite(b.p));
  const tMin = Math.min(finite(a.t), finite(b.t));
  const tMax = Math.max(finite(a.t), finite(b.t));
  const dp = pMax - pMin;
  const dt = tMax - tMin;
  return {
    h: GANN_BOX_RATIOS.map((ratio) => ({ ratio, p: finite(pMin + dp * ratio) })),
    v: GANN_BOX_RATIOS.map((ratio) => ({ ratio, t: finite(tMin + dt * ratio) })),
  };
}

export function normalizeRect(a: { x: number; y: number }, b: { x: number; y: number }): { x: number; y: number; w: number; h: number } {
  const x = Math.min(finite(a.x), finite(b.x));
  const y = Math.min(finite(a.y), finite(b.y));
  const w = Math.abs(finite(b.x) - finite(a.x));
  const h = Math.abs(finite(b.y) - finite(a.y));
  return { x, y, w, h };
}

export function regressionChannel(points: Point[], k: number): { mid: [Point, Point]; upper: [Point, Point]; lower: [Point, Point] } {
  // Empty input maps to a zero-length origin channel; repeated times use the mean price as a flat fit.
  if (!points.length) {
    const zero: [Point, Point] = [point(0, 0), point(0, 0)];
    return { mid: zero, upper: zero, lower: zero };
  }
  const xs = points.map(p => finite(p.t));
  const ys = points.map(p => finite(p.p));
  const xbar = xs.reduce((s, x) => s + x, 0) / xs.length;
  const ybar = ys.reduce((s, y) => s + y, 0) / ys.length;
  const denom = xs.reduce((s, x) => s + (x - xbar) ** 2, 0);
  const slope = denom === 0 ? 0 : finite(xs.reduce((s, x, i) => s + (x - xbar) * (ys[i] - ybar), 0) / denom);
  const at = (x: number) => ybar + slope * (x - xbar);
  const residuals = points.map((p, i) => finite(p.p - at(xs[i])));
  const width = Math.max(0, finite(k)) * Math.sqrt(residuals.reduce((s, r) => s + r * r, 0) / residuals.length);
  const min = Math.min(...xs), max = Math.max(...xs);
  const mid: [Point, Point] = [point(min, at(min)), point(max, at(max))];
  return { mid, upper: [point(min, at(min) + width), point(max, at(max) + width)], lower: [point(min, at(min) - width), point(max, at(max) - width)] };
}
