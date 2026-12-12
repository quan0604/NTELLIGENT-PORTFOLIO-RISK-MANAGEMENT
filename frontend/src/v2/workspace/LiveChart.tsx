import { useEffect, useRef } from "react";
import {
  CandlestickSeries,
  createChart,
  HistogramSeries,
  LineSeries,
  type IChartApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { InstrumentBar, WsInterval } from "../../api/workspace";
import { candlePoint, linePoint, planRender, volumePoint } from "./live-model";

const UP = "rgba(0,168,136,0.4)";
const DOWN = "rgba(236,70,71,0.4)";

export type ChartKind = "candle" | "line";

/** Thời gian của lightweight-charts là số giây UTC có kiểu riêng; hàm này chỉ ép kiểu cho rõ. */
function withTime<T extends { time: number }>(point: T): T & { time: UTCTimestamp } {
  return { ...point, time: point.time as UTCTimestamp };
}

interface PriceSeries {
  setAll(bars: readonly InstrumentBar[]): void;
  update(bar: InstrumentBar): void;
}

interface VolumeSeries {
  setAll(bars: readonly InstrumentBar[]): void;
  update(bar: InstrumentBar): void;
}

interface Rendered {
  chart: IChartApi;
  price: PriceSeries;
  volume: VolumeSeries;
}

function attachPriceSeries(chart: IChartApi, kind: ChartKind, priceDigits: number): PriceSeries {
  const priceFormat = {
    type: "price" as const,
    precision: priceDigits,
    minMove: 1 / 10 ** priceDigits,
  };
  if (kind === "line") {
    const series = chart.addSeries(LineSeries, { color: "#257de0", lineWidth: 2, priceFormat });
    return {
      setAll: (bars) => series.setData(bars.map((bar) => withTime(linePoint(bar)))),
      update: (bar) => series.update(withTime(linePoint(bar))),
    };
  }
  const series = chart.addSeries(CandlestickSeries, {
    upColor: "#00a888",
    downColor: "#ec4647",
    wickUpColor: "#00a888",
    wickDownColor: "#ec4647",
    borderVisible: false,
    priceFormat,
  });
  return {
    setAll: (bars) => series.setData(bars.map((bar) => withTime(candlePoint(bar)))),
    update: (bar) => series.update(withTime(candlePoint(bar))),
  };
}

function attachVolumeSeries(chart: IChartApi): VolumeSeries {
  const series = chart.addSeries(HistogramSeries, {
    priceScaleId: "volume",
    priceFormat: { type: "volume" },
    lastValueVisible: false,
    priceLineVisible: false,
  });
  const point = (bar: InstrumentBar) => {
    const { time, value, up } = volumePoint(bar);
    return { time: time as UTCTimestamp, value, color: up ? UP : DOWN };
  };
  return {
    setAll: (bars) => series.setData(bars.map(point)),
    update: (bar) => series.update(point(bar)),
  };
}

/**
 * Biểu đồ nến hoặc đường cùng khối lượng. Chart chỉ được tạo lại khi đổi mã, khung, loại hoặc số lẻ.
 * Khi nến đổi nhỏ (nến cuối đổi hoặc thêm một nến) thì dùng `update()`. Khi phải nạp lại (đồng bộ lịch sử)
 * thì `setData` và giữ vùng đang xem và mức thu phóng; chỉ bám nến mới nếu người dùng đang ở mép phải.
 */
export function LiveChart({
  bars,
  symbol,
  interval,
  priceDigits,
  kind = "candle",
}: {
  bars: InstrumentBar[];
  symbol: string;
  interval: WsInterval;
  priceDigits: number;
  kind?: ChartKind;
}) {
  const host = useRef<HTMLDivElement>(null);
  const rendered = useRef<Rendered | null>(null);
  const shown = useRef<readonly InstrumentBar[]>([]);
  const chartKey = `${symbol}|${interval}|${kind}|${priceDigits}`;

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const chart = createChart(element, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: getComputedStyle(element).color },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.2)" } },
    });
    rendered.current = {
      chart,
      price: attachPriceSeries(chart, kind, priceDigits),
      volume: attachVolumeSeries(chart),
    };
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    shown.current = [];
    return () => {
      chart.remove();
      rendered.current = null;
      shown.current = [];
    };
  }, [chartKey]);

  useEffect(() => {
    const target = rendered.current;
    if (!target) return;
    const previous = shown.current;
    const plan = planRender(previous, bars);
    if (plan.mode === "none") return;
    if (plan.mode === "update") {
      for (let index = plan.from; index < bars.length; index += 1) {
        target.price.update(bars[index]);
        target.volume.update(bars[index]);
      }
    } else {
      redraw(target, bars, previous.length);
    }
    shown.current = bars;
  }, [bars, chartKey]);

  return <div ref={host} className="ws-chart" role="img" aria-label="Biểu đồ giá và khối lượng" />;
}

/** Nạp lại toàn bộ dữ liệu. Lần đầu thì vừa khung; các lần sau giữ vùng xem, chỉ bám nến mới khi đang ở mép phải. */
function redraw(target: Rendered, bars: readonly InstrumentBar[], previousLength: number): void {
  const { chart } = target;
  const timeScale = chart.timeScale();
  if (previousLength === 0) {
    target.price.setAll(bars);
    target.volume.setAll(bars);
    timeScale.fitContent();
    return;
  }
  const logical = timeScale.getVisibleLogicalRange();
  const visibleTimes = timeScale.getVisibleRange();
  const atRightEdge = logical !== null && logical.to >= previousLength - 2;
  target.price.setAll(bars);
  target.volume.setAll(bars);
  if (atRightEdge) {
    timeScale.scrollToRealTime();
  } else if (visibleTimes !== null) {
    timeScale.setVisibleRange(visibleTimes);
  }
}
