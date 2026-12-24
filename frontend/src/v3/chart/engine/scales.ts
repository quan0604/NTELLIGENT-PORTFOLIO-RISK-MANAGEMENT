export interface Bar {
  t: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

export interface VisibleRange {
  pw: number;
  end: number;
  start: number;
}

export interface PriceRange {
  lo: number;
  hi: number;
}

export const PRICE_AXIS_W = 74;
export const TIME_AXIS_H = 26;
export const DEFAULT_BW = 9;
export const MIN_BW = 3;
export const MAX_BW = 32;
export const ZOOM_LERP = 0.32;
export const PRICE_LERP = 0.18;

/** Keep the fractional candle under the pointer fixed as bar width changes. */
export function offsetForAnchor(n: number, index: number, x: number, pw: number, bw: number): number {
  return clampOffset(n - index - (pw - x) / bw - 0.5, n);
}

/** Normalize wheel units and bound a single event while retaining trackpad precision. */
export function wheelZoomFactor(delta: number, mode: number, pageHeight: number): number {
  if (!Number.isFinite(delta)) return 1;
  const pixels = delta * (mode === 1 ? 16 : mode === 2 ? pageHeight : 1);
  return Math.exp(-Math.max(-100, Math.min(100, pixels)) * 0.0014);
}

export function scalePriceRange(
  range: PriceRange, anchor: number, factor: number, referenceSpan: number,
): PriceRange {
  const span = range.hi - range.lo;
  if (!(span > 0) || !(referenceSpan > 0) || !Number.isFinite(anchor) || !(factor > 0)) return range;
  const nextSpan = Math.max(referenceSpan * 0.05, Math.min(referenceSpan * 20, span * factor));
  const ratio = nextSpan / span;
  const next = { lo: anchor + (range.lo - anchor) * ratio, hi: anchor + (range.hi - anchor) * ratio };
  return Number.isFinite(next.lo) && Number.isFinite(next.hi) && next.hi > next.lo ? next : range;
}

export function translatePriceRange(
  range: PriceRange, dy: number, paneHeight: number, maxShift = Infinity,
): PriceRange {
  const shift = Math.max(-maxShift, Math.min(maxShift,
    dy * (range.hi - range.lo) / Math.max(8, paneHeight * 0.8 - 8)));
  const next = { lo: range.lo + shift, hi: range.hi + shift };
  return Number.isFinite(next.lo) && Number.isFinite(next.hi) && next.hi > next.lo ? next : range;
}

export function clampOffset(offset: number, n: number): number {
  const maxOff = Math.max(0, n - 20);
  return Math.max(-40, Math.min(maxOff, offset));
}

export function visibleRange(
  n: number,
  width: number,
  barWidth: number,
  offset: number,
): VisibleRange {
  const pw = Math.max(1, width - PRICE_AXIS_W);
  const bw = Math.max(MIN_BW, barWidth);
  const count = Math.ceil(pw / bw) + 1;
  const end = n - offset;
  const start = Math.max(0, Math.floor(end - count));
  return { pw, end, start };
}

export function indexToX(i: number, v: VisibleRange, barWidth: number): number {
  return v.pw - (v.end - i - 0.5) * barWidth;
}

export function xToIndex(x: number, v: VisibleRange, barWidth: number): number {
  return v.end - (v.pw - x) / barWidth - 0.5;
}

export function priceRange(bars: readonly Bar[], start: number, end: number): PriceRange {
  let lo = Infinity;
  let hi = -Infinity;
  const hiIdx = Math.min(bars.length, Math.ceil(end));
  for (let i = Math.max(0, start); i < hiIdx; i++) {
    const b = bars[i];
    if (!b) continue;
    if (b.l < lo) lo = b.l;
    if (b.h > hi) hi = b.h;
  }
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) {
    return { lo: 0, hi: 2 };
  }
  const pad = (hi - lo) * 0.12 || 1;
  return { lo: lo - pad, hi: hi + pad * 0.6 };
}

export function priceToY(p: number, rg: PriceRange, paneHeight: number): number {
  const span = rg.hi - rg.lo || 1;
  const usable = Math.max(8, paneHeight * 0.8 - 8);
  return 8 + ((rg.hi - p) / span) * usable;
}

export function yToPrice(y: number, rg: PriceRange, paneHeight: number): number {
  const span = rg.hi - rg.lo || 1;
  const usable = Math.max(8, paneHeight * 0.8 - 8);
  return rg.hi - ((y - 8) / usable) * span;
}

export function niceStep(r: number): number {
  if (!Number.isFinite(r) || r <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(r)));
  const n = r / p;
  return (n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10) * p;
}

export function mainPaneLayout(
  height: number,
  subCount: number,
): { pa: number; mh: number; sh: number } {
  const pa = Math.max(40, height - TIME_AXIS_H);
  const clampedSubs = Math.max(0, Math.min(2, subCount));
  const sh = clampedSubs > 0 ? Math.round(pa * 0.2) : 0;
  const mh = Math.max(40, pa - sh * clampedSubs);
  return { pa, mh, sh };
}
