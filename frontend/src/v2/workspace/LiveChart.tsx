import { useEffect, useRef } from "react";
import {
  CandlestickSeries,
  createChart,
  HistogramSeries,
  LineSeries,
  type UTCTimestamp,
} from "lightweight-charts";
import type { InstrumentBar } from "../../api/workspace";

const UP = "#00a888";
const DOWN = "#ec4647";

export type ChartKind = "candle" | "line";

/** Biểu đồ nến và khối lượng. Thời gian là epoch giây UTC nên trục hiển thị UTC. */
export function LiveChart({
  bars,
  priceDigits,
  kind = "candle",
}: {
  bars: InstrumentBar[];
  priceDigits: number;
  kind?: ChartKind;
}) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = host.current;
    if (!element || bars.length === 0) return;
    const chart = createChart(element, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: getComputedStyle(element).color },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.2)" } },
    });
    const priceFormat = {
      type: "price" as const,
      precision: priceDigits,
      minMove: 1 / 10 ** priceDigits,
    };
    const candles = bars.map((bar) => ({
      time: bar.open_time as UTCTimestamp,
      open: Number(bar.open),
      high: Number(bar.high),
      low: Number(bar.low),
      close: Number(bar.close),
    }));

    if (kind === "line") {
      chart
        .addSeries(LineSeries, { color: "#257de0", lineWidth: 2, priceFormat })
        .setData(candles.map((candle) => ({ time: candle.time, value: candle.close })));
    } else {
      chart
        .addSeries(CandlestickSeries, {
          upColor: UP,
          downColor: DOWN,
          wickUpColor: UP,
          wickDownColor: DOWN,
          borderVisible: false,
          priceFormat,
        })
        .setData(candles);
    }

    const volume = chart.addSeries(HistogramSeries, {
      priceScaleId: "volume",
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    volume.setData(
      bars.map((bar) => ({
        time: bar.open_time as UTCTimestamp,
        value: Number(bar.volume),
        color: Number(bar.close) >= Number(bar.open) ? "rgba(0,168,136,0.4)" : "rgba(236,70,71,0.4)",
      })),
    );
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    chart.timeScale().fitContent();

    return () => chart.remove();
  }, [bars, priceDigits, kind]);

  return <div ref={host} className="ws-chart" role="img" aria-label="Biểu đồ giá và khối lượng" />;
}
