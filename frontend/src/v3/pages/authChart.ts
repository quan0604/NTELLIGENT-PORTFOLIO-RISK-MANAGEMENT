import { REDUCE } from "../design/motion";

interface Candle {
  o: number;
  h: number;
  l: number;
  c: number;
}

function createRng(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function genCandles(p0: number, count: number, rnd: () => number): Candle[] {
  const list: Candle[] = [];
  let p = p0 * 0.985;
  for (let i = 0; i < count; i += 1) {
    const o = p;
    const drift = Math.sin(i / 23) * 0.0009 + Math.sin(i / 7) * 0.0004;
    p = o * (1 + drift + (rnd() - 0.5) * 0.0042);
    const h = Math.max(o, p) * (1 + rnd() * 0.0018);
    const l = Math.min(o, p) * (1 - rnd() * 0.0018);
    list.push({ o, h, l, c: p });
  }
  const k = p0 / list[list.length - 1].c;
  for (const bar of list) {
    bar.o *= k;
    bar.h *= k;
    bar.l *= k;
    bar.c *= k;
  }
  return list;
}

/** Vẽ biểu đồ nến nền ở màn Đăng nhập bám tham số prototype; trả hàm dọn dẹp. */
export function drawAuthChart(canvas: HTMLCanvasElement): () => void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return () => {};

  const rnd = createRng(20261212);
  const data = genCandles(100, 90, rnd);
  let t = 0;
  let width = 0;
  let height = 0;
  let rafId = 0;
  let disposed = false;

  const paint = () => {
    if (disposed || !document.body.contains(canvas)) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    if (rect.width !== width || rect.height !== height) {
      width = rect.width;
      height = rect.height;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    const w = width;
    const h = height;
    if (w <= 0 || h <= 0) return;

    ctx.clearRect(0, 0, w, h);
    let lo = Infinity;
    let hi = -Infinity;
    for (const bar of data) {
      if (bar.l < lo) lo = bar.l;
      if (bar.h > hi) hi = bar.h;
    }
    const span = hi - lo || 1;
    const bw = w / data.length;
    const styles = getComputedStyle(document.documentElement);
    const upColor = styles.getPropertyValue("--up").trim() || "#2bc48a";
    const dnColor = styles.getPropertyValue("--dn").trim() || "#f06560";
    const y = (price: number) => h - 20 - ((price - lo) / span) * (h - 60);

    data.forEach((bar, i) => {
      ctx.fillStyle = bar.c >= bar.o ? upColor : dnColor;
      ctx.globalAlpha = 0.15 + 0.55 * (i / data.length);
      const bodyTop = Math.min(y(bar.o), y(bar.c));
      const bodyHeight = Math.max(1, Math.abs(y(bar.o) - y(bar.c)));
      ctx.fillRect(i * bw + bw * 0.2, bodyTop, bw * 0.6, bodyHeight);
      ctx.fillRect(i * bw + bw * 0.5 - 0.5, y(bar.h), 1, y(bar.l) - y(bar.h));
    });
    ctx.globalAlpha = 1;
  };

  const frame = () => {
    if (disposed || !document.body.contains(canvas)) return;
    paint();
    t += 1;
    if (t % 40 === 0) {
      const last = data[data.length - 1];
      const nextClose = last.c * (1 + (rnd() - 0.48) * 0.01);
      data.push({
        o: last.c,
        c: nextClose,
        h: Math.max(last.c, nextClose) * 1.002,
        l: Math.min(last.c, nextClose) * 0.998,
      });
      data.shift();
    }
    rafId = window.requestAnimationFrame(frame);
  };

  const onResize = () => paint();
  window.addEventListener("resize", onResize);

  if (REDUCE()) {
    paint();
  } else {
    frame();
  }

  return () => {
    disposed = true;
    if (rafId) window.cancelAnimationFrame(rafId);
    window.removeEventListener("resize", onResize);
  };
}
