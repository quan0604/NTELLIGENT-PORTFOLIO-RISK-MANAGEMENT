import { nf } from "../../design/format";
import { timeMsToX, xToTimeMs } from "../drawing/interaction";
import { renderDrawings } from "../drawing/renderers";
import type { ComputedPriceAction } from "../drawing/price-action";
import type { Drawing, Point, ToolId } from "../drawing/types";
import type { ComputedIndicators } from "../indicators";
import { formatReplayPickTag } from "../replay-model";
import type { RunResult } from "../script/run";
import {
  indexToX,
  mainPaneLayout,
  niceStep,
  priceRange,
  priceToY,
  TIME_AXIS_H,
  visibleRange,
  xToIndex,
  yToPrice,
  type Bar,
  type PriceRange,
  type VisibleRange,
} from "./scales";
import { clampTimePillX, formatCrosshairTime, resolveCrosshairTarget } from "./crosshair";

export type ChartType = "candle" | "line" | "area";

export interface DrawState {
  bars: readonly Bar[];
  width: number;
  height: number;
  barWidth: number;
  offset: number;
  priceRange?: PriceRange | null;
  chartType: ChartType;
  priceDigits: number;
  intervalMs: number;
  mouse: { x: number; y: number } | null;
  alerts?: readonly number[];
  indicators?: ComputedIndicators;
  scriptResult?: RunResult | null;
  scriptEntryLabel?: string | null;
  replayPicking?: boolean;
  drawings?: readonly Drawing[];
  pendingDrawing?: { tool: ToolId; points: Point[] } | null;
  selectedDrawingId?: string | null;
  priceAction?: ComputedPriceAction | null;
}

function readThemeColors() {
  const cs = typeof document !== "undefined" && typeof getComputedStyle === "function"
    ? getComputedStyle(document.documentElement)
    : null;
  const col = (name: string, fallback: string) => cs?.getPropertyValue(name).trim() || fallback;
  return {
    bg: col("--bg", "#090C11"),
    up: col("--up", "#2BC4A4"),
    dn: col("--dn", "#F0616A"),
    upBg: col("--up-bg", "rgba(43,196,164,.14)"),
    grid: col("--grid", "rgba(255,255,255,.05)"),
    mut: col("--mut", "#8B95A8"),
    tx: col("--tx", "#E8ECF3"),
    line: col("--line", "#222A37"),
    s3: col("--s3", "#1D2430"),
    acc: col("--acc", "#2BC4A4"),
    accInk: col("--acc-ink", "#041612"),
    warn: col("--warn", "#F5B84B"),
    mono: col("--mono", "monospace"),
  };
}

function roundRect(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  c.beginPath();
  c.moveTo(x + r, y);
  c.arcTo(x + w, y, x + w, y + h, r);
  c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r);
  c.arcTo(x, y, x + w, y, r);
  c.closePath();
}

function drawTag(
  c: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  bg: string,
  fg: string,
  mono: string,
) {
  c.font = `600 11px ${mono}`;
  const w = c.measureText(text).width + 12;
  c.fillStyle = bg;
  roundRect(c, x + 2, y - 9, w, 18, 4);
  c.fill();
  c.fillStyle = fg;
  c.textBaseline = "middle";
  c.fillText(text, x + 8, y + 0.5);
  c.font = `11px ${mono}`;
}

function drawTimePill(
  c: CanvasRenderingContext2D,
  centerX: number,
  plotWidth: number,
  axisTop: number,
  axisHeight: number,
  text: string,
  bg: string,
  border: string,
  fg: string,
  mono: string,
) {
  if (!text) return;
  c.font = `600 11px ${mono}`;
  const pillW = Math.ceil(c.measureText(text).width) + 16;
  const pillH = Math.min(20, Math.max(16, axisHeight - 4));
  const pillX = clampTimePillX(centerX, pillW, plotWidth);
  const pillY = axisTop + Math.round((axisHeight - pillH) / 2);
  c.fillStyle = bg;
  roundRect(c, pillX, pillY, pillW, pillH, 6);
  c.fill();
  c.strokeStyle = border;
  c.lineWidth = 1;
  roundRect(c, pillX + 0.5, pillY + 0.5, pillW - 1, pillH - 1, 6);
  c.stroke();
  c.fillStyle = fg;
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.fillText(text, pillX + pillW / 2, pillY + pillH / 2 + 0.5);
  c.textAlign = "left";
  c.textBaseline = "alphabetic";
  c.font = `11px ${mono}`;
}

export function drawChart(
  c: CanvasRenderingContext2D,
  state: DrawState,
): { vis: VisibleRange; hoverBar: Bar | null } {
  const { bars, width: w, height: h, barWidth, offset, chartType, priceDigits, intervalMs, mouse } = state;
  if (!w || !h) {
    return { vis: { pw: 0, end: 0, start: 0 }, hoverBar: null };
  }

  const colors = readThemeColors();
  const vis = visibleRange(bars.length, w, barWidth, offset);
  const indSubs = state.indicators?.subs ?? [];
  const subs = state.scriptResult?.sub ? [...indSubs, state.scriptResult.sub].slice(-2) : indSubs;
  const { pa, mh, sh } = mainPaneLayout(h, subs.length);
  const rg = state.priceRange ?? priceRange(bars, vis.start, vis.end);

  c.clearRect(0, 0, w, h);
  c.font = `11px ${colors.mono}`;

  const lo = Math.max(0, vis.start);
  const hiI = Math.min(bars.length, Math.ceil(vis.end));

  // 1. Lưới và trục giá + trục thời gian
  c.strokeStyle = colors.grid;
  c.lineWidth = 1;
  c.fillStyle = colors.mut;
  c.textBaseline = "middle";
  const stepP = Math.max(10 ** -priceDigits, niceStep((rg.hi - rg.lo) / 6));
  const firstP = Math.ceil(rg.lo / stepP) * stepP;
  for (let tick = 0; tick < 16; tick++) {
    const p = firstP + tick * stepP;
    if (p >= rg.hi) break;
    const y = Math.round(priceToY(p, rg, mh)) + 0.5;
    if (y > mh * 0.8) continue;
    c.beginPath();
    c.moveTo(0, y);
    c.lineTo(vis.pw, y);
    c.stroke();
    c.fillText(nf(p, priceDigits), vis.pw + 8, y);
  }

  c.textBaseline = "alphabetic";
  const every = Math.max(1, Math.round(90 / barWidth));
  const isDaily = intervalMs >= 86_400_000;
  for (let i = Math.ceil(vis.start / every) * every; i < vis.end; i += every) {
    const b = bars[i];
    if (!b) continue;
    const x = Math.round(indexToX(i, vis, barWidth)) + 0.5;
    c.beginPath();
    c.moveTo(x, 0);
    c.lineTo(x, pa);
    c.stroke();
    const dt = new Date(b.t);
    const label = isDaily
      ? dt.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", timeZone: "UTC" })
      : dt.toISOString().slice(11, 16);
    c.fillText(label, x - 16, h - 8);
  }

  c.strokeStyle = colors.line;
  c.beginPath();
  c.moveTo(vis.pw + 0.5, 0);
  c.lineTo(vis.pw + 0.5, h);
  c.moveTo(0, pa + 0.5);
  c.lineTo(w, pa + 0.5);
  c.stroke();

  if (bars.length === 0) {
    return { vis, hoverBar: null };
  }

  // 2. Khối lượng
  let vmax = 0;
  for (let i = lo; i < hiI; i++) vmax = Math.max(vmax, bars[i].v);
  const bw = Math.max(1, barWidth * 0.7);
  if (vmax > 0) {
    for (let i = lo; i < hiI; i++) {
      const b = bars[i];
      const x = indexToX(i, vis, barWidth);
      c.globalAlpha = 0.3;
      c.fillStyle = b.c >= b.o ? colors.up : colors.dn;
      const vh = (b.v / vmax) * mh * 0.15;
      c.fillRect(x - bw / 2, mh - vh, bw, vh);
      c.globalAlpha = 1;
    }
  }

  // 3. Nến / Đường / Vùng
  if (chartType === "candle") {
    for (let i = lo; i < hiI; i++) {
      const b = bars[i];
      const x = indexToX(i, vis, barWidth);
      const isUp = b.c >= b.o;
      c.fillStyle = isUp ? colors.up : colors.dn;
      c.strokeStyle = c.fillStyle;
      c.beginPath();
      c.moveTo(Math.round(x) + 0.5, priceToY(b.h, rg, mh));
      c.lineTo(Math.round(x) + 0.5, priceToY(b.l, rg, mh));
      c.stroke();
      const yo = priceToY(b.o, rg, mh);
      const yc = priceToY(b.c, rg, mh);
      c.fillRect(x - bw / 2, Math.min(yo, yc), bw, Math.max(1, Math.abs(yc - yo)));
    }
  } else {
    c.strokeStyle = colors.acc;
    c.lineWidth = 1.8;
    c.beginPath();
    let firstX = 0;
    let lastX = 0;
    let started = false;
    for (let i = lo; i < hiI; i++) {
      const b = bars[i];
      const x = indexToX(i, vis, barWidth);
      const y = priceToY(b.c, rg, mh);
      if (!started) {
        c.moveTo(x, y);
        firstX = x;
        started = true;
      } else {
        c.lineTo(x, y);
      }
      lastX = x;
    }
    c.stroke();
    c.lineWidth = 1;
    if (chartType === "area" && started) {
      c.lineTo(lastX, mh);
      c.lineTo(firstX, mh);
      c.closePath();
      c.fillStyle = colors.upBg;
      c.fill();
    }
  }

  // 4. Lớp chỉ báo trên biểu đồ và khung phụ (Task 42)
  const drawSeriesLine = (
    vals: readonly (number | null)[],
    color: string,
    lineWidth = 1.5,
    yf: (val: number) => number = (p) => priceToY(p, rg, mh),
  ) => {
    c.strokeStyle = color;
    c.lineWidth = lineWidth;
    c.beginPath();
    let pen = false;
    for (let i = lo; i < hiI; i++) {
      const val = vals[i];
      if (val === null || val === undefined || !Number.isFinite(val)) {
        pen = false;
        continue;
      }
      const x = indexToX(i, vis, barWidth);
      const y = yf(val);
      if (pen) c.lineTo(x, y);
      else c.moveTo(x, y);
      pen = true;
    }
    c.stroke();
    c.lineWidth = 1;
  };

  if (state.indicators) {
    for (const band of state.indicators.bands) {
      c.fillStyle = band.color;
      c.globalAlpha = 0.07;
      c.beginPath();
      let startedBand = false;
      for (let i = lo; i < hiI; i++) {
        const u = band.up[i];
        if (u === null || u === undefined || !Number.isFinite(u)) continue;
        const x = indexToX(i, vis, barWidth);
        if (!startedBand) {
          c.moveTo(x, priceToY(u, rg, mh));
          startedBand = true;
        } else {
          c.lineTo(x, priceToY(u, rg, mh));
        }
      }
      for (let i = hiI - 1; i >= lo; i--) {
        const l = band.lo[i];
        if (l === null || l === undefined || !Number.isFinite(l)) continue;
        c.lineTo(indexToX(i, vis, barWidth), priceToY(l, rg, mh));
      }
      if (startedBand) {
        c.closePath();
        c.fill();
      }
      c.globalAlpha = 1;
      drawSeriesLine(band.up, band.color, 1);
      drawSeriesLine(band.lo, band.color, 1);
      drawSeriesLine(band.mid, band.color, 1);
    }

    for (const overlay of state.indicators.over) {
      drawSeriesLine(overlay.vals, overlay.color, 1.6);
    }
  }

  if (state.scriptResult) {
    for (const overlay of state.scriptResult.over) {
      drawSeriesLine(overlay.vals, overlay.color, 2);
    }
    if (state.scriptResult.trades.length > 0 && lo < hiI) {
      const entryLabel = state.scriptEntryLabel || "Mua";
      c.font = `600 10.5px ${colors.mono}`;
      c.textAlign = "center";
      for (const trade of state.scriptResult.trades) {
        if (trade.ei >= lo && trade.ei < hiI) {
          const b = bars[trade.ei];
          if (b) {
            const x = indexToX(trade.ei, vis, barWidth);
            const y = priceToY(b.l, rg, mh) + 14;
            c.fillStyle = colors.up;
            c.beginPath();
            c.moveTo(x, y - 7);
            c.lineTo(x - 5, y + 2);
            c.lineTo(x + 5, y + 2);
            c.closePath();
            c.fill();
            c.fillText(entryLabel, x, y + 14);
          }
        }
        if (trade.xi !== null && !trade.open && trade.xi >= lo && trade.xi < hiI) {
          const b = bars[trade.xi];
          if (b) {
            const x = indexToX(trade.xi, vis, barWidth);
            const y = priceToY(b.h, rg, mh) - 14;
            c.fillStyle = colors.dn;
            c.beginPath();
            c.moveTo(x, y + 7);
            c.lineTo(x - 5, y - 2);
            c.lineTo(x + 5, y - 2);
            c.closePath();
            c.fill();
            c.fillText("Đóng", x, y - 8);
          }
        }
      }
      c.textAlign = "left";
      c.font = `11px ${colors.mono}`;
    }
  }

  // 5-6. Lệnh chiến lược & khung phụ
  subs.forEach((sp, k) => {
    const top = mh + k * sh;
    c.strokeStyle = colors.line;
    c.beginPath();
    c.moveTo(0, top + 0.5);
    c.lineTo(w, top + 0.5);
    c.stroke();

    let mn = sp.min;
    let mx = sp.max;
    if (mn === undefined || mx === undefined) {
      mn = Infinity;
      mx = -Infinity;
      for (const s of sp.series) {
        for (let i = lo; i < hiI; i++) {
          const q = s.vals[i];
          if (q !== null && q !== undefined && Number.isFinite(q)) {
            if (q < mn) mn = q;
            if (q > mx) mx = q;
          }
        }
      }
      if (sp.hist) {
        for (let i = lo; i < hiI; i++) {
          const q = sp.hist[i];
          if (q !== null && q !== undefined && Number.isFinite(q)) {
            if (q < mn) mn = q;
            if (q > mx) mx = q;
          }
        }
      }
      if (!Number.isFinite(mn) || !Number.isFinite(mx)) {
        mn = -1;
        mx = 1;
      } else {
        const pad = (mx - mn) * 0.12 || 1;
        mn -= pad;
        mx += pad;
      }
    }

    const span = mx - mn || 1;
    const yf = (q: number) => top + 6 + ((mx! - q) / span) * Math.max(4, sh - 12);

    if (sp.guides) {
      for (const g of sp.guides) {
        const y = Math.round(yf(g)) + 0.5;
        c.strokeStyle = colors.grid;
        c.setLineDash([3, 3]);
        c.beginPath();
        c.moveTo(0, y);
        c.lineTo(vis.pw, y);
        c.stroke();
        c.setLineDash([]);
        c.fillStyle = colors.mut;
        c.textBaseline = "middle";
        c.fillText(nf(g, 0), vis.pw + 8, y);
      }
    }

    if (sp.hist) {
      const z = yf(0);
      for (let i = lo; i < hiI; i++) {
        const q = sp.hist[i];
        if (q === null || q === undefined || !Number.isFinite(q)) continue;
        const x = indexToX(i, vis, barWidth);
        const yq = yf(q);
        c.fillStyle = q >= 0 ? colors.up : colors.dn;
        c.globalAlpha = 0.45;
        c.fillRect(x - bw / 2, Math.min(z, yq), bw, Math.abs(yq - z));
        c.globalAlpha = 1;
      }
    }

    for (const s of sp.series) {
      drawSeriesLine(s.vals, s.color, 1.5, yf);
    }

    const li = hiI - 1;
    c.fillStyle = colors.tx;
    c.textBaseline = "top";
    c.font = `600 11px ${colors.mono}`;
    let tx = 8;
    c.fillText(sp.name, tx, top + 6);
    tx += c.measureText(sp.name).width + 10;
    c.font = `11px ${colors.mono}`;
    for (const s of sp.series) {
      const q = li >= 0 ? s.vals[li] : null;
      if (q === null || q === undefined || !Number.isFinite(q)) continue;
      const t = nf(q, 2);
      c.fillStyle = s.color;
      c.fillText(t, tx, top + 6);
      tx += c.measureText(t).width + 8;
    }
    c.textBaseline = "alphabetic";
  });

  // 7. Cảnh báo giá trên biểu đồ (Task 41)
  if (state.alerts && state.alerts.length > 0) {
    for (const lv of state.alerts) {
      if (!Number.isFinite(lv)) continue;
      const y = Math.round(priceToY(lv, rg, mh)) + 0.5;
      if (y < 0 || y > mh) continue;
      c.setLineDash([4, 4]);
      c.strokeStyle = colors.warn;
      c.beginPath();
      c.moveTo(0, y);
      c.lineTo(vis.pw, y);
      c.stroke();
      c.setLineDash([]);
      drawTag(c, vis.pw, y, nf(lv, priceDigits), colors.warn, "#1A1206", colors.mono);
    }
  }

  // 7b. Lớp Price Action (Task 31)
  if (state.priceAction) {
    const paData = state.priceAction;
    c.font = `10px ${colors.mono}`;
    for (const gap of paData.gaps) {
      if (gap.startIndex < 0 || gap.startIndex >= bars.length) continue;
      const x0 = indexToX(Math.max(0, gap.startIndex - 2), vis, barWidth);
      const endIdx = gap.endIndex ?? bars.length - 1;
      const x1 = Math.min(vis.pw, indexToX(endIdx, vis, barWidth) + barWidth * 0.5);
      if (x1 < 0 || x0 > vis.pw) continue;
      const yTop = priceToY(gap.top, rg, mh);
      const yBot = priceToY(gap.bottom, rg, mh);
      if (yBot < 0 || yTop > mh) continue;
      c.fillStyle = gap.kind === "up" ? colors.up : colors.dn;
      c.globalAlpha = gap.filled ? 0.05 : 0.12;
      c.fillRect(Math.max(0, x0), yTop, Math.max(2, x1 - Math.max(0, x0)), Math.max(1, yBot - yTop));
      c.globalAlpha = 1;
      if (!gap.filled) {
        c.fillText(gap.kind === "up" ? "Vùng chênh lệch tăng" : "Vùng chênh lệch giảm", Math.max(4, x0 + 4), yTop + 10);
      }
    }
    for (const ob of paData.orderBlocks) {
      if (ob.index < 0 || ob.index >= bars.length) continue;
      const x0 = indexToX(ob.index, vis, barWidth);
      const x1 = Math.min(vis.pw, indexToX(bars.length - 1, vis, barWidth));
      if (x1 < 0 || x0 > vis.pw) continue;
      const yTop = priceToY(ob.top, rg, mh);
      const yBot = priceToY(ob.bottom, rg, mh);
      c.fillStyle = colors.acc;
      c.globalAlpha = 0.09;
      c.fillRect(Math.max(0, x0), yTop, Math.max(2, x1 - Math.max(0, x0)), Math.max(1, yBot - yTop));
      c.globalAlpha = 1;
      c.fillText("Khối lệnh", Math.max(4, x0 + 4), yTop + 10);
    }
    for (const lv of paData.liquidity) {
      const y = Math.round(priceToY(lv.price, rg, mh)) + 0.5;
      if (y < 0 || y > mh) continue;
      c.setLineDash([2, 4]);
      c.strokeStyle = colors.warn;
      c.beginPath();
      c.moveTo(0, y);
      c.lineTo(vis.pw, y);
      c.stroke();
      c.setLineDash([]);
      c.fillStyle = colors.warn;
      c.fillText(`Thanh khoản (${lv.touches})`, 6, y - 4);
    }
  }

  // 8. Nét vẽ (Task 28–30)
  if ((state.drawings && state.drawings.length > 0) || state.pendingDrawing) {
    renderDrawings(c, {
      drawings: state.drawings ?? [],
      pending: state.pendingDrawing ?? null,
      previewPoint:
        mouse && mouse.x < vis.pw && mouse.y < mh
          ? {
              t: xToTimeMs(mouse.x, bars, vis, barWidth, intervalMs),
              p: yToPrice(mouse.y, rg, mh),
            }
          : null,
      selectedId: state.selectedDrawingId ?? null,
      toCanvas: (pt) => ({
        x: timeMsToX(pt.t, bars, vis, barWidth, intervalMs),
        y: priceToY(pt.p, rg, mh),
      }),
      pw: vis.pw,
      ph: mh,
      priceDigits,
      bars,
      colors: {
        acc: colors.acc,
        accInk: colors.accInk,
        warn: colors.warn,
        mono: colors.mono,
      },
    });
  }

  // 9. Giá cuối
  const lb = bars[bars.length - 1];
  const ly = Math.round(priceToY(lb.c, rg, mh)) + 0.5;
  const lup = lb.c >= lb.o;
  c.setLineDash([2, 3]);
  c.strokeStyle = lup ? colors.up : colors.dn;
  c.beginPath();
  c.moveTo(0, ly);
  c.lineTo(vis.pw, ly);
  c.stroke();
  c.setLineDash([]);
  if (ly >= 9 && ly <= mh - 9) {
    drawTag(c, vis.pw, ly, nf(lb.c, priceDigits), lup ? colors.up : colors.dn, "#fff", colors.mono);
  }

  // 10. Replay: lớp phủ chọn điểm bắt đầu
  if (state.replayPicking && mouse && mouse.x < vis.pw) {
    c.fillStyle = colors.bg;
    c.globalAlpha = 0.55;
    c.fillRect(mouse.x, 0, vis.pw - mouse.x, pa);
    c.globalAlpha = 1;
    c.strokeStyle = colors.acc;
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(mouse.x + 0.5, 0);
    c.lineTo(mouse.x + 0.5, pa);
    c.stroke();
    c.lineWidth = 1;
    const pickIdx = Math.round(xToIndex(mouse.x, vis, barWidth));
    const pickBar = bars[pickIdx];
    if (pickBar) {
      drawTag(
        c,
        Math.max(0, Math.min(mouse.x + 4, vis.pw - 170)),
        pa - 14,
        formatReplayPickTag(pickBar.t),
        colors.acc,
        colors.accInk,
        colors.mono,
      );
    }
  }

  // 11. Chữ thập
  let hoverBar: Bar | null = lb;
  if (!state.replayPicking && mouse && mouse.x < vis.pw && mouse.y < pa) {
    const target = resolveCrosshairTarget(mouse.x, bars, vis, barWidth, intervalMs);
    const cx = mouse.x + 0.5;
    c.strokeStyle = colors.mut;
    c.setLineDash([3, 3]);
    c.beginPath();
    c.moveTo(cx, 0);
    c.lineTo(cx, pa);
    if (mouse.y < mh) {
      c.moveTo(0, mouse.y + 0.5);
      c.lineTo(vis.pw, mouse.y + 0.5);
    }
    c.stroke();
    c.setLineDash([]);
    if (mouse.y < mh) {
      drawTag(
        c,
        vis.pw,
        mouse.y,
        nf(yToPrice(mouse.y, rg, mh), priceDigits),
        colors.s3,
        colors.tx,
        colors.mono,
      );
    }
    if (target) {
      const label = formatCrosshairTime(target.timeMs, intervalMs);
      drawTimePill(c, target.snapX, vis.pw, pa, TIME_AXIS_H, label, colors.s3, colors.line, colors.tx, colors.mono);
      hoverBar = target.bar ?? lb;
    } else {
      const idx = Math.round(xToIndex(mouse.x, vis, barWidth));
      hoverBar = bars[idx] ?? lb;
    }
  }

  return { vis, hoverBar };
}
