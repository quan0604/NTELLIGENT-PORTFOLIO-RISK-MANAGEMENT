import { useEffect, useRef } from "react";
import {
  CandlestickSeries,
  createChart,
  createSeriesMarkers,
  HistogramSeries,
  LineSeries,
  LineStyle,
  type ISeriesApi,
} from "lightweight-charts";
import { movingAverage, snapToBars, toChartSeries, type CandleBar, type TradeMarker } from "./market-model";

const UP = "#00a888";
const DOWN = "#ec4647";

type MainSeries = ISeriesApi<"Candlestick"> | ISeriesApi<"Line">;

export function PriceChart(props: {
  bars: CandleBar[];
  mode: "candle" | "line";
  showMa: boolean;
  markers: TradeMarker[];
  avgCost: number | null;
  onHover: (date: string | null) => void;
}) {
  const { bars, mode, showMa, markers, avgCost, onHover } = props;
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = host.current;
    if (!element || bars.length === 0) return;
    const chart = createChart(element, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: getComputedStyle(element).color },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.2)" } },
    });
    const { candles, volumes } = toChartSeries(bars);

    let main: MainSeries;
    if (mode === "candle") {
      const series = chart.addSeries(CandlestickSeries, {
        upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN, borderVisible: false,
      });
      series.setData(candles);
      main = series;
    } else {
      const series = chart.addSeries(LineSeries, { color: "#257de0", lineWidth: 2 });
      series.setData(candles.map((c) => ({ time: c.time, value: c.close })));
      main = series;
    }

    const volume = chart.addSeries(HistogramSeries, {
      priceScaleId: "volume", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false,
    });
    volume.setData(volumes.map((v) => ({ time: v.time, value: v.value, color: v.up ? "rgba(0,168,136,0.4)" : "rgba(236,70,71,0.4)" })));
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

    if (showMa) {
      const average = movingAverage(candles.map((c) => c.close), 20);
      chart.addSeries(LineSeries, { color: "#f47230", lineWidth: 1, priceLineVisible: false })
        .setData(candles.flatMap((c, i) => (average[i] === null ? [] : [{ time: c.time, value: average[i] as number }])));
    }

    createSeriesMarkers(
      main,
      snapToBars(markers, candles.map((c) => c.time)).map((m) => ({
        time: m.time,
        position: m.side === "buy" ? ("belowBar" as const) : ("aboveBar" as const),
        shape: m.side === "buy" ? ("arrowUp" as const) : ("arrowDown" as const),
        color: m.side === "buy" ? UP : DOWN,
        text: `${m.side === "buy" ? "Mua" : "Bán"} ${m.quantity}`,
      })),
    );
    if (avgCost !== null) {
      main.createPriceLine({ price: avgCost, color: "#257de0", lineWidth: 1, lineStyle: LineStyle.Dashed, title: "Giá vốn" });
    }

    chart.subscribeCrosshairMove((param) => onHover(typeof param.time === "string" ? param.time : null));
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [bars, mode, showMa, markers, avgCost, onHover]);

  return <div ref={host} className="mk-chart" role="img" aria-label={`Biểu đồ giá, ${bars.length} nến`} />;
}
