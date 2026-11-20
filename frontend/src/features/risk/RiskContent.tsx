import { useState } from "react";
import { ApiError } from "../../api/client";
import type { MissingPrice } from "../dashboard/dashboard-data";
import { formatRiskValue, riskPeriods, riskReasonText } from "./risk-data";
import type { CorrelationCell, RiskAnalytics, RiskMetric, RiskReason } from "./risk-data";
import "./risk.css";

const metricLabels = {
  volatility: "Volatility",
  sharpe: "Sharpe",
  max_drawdown: "Mức sụt giảm tối đa (MDD)",
} as const;

const priceSources: Record<string, string> = {
  fixture: "Bộ dữ liệu mẫu",
  csv: "Tệp CSV",
  twelvedata: "Twelve Data",
  mixed: "Nhiều nguồn",
};

function formatPeriod({ type, start, end }: RiskMetric["period"]): string {
  return `${riskPeriods[type]} · ${start === end ? end : `${start} – ${end}`}`;
}

function metricReason(metric: RiskMetric): string {
  return metric.reason ? riskReasonText[metric.reason] : "Chưa xác định.";
}

export function RiskError({ error, message, onRetry }: { error: Error; message: string; onRetry?: () => void }) {
  const details = error instanceof ApiError ? error.details : [];
  return (
    <div className="notice notice-error" role="alert">
      <div>
        <strong>Không tải được dữ liệu rủi ro.</strong>
        <p>{message}</p>
        {details.length > 0 && (
          <ul>{details.map(({ field, code, message }, index) => <li key={`${field}:${code}:${index}`}>{message}</li>)}</ul>
        )}
      </div>
      {onRetry && <button className="text-button" type="button" onClick={onRetry}>Thử lại</button>}
    </div>
  );
}

export function RiskContent({ data }: { data: RiskAnalytics }) {
  const source = data.price_source;

  return (
    <>
      <dl className="risk-summary">
        <div><dt>Phiên chốt XNYS</dt><dd><time dateTime={data.as_of}>{data.as_of}</time></dd></div>
        <div><dt>Kỳ hiệu lực</dt><dd>{formatPeriod(data.period)}</dd></div>
        <div><dt>Nguồn giá</dt><dd>{source === null ? "Không dùng giá thị trường" : priceSources[source] ?? source}</dd></div>
        {data.is_simulated && <div className="risk-source-tag"><dt className="sr-only">Loại dữ liệu</dt><dd>Dữ liệu mô phỏng</dd></div>}
      </dl>
      {data.data_reason === "no_transactions" && (
        <p className="notice notice-info" role="status">{riskReasonText.no_transactions}</p>
      )}
      {data.missing_prices_total > 0 && (
        <details className="notice notice-warning risk-missing">
          <summary>Thiếu giá đóng cửa tại {data.missing_prices_total} cặp mã và phiên</summary>
          <MissingPrices prices={data.missing_prices} total={data.missing_prices_total} />
        </details>
      )}

      <section className="risk-section" aria-label="Chỉ số rủi ro">
        <div className="risk-metrics">
          {(Object.keys(metricLabels) as (keyof typeof metricLabels)[]).map(key => {
            const metric = data.metrics[key];
            return (
              <article className="page-card risk-metric" key={key} data-status={metric.status}>
                <h2>{metricLabels[key]}</h2>
                <strong>{formatRiskValue(metric)}</strong>
                {metric.value === null && <p>{metricReason(metric)}</p>}
                <dl>
                  <div><dt>Đơn vị</dt><dd>{metric.unit === "percent" ? "%" : "Tỷ số"}</dd></div>
                  <div><dt>Số quan sát</dt><dd>{metric.observations ?? "—"}</dd></div>
                  <div><dt>Phiên chốt</dt><dd><time dateTime={metric.as_of}>{metric.as_of}</time></dd></div>
                  <div><dt>Kỳ tính</dt><dd>{formatPeriod(metric.period)}</dd></div>
                </dl>
              </article>
            );
          })}
        </div>
        <p className="risk-footnote">Quy đổi {data.parameters.annualization_days} phiên mỗi năm · Lãi suất phi rủi ro {formatRiskValue({ value: data.parameters.risk_free_rate, unit: "percent" })}</p>
      </section>

      <Concentration concentration={data.concentration} asOf={data.as_of} />
      <Correlation key={`${data.portfolio_id}:${data.as_of}:${data.period.type}`} correlation={data.correlation} />
    </>
  );
}

function MissingPrices({ prices, total = prices.length }: { prices: MissingPrice[]; total?: number }) {
  return (
    <>
      <ul className="risk-price-list">
        {prices.map(price => <li key={`${price.symbol}:${price.date}`}>{price.symbol} · <time dateTime={price.date}>{price.date}</time></li>)}
      </ul>
      {total > prices.length && <p>Còn {total - prices.length} cặp mã và phiên ngoài danh sách phản hồi.</p>}
    </>
  );
}

function Concentration({ concentration, asOf }: { concentration: RiskAnalytics["concentration"]; asOf: string }) {
  const { largest_position: largest, largest_position_symbol: symbol, cash_weight: cash, by_symbol: symbols, by_sector: sectors } = concentration;
  const emptyReason = largest.reason === "no_positions" && cash.value === null
    ? "NAV bằng 0 tại ngày chốt."
    : metricReason(largest);

  return (
    <section className="page-card risk-panel" aria-labelledby="risk-concentration">
      <h2 id="risk-concentration">Tập trung vốn</h2>
      <p className="risk-footnote">Tỷ trọng theo NAV tại phiên <time dateTime={asOf}>{asOf}</time></p>
      <dl className="risk-weights">
        <div data-status={largest.status}>
          <dt>Vị thế lớn nhất{symbol && ` · ${symbol}`}</dt>
          <dd><strong>{formatRiskValue(largest)}</strong></dd>
          {largest.value === null && <dd>{emptyReason}</dd>}
        </div>
        <div data-status={cash.status}>
          <dt>Tiền mặt</dt>
          <dd><strong>{formatRiskValue(cash)}</strong></dd>
          {cash.value === null && <dd>{cash.reason === "no_positions" ? emptyReason : metricReason(cash)}</dd>}
        </div>
      </dl>
      <div className="risk-weight-tables">
        <WeightTable name="Theo mã" header="Mã" rows={symbols} rowKey={row => row.symbol} emptyReason={emptyReason} />
        <WeightTable
          name="Theo ngành"
          header="Ngành"
          rows={sectors}
          rowKey={row => row.sector}
          rowLabel={row => sectorLabel(row.sector)}
          emptyReason={emptyReason}
        />
      </div>
    </section>
  );
}

// Hợp đồng trả khóa `unclassified`; giao diện T13 hiển thị nhãn tiếng Việt.
const sectorLabel = (sector: string): string => (sector === "unclassified" ? "Chưa phân loại" : sector);

function WeightTable<T extends RiskMetric>({ name, header, rows, rowKey, rowLabel, emptyReason }: {
  name: string;
  header: string;
  rows: T[];
  rowKey: (row: T) => string;
  rowLabel?: (row: T) => string;
  emptyReason: string;
}) {
  return (
    <div className="risk-table-wrap">
      <table className="risk-weight-table">
        <caption>{name}</caption>
        <thead><tr><th scope="col">{header}</th><th scope="col">Tỷ trọng</th></tr></thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={2}>{emptyReason}</td></tr>
          ) : rows.map(row => (
            <tr key={rowKey(row)} data-status={row.status}>
              <th scope="row">{rowLabel ? rowLabel(row) : rowKey(row)}</th>
              <td>{formatRiskValue(row)}{row.value === null && <small>{metricReason(row)}</small>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const heatmapReason: Partial<Record<RiskReason, string>> = {
  insufficient_observations: "Thiếu mẫu",
  zero_variance: "Phương sai 0",
};

function heatColor(value: string | null): string | undefined {
  if (value === null) return undefined;
  const magnitude = Math.round(Math.abs(Number(value)) * 100);
  return `color-mix(in srgb, ${Number(value) < 0 ? "#ecab9a" : "#80c7ad"} ${magnitude}%, #f5f8f6)`;
}

function Correlation({ correlation }: { correlation: RiskAnalytics["correlation"] }) {
  const { symbols, symbols_total: total, matrix, reason, status } = correlation;
  const [selected, setSelected] = useState<CorrelationCell | null>(null);

  return (
    <section className="page-card risk-panel" aria-labelledby="risk-correlation" data-status={status}>
      <h2 id="risk-correlation">Tương quan Pearson</h2>
      {reason && <p className="risk-footnote">{riskReasonText[reason]}</p>}
      {symbols.length > 0 && (
        <>
          {total > symbols.length && <p className="risk-footnote">Hiển thị {symbols.length} / {total} mã đang nắm giữ.</p>}
          <div className="risk-legend" aria-label="Thang màu tương quan từ −1 đến 1">
            <span>−1</span><span className="risk-gradient" aria-hidden="true" /><span>1</span>
          </div>
          <div className="risk-table-wrap" tabIndex={0} role="region" aria-label="Bảng tương quan có thể cuộn ngang">
            <table className="risk-heatmap">
              <caption className="sr-only">Hệ số tương quan theo cặp mã</caption>
              <thead><tr><th scope="col">Mã</th>{symbols.map(symbol => <th scope="col" key={symbol}>{symbol}</th>)}</tr></thead>
              <tbody>{matrix.map((row, index) => (
                <tr key={symbols[index]}>
                  <th scope="row">{symbols[index]}</th>
                  {row.map(cell => (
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
                        {cell.reason && <small>{heatmapReason[cell.reason] ?? riskReasonText[cell.reason]}</small>}
                      </button>
                    </td>
                  ))}
                </tr>
              ))}</tbody>
            </table>
          </div>
          <div className="risk-cell-detail" aria-live="polite">
            {selected ? (
              <>
                <p><strong>{selected.pair.join(" / ")}</strong> · {formatRiskValue(selected)} · {selected.observations} cặp quan sát</p>
                {selected.reason && <p>{riskReasonText[selected.reason]}</p>}
                {selected.missing_prices.length > 0 && (
                  <details open>
                    <summary>Giá thiếu của cặp mã</summary>
                    <MissingPrices prices={selected.missing_prices} />
                  </details>
                )}
              </>
            ) : <p>Chọn một ô để xem số cặp quan sát và giá thiếu.</p>}
          </div>
        </>
      )}
    </section>
  );
}
