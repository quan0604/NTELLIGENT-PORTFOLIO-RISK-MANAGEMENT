import type { BenchmarkSeriesPoint } from "../../api/types";
import { chartPoints, formatRatio } from "./benchmark-model";

const WIDTH = 760;
const HEIGHT = 280;
const PAD = { left: 56, right: 16, top: 16, bottom: 34 };

/**
 * Hai chuỗi chỉ số trên cùng trục thời gian, vẽ bằng SVG nội tuyến (không thư viện biểu đồ).
 * Bảng dữ liệu bên dưới là bản đọc được cho trình đọc màn hình.
 */
export function BenchmarkChart({
  series,
  portfolioLabel,
  benchmarkLabel,
}: {
  series: BenchmarkSeriesPoint[];
  portfolioLabel: string;
  benchmarkLabel: string;
}) {
  const points = chartPoints(series);
  if (points.length < 2) {
    return (
      <p className="v2-muted" role="status">
        Chưa đủ điểm ({points.length}) để vẽ hai chuỗi trên cùng trục thời gian.
      </p>
    );
  }

  const values = points.flatMap((point) => [point.portfolio, point.benchmark]);
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (min === max) {
    min -= 0.01;
    max += 0.01;
  }
  const span = max - min;
  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  const x = (index: number) => PAD.left + (plotWidth * index) / (points.length - 1);
  const y = (value: number) => PAD.top + (plotHeight * (max - value)) / span;
  const line = (key: "portfolio" | "benchmark") =>
    points.map((point, index) => `${x(index).toFixed(1)},${y(point[key]).toFixed(1)}`).join(" ");
  const ticks = [0, 1, 2, 3, 4].map((step) => min + (span * step) / 4);
  const dateIndexes = [0, Math.floor((points.length - 1) / 2), points.length - 1];

  return (
    <div className="b2-chart">
      <ul className="b2-legend">
        <li><span className="b2-swatch" aria-hidden="true" />{portfolioLabel}</li>
        <li><span className="b2-swatch b2-swatch-benchmark" aria-hidden="true" />{benchmarkLabel}</li>
      </ul>
      <svg
        role="img"
        aria-label={`Chuỗi chỉ số ${portfolioLabel} và ${benchmarkLabel} trên cùng trục thời gian`}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      >
        <title>So sánh chỉ số danh mục và chỉ số tham chiếu</title>
        <desc>
          {points.length} điểm từ {points[0].date} đến {points[points.length - 1].date}. Bảng dữ liệu chi tiết
          nằm ngay dưới biểu đồ.
        </desc>
        {ticks.map((tick, index) => {
          const ty = y(tick);
          return (
            <g key={index}>
              <line className="b2-chart-grid" x1={PAD.left} x2={WIDTH - PAD.right} y1={ty} y2={ty} />
              <text className="b2-chart-axis" x={PAD.left - 8} y={ty + 4} textAnchor="end">
                {formatRatio(String(tick)) ?? String(tick)}
              </text>
            </g>
          );
        })}
        {dateIndexes.map((index, position) => (
          <text
            key={`date-${index}`}
            className="b2-chart-axis"
            x={x(index)}
            y={HEIGHT - 10}
            textAnchor={position === 0 ? "start" : position === 2 ? "end" : "middle"}
          >
            {points[index].date}
          </text>
        ))}
        <polyline className="b2-line-portfolio" points={line("portfolio")} />
        <polyline className="b2-line-benchmark" points={line("benchmark")} />
      </svg>
      <details className="v2-disclosure">
        <summary>Bảng dữ liệu hai chuỗi</summary>
        <div className="v2-table-wrap">
          <table className="v2-table">
            <caption className="v2-visually-hidden">Chỉ số danh mục và chỉ số tham chiếu theo ngày</caption>
            <thead>
              <tr>
                <th scope="col">Ngày</th>
                <th scope="col">{portfolioLabel}</th>
                <th scope="col">{benchmarkLabel}</th>
              </tr>
            </thead>
            <tbody>
              {series.map((point) => (
                <tr key={point.date}>
                  <th scope="row">{point.date}</th>
                  <td>{point.portfolio_index}</td>
                  <td>{point.benchmark_index}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
