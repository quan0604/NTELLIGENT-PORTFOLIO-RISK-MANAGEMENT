import { useEffect, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import { getSeasonality, type Seasonality } from "../../api/market";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { seasonEnough, seasonPath, seasonRange } from "./analysis-model";
import { formatPercent, percentTone } from "./SymbolPanel";

const YEAR_COUNT = 3;
// Nét theo thứ tự năm trong phản hồi (mới nhất trước): liền, gạch, chấm gạch.
const LINE_STYLES: readonly { color: string; dash?: string }[] = [
  { color: "#257de0" },
  { color: "#00b894", dash: "2 3" },
  { color: "#f47230", dash: "12 4" },
];
const PLOT = { x: 40, y: 10, width: 580, height: 190 };
const MONTHS = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12"];
// Ngày bắt đầu mỗi tháng trong năm không nhuận; chỉ dùng để đặt nhãn trục.
const MONTH_START = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335];

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: Seasonality };

/**
 * Tab Mùa vụ. Đổi mã thì trang gắn lại `key={assetId}`; rời tab thì cleanup hủy yêu cầu đang chạy.
 * Nút bật tắt năm chỉ đổi biểu đồ, không đụng dữ liệu tải về, nên phản hồi cũ không ghi đè lựa chọn.
 */
export function SeasonalsTab({ assetId }: { assetId: string }) {
  const [reloadKey, setReloadKey] = useState(0);
  const [load, setLoad] = useState<LoadState>({ status: "loading" });
  const [hidden, setHidden] = useState<readonly number[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setLoad({ status: "loading" });
    getSeasonality(assetId, YEAR_COUNT, signal)
      .then((data) => {
        if (!signal.aborted) setLoad({ status: "ready", data });
      })
      .catch((error: unknown) => {
        if (!signal.aborted) {
          setLoad({ status: "error", message: messageWithRequestId(error, "Kiểm tra kết nối rồi thử lại.") });
        }
      });
    return () => controller.abort();
  }, [assetId, reloadKey]);

  const retry = () => setReloadKey((value) => value + 1);
  const toggle = (year: number) =>
    setHidden((current) => (current.includes(year) ? current.filter((item) => item !== year) : [...current, year]));

  if (load.status === "loading") return <Skeleton label="Đang tải mùa vụ" />;
  if (load.status === "error") {
    return <ErrorState title="Không tải được mùa vụ" body={load.message} onRetry={retry} />;
  }

  const { data } = load;
  if (!seasonEnough(data.years)) {
    return (
      <section className="mk-season" aria-label="Mùa vụ">
        {data.is_simulated ? <span className="mk-badge">Dữ liệu mô phỏng</span> : null}
        <EmptyState title="Chưa đủ dữ liệu" body="Cần ít nhất ba phiên giá trong một năm để vẽ mùa vụ." />
      </section>
    );
  }

  const shown = data.years.filter((year) => !hidden.includes(year.year));
  const [low, high] = seasonRange(shown);
  const ticks: number[] = [];
  for (let value = low; value <= high; value += 10) ticks.push(value);
  const y = (value: number) => ((high - value) / (high - low)) * PLOT.height;

  return (
    <section className="mk-season" aria-label="Mùa vụ">
      <div className="mk-toolbar">
        <div className="mk-segment" role="group" aria-label="Năm hiển thị">
          {data.years.map((year, index) => {
            const style = LINE_STYLES[index];
            const on = !hidden.includes(year.year);
            return (
              <button
                key={year.year}
                type="button"
                className={on ? "mk-segment-item is-active" : "mk-segment-item"}
                aria-pressed={on}
                onClick={() => toggle(year.year)}
              >
                <svg width="22" height="8" aria-hidden="true" className="mk-season-key">
                  <line x1="0" y1="4" x2="22" y2="4" stroke={style.color} strokeWidth={2} strokeDasharray={style.dash} />
                </svg>
                {year.year}
              </button>
            );
          })}
        </div>
        {data.is_simulated ? <span className="mk-badge">Dữ liệu mô phỏng</span> : null}
      </div>

      <div className="mk-card">
        <svg viewBox="0 0 700 220" role="img" aria-label="Biến động từ đầu năm của các năm, chồng lên nhau" className="mk-season-chart">
          <g transform={`translate(${PLOT.x},${PLOT.y})`}>
            {ticks.map((value) => (
              <g key={value}>
                <line
                  x1={0}
                  x2={PLOT.width}
                  y1={y(value)}
                  y2={y(value)}
                  className={value === 0 ? "mk-season-zero" : "mk-season-grid"}
                />
                <text x={PLOT.width + 8} y={y(value)} dominantBaseline="middle" className="mk-season-axis">
                  {`${value}%`}
                </text>
              </g>
            ))}
            {shown.map((year) => {
              const style = LINE_STYLES[data.years.indexOf(year)];
              return (
                <path
                  key={year.year}
                  d={seasonPath(year.points, [low, high], PLOT.width, PLOT.height)}
                  fill="none"
                  stroke={style.color}
                  strokeWidth={2}
                  strokeDasharray={style.dash}
                />
              );
            })}
            {MONTHS.map((label, index) => (
              <text key={label} x={((MONTH_START[index] - 1) / 365) * PLOT.width} y={PLOT.height + 16} className="mk-season-axis">
                {label}
              </text>
            ))}
          </g>
        </svg>
      </div>

      <div className="mk-card mk-season-scroll">
        <table className="mk-season-table">
          <thead>
            <tr>
              <th scope="col">Năm</th>
              {MONTHS.map((label) => (
                <th scope="col" key={label}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.years.map((year) => (
              <tr key={year.year}>
                <th scope="row">{year.year}</th>
                {year.monthly.map((value, index) => (
                  <td
                    key={MONTHS[index]}
                    className={value === null ? undefined : `${percentTone(value)} mk-season-cell`}
                  >
                    {formatPercent(value)}
                  </td>
                ))}
              </tr>
            ))}
            <tr className="mk-season-count">
              <th scope="row">Số năm tăng</th>
              {data.positive.map((item) => (
                <td key={item.month}>{item.total === 0 ? "—" : `${item.positive}/${item.total}`}</td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      <p className="v2-muted mk-legend">Thống kê quá khứ, không phải dự báo.</p>
    </section>
  );
}
