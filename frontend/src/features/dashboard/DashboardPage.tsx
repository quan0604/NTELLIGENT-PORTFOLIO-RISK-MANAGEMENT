import { useEffect, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getPortfolio } from "../../api/resources";
import type { Portfolio } from "../../api/types";
import { dimensions, getDashboard, periods } from "./dashboard-data";
import type { Allocation, DashboardData, Dimension, MissingPrice, PeriodChoice, SeriesPoint } from "./dashboard-data";
import { getDashboardSample, sampleNames } from "./dashboard-samples";
import { sampleDataSourceEnabled } from "./dashboard-source";
import type { Sample } from "./dashboard-samples";
import { dimensionLabels, formatDecimal, getPerformanceView, reasonText } from "./dashboard-view";
import "./dashboard.css";

const periodLabels: Record<PeriodChoice, string> = {
  "1D": "Ngày", "1M": "1 tháng", "3M": "3 tháng", "6M": "6 tháng",
  "YTD": "Từ đầu năm", "1Y": "1 năm", "ALL": "Tất cả",
};

export function DashboardPage({ portfolioId, navigate }: {
  portfolioId: string;
  navigate: (path: string) => void;
}) {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);
  const [portfolioAttempt, setPortfolioAttempt] = useState(0);
  const [period, setPeriod] = useState<PeriodChoice>("1M");
  const [dimension, setDimension] = useState<Dimension>("symbol");
  const [sample, setSample] = useState<Sample>("flat");

  useEffect(() => {
    const controller = new AbortController();
    getPortfolio(portfolioId, controller.signal).then(
      result => { if (!controller.signal.aborted) setPortfolio(result); },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setPortfolioError(error instanceof ApiError && error.status === 404
          ? "Không tìm thấy danh mục hoặc bạn không có quyền truy cập."
          : messageWithRequestId(error, "Không tải được danh mục."));
      },
    );
    return () => controller.abort();
  }, [portfolioId, portfolioAttempt]);

  return (
    <section className="page-section dashboard" aria-labelledby="dashboard-title">
      <button className="back-link" type="button" onClick={() => navigate(`/portfolios/${encodeURIComponent(portfolioId)}`)}>← Chi tiết danh mục</button>
      <header className="dashboard-heading">
        <div>
          <h1 id="dashboard-title">Hiệu suất danh mục</h1>
          {portfolio && <p>{portfolio.name}</p>}
        </div>
        <button className="button button-secondary" type="button" onClick={() => navigate(`/portfolios/${encodeURIComponent(portfolioId)}/risk`)}>Xem rủi ro</button>
        {sampleDataSourceEnabled && portfolio && (
          <label className="dashboard-select">
            <span>Kịch bản mẫu</span>
            <select value={sample} onChange={event => setSample(event.currentTarget.value as Sample)}>
              {(Object.entries(sampleNames) as [Sample, string][]).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </label>
        )}
      </header>

      {portfolioError ? (
        <div className="notice notice-error" role="alert">
          <span>{portfolioError}</span>
          <button className="text-button" type="button" onClick={() => { setPortfolioError(null); setPortfolioAttempt(value => value + 1); }}>Thử lại</button>
        </div>
      ) : !portfolio ? (
        <div className="page-card loading-card" role="status">Đang tải danh mục…</div>
      ) : (
        <>
          {sampleDataSourceEnabled && (
            <div className="dashboard-sample-note" role="note">
              <strong>Dữ liệu mô phỏng</strong>
              <span>Số liệu mẫu không lấy từ sổ giao dịch của danh mục này.</span>
            </div>
          )}
          <div className="dashboard-period">
            <span>Kỳ hiệu suất</span>
            <div className="dashboard-options" role="group" aria-label="Kỳ hiệu suất">
              {periods.map(choice => (
                <button key={choice} type="button" aria-pressed={period === choice} onClick={() => setPeriod(choice)}>{periodLabels[choice]}</button>
              ))}
            </div>
          </div>

          {sampleDataSourceEnabled ? (
            <DashboardContent data={getDashboardSample(sample, period, dimension)} period={period} setDimension={setDimension} />
          ) : (
            <DashboardFromApi
              key={`${portfolio.id}:${period}:${dimension}`}
              portfolioId={portfolio.id} period={period} dimension={dimension} setDimension={setDimension}
            />
          )}
        </>
      )}
    </section>
  );
}

function DashboardFromApi({ portfolioId, period, dimension, setDimension }: {
  portfolioId: string;
  period: PeriodChoice;
  dimension: Dimension;
  setDimension: (value: Dimension) => void;
}) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getDashboard(portfolioId, period, dimension, controller.signal).then(
      response => { if (!controller.signal.aborted) setData(response); },
      (failure: unknown) => {
        if (!controller.signal.aborted) setError(messageWithRequestId(failure, "Không tải được Dashboard."));
      },
    );
    return () => controller.abort();
  }, [portfolioId, period, dimension, attempt]);

  if (error) {
    return (
      <div className="notice notice-error" role="alert">
        <span>{error}</span>
        <button className="text-button" type="button" onClick={() => { setError(null); setAttempt(value => value + 1); }}>Thử lại</button>
      </div>
    );
  }
  if (!data) return <div className="page-card loading-card" role="status">Đang tải Dashboard…</div>;
  return <DashboardContent data={data} period={period} setDimension={setDimension} showSourceMarker />;
}

function sourceLabel(source: string | null) {
  if (source === null) return "Không dùng giá thị trường";
  if (source === "mixed") return "Nhiều nguồn";
  if (source === "fixture") return "Bộ dữ liệu mẫu";
  if (source === "csv") return "Tệp CSV";
  if (source === "twelvedata") return "Twelve Data";
  return source;
}

function DashboardContent({ data, period, setDimension, showSourceMarker = false }: {
  data: DashboardData;
  period: PeriodChoice;
  setDimension: (value: Dimension) => void;
  showSourceMarker?: boolean;
}) {
  const { valuation, performance, allocation, priceStatus } = data;
  const view = getPerformanceView(performance, period);
  const periodText = view.start === view.end ? view.end : `${view.start} – ${view.end}`;
  const valuationReason = valuation.data_reason && reasonText[valuation.data_reason];
  const isSimulated = valuation.is_simulated || performance.is_simulated || allocation.is_simulated;
  const sameMissingPrices = valuation.missing_prices_total === performance.missing_prices_total
    && valuation.missing_prices.length === performance.missing_prices.length
    && valuation.missing_prices.every((price, index) => {
      const other = performance.missing_prices[index];
      return price.symbol === other.symbol && price.date === other.date;
    });

  return (
    <>
      <div className="dashboard-snapshot">
        <dl>
          <div><dt>Chốt phiên XNYS</dt><dd><time dateTime={valuation.as_of}>{valuation.as_of}</time></dd></div>
          <div><dt>Kỳ hiệu lực</dt><dd>{periodText}</dd></div>
          <div><dt>Nguồn giá định giá</dt><dd>{sourceLabel(valuation.price_source)}</dd></div>
        </dl>
        {showSourceMarker && isSimulated && <strong className="dashboard-source-pill">Dữ liệu mô phỏng</strong>}
      </div>
      {priceStatus.is_stale && (
        <p className="notice notice-warning dashboard-status" role="status">
          {priceStatus.latest_session_date
            ? `Kho giá mới có đến ${priceStatus.latest_session_date}. Phiên kỳ vọng là ${priceStatus.expected_session_date}.`
            : `Kho giá chưa có dữ liệu. Phiên kỳ vọng là ${priceStatus.expected_session_date}.`}
        </p>
      )}
      {valuation.data_reason === "no_transactions" && <p className="notice notice-info dashboard-status">{valuationReason}</p>}
      <MissingPrices title="Giá thiếu tại ngày chốt" prices={valuation.missing_prices} total={valuation.missing_prices_total} />

      <div className="dashboard-metrics">
        <div className="dashboard-nav-card page-card">
          <p>Giá trị tài sản ròng (NAV)</p>
          <strong>{formatDecimal(valuation.nav, valuation.currency)}</strong>
          <span>{valuation.nav === null ? valuationReason : `Tại phiên ${valuation.as_of}`}</span>
        </div>
        <div className="dashboard-side-metrics">
          <ValueCard label="Tiền mặt" value={formatDecimal(valuation.cash, valuation.currency)} />
          <ValueCard label="Nạp/rút ròng" value={formatDecimal(view.flow, valuation.currency, true)} detail={periodText} />
          <ValueCard label="Lãi/lỗ đã thực hiện" value={formatDecimal(valuation.realized_pnl, valuation.currency, true)} detail="Lũy kế đến ngày chốt" />
          <ValueCard label="Lãi/lỗ chưa thực hiện" value={formatDecimal(valuation.unrealized_pnl, valuation.currency, true)} detail={valuation.unrealized_pnl === null ? valuationReason : "Theo giá đóng cửa ngày chốt"} />
        </div>
      </div>

      <div className="dashboard-panels">
        <section className="page-card dashboard-panel" aria-labelledby="performance-title">
          <div className="dashboard-panel-header">
            <div>
              <h2 id="performance-title">Hiệu suất</h2>
              <p>Nguồn giá: {sourceLabel(performance.price_source)}</p>
            </div>
            <div className="dashboard-return" aria-label={period === "1D" ? "Lợi suất phiên" : "TWR cả kỳ"}>
              <span>{period === "1D" ? "Lợi suất phiên" : "TWR cả kỳ"}</span>
              <strong>{formatDecimal(view.value, "%", true)}</strong>
            </div>
          </div>
          {view.hasChart && view.reason && <p className="dashboard-return-reason">{view.reason}</p>}
          {view.hasChart ? <ReturnChart points={view.points} /> : (
            <div className="dashboard-chart-empty">{view.reason ?? "Chưa có điểm lợi suất để vẽ biểu đồ."}</div>
          )}
          {!sameMissingPrices && <MissingPrices title="Giá thiếu trong kỳ hiệu suất" prices={performance.missing_prices} total={performance.missing_prices_total} />}
          {view.points.length > 0 && <SeriesTable points={view.points} />}
        </section>
        <AllocationPanel allocation={allocation} setDimension={setDimension} />
      </div>
    </>
  );
}

function ValueCard({ label, value, detail }: { label: string; value: string; detail?: string | null }) {
  return (
    <div className="page-card dashboard-value">
      <p>{label}</p>
      <strong>{value}</strong>
      {detail && <span>{detail}</span>}
    </div>
  );
}

function MissingPrices({ title, prices, total }: { title: string; prices: MissingPrice[]; total: number }) {
  if (total === 0) return null;
  const shown = prices.slice(0, 5);
  return (
    <div className="dashboard-missing notice notice-warning" role="status">
      <strong>{title}</strong>
      <span>{shown.map(price => `${price.symbol} · ${price.date}`).join("; ")}
        {total > shown.length && ` (+${total - shown.length} mã/phiên)`}
      </span>
    </div>
  );
}

function ReturnChart({ points }: { points: SeriesPoint[] }) {
  const extent = Math.max(0.01, ...points.map(point => Math.abs(Number(point.daily_return))));
  return (
    <figure className="dashboard-chart">
      <figcaption>Lợi suất theo phiên (%)</figcaption>
      <div className="dashboard-chart-plot" aria-hidden="true">
        {points.map(point => {
          const number = Number(point.daily_return);
          const height = `${Math.abs(number) / extent * 43}%`;
          return (
            <div className="dashboard-chart-point" key={point.date} title={`${point.date} · ${formatDecimal(point.daily_return, "%")}`}>
              {point.daily_return !== null && (
                <span
                  className={number < 0 ? "dashboard-mark negative" : number === 0 ? "dashboard-mark zero" : "dashboard-mark"}
                  style={{ height: number === 0 ? undefined : height }}
                />
              )}
            </div>
          );
        })}
      </div>
      <div className="dashboard-chart-axis" aria-hidden="true">
        <span>{points[0].date}</span>
        {points.length > 1 && <span>{points.at(-1)?.date}</span>}
      </div>
    </figure>
  );
}

function SeriesTable({ points }: { points: SeriesPoint[] }) {
  return (
    <details className="dashboard-series">
      <summary>Xem bảng dữ liệu theo phiên</summary>
      <div className="dashboard-table-wrap">
        <table>
          <caption className="sr-only">Giá trị tài sản, dòng vốn và lợi suất theo phiên</caption>
          <thead><tr><th scope="col">Phiên</th><th scope="col">NAV</th><th scope="col">Dòng vốn ròng</th><th scope="col">Lợi suất</th></tr></thead>
          <tbody>{points.map(point => (
            <tr key={point.date}>
              <th scope="row">{point.date}</th>
              <td>{formatDecimal(point.nav, "USD")}</td>
              <td>{formatDecimal(point.net_cash_flow, "USD")}</td>
              <td>{formatDecimal(point.daily_return, "%")}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </details>
  );
}

function AllocationPanel({ allocation, setDimension }: { allocation: Allocation; setDimension: (value: Dimension) => void }) {
  const rows = [...allocation.items, { ...allocation.cash, key: "__cash", label: "Tiền mặt" }];
  const reason = allocation.data_reason
    ? reasonText[allocation.data_reason]
    : allocation.nav === "0.00" ? "NAV bằng 0 nên chưa xác định được tỷ trọng." : null;
  return (
    <section className="page-card dashboard-panel" aria-labelledby="allocation-title">
      <div className="dashboard-panel-header">
        <div>
          <h2 id="allocation-title">Phân bổ danh mục</h2>
          <p>{allocation.as_of} · {sourceLabel(allocation.price_source)}</p>
        </div>
      </div>
      <div className="dashboard-options dashboard-dimensions" role="group" aria-label="Nhóm phân bổ">
        {dimensions.map(dimension => (
          <button key={dimension} type="button" aria-pressed={allocation.dimension === dimension} onClick={() => setDimension(dimension)}>{dimensionLabels[dimension]}</button>
        ))}
      </div>
      {reason && <p className="dashboard-allocation-reason">{reason}</p>}
      <ul className="dashboard-allocation" aria-label="Giá trị và tỷ trọng phân bổ">
        {rows.map((row, index) => (
          <li key={row.key}>
            <div><strong>{row.label}</strong><strong>{formatDecimal(row.weight.value, "%")}</strong></div>
            {row.weight.value !== null && (
              <div className="dashboard-weight" aria-hidden="true">
                <span className={index % 2 ? "secondary" : undefined} style={{ width: `${row.weight.value}%` }} />
              </div>
            )}
            <p>{row.key !== "__cash" && row.value === null && row.weight.value === null
              ? "Thiếu dữ liệu"
              : formatDecimal(row.value, allocation.currency)}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
