import { useEffect, useMemo, useRef, useState } from "react";
import type { InstrumentBar, WsInterval } from "../../api/workspace";
import { planRender } from "../../v2/workspace/live-model";
import { arrow, nf, pct } from "../design/format";
import { ChartEngine } from "./engine/ChartEngine";
import type { ChartType } from "./engine/draw";
import type { Bar } from "./engine/scales";
import { IndicatorLegend } from "./IndicatorLegend";
import type { ActiveIndicator, IndicatorId } from "./indicators";
import type { Drawing, ToolId } from "./drawing/types";
import { ReplayBar, type ReplayBarProps } from "./ReplayBar";
import type { CompiledProgram } from "./script/compile";

const INTERVAL_MS: Record<WsInterval, number> = {
  "1m": 60_000,
  "5m": 300_000,
  "15m": 900_000,
  "1h": 3_600_000,
  "4h": 14_400_000,
  "1d": 86_400_000,
};

function toEngineBar(bar: InstrumentBar): Bar {
  return {
    t: bar.open_time * 1000,
    o: Number(bar.open),
    h: Number(bar.high),
    l: Number(bar.low),
    c: Number(bar.close),
    v: Number(bar.volume),
  };
}

export function syncEngineBars(
  engine: Pick<ChartEngine, "setBars" | "applyBar">,
  prevRaw: readonly InstrumentBar[],
  nextRaw: readonly InstrumentBar[],
  engineBars: readonly Bar[],
  isSameSeries: boolean,
): "none" | "reset" | "update" {
  const plan = isSameSeries ? planRender(prevRaw, nextRaw) : ({ mode: "reset" } as const);
  if (plan.mode === "none") return "none";
  if (plan.mode === "reset") {
    engine.setBars(engineBars);
    return "reset";
  }

  const prevLast = prevRaw[prevRaw.length - 1];
  const fromBar = engineBars[plan.from];
  if (
    plan.from < engineBars.length - 1
    && prevLast
    && fromBar
    && fromBar.t !== prevLast.open_time * 1000
  ) {
    engine.setBars(engineBars);
    return "reset";
  }

  for (let idx = plan.from; idx < engineBars.length; idx += 1) {
    const item = engineBars[idx];
    if (item) engine.applyBar(item);
  }
  return "update";
}

export interface ChartCanvasProps {
  symbol: string;
  interval: WsInterval;
  sourceLabel: string;
  priceDigits: number;
  bars: InstrumentBar[];
  chartType: ChartType;
  seriesKey: string;
  alerts?: readonly number[];
  indicators?: readonly ActiveIndicator[];
  activeScript?: CompiledProgram | null;
  activeScriptName?: string | null;
  onToggleIndicatorHidden?: (id: IndicatorId) => void;
  onRemoveIndicator?: (id: IndicatorId) => void;
  onEditScript?: () => void;
  onRemoveScript?: () => void;
  onContextMenu?: (x: number, y: number, price: number | null, onAxis: boolean) => void;
  replayPicking?: boolean;
  replayActive?: boolean;
  onPickReplay?: (index: number) => void;
  replayBar?: ReplayBarProps | null;
  drawings?: readonly Drawing[];
  drawingTool?: ToolId | null;
  onDrawingsChange?: (drawings: Drawing[]) => void;
  onDrawingStateChange?: (state: {
    tool: ToolId | null;
    selectedId: string | null;
    selectedLocked: boolean;
    allHidden: boolean;
  }) => void;
  engineRefOut?: React.MutableRefObject<ChartEngine | null>;
}

export function ChartCanvas({
  symbol,
  interval,
  sourceLabel,
  priceDigits,
  bars,
  chartType,
  seriesKey,
  alerts = [],
  indicators = [],
  activeScript = null,
  activeScriptName = null,
  onToggleIndicatorHidden,
  onRemoveIndicator,
  onEditScript,
  onRemoveScript,
  onContextMenu,
  replayPicking = false,
  replayActive = false,
  onPickReplay,
  replayBar = null,
  drawings = [],
  drawingTool = null,
  onDrawingsChange,
  onDrawingStateChange,
  engineRefOut,
}: ChartCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const engineRef = useRef<ChartEngine | null>(null);
  const onContextMenuRef = useRef(onContextMenu);
  onContextMenuRef.current = onContextMenu;
  const onPickReplayRef = useRef(onPickReplay);
  onPickReplayRef.current = onPickReplay;
  const onDrawingsChangeRef = useRef(onDrawingsChange);
  onDrawingsChangeRef.current = onDrawingsChange;
  const onDrawingStateChangeRef = useRef(onDrawingStateChange);
  onDrawingStateChangeRef.current = onDrawingStateChange;
  const lastSeriesKeyRef = useRef<string>("");
  const prevRawBarsRef = useRef<readonly InstrumentBar[]>([]);
  const prevReplayActiveRef = useRef<boolean>(replayActive);

  const engineBars = useMemo(() => bars.map(toEngineBar), [bars]);
  const [hoverBar, setHoverBar] = useState<Bar | null>(() => engineBars[engineBars.length - 1] ?? null);

  useEffect(() => {
    const cv = canvasRef.current;
    if (!cv) return;
    const engine = new ChartEngine(cv, {
      symbol,
      sourceLabel,
      priceDigits,
      intervalMs: INTERVAL_MS[interval],
      onHover: (bar) => setHoverBar(bar),
      onContextMenu: (x, y, price, onAxis) => onContextMenuRef.current?.(x, y, price, onAxis),
      onPickReplay: (index) => onPickReplayRef.current?.(index),
      onDrawingsChange: (next) => onDrawingsChangeRef.current?.(next),
      onDrawingStateChange: (next) => onDrawingStateChangeRef.current?.(next),
    });
    engineRef.current = engine;
    if (engineRefOut) engineRefOut.current = engine;
    lastSeriesKeyRef.current = "";
    prevRawBarsRef.current = [];
    return () => {
      engine.destroy();
      engineRef.current = null;
      if (engineRefOut) engineRefOut.current = null;
    };
    // Khởi tạo engine một lần khi canvas mount; metadata cập nhật qua setMeta.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    engineRef.current?.setMeta({
      symbol,
      sourceLabel,
      priceDigits,
      intervalMs: INTERVAL_MS[interval],
    });
  }, [symbol, sourceLabel, priceDigits, interval]);

  useEffect(() => {
    engineRef.current?.setChartType(chartType);
  }, [chartType]);

  useEffect(() => {
    engineRef.current?.setAlerts(alerts);
  }, [alerts]);

  useEffect(() => {
    engineRef.current?.setIndicators(indicators);
  }, [indicators]);

  useEffect(() => {
    engineRef.current?.setScript(activeScript);
  }, [activeScript]);

  useEffect(() => {
    engineRef.current?.setDrawings(drawings);
  }, [drawings]);

  useEffect(() => {
    engineRef.current?.setDrawingTool(drawingTool);
  }, [drawingTool]);

  useEffect(() => {
    const engine = engineRef.current;
    if (!engine) return;
    const wasReplay = prevReplayActiveRef.current;
    prevReplayActiveRef.current = replayActive;

    if (replayActive) {
      if (!engine.isReplaying() && engine.getBars().length !== engineBars.length) {
        engine.setBars(engineBars);
      }
      lastSeriesKeyRef.current = seriesKey;
      prevRawBarsRef.current = bars;
      setHoverBar(engineBars[engineBars.length - 1] ?? null);
      return;
    }

    if (wasReplay) {
      engine.exitReplay(engineBars);
      lastSeriesKeyRef.current = seriesKey;
      prevRawBarsRef.current = bars;
      setHoverBar(engineBars[engineBars.length - 1] ?? null);
      return;
    }

    const isSameSeries = lastSeriesKeyRef.current === seriesKey;
    const mode = syncEngineBars(engine, prevRawBarsRef.current, bars, engineBars, isSameSeries);
    if (mode === "none") return;
    lastSeriesKeyRef.current = seriesKey;
    prevRawBarsRef.current = bars;
    setHoverBar(engineBars[engineBars.length - 1] ?? null);
  }, [bars, engineBars, seriesKey, replayActive]);

  const activeBar = hoverBar ?? engineBars[engineBars.length - 1] ?? null;
  const chg = activeBar && activeBar.o > 0 ? ((activeBar.c - activeBar.o) / activeBar.o) * 100 : 0;
  const isUp = activeBar ? activeBar.c >= activeBar.o : true;
  const tone = isUp ? "up" : "dn";
  const lastBar = engineBars[engineBars.length - 1];
  const ariaLabel = lastBar
    ? `Biểu đồ nến ${symbol} khung ${interval}, giá cuối ${nf(lastBar.c, priceDigits)}. Dùng phím mũi tên trái phải để di chuyển, cộng trừ để phóng.`
    : `Biểu đồ nến ${symbol} khung ${interval}.`;

  return (
    <div className={`chart-wrap${replayPicking ? " picking" : ""}${drawingTool ? " drawing" : ""}`} id="cw">
      <canvas ref={canvasRef} id="cv" tabIndex={0} role="img" aria-label={ariaLabel} />
      <div className="legend" id="legend">
        <b>{symbol}</b>
        <span className="mut">
          {interval} · {sourceLabel}{replayActive ? " · Replay" : ""}
        </span>
        {activeBar ? (
          <>
            {(
              [
                ["O", activeBar.o],
                ["H", activeBar.h],
                ["L", activeBar.l],
                ["C", activeBar.c],
              ] as const
            ).map(([k, val]) => (
              <span key={k} className="num">
                <span className="mut">{k}</span> <span className={tone}>{nf(val, priceDigits)}</span>
              </span>
            ))}
            <span className={`num ${tone}`}>
              {arrow(chg)} {pct(chg)}
            </span>
          </>
        ) : null}
      </div>
      {onToggleIndicatorHidden && onRemoveIndicator ? (
        <IndicatorLegend
          active={indicators}
          activeScriptName={activeScriptName}
          onToggleHidden={onToggleIndicatorHidden}
          onRemove={onRemoveIndicator}
          onEditScript={onEditScript}
          onRemoveScript={onRemoveScript}
        />
      ) : (
        <div className="ind-legend" id="indLegend" />
      )}
      <div className="rp-hint" id="rpHint" hidden={!replayPicking}>
        <span className="chip warn">Replay</span> Bấm lên biểu đồ để chọn điểm bắt đầu · <kbd>Esc</kbd> để hủy
      </div>
      {replayBar ? (
        <ReplayBar {...replayBar} />
      ) : (
        <ReplayBar
          open={false}
          playing={false}
          speed={3}
          currentDateUtc=""
          onBack={() => {}}
          onTogglePlay={() => {}}
          onStep={() => {}}
          onSpeedChange={() => {}}
          onExit={() => {}}
        />
      )}
    </div>
  );
}
