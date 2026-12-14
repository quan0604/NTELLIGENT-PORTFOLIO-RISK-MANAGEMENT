import { describe, expect, it } from 'vitest';
import {
  extendLine,
  fibExtension,
  fibLevels,
  gannBox,
  gannFanAngles,
  normalizeRect,
  parallelOffset,
  pitchfork,
  regressionChannel,
} from './geometry';
import type { Point } from './types';

describe('drawing geometry', () => {
  it('computes retracement levels from high to low', () => {
    expect(fibLevels({ t: 0, p: 100 }, { t: 10, p: 200 }, [0, 0.382, 0.5, 0.618, 1]).map(x => x.p))
      .toEqual([200, 161.8, 150, 138.2, 100]);
  });
  it('offsets a line through the third point with the same slope', () => {
    const [a, b] = parallelOffset({ t: 0, p: 2 }, { t: 2, p: 6 }, { t: 4, p: 10 });
    expect(a).toEqual({ t: 4, p: 10 });
    expect(b.t - a.t).toBe(2);
    expect(b.p - a.p).toBe(4);
  });
  it('places Andrews median through A and midpoint of BC', () => {
    const { median } = pitchfork({ t: 0, p: 0 }, { t: 2, p: 4 }, { t: 4, p: 2 }, 'andrews');
    expect(median[0]).toEqual({ t: 0, p: 0 });
    expect((median[1].p - median[0].p) / (median[1].t - median[0].t)).toBeCloseTo(1);
  });
  it('extends through both requested time edges and handles vertical inputs', () => {
    expect(extendLine({ t: 2, p: 4 }, { t: 4, p: 8 }, { t0: 0, t1: 6 }).map(p => p.t)).toEqual([0, 6]);
    expect(extendLine({ t: 2, p: 4 }, { t: 2, p: 8 }, { t0: 0, t1: 6 }).every(p => Number.isFinite(p.p))).toBe(true);
  });
  it('returns a zero width channel for collinear samples', () => {
    const pts: Point[] = [{ t: 0, p: 1 }, { t: 1, p: 3 }, { t: 2, p: 5 }];
    const result = regressionChannel(pts, 2);
    expect(result.upper.map(p => p.p)).toEqual(result.mid.map(p => p.p));
    expect(result.lower.map(p => p.p)).toEqual(result.mid.map(p => p.p));
  });
  it('computes fibExtension from C using A->B impulse and gannFanAngles with ms timestamps', () => {
    const a: Point = { t: 1_765_500_000_000, p: 100 };
    const b: Point = { t: 1_765_500_300_000, p: 150 };
    const c: Point = { t: 1_765_500_600_000, p: 120 };
    const ext = fibExtension(a, b, c, [0, 1, 1.618]);
    expect(ext[0].p).toBeCloseTo(120, 9);
    expect(ext[1].p).toBeCloseTo(170, 9);
    expect(ext[2].p).toBeCloseTo(200.9, 9);

    const angles = gannFanAngles(a, { t: b.t, p: 130 });
    expect(angles).toHaveLength(7);
    expect(angles.find(x => x.ratio === '2x1')?.to.p).toBeCloseTo(160, 9);
    expect(angles.every(x => x.to.t === b.t && Number.isFinite(x.to.p))).toBe(true);
  });

  it('computes gannBox 7x7 ratios and normalizes rectangle coordinates regardless of drag order', () => {
    const box = gannBox({ t: 1000, p: 200 }, { t: 500, p: 100 });
    expect(box.h.map(x => x.ratio)).toEqual([0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]);
    expect(box.v.map(x => x.ratio)).toEqual([0, 0.25, 0.382, 0.5, 0.618, 0.75, 1]);
    expect(box.h[0].p).toBe(100);
    expect(box.h[3].p).toBe(150);
    expect(box.h[6].p).toBe(200);
    expect(box.v[0].t).toBe(500);
    expect(box.v[6].t).toBe(1000);

    expect(normalizeRect({ x: 300, y: 250 }, { x: 120, y: 90 })).toEqual({
      x: 120,
      y: 90,
      w: 180,
      h: 160,
    });
  });
});
