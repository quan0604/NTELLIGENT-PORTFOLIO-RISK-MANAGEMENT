import { useEffect, useRef, useState } from "react";
import {
  CandlestickSeries,
  createChart,
  HistogramSeries,
  LineSeries,
  LineStyle,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { InstrumentBar, PriceAlert, WsInterval } from "../../api/workspace";
import { formatAlertLine, formatPriceText, isInPriceAxis, priceAtY, priceToTargetText } from "./alert-model";
import { candlePoint, linePoint, planRender, volumePoint } from "./live-model";

const UP = "rgba(0,168,136,0.4)";
const DOWN = "rgba(236,70,71,0.4)";
const ALERT_LINE = "#d98e04";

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

type AnySeries = ISeriesApi<"Candlestick"> | ISeriesApi<"Line">;

interface LineEntry {
  line: IPriceLine;
  price: number;
  title: string;
}

interface Rendered {
  chart: IChartApi;
  price: PriceSeries;
  volume: VolumeSeries;
  series: AnySeries;
  /** Đường giá của cảnh báo đang vẽ, theo id. Tạo lại cùng chart nên đổi mã, khung hoặc loại thì đường cũ mất theo. */
  lines: Map<number, LineEntry>;
}

/** Nhãn bấm được nằm cạnh trục giá, đặt theo toạ độ Y của đường cảnh báo. */
interface AxisLabel {
  id: number;
  top: number;
  text: string;
  alert: PriceAlert;
}

interface ContextMenu {
  x: number;
  y: number;
  price: number;
}

function attachPriceSeries(chart: IChartApi, kind: ChartKind, priceDigits: number): { price: PriceSeries; series: AnySeries } {
  const priceFormat = {
    type: "price" as const,
    precision: priceDigits,
    minMove: 1 / 10 ** priceDigits,
  };
  if (kind === "line") {
    const series = chart.addSeries(LineSeries, { color: "#257de0", lineWidth: 2, priceFormat });
    return {
      series,
      price: {
        setAll: (bars) => series.setData(bars.map((bar) => withTime(linePoint(bar)))),
        update: (bar) => series.update(withTime(linePoint(bar))),
      },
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
    series,
    price: {
      setAll: (bars) => series.setData(bars.map((bar) => withTime(candlePoint(bar)))),
      update: (bar) => series.update(withTime(candlePoint(bar))),
    },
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

/** Nhãn cho các đường cảnh báo đang nằm trong vùng giá nhìn thấy. */
function layoutLabels(target: Rendered, alerts: readonly PriceAlert[], digits: number): AxisLabel[] {
  const labels: AxisLabel[] = [];
  for (const alert of alerts) {
    const price = Number(alert.target_price);
    const top = target.series.priceToCoordinate(price) as number | null;
    if (top === null || !Number.isFinite(top)) continue;
    const shown = formatPriceText(priceToTargetText(price, digits) ?? alert.target_price);
    labels.push({ id: alert.id, top, text: `${alert.direction === "cross_up" ? "▲" : "▼"} ${shown}`, alert });
  }
  return labels;
}

function sameLabels(a: readonly AxisLabel[], b: readonly AxisLabel[]): boolean {
  if (a.length !== b.length) return false;
  return a.every((item, index) => item.id === b[index].id && item.top === b[index].top && item.text === b[index].text);
}

function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

/**
 * Biểu đồ nến hoặc đường cùng khối lượng. Chart chỉ được tạo lại khi đổi mã, khung, loại hoặc số lẻ.
 * Khi nến đổi nhỏ (nến cuối đổi hoặc thêm một nến) thì dùng `update()`. Khi phải nạp lại (đồng bộ lịch sử)
 * thì `setData` và giữ vùng đang xem và mức thu phóng; chỉ bám nến mới nếu người dùng đang ở mép phải.
 *
 * Cảnh báo: `alerts` là các cảnh báo đang chạy của đúng mã và nguồn đang hiển thị, vẽ thành đường nét đứt có nhãn.
 * Chuột phải trong vùng trục giá mở menu đặt cảnh báo; Alt+A đặt tại giá con trỏ hợp lệ. Cả hai gọi `onCreateAt`.
 * Bấm nhãn gọi `onEditAlert`. Cập nhật `alerts` chỉ đổi đường, không dựng lại chart.
 */
export function LiveChart({
  bars,
  symbol,
  interval,
  priceDigits,
  kind = "candle",
  alerts = [],
  blocked = false,
  onCreateAt,
  onEditAlert,
}: {
  bars: InstrumentBar[];
  symbol: string;
  interval: WsInterval;
  priceDigits: number;
  kind?: ChartKind;
  alerts?: PriceAlert[];
  blocked?: boolean;
  onCreateAt?: (price: number) => void;
  onEditAlert?: (alert: PriceAlert) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const rendered = useRef<Rendered | null>(null);
  const shown = useRef<readonly InstrumentBar[]>([]);
  const alertsRef = useRef<readonly PriceAlert[]>(alerts);
  const cursor = useRef<number | null>(null);
  const handlers = useRef({ blocked, onCreateAt, onEditAlert, digits: priceDigits });
  const [labels, setLabels] = useState<AxisLabel[]>([]);
  const [menu, setMenu] = useState<ContextMenu | null>(null);
  const chartKey = `${symbol}|${interval}|${kind}|${priceDigits}`;

  useEffect(() => {
    handlers.current = { blocked, onCreateAt, onEditAlert, digits: priceDigits };
  });

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const chart = createChart(element, {
      autoSize: true,
      layout: { background: { color: "transparent" }, textColor: getComputedStyle(element).color },
      grid: { vertLines: { visible: false }, horzLines: { color: "rgba(128,128,128,0.2)" } },
    });
    const attached = attachPriceSeries(chart, kind, priceDigits);
    const state: Rendered = {
      chart,
      price: attached.price,
      series: attached.series,
      volume: attachVolumeSeries(chart),
      lines: new Map(),
    };
    rendered.current = state;
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    shown.current = [];
    cursor.current = null;
    setMenu(null);

    const refresh = () => {
      const target = rendered.current;
      if (!target) return;
      const next = layoutLabels(target, alertsRef.current, handlers.current.digits);
      setLabels((previous) => (sameLabels(previous, next) ? previous : next));
    };
    const onCrosshair = (param: { point?: { x: number; y: number } }) => {
      if (!param.point) {
        cursor.current = null;
        return;
      }
      cursor.current = priceAtY(state.series, param.point.y);
      refresh();
    };
    const onRange = () => refresh();
    chart.subscribeCrosshairMove(onCrosshair);
    chart.timeScale().subscribeVisibleLogicalRangeChange(onRange);
    const resizeObserver = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => refresh());
    resizeObserver?.observe(element);

    const onContextMenu = (event: MouseEvent) => {
      const rect = element.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;
      // Chỉ vùng trục giá mới mở menu; ngoài trục giữ menu trình duyệt như cũ.
      if (!isInPriceAxis(x, rect.width, chart.priceScale("right").width())) return;
      event.preventDefault();
      const price = priceAtY(state.series, y);
      if (price === null) return;
      setMenu({ x: Math.max(0, Math.min(x, rect.width - 220)), y, price });
    };
    element.addEventListener("contextmenu", onContextMenu);

    return () => {
      element.removeEventListener("contextmenu", onContextMenu);
      resizeObserver?.disconnect();
      chart.unsubscribeCrosshairMove(onCrosshair);
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(onRange);
      chart.remove();
      rendered.current = null;
      shown.current = [];
      cursor.current = null;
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
    setLabels((current) => {
      const next = layoutLabels(target, alertsRef.current, handlers.current.digits);
      return sameLabels(current, next) ? current : next;
    });
  }, [bars, chartKey]);

  // Đường cảnh báo: thêm, đổi giá hoặc bỏ theo danh sách; không đụng tới thang thời gian hay vùng đang xem.
  useEffect(() => {
    alertsRef.current = alerts;
    const target = rendered.current;
    if (!target) return;
    const wanted = new Set<number>();
    for (const alert of alerts) {
      const price = Number(alert.target_price);
      const title = formatAlertLine(alert);
      wanted.add(alert.id);
      const entry = target.lines.get(alert.id);
      if (!entry) {
        const line = target.series.createPriceLine({
          price,
          color: ALERT_LINE,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title,
        });
        target.lines.set(alert.id, { line, price, title });
      } else if (entry.price !== price || entry.title !== title) {
        entry.line.applyOptions({ price, title });
        entry.price = price;
        entry.title = title;
      }
    }
    for (const [id, entry] of target.lines) {
      if (!wanted.has(id)) {
        target.series.removePriceLine(entry.line);
        target.lines.delete(id);
      }
    }
    const next = layoutLabels(target, alerts, handlers.current.digits);
    setLabels((current) => (sameLabels(current, next) ? current : next));
  }, [alerts, chartKey]);

  // Khi đang có hộp thoại hoặc hộp tìm mã, không mở menu và không đặt bằng Alt+A.
  useEffect(() => {
    if (blocked) setMenu(null);
  }, [blocked]);

  // Esc đóng menu; bấm ngoài menu cũng đóng.
  useEffect(() => {
    if (menu === null) return;
    const onPointer = (event: PointerEvent) => {
      const inside = event.target instanceof Element && event.target.closest(".ws-chart-menu") !== null;
      if (!inside) setMenu(null);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenu(null);
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [menu]);

  // Alt+A: đặt cảnh báo tại giá con trỏ hợp lệ. Bỏ qua khi đang nhập liệu, khi có hộp khác mở, hoặc khi con trỏ không ở trên biểu đồ.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const isA = event.code === "KeyA" || event.key.toLowerCase() === "a";
      if (!event.altKey || event.ctrlKey || event.metaKey || !isA) return;
      const current = handlers.current;
      if (current.blocked || current.onCreateAt === undefined || isEditable(event.target)) return;
      const price = cursor.current;
      if (price === null) return;
      event.preventDefault();
      current.onCreateAt(price);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const menuLabel = menu === null ? "" : formatPriceText(priceToTargetText(menu.price, priceDigits) ?? String(menu.price));

  return (
    <div className="ws-chart-wrap">
      <div ref={host} className="ws-chart" role="img" aria-label="Biểu đồ giá và khối lượng" />
      <div className="ws-alert-layer">
        {labels.map((label) => (
          <button
            key={label.id}
            type="button"
            className="ws-alert-label"
            style={{ top: label.top }}
            aria-label={`Cảnh báo ${formatAlertLine(label.alert)}. Mở để sửa hoặc hủy.`}
            onClick={() => handlers.current.onEditAlert?.(label.alert)}
          >
            {label.text}
          </button>
        ))}
      </div>
      {menu !== null ? (
        <div className="ws-chart-menu" role="menu" style={{ left: menu.x, top: menu.y }}>
          <button
            type="button"
            role="menuitem"
            autoFocus
            onClick={() => {
              const price = menu.price;
              setMenu(null);
              handlers.current.onCreateAt?.(price);
            }}
          >
            Thêm cảnh báo tại {menuLabel}
          </button>
        </div>
      ) : null}
    </div>
  );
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
