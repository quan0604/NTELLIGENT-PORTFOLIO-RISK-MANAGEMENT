import { DrawingInteraction, timeMsToX, xToTimeMs } from "../drawing/interaction";
import { computePriceAction, type ComputedPriceAction, type PriceActionConfig } from "../drawing/price-action";
import type { Drawing, Point, ToolId } from "../drawing/types";
import { computeInds, MAX_SUBPANES, type ActiveIndicator, type ComputedIndicators } from "../indicators";
import { clampReplayStartIndex } from "../replay-model";
import type { CompiledProgram } from "../script/compile";
import { runScript, type RunResult } from "../script/run";
import { drawChart, type ChartType } from "./draw";
import {
  clampOffset,
  DEFAULT_BW,
  mainPaneLayout,
  MAX_BW,
  MIN_BW,
  offsetForAnchor,
  PRICE_AXIS_W,
  PRICE_LERP,
  priceRange,
  priceToY,
  scalePriceRange,
  translatePriceRange,
  visibleRange,
  wheelZoomFactor,
  xToIndex,
  yToPrice,
  ZOOM_LERP,
  type Bar,
  type PriceRange,
} from "./scales";

export interface ChartEngineOptions {
  symbol: string;
  sourceLabel: string;
  priceDigits: number;
  intervalMs: number;
  timeZone?: string;
  onHover?: (bar: Bar | null) => void;
  onContextMenu?: (x: number, y: number, price: number | null, onAxis: boolean) => void;
  onPickReplay?: (index: number) => void;
  onDrawingsChange?: (drawings: Drawing[]) => void;
  onRequestTextNote?: (pt: Point, x: number, y: number) => void;
  onDrawingStateChange?: (state: {
    tool?: ToolId | null;
    selectedId: string | null;
    selectedLocked: boolean;
    allHidden: boolean;
  }) => void;
}

function prefersReducedMotion(): boolean {
  return typeof window !== "undefined"
    && typeof window.matchMedia === "function"
    && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export class ChartEngine {
  private readonly cv: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D | null;
  private readonly parent: HTMLElement | null;
  private opts: ChartEngineOptions;

  private data: Bar[] = [];
  private chartType: ChartType = "candle";
  private bw = DEFAULT_BW;
  private bwT = DEFAULT_BW;
  private off = 0;
  private zx: number | null = null;
  private priceT: number | null = null;
  private manualRange: PriceRange | null = null;
  private priceReferenceSpan: number | null = null;
  private mouse: { x: number; y: number } | null = null;
  private drag: { kind: "pan" | "scale"; lx: number; ly: number } | null = null;
  private activePointer: number | null = null;
  private readonly touchPointers = new Map<number, { x: number; y: number }>();
  private pinch: { dist: number; midX: number; midY: number; bw: number } | null = null;
  private lastTap: { time: number; x: number; y: number } | null = null;
  private raf = 0;
  private w = 0;
  private h = 0;
  private destroyed = false;

  // Hook cho các task sau (Task 41-46)
  private alerts: number[] = [];
  private indicators: ActiveIndicator[] = [];
  private computedIndicators: ComputedIndicators = { over: [], bands: [], subs: [] };
  private script: CompiledProgram | null = null;
  private scriptResult: RunResult | null = null;
  private priceActionConfig: PriceActionConfig = { fvg: false, orderBlock: false, liquidity: false };
  private computedPriceAction: ComputedPriceAction | null = null;
  private readonly drawingInteraction = new DrawingInteraction();
  private saved: Bar[] | null = null;
  private rpIdx: number | null = null;
  private rpTarget: Bar | null = null;
  private picking = false;

  private readonly ro: ResizeObserver | null;

  constructor(canvas: HTMLCanvasElement, opts: ChartEngineOptions) {
    this.cv = canvas;
    this.ctx = canvas.getContext("2d");
    this.parent = canvas.parentElement;
    this.opts = { ...opts };

    const target = this.parent ?? this.cv;
    this.ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => this.size()) : null;
    this.ro?.observe(target);

    target.addEventListener("wheel", this.onWheel as EventListener, { passive: false });
    target.addEventListener("pointerdown", this.onPointerDown as EventListener);
    target.addEventListener("pointermove", this.onPointerMove as EventListener);
    target.addEventListener("pointerup", this.onPointerUp as EventListener);
    target.addEventListener("pointercancel", this.onPointerCancel as EventListener);
    target.addEventListener("lostpointercapture", this.onPointerCancel as EventListener);
    target.addEventListener("pointerleave", this.onPointerLeave as EventListener);
    target.addEventListener("dblclick", this.onDoubleClick as EventListener);
    target.addEventListener("contextmenu", this.onContextMenu as EventListener);
    this.cv.addEventListener("keydown", this.onKeyDown as EventListener);
    this.drawingInteraction.setOnChange((nextDrawings) => {
      this.opts.onDrawingsChange?.(nextDrawings);
      this.emitDrawingState();
    });
    this.drawingInteraction.setOnRequestTextNote((pt, x, y) => {
      const disp = this.toDisplayPoint(x, y);
      this.opts.onRequestTextNote?.(pt, disp.x, disp.y);
    });

    this.size();
  }

  private emitDrawingState(includeTool = true): void {
    const selectedId = this.drawingInteraction.getSelectedId();
    const selected = selectedId
      ? this.drawingInteraction.getDrawings().find((d) => d.id === selectedId) ?? null
      : null;
    this.opts.onDrawingStateChange?.({
      ...(includeTool ? { tool: this.drawingInteraction.getTool() } : {}),
      selectedId,
      selectedLocked: Boolean(selected?.locked),
      allHidden: this.drawingInteraction.areAllHidden(),
    });
  }

  private drawingConverters(): {
    vis: ReturnType<typeof visibleRange>;
    mh: number;
    toPoint: (cx: number, cy: number) => Point;
    toCanvas: (pt: Point) => { x: number; y: number };
  } | null {
    if (this.data.length === 0 || !this.w || !this.h) return null;
    const vis = visibleRange(this.data.length, this.w, this.bw, this.off);
    const { mh } = mainPaneLayout(this.h, this.subCount());
    const rg = this.rangeFor(vis);
    return {
      vis,
      mh,
      toPoint: (cx, cy) => ({
        t: xToTimeMs(cx, this.data, vis, this.bw, this.opts.intervalMs),
        p: yToPrice(Math.max(0, Math.min(mh, cy)), rg, mh),
      }),
      toCanvas: (pt) => ({
        x: timeMsToX(pt.t, this.data, vis, this.bw, this.opts.intervalMs),
        y: priceToY(pt.p, rg, mh),
      }),
    };
  }

  setBars(bars: readonly Bar[]): void {
    this.saved = null;
    this.rpIdx = null;
    this.rpTarget = null;
    this.picking = false;
    this.data = bars.map((b) => ({ ...b }));
    this.priceT = null;
    this.manualRange = null;
    this.priceReferenceSpan = null;
    this.off = clampOffset(this.off, this.data.length);
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
    this.syncPriceAction();
    this.draw();
  }

  private hasActivePriceAction(): boolean {
    return this.priceActionConfig.fvg || this.priceActionConfig.orderBlock || this.priceActionConfig.liquidity;
  }

  private syncPriceAction(): void {
    this.computedPriceAction = this.hasActivePriceAction()
      ? computePriceAction(this.data, this.priceActionConfig)
      : null;
  }

  setPriceActionConfig(config: PriceActionConfig): void {
    this.priceActionConfig = { ...config };
    this.syncPriceAction();
    this.draw();
  }

  applyBar(bar: Bar): void {
    // Trong lúc Replay, bỏ qua cập nhật giá trực tiếp để không trộn vào chuỗi replay.
    if (this.saved !== null) return;
    const last = this.data[this.data.length - 1];
    if (!last) {
      this.data = [{ ...bar }];
      this.draw();
      return;
    }
    if (bar.t < last.t) {
      return;
    }
    if (bar.t > last.t) {
      if (this.priceT !== null) {
        last.c = this.priceT;
        last.h = Math.max(last.h, last.c);
        last.l = Math.min(last.l, last.c);
        this.priceT = null;
      }
      // A positive offset means the reader is viewing history. Keep the same
      // right-edge candle when the series grows.
      if (this.off > 0) this.off += 1;
      this.data.push({ ...bar });
      this.off = clampOffset(this.off, this.data.length);
    } else {
      last.o = bar.o;
      last.h = bar.h;
      last.l = bar.l;
      // Giữ giá đóng đang tween trong biên [low, high] mới để loop() không làm phình lại high/low vừa thu hẹp.
      last.c = Math.min(last.h, Math.max(last.l, last.c));
      last.v = bar.v;
    }
    if (prefersReducedMotion()) {
      const cur = this.data[this.data.length - 1];
      cur.c = bar.c;
      cur.h = Math.max(cur.h, bar.c);
      cur.l = Math.min(cur.l, bar.c);
      this.priceT = null;
      this.computedIndicators = computeInds(this.data, this.indicators);
      this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
      this.syncPriceAction();
      this.draw();
    } else {
      this.priceT = bar.c;
      this.computedIndicators = computeInds(this.data, this.indicators);
      this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
      this.syncPriceAction();
      this.loop();
    }
  }

  setChartType(type: ChartType): void {
    this.chartType = type;
    this.draw();
  }

  setMeta(next: Partial<ChartEngineOptions>): void {
    this.opts = { ...this.opts, ...next };
    this.draw();
  }

  setAlerts(list: readonly number[]): void {
    this.alerts = list.filter((v) => Number.isFinite(v));
    this.draw();
  }

  private subCount(): number {
    const rawCount = this.computedIndicators.subs.length + (this.scriptResult?.sub ? 1 : 0);
    return Math.min(MAX_SUBPANES, rawCount);
  }

  priceAt(y: number): number | null {
    if (this.data.length === 0 || !this.w || !this.h) return null;
    const vis = visibleRange(this.data.length, this.w, this.bw, this.off);
    const { mh } = mainPaneLayout(this.h, this.subCount());
    const clampedY = Math.max(0, Math.min(mh, y));
    const rg = this.rangeFor(vis);
    return yToPrice(clampedY, rg, mh);
  }

  private rangeFor(vis: ReturnType<typeof visibleRange>): PriceRange {
    return this.manualRange ?? priceRange(this.data, vis.start, vis.end);
  }

  private currentRange(): PriceRange {
    return this.rangeFor(visibleRange(this.data.length, this.w, this.bw, this.off));
  }

  resetPriceScale(): void {
    this.manualRange = null;
    this.priceReferenceSpan = null;
    this.draw();
  }

  getCursorPrice(): number | null {
    if (!this.mouse || !this.w || !this.h) return null;
    const { mh } = mainPaneLayout(this.h, this.subCount());
    if (this.mouse.x < 0 || this.mouse.x > this.w || this.mouse.y < 0 || this.mouse.y > mh) {
      return null;
    }
    return this.priceAt(this.mouse.y);
  }

  setIndicators(list: readonly ActiveIndicator[]): void {
    this.indicators = list.map((item) => ({ ...item }));
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.draw();
  }

  setScript(program: CompiledProgram | null): void {
    this.script = program;
    this.scriptResult = program && this.data.length > 0 ? runScript(this.data, program) : null;
    this.draw();
  }

  setDrawings(list: readonly Drawing[]): void {
    this.drawingInteraction.setDrawings(list);
    // A data refresh must not overwrite a tool selection still waiting for the React effect.
    this.emitDrawingState(false);
    this.draw();
  }

  setDrawingTool(tool: ToolId | null): void {
    this.drawingInteraction.setTool(tool);
    this.emitDrawingState();
    this.draw();
  }

  deleteSelectedDrawing(): boolean {
    const changed = this.drawingInteraction.deleteSelected();
    if (changed) {
      this.emitDrawingState();
      this.draw();
    }
    return changed;
  }

  toggleLockSelectedDrawing(): boolean {
    const changed = this.drawingInteraction.toggleLockSelected();
    if (changed) {
      this.emitDrawingState();
      this.draw();
    }
    return changed;
  }

  toggleHiddenAllDrawings(): boolean {
    const changed = this.drawingInteraction.toggleHiddenAll();
    if (changed) {
      this.emitDrawingState();
      this.draw();
    }
    return changed;
  }

  handleDrawingEscape(): boolean {
    const handled = this.drawingInteraction.handleEscape();
    if (handled) {
      this.emitDrawingState();
      this.draw();
    }
    return handled;
  }

  commitTextNote(pt: Point, text: string): boolean {
    const saved = this.drawingInteraction.commitTextNote(pt, text);
    this.emitDrawingState();
    this.draw();
    return saved;
  }

  resetView(): void {
    this.bw = DEFAULT_BW;
    this.bwT = DEFAULT_BW;
    this.off = 0;
    this.zx = null;
    this.manualRange = null;
    this.priceReferenceSpan = null;
    this.draw();
  }

  zoomBy(factor: number): void {
    if (!Number.isFinite(factor) || factor <= 0) return;
    if (this.w > 0) {
      this.zx = Math.max(1, this.w - PRICE_AXIS_W) / 2;
    } else {
      this.zx = null;
    }
    this.bwT = Math.max(MIN_BW, Math.min(MAX_BW, this.bwT * factor));
    if (prefersReducedMotion()) {
      this.setWidth(this.bwT);
      this.draw();
    } else {
      this.loop();
    }
  }

  scrollToLatest(): void {
    this.off = 0;
    this.zx = null;
    this.manualRange = null;
    this.priceReferenceSpan = null;
    this.draw();
  }

  getBars(): readonly Bar[] {
    return this.data;
  }

  getScriptResult(): RunResult | null {
    return this.scriptResult;
  }

  isPickingReplay(): boolean {
    return this.picking;
  }

  isReplaying(): boolean {
    return this.saved !== null;
  }

  startPick(): void {
    this.picking = true;
    this.draw();
  }

  cancelPick(): void {
    if (!this.picking) return;
    this.picking = false;
    this.draw();
  }

  startReplay(index: number): boolean {
    const sourceBars = this.saved ?? this.data;
    const clamped = clampReplayStartIndex(index, sourceBars.length);
    if (clamped === null) return false;
    this.saved = sourceBars.map((b) => ({ ...b }));
    this.rpIdx = clamped;
    this.rpTarget = null;
    this.priceT = null;
    this.picking = false;
    this.off = 0;
    this.data = this.saved.slice(0, clamped + 1).map((b) => ({ ...b }));
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
    this.syncPriceAction();
    this.draw();
    return true;
  }

  step(): "stepped" | "ended" | "inactive" {
    if (!this.saved) return "inactive";
    if (this.rpTarget && this.data.length > 0) {
      Object.assign(this.data[this.data.length - 1], this.rpTarget);
      this.rpTarget = null;
    }
    const n = this.data.length;
    if (n >= this.saved.length) {
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
    this.syncPriceAction();
    this.draw();
    return "ended";
  }
  const b = this.saved[n];
  if (prefersReducedMotion()) {
    this.data.push({ ...b });
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
    this.syncPriceAction();
    this.draw();
    return "stepped";
  }
  this.data.push({ ...b, c: b.o, h: b.o, l: b.o });
  this.rpTarget = { ...b };
  this.computedIndicators = computeInds(this.data, this.indicators);
  this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
  this.syncPriceAction();
  this.loop();
    return "stepped";
  }

  back(): boolean {
    if (!this.saved || this.rpIdx === null) return false;
    this.rpTarget = null;
    this.data = this.saved.slice(0, this.rpIdx + 1).map((b) => ({ ...b }));
    this.off = 0;
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
    this.syncPriceAction();
    this.draw();
    return true;
  }

  exitReplay(freshBars?: readonly Bar[]): boolean {
    const hadReplay = this.saved !== null || this.picking;
    if (freshBars) {
      this.data = freshBars.map((b) => ({ ...b }));
    } else if (this.saved) {
      this.data = this.saved.map((b) => ({ ...b }));
    }
    this.saved = null;
    this.rpIdx = null;
    this.rpTarget = null;
    this.picking = false;
    this.off = 0;
    this.computedIndicators = computeInds(this.data, this.indicators);
    this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
    this.syncPriceAction();
    this.draw();
    return hadReplay;
  }

  getViewState(): { offset: number; barWidth: number; barWidthTarget: number } {
    return { offset: this.off, barWidth: this.bw, barWidthTarget: this.bwT };
  }

  handleKey(key: string): boolean {
    if (key === "ArrowLeft") {
      this.off = clampOffset(this.off + 4, this.data.length);
      this.draw();
      return true;
    }
    if (key === "ArrowRight") {
      this.off = clampOffset(this.off - 4, this.data.length);
      this.draw();
      return true;
    }
    if (key === "+" || key === "=") {
      this.zx = null;
      this.bwT = Math.max(MIN_BW, Math.min(MAX_BW, this.bwT * 1.15));
      if (prefersReducedMotion()) {
        this.bw = this.bwT;
        this.draw();
      } else {
        this.loop();
      }
      return true;
    }
    if (key === "-" || key === "_") {
      this.zx = null;
      this.bwT = Math.max(MIN_BW, Math.min(MAX_BW, this.bwT * 0.87));
      if (prefersReducedMotion()) {
        this.bw = this.bwT;
        this.draw();
      } else {
        this.loop();
      }
      return true;
    }
    return false;
  }

  draw(): void {
    if (this.destroyed || !this.ctx || !this.w || !this.h) return;
    const { hoverBar } = drawChart(this.ctx, {
      bars: this.data,
      width: this.w,
      height: this.h,
      barWidth: this.bw,
      offset: this.off,
      priceRange: this.manualRange,
      chartType: this.chartType,
      priceDigits: this.opts.priceDigits,
      intervalMs: this.opts.intervalMs,
      timeZone: this.opts.timeZone,
      mouse: this.mouse,
      alerts: this.alerts,
      indicators: this.computedIndicators,
      scriptResult: this.scriptResult,
      scriptEntryLabel: this.script?.entryLabel ?? null,
      replayPicking: this.picking,
      drawings: this.drawingInteraction.getDrawings(),
      pendingDrawing: this.drawingInteraction.getPending(),
      selectedDrawingId: this.drawingInteraction.getSelectedId(),
      priceAction: this.computedPriceAction,
    });
    this.opts.onHover?.(hoverBar);
  }

  size(): void {
    if (this.destroyed || !this.ctx) return;
    const el = this.parent ?? this.cv;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    if (this.mouse && this.w > 0 && this.h > 0) {
      this.mouse = {
        x: (this.mouse.x * r.width) / this.w,
        y: (this.mouse.y * r.height) / this.h,
      };
    }
    const dpr = (typeof window !== "undefined" ? window.devicePixelRatio : 1) || 1;
    this.w = r.width;
    this.h = r.height;
    this.cv.width = r.width * dpr;
    this.cv.height = r.height * dpr;
    this.cv.style.width = `${r.width}px`;
    this.cv.style.height = `${r.height}px`;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.draw();
  }

  destroy(): void {
    this.destroyed = true;
    if (this.raf) {
      cancelAnimationFrame(this.raf);
      this.raf = 0;
    }
    this.ro?.disconnect();
    const target = this.parent ?? this.cv;
    target.removeEventListener("wheel", this.onWheel as EventListener);
    target.removeEventListener("pointerdown", this.onPointerDown as EventListener);
    target.removeEventListener("pointermove", this.onPointerMove as EventListener);
    target.removeEventListener("pointerup", this.onPointerUp as EventListener);
    target.removeEventListener("pointercancel", this.onPointerCancel as EventListener);
    target.removeEventListener("lostpointercapture", this.onPointerCancel as EventListener);
    target.removeEventListener("pointerleave", this.onPointerLeave as EventListener);
    target.removeEventListener("dblclick", this.onDoubleClick as EventListener);
    target.removeEventListener("contextmenu", this.onContextMenu as EventListener);
    this.cv.removeEventListener("keydown", this.onKeyDown as EventListener);
    this.touchPointers.clear();
    this.pinch = null;
    this.lastTap = null;
    this.finishPointer();
    void this.alerts;
    void this.indicators;
    void this.script;
  }

  private loop(): void {
    if (this.raf || this.destroyed) return;
    const step = () => {
      this.raf = 0;
      if (this.destroyed) return;
      let more = false;
      if (Math.abs(this.bwT - this.bw) > 0.01) {
        this.setWidth(this.bw + (this.bwT - this.bw) * ZOOM_LERP);
        more = true;
      } else {
        this.setWidth(this.bwT);
      }

      if (this.priceT !== null && this.data.length > 0) {
        const last = this.data[this.data.length - 1];
        const d = this.priceT - last.c;
        if (Math.abs(d) > Math.abs(this.priceT) * 1e-7) {
          last.c += d * PRICE_LERP;
          last.h = Math.max(last.h, last.c);
          last.l = Math.min(last.l, last.c);
          more = true;
        } else {
          last.c = this.priceT;
          this.priceT = null;
        }
        this.computedIndicators = computeInds(this.data, this.indicators);
        this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
      }

      if (this.rpTarget && this.data.length > 0) {
        const last = this.data[this.data.length - 1];
        const d = this.rpTarget.c - last.c;
        if (Math.abs(d) > Math.abs(this.rpTarget.c) * 1e-6) {
          last.c += d * PRICE_LERP;
          last.h = Math.max(last.h, last.c);
          last.l = Math.min(last.l, last.c);
          more = true;
        } else {
          Object.assign(last, this.rpTarget);
          this.rpTarget = null;
        }
        this.computedIndicators = computeInds(this.data, this.indicators);
        this.scriptResult = this.script && this.data.length > 0 ? runScript(this.data, this.script) : null;
      }

      this.draw();
      if (more && !this.destroyed) {
        this.raf = requestAnimationFrame(step);
      }
    };
    this.raf = requestAnimationFrame(step);
  }

  private setWidth(width: number): void {
    if (width === this.bw) return;
    const vis = visibleRange(this.data.length, this.w, this.bw, this.off);
    const index = this.zx !== null ? xToIndex(this.zx, vis, this.bw) : null;
    this.bw = width;
    if (index !== null && this.zx !== null) {
      this.off = offsetForAnchor(this.data.length, index, this.zx, vis.pw, this.bw);
    }
  }

  private toEnginePoint(clientX: number, clientY: number): { x: number; y: number } {
    const r = this.cv.getBoundingClientRect();
    const lx = clientX - r.left;
    const ly = clientY - r.top;
    const sx = r.width > 0 && this.w > 0 ? this.w / r.width : 1;
    const sy = r.height > 0 && this.h > 0 ? this.h / r.height : 1;
    return { x: lx * sx, y: ly * sy };
  }

  private toDisplayPoint(x: number, y: number): { x: number; y: number } {
    const r = this.cv.getBoundingClientRect();
    const sx = r.width > 0 && this.w > 0 ? r.width / this.w : 1;
    const sy = r.height > 0 && this.h > 0 ? r.height / this.h : 1;
    return { x: x * sx, y: y * sy };
  }

  private readonly onWheel = (e: WheelEvent) => {
    if (e.target !== this.cv) return;
    e.preventDefault();
    const factor = wheelZoomFactor(e.deltaY, e.deltaMode, this.h);
    if (factor === 1) return;
    const { x: mx } = this.toEnginePoint(e.clientX, e.clientY);
    this.zx = Math.max(0, Math.min(mx, Math.max(1, this.w - PRICE_AXIS_W)));
    this.bwT = Math.max(MIN_BW, Math.min(MAX_BW, this.bwT * factor));
    if (prefersReducedMotion()) {
      this.setWidth(this.bwT);
      this.draw();
    } else {
      this.loop();
    }
  };

  private capturePointer(id: number): void {
    this.activePointer = id;
    try { this.cv.setPointerCapture?.(id); } catch { /* Pointer may already be released. */ }
  }

  private finishPointer(): void {
    const id = this.activePointer;
    this.activePointer = null;
    this.drag = null;
    const target = this.parent ?? this.cv;
    target.style.cursor = "";
    if (id !== null && this.cv.hasPointerCapture?.(id)) this.cv.releasePointerCapture(id);
    if (this.drawingInteraction.handlePointerUp() && !this.destroyed) this.emitDrawingState();
  }

  private readonly onPointerDown = (e: PointerEvent) => {
    if (e.button !== 0 || e.target !== this.cv) return;
    if (e.pointerType === "touch") {
      this.touchPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this.touchPointers.size === 2) {
        const [p1, p2] = Array.from(this.touchPointers.values());
        const e1 = this.toEnginePoint(p1.x, p1.y);
        const e2 = this.toEnginePoint(p2.x, p2.y);
        const dist = Math.max(1, Math.hypot(e2.x - e1.x, e2.y - e1.y));
        const midX = (e1.x + e2.x) / 2;
        const midY = (e1.y + e2.y) / 2;
        this.drag = null;
        this.activePointer = null;
        this.lastTap = null;
        this.pinch = { dist, midX, midY, bw: this.bw };
        try { this.cv.setPointerCapture?.(e.pointerId); } catch { /* Pointer may already be released. */ }
        return;
      }
      if (this.touchPointers.size > 2) return;
      if (!this.picking && !this.drawingInteraction.getTool()) {
        const { x: tx, y: ty } = this.toEnginePoint(e.clientX, e.clientY);
        const now = Date.now();
        if (this.lastTap && now - this.lastTap.time < 300 && Math.hypot(tx - this.lastTap.x, ty - this.lastTap.y) < 24) {
          this.lastTap = null;
          this.touchPointers.delete(e.pointerId);
          this.resetView();
          return;
        }
        this.lastTap = { time: now, x: tx, y: ty };
      } else {
        this.lastTap = null;
      }
    }
    if (this.activePointer !== null) return;
    const { x: mx, y: my } = this.toEnginePoint(e.clientX, e.clientY);
    if (this.picking) {
      if (mx >= this.w - PRICE_AXIS_W) return;
      const vis = visibleRange(this.data.length, this.w, this.bw, this.off);
      const idx = Math.round(xToIndex(mx, vis, this.bw));
      this.opts.onPickReplay?.(idx);
      return;
    }
    if (mx >= this.w - PRICE_AXIS_W && !this.drawingInteraction.getTool() && this.data.length > 0) {
      this.capturePointer(e.pointerId);
      this.drag = { kind: "scale", lx: mx, ly: my };
      (this.parent ?? this.cv).style.cursor = "ns-resize";
      return;
    }
    const conv = this.drawingConverters();
    if (conv) {
      const res = this.drawingInteraction.handlePointerDown(
        mx,
        my,
        conv.toPoint,
        conv.toCanvas,
        { pw: conv.vis.pw, ph: conv.mh, bars: this.data },
      );
      if (res === "consumed") {
        this.capturePointer(e.pointerId);
        this.emitDrawingState();
        this.draw();
        return;
      }
      this.emitDrawingState();
    }
    this.drag = { kind: "pan", lx: e.clientX, ly: e.clientY };
    const target = this.parent ?? this.cv;
    this.capturePointer(e.pointerId);
    target.style.cursor = "grabbing";
  };

  private readonly onPointerMove = (e: PointerEvent) => {
    if (e.pointerType === "touch" && this.touchPointers.has(e.pointerId)) {
      this.touchPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this.pinch && this.touchPointers.size >= 2) {
        const [p1, p2] = Array.from(this.touchPointers.values());
        const e1 = this.toEnginePoint(p1.x, p1.y);
        const e2 = this.toEnginePoint(p2.x, p2.y);
        const dist = Math.max(1, Math.hypot(e2.x - e1.x, e2.y - e1.y));
        const midX = (e1.x + e2.x) / 2;
        const pw = Math.max(1, this.w - PRICE_AXIS_W);
        this.zx = Math.max(0, Math.min(midX, pw));
        const nextBw = Math.max(MIN_BW, Math.min(MAX_BW, this.pinch.bw * (dist / this.pinch.dist)));
        this.bwT = nextBw;
        this.setWidth(nextBw);
        this.draw();
        return;
      }
    }
    if (this.activePointer !== null && e.pointerId !== undefined && e.pointerId !== this.activePointer) return;
    const { x: mx, y: my } = this.toEnginePoint(e.clientX, e.clientY);
    this.mouse = { x: mx, y: my };
    const conv = this.drawingConverters();
    if (conv && this.drawingInteraction.handlePointerMove(mx, my, conv.toPoint)) {
      this.draw();
      return;
    }
    if (this.drag) {
      const r = this.cv.getBoundingClientRect();
      const sx = r.width > 0 && this.w > 0 ? this.w / r.width : 1;
      const sy = r.height > 0 && this.h > 0 ? this.h / r.height : 1;
      const dx = (e.clientX - this.drag.lx) * sx;
      const dy = (e.clientY - this.drag.ly) * sy;
      this.drag.lx = e.clientX;
      this.drag.ly = e.clientY;
      const { mh } = mainPaneLayout(this.h, this.subCount());
      if (this.drag.kind === "scale" && dy !== 0) {
        const range = this.currentRange();
        this.priceReferenceSpan ??= range.hi - range.lo;
        this.manualRange = scalePriceRange(range, (range.lo + range.hi) / 2,
          Math.exp(Math.max(-100, Math.min(100, dy)) * 0.008), this.priceReferenceSpan);
      } else if (this.drag.kind === "pan") {
        const range = dy !== 0 ? this.currentRange() : null;
        this.off = clampOffset(this.off + dx / this.bw, this.data.length);
        if (range && this.data.length > 0) {
          this.priceReferenceSpan ??= range.hi - range.lo;
          this.manualRange = translatePriceRange(range, dy, mh, this.priceReferenceSpan * 10);
        }
      }
    } else if (this.activePointer === null) {
      (this.parent ?? this.cv).style.cursor =
        !this.picking && !this.drawingInteraction.getTool() && mx >= this.w - PRICE_AXIS_W
          ? "ns-resize" : "";
    }
    this.draw();
  };

  private readonly onPointerUp = (e: PointerEvent) => {
    if (e.pointerType === "touch") {
      this.touchPointers.delete(e.pointerId);
      if (this.pinch) {
        if (this.touchPointers.size < 2) {
          this.pinch = null;
          if (this.touchPointers.size === 1) {
            const [remId, remPos] = this.touchPointers.entries().next().value as [number, { x: number; y: number }];
            this.activePointer = remId;
            this.drag = { kind: "pan", lx: remPos.x, ly: remPos.y };
          } else {
            this.finishPointer();
          }
          this.draw();
        }
        return;
      }
    }
    if (e.pointerId !== undefined && e.pointerId !== this.activePointer) return;
    this.finishPointer();
    this.draw();
  };

  private readonly onPointerCancel = (e: PointerEvent) => {
    if (e.pointerType === "touch") {
      this.touchPointers.delete(e.pointerId);
      if (this.pinch && this.touchPointers.size < 2) {
        this.pinch = null;
        if (this.touchPointers.size === 1) {
          const [remId, remPos] = this.touchPointers.entries().next().value as [number, { x: number; y: number }];
          this.activePointer = remId;
          this.drag = { kind: "pan", lx: remPos.x, ly: remPos.y };
        } else {
          this.finishPointer();
        }
        this.draw();
        return;
      }
    }
    if (e.pointerId !== undefined && e.pointerId !== this.activePointer) return;
    this.finishPointer();
    this.mouse = null;
    this.draw();
  };

  private readonly onDoubleClick = (e: MouseEvent) => {
    if (e.target !== this.cv || this.picking || this.drawingInteraction.getTool()) return;
    const { x } = this.toEnginePoint(e.clientX, e.clientY);
    if (x >= this.w - PRICE_AXIS_W) {
      e.preventDefault();
      this.resetPriceScale();
    }
  };

  private readonly onPointerLeave = () => {
    this.mouse = null;
    if (this.activePointer === null) (this.parent ?? this.cv).style.cursor = "";
    this.draw();
  };

  private readonly onContextMenu = (e: MouseEvent) => {
    e.preventDefault();
    const { x: mx, y: my } = this.toEnginePoint(e.clientX, e.clientY);
    this.opts.onContextMenu?.(e.clientX, e.clientY, this.priceAt(my), mx > this.w - PRICE_AXIS_W);
  };

  private readonly onKeyDown = (e: KeyboardEvent) => {
    if (this.handleKey(e.key)) {
      e.preventDefault();
    }
  };
}
