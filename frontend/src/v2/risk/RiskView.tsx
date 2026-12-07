import { useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import type { MissingPrice } from "../../features/dashboard/dashboard-data";
import {
  formatRiskValue,
  riskPeriods,
  riskReasonText,
  type CorrelationCell,
  type RiskAnalytics,
  type RiskMetric,
  type RiskReason,
} from "../../features/risk/risk-data";
import { sourceLabel } from "../portfolio/sections";
import "./risk.css";

const metricLabels = {
  volatility: "Volatility",
  sharpe: "Sharpe",
  max_drawdown: "Mức sụt giảm tối đa (MDD)",
} as const;

/** Nhãn ngành. Hợp đồng trả khóa `unclassified`; giao diện hiện tiếng Việt. */
export const sectorLabel = (sector: string): string => (sector === "unclassified" ? "Chưa phân loại" : sector);

export function formatPeriod({ type, start, end }: RiskMetric["period"]): string {
  return `${riskPeriods[type]} · ${start === end ? end : `${start} – ${end}`}`;
}

export function metricReason(metric: Pick<RiskMetric, "reason">): string {
  return metric.reason ? riskReasonText[metric.reason] : "Chưa xác định.";
}

const heatmapReason: Partial<Record<RiskReason, string>> = {
  insufficient_observations: "Thiếu mẫu",
  zero_variance: "Phương sai 0",
};

export function heatColor(value: string | null): string | undefined {
  if (value === null) return undefined;
  const magnitude = Math.round(Math.abs(Number(value)) * 100);
  return `color-mix(in srgb, ${Number(value) < 0 ? "#ecab9a" : "#80c7ad"} ${magnitude}%, var(--surface))`;
}

/** Lỗi tải rủi ro. 404 và 422 không có nút thử lại vì tải lại không đổi kết quả. */
export function RiskFailure({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const apiError = error instanceof ApiError ? error : null;
  const retryable = !(apiError !== null && (apiError.status === 404 || apiError.status === 422));
  return (
    <section className="v2-state v2-state-error" role="alert">
      {apiError ? <p className="v2-state-code">HTTP {apiError.status}</p> : null}
      <h3 className="v2-state-title">Không tải được dữ liệu rủi ro</h3>
      <p className="v2-state-body">{messageWithRequestId(error, "Không tải được dữ liệu rủi ro.")}</p>
      {apiError && apiError.details.length > 0 ? (
        <ul className="v2-list">
          {apiError.details.map(({ field, code, message }, index) => (
            <li key={`${field}:${code}:${index}`}>{message}</li>
          ))}
        </ul>
      ) : null}
      {retryable ? (
        <div className="v2-state-action">
          <button type="button" className="v2-button" onClick={onRetry}>Thử lại</button>
        </div>
      ) : null}
    </section>
  );
}

/** Toàn bộ nội dung một kết quả getRisk: kỳ và ngày chốt, ba chỉ số, tập trung vốn, tương quan. */
export function RiskReport({ data }: { data: RiskAnalytics }) {
  return (
    <div className="risk-report">
      <RiskSummary data={data} />
      {data.data_reason === "no_transactions" ? (
        <p className="v2-notice" role="status">{riskReasonText.no_transactions}</p>
      ) : null}
      {data.missing_prices_total > 0 ? (
        <details className="v2-notice v2-notice-warn risk-missing">
          <summary>Thiếu giá đóng cửa tại {data.missing_prices_total} cặp mã và phiên</summary>
          <MissingPrices prices={data.missing_prices} total={data.missing_prices_total} />
        </details>
      ) : null}
      <RiskMetrics data={data} />
      <Concentration concentration={data.concentration} asOf={data.as_of} />
      <Correlation correlation={data.correlation} />
    </div>
  );
}

export function RiskSummary({ data }: { data: RiskAnalytics }) {
  return (
    <dl className="v2-kv risk-summary">
      <div>
        <dt>Phiên chốt XNYS</dt>
        <dd><time dateTime={data.as_of}>{data.as_of}</time></dd>
      </div>
      <div>
        <dt>Kỳ hiệu lực</dt>
        <dd>{formatPeriod(data.period)}</dd>
      </div>
      <div>
        <dt>Nguồn giá</dt>
        <dd>{sourceLabel(data.price_source)}</dd>
      </div>
      {data.is_simulated ? (
        <div className="risk-source-tag">
          <dt>Loại dữ liệu</dt>
          <dd>Dữ liệu mô phỏng</dd>
        </div>
      ) : null}
    </dl>
  );
}

export function RiskMetrics({ data }: { data: RiskAnalytics }) {
  return (
    <section className="risk-section" aria-label="Chỉ số rủi ro">
      <div className="v2-metric-grid">
        {(Object.keys(metricLabels) as (keyof typeof metricLabels)[]).map((key) => {
          const metric = data.metrics[key];
          return (
            <article className="v2-card risk-metric" key={key} data-status={metric.status}>
              <h2>{metricLabels[key]}</h2>
              <strong className="risk-value">{formatRiskValue(metric)}</strong>
              {metric.value === null ? <p className="v2-muted">{metricReason(metric)}</p> : null}
              <dl className="v2-kv">
                <div><dt>Đơn vị</dt><dd>{metric.unit === "percent" ? "%" : "Tỷ số"}</dd></div>
                <div><dt>Số quan sát</dt><dd>{metric.observations ?? "—"}</dd></div>
                <div><dt>Phiên chốt</dt><dd><time dateTime={metric.as_of}>{metric.as_of}</time></dd></div>
                <div><dt>Kỳ tính</dt><dd>{formatPeriod(metric.period)}</dd></div>
              </dl>
            </article>
          );
        })}
      </div>
      <p className="v2-muted risk-footnote">
        Quy đổi {data.parameters.annualization_days} phiên mỗi năm · Lãi suất phi rủi ro{" "}
        {formatRiskValue({ value: data.parameters.risk_free_rate, unit: "percent" })}
      </p>
    </section>
  );
}

function MissingPrices({ prices, total }: { prices: MissingPrice[]; total: number }) {
  return (
    <>
      <ul className="v2-list">
        {prices.map((price) => (
          <li key={`${price.symbol}:${price.date}`}>{price.symbol} · <time dateTime={price.date}>{price.date}</time></li>
        ))}
      </ul>
      {total > prices.length ? <p className="v2-muted">Còn {total - prices.length} cặp mã và phiên ngoài danh sách phản hồi.</p> : null}
    </>
  );
}

function Concentration({ concentration, asOf }: { concentration: RiskAnalytics["concentration"]; asOf: string }) {
  const { largest_position: largest, largest_position_symbol: symbol, cash_weight: cash, by_symbol: symbols, by_sector: sectors } = concentration;
  // NAV bằng 0: không có vị thế và tiền mặt cũng không tính được, nên giải thích một lần cho cả hai bảng.
  const emptyReason = largest.reason === "no_positions" && cash.value === null
    ? "NAV bằng 0 tại ngày chốt."
    : metricReason(largest);

  return (
    <section className="v2-card v2-section risk-panel" aria-labelledby="v2-risk-concentration">
      <h2 id="v2-risk-concentration">Tập trung vốn</h2>
      <p className="v2-muted">Tỷ trọng theo NAV tại phiên <time dateTime={asOf}>{asOf}</time></p>
      <dl className="v2-kv risk-weights">
        <div data-status={largest.status}>
          <dt>Vị thế lớn nhất{symbol ? ` · ${symbol}` : ""}</dt>
          <dd><strong>{formatRiskValue(largest)}</strong></dd>
          {largest.value === null ? <dd>{emptyReason}</dd> : null}
        </div>
        <div data-status={cash.status}>
          <dt>Tiền mặt</dt>
          <dd><strong>{formatRiskValue(cash)}</strong></dd>
          {cash.value === null ? <dd>{cash.reason === "no_positions" ? emptyReason : metricReason(cash)}</dd> : null}
        </div>
      </dl>
      <div className="risk-weight-tables">
        <WeightTable caption="Theo mã" header="Mã" rows={symbols} rowKey={(row) => row.symbol} emptyReason={emptyReason} />
        <WeightTable
          caption="Theo ngành"
          header="Ngành"
          rows={sectors}
          rowKey={(row) => row.sector}
          rowLabel={(row) => sectorLabel(row.sector)}
          emptyReason={emptyReason}
        />
      </div>
    </section>
  );
}

function WeightTable<T extends RiskMetric>({ caption, header, rows, rowKey, rowLabel, emptyReason }: {
  caption: string;
  header: string;
  rows: T[];
  rowKey: (row: T) => string;
  rowLabel?: (row: T) => string;
  emptyReason: string;
}) {
  return (
    <div className="v2-table-wrap">
      <table className="v2-table risk-weight-table">
        <caption>{caption}</caption>
        <thead>
          <tr><th scope="col">{header}</th><th scope="col">Tỷ trọng</th></tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={2}>{emptyReason}</td></tr>
          ) : rows.map((row) => (
            <tr key={rowKey(row)} data-status={row.status}>
              <th scope="row">{rowLabel ? rowLabel(row) : rowKey(row)}</th>
              <td>
                {formatRiskValue(row)}
                {row.value === null ? <small className="v2-metric-reason">{metricReason(row)}</small> : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Correlation({ correlation }: { correlation: RiskAnalytics["correlation"] }) {
  const { symbols, symbols_total: total, matrix, reason, status } = correlation;
  const [selected, setSelected] = useState<CorrelationCell | null>(null);

  return (
    <section className="v2-card v2-section risk-panel" aria-labelledby="v2-risk-correlation" data-status={status}>
      <h2 id="v2-risk-correlation">Tương quan Pearson</h2>
      {reason ? <p className="v2-muted">{riskReasonText[reason]}</p> : null}
      {symbols.length > 0 ? (
        <>
          {total > symbols.length ? <p className="v2-muted">Hiển thị {symbols.length} / {total} mã đang nắm giữ.</p> : null}
          <div className="risk-legend" aria-label="Thang màu tương quan từ −1 đến 1">
            <span>−1</span><span className="risk-gradient" aria-hidden="true" /><span>1</span>
          </div>
          <div className="v2-table-wrap" tabIndex={0} role="region" aria-label="Bảng tương quan có thể cuộn ngang">
            <table className="v2-table risk-heatmap">
              <caption className="v2-visually-hidden">Hệ số tương quan theo cặp mã</caption>
              <thead>
                <tr><th scope="col">Mã</th>{symbols.map((symbol) => <th scope="col" key={symbol}>{symbol}</th>)}</tr>
              </thead>
              <tbody>
                {matrix.map((row, index) => (
                  <tr key={symbols[index]}>
                    <th scope="row">{symbols[index]}</th>
                    {row.map((cell) => (
                      <td key={cell.pair[1]} data-status={cell.status}>
                        <button
                          className="risk-cell"
                          type="button"
                          style={{ backgroundColor: heatColor(cell.value) }}
                          aria-pressed={selected === cell}
                          aria-label={`${cell.pair.join(" / ")} · ${formatRiskValue(cell)} · ${cell.observations} cặp quan sát${cell.reason ? ` · ${riskReasonText[cell.reason]}` : ""}`}
                          onClick={() => setSelected(cell)}
                        >
                          <span>{formatRiskValue(cell)}</span>
                          {cell.reason ? <small>{heatmapReason[cell.reason] ?? riskReasonText[cell.reason]}</small> : null}
                        </button>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="risk-cell-detail" aria-live="polite">
            {selected !== null ? (
              <>
                <p><strong>{selected.pair.join(" / ")}</strong> · {formatRiskValue(selected)} · {selected.observations} cặp quan sát</p>
                {selected.reason ? <p>{riskReasonText[selected.reason]}</p> : null}
                {selected.missing_prices.length > 0 ? (
                  <details open>
                    <summary>Giá thiếu của cặp mã</summary>
                    <MissingPrices prices={selected.missing_prices} total={selected.missing_prices.length} />
                  </details>
                ) : null}
              </>
            ) : <p>Chọn một ô để xem số cặp quan sát và giá thiếu.</p>}
          </div>
        </>
      ) : null}
    </section>
  );
}
