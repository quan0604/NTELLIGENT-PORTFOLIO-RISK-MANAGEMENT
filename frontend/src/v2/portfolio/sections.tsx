import { useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { createPortfolio } from "../../api/resources";
import type { Holdings, Portfolio } from "../../api/types";
import {
  dimensions,
  periods,
  type Allocation,
  type DashboardData,
  type Dimension,
  type MissingPrice,
  type PeriodChoice,
  type Performance,
  type Valuation,
} from "../../features/dashboard/dashboard-data";
import { getPerformanceView, reasonText } from "../../features/dashboard/dashboard-view";
import { isSharedStatus } from "../status";
import { EmptyState, ErrorState, HttpStatusState, MetricValue } from "../components/States";
import { formatPercent, formatQuantity, formatUsd } from "./format";
import { priceNotice, type PriceStatusView } from "./priceNotice";

export const periodLabels: Record<PeriodChoice, string> = {
  "1D": "Ngày", "1M": "1 tháng", "3M": "3 tháng", "6M": "6 tháng",
  "YTD": "Từ đầu năm", "1Y": "1 năm", "ALL": "Tất cả",
};
export const dimensionLabels: Record<Dimension, string> = { symbol: "Mã", asset_type: "Loại", sector: "Ngành" };

const sourceLabels: Record<string, string> = {
  mixed: "Nhiều nguồn",
  fixture: "Bộ dữ liệu mẫu",
  csv: "Tệp CSV",
  twelvedata: "Twelve Data",
};

export function sourceLabel(source: string | null): string {
  if (source === null) return "Không dùng giá thị trường";
  return sourceLabels[source] ?? source;
}

/** Lỗi tải: mã HTTP chuẩn dùng nội dung của L2; lỗi khác hiện thông điệp kèm mã yêu cầu. */
export function ErrorView({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  if (error instanceof ApiError && isSharedStatus(error.status)) {
    const retryAfter = error.retryAfterSeconds === undefined ? null : String(error.retryAfterSeconds);
    return <HttpStatusState status={error.status} retryAfter={retryAfter} onRetry={onRetry} />;
  }
  return (
    <ErrorState
      title="Không tải được dữ liệu"
      body={messageWithRequestId(error, "Thử lại sau ít phút.")}
      onRetry={onRetry}
    />
  );
}

export function PeriodControl({ period, onChange }: { period: PeriodChoice; onChange: (value: PeriodChoice) => void }) {
  return (
    <div className="v2-segment" role="group" aria-label="Kỳ hiệu suất">
      {periods.map((choice) => (
        <button key={choice} type="button" aria-pressed={period === choice} onClick={() => onChange(choice)}>
          {periodLabels[choice]}
        </button>
      ))}
    </div>
  );
}

export function DimensionControl({ dimension, onChange }: { dimension: Dimension; onChange: (value: Dimension) => void }) {
  return (
    <div className="v2-segment" role="group" aria-label="Chiều phân bổ">
      {dimensions.map((choice) => (
        <button key={choice} type="button" aria-pressed={dimension === choice} onClick={() => onChange(choice)}>
          {dimensionLabels[choice]}
        </button>
      ))}
    </div>
  );
}

export function PortfolioHeader({ portfolio }: { portfolio: Portfolio }) {
  return (
    <header className="v2-page-head">
      <p className="v2-eyebrow">Danh mục · {portfolio.base_currency}</p>
      <h1>{portfolio.name}</h1>
      <p className="v2-muted">{portfolio.description || "Chưa có mô tả."}</p>
      <p className="v2-muted">{portfolio.transaction_count} giao dịch</p>
    </header>
  );
}

/** Ngày giá mới nhất và phiên kỳ vọng, đều lấy từ API. Thiếu ngày mới nhất thì hiện "—" kèm lý do. */
export function PriceStatusBlock({ status }: { status: PriceStatusView }) {
  const notice = priceNotice(status);
  return (
    <div className="v2-price-status">
      <dl className="v2-kv">
        <div>
          <dt>Ngày giá mới nhất</dt>
          <dd>
            <MetricValue value={status.latest_session_date} missingReason="Kho giá chưa có dữ liệu" />
          </dd>
        </div>
        <div>
          <dt>Phiên kỳ vọng</dt>
          <dd>{status.expected_session_date}</dd>
        </div>
      </dl>
      {notice !== null ? (
        <p className="v2-notice v2-notice-warn" role="status">{notice}</p>
      ) : null}
    </div>
  );
}

function MissingPrices({ prices, total }: { prices: MissingPrice[]; total: number }) {
  if (total === 0) return null;
  return (
    <section className="v2-card" aria-labelledby="v2-missing-prices-title">
      <h3 id="v2-missing-prices-title">Giá thiếu tại ngày chốt</h3>
      <ul className="v2-list">
        {prices.map((price) => (
          <li key={`${price.symbol}:${price.date}`}>{price.symbol} · {price.date}</li>
        ))}
      </ul>
      {total > prices.length ? <p className="v2-muted">Còn {total - prices.length} cặp mã/phiên khác.</p> : null}
    </section>
  );
}

export function OverviewSection({ valuation, priceStatus }: { valuation: Valuation; priceStatus: PriceStatusView }) {
  const reason = valuation.data_reason ? reasonText[valuation.data_reason] : "Chưa có dữ liệu định giá";
  return (
    <section className="v2-card v2-section" aria-labelledby="v2-overview-title">
      <h2 id="v2-overview-title">Tổng quan</h2>
      <dl className="v2-kv">
        <div>
          <dt>Chốt phiên</dt>
          <dd><time dateTime={valuation.as_of}>{valuation.as_of}</time></dd>
        </div>
        <div>
          <dt>Nguồn giá định giá</dt>
          <dd>{sourceLabel(valuation.price_source)}</dd>
        </div>
      </dl>
      <PriceStatusBlock status={priceStatus} />
      <MissingPrices prices={valuation.missing_prices} total={valuation.missing_prices_total} />
      <div className="v2-metric-grid">
        <div className="v2-metric-card">
          <p>Giá trị tài sản ròng (NAV)</p>
          <MetricValue value={formatUsd(valuation.nav)} missingReason={reason} />
        </div>
        <div className="v2-metric-card">
          <p>Tiền mặt</p>
          <MetricValue value={formatUsd(valuation.cash)} missingReason="Chưa có số dư tiền" />
        </div>
        <div className="v2-metric-card">
          <p>Lãi/lỗ đã thực hiện</p>
          <MetricValue value={formatUsd(valuation.realized_pnl, true)} missingReason="Chưa có dữ liệu" />
        </div>
        <div className="v2-metric-card">
          <p>Lãi/lỗ chưa thực hiện</p>
          <MetricValue
            value={formatUsd(valuation.unrealized_pnl, true)}
            missingReason={valuation.unrealized_pnl === null ? reason : "Chưa có dữ liệu"}
          />
        </div>
      </div>
    </section>
  );
}

export function PerformanceSection({ performance, period }: { performance: Performance; period: PeriodChoice }) {
  const view = getPerformanceView(performance, period);
  const periodText = view.start === view.end ? view.end : `${view.start} – ${view.end}`;
  return (
    <section className="v2-card v2-section" aria-labelledby="v2-performance-title">
      <h2 id="v2-performance-title">Hiệu suất</h2>
      <p className="v2-muted">Kỳ {periodText} · Nguồn giá: {sourceLabel(performance.price_source)}</p>
      <div className="v2-metric-grid">
        <div className="v2-metric-card">
          <p>{period === "1D" ? "Lợi suất ngày" : "Lợi suất theo thời gian (TWR)"}</p>
          <MetricValue value={formatPercent(view.value, true)} missingReason={view.reason ?? "Chưa đủ dữ liệu"} />
        </div>
        <div className="v2-metric-card">
          <p>Nạp/rút ròng</p>
          <MetricValue value={formatUsd(view.flow, true)} missingReason="Chưa có dữ liệu dòng tiền" />
        </div>
        <div className="v2-metric-card">
          <p>NAV đầu kỳ</p>
          <MetricValue value={formatUsd(performance.baseline?.nav ?? null)} missingReason="Chưa có NAV đầu kỳ" />
        </div>
      </div>
      {view.points.length === 0 ? (
        <EmptyState title="Chưa có chuỗi theo ngày" body="Kỳ này chưa có phiên nào được định giá." />
      ) : (
        <div className="v2-table-wrap">
          <table className="v2-table">
            <caption className="v2-visually-hidden">NAV và lợi suất theo ngày trong kỳ</caption>
            <thead>
              <tr><th scope="col">Ngày</th><th scope="col">NAV</th><th scope="col">Lợi suất ngày</th></tr>
            </thead>
            <tbody>
              {view.points.map((point) => (
                <tr key={point.date}>
                  <th scope="row">{point.date}</th>
                  <td><MetricValue value={formatUsd(point.nav)} missingReason="Thiếu giá" /></td>
                  <td><MetricValue value={formatPercent(point.daily_return, true)} missingReason="Thiếu giá hoặc NAV đầu kỳ" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function AllocationSection({
  allocation,
  dimension,
  onDimensionChange,
}: {
  allocation: Allocation;
  dimension: Dimension;
  onDimensionChange: (value: Dimension) => void;
}) {
  return (
    <section className="v2-card v2-section" aria-labelledby="v2-allocation-title">
      <div className="v2-section-head">
        <h2 id="v2-allocation-title">Phân bổ</h2>
        <DimensionControl dimension={dimension} onChange={onDimensionChange} />
      </div>
      <p className="v2-muted">Theo {dimensionLabels[dimension].toLowerCase()} · tại {allocation.as_of}</p>
      {allocation.items.length === 0 && allocation.cash.value === null ? (
        <EmptyState title="Chưa có vị thế để phân bổ" body="Danh mục chưa có giá trị để chia theo chiều này." />
      ) : (
        <div className="v2-table-wrap">
          <table className="v2-table">
            <caption className="v2-visually-hidden">Giá trị và tỷ trọng theo {dimensionLabels[dimension].toLowerCase()}</caption>
            <thead>
              <tr><th scope="col">{dimensionLabels[dimension]}</th><th scope="col">Giá trị</th><th scope="col">Tỷ trọng</th></tr>
            </thead>
            <tbody>
              {allocation.items.map((item) => (
                <tr key={item.key}>
                  <th scope="row">{item.label}</th>
                  <td><MetricValue value={formatUsd(item.value)} missingReason="Thiếu giá đóng cửa" /></td>
                  <td><MetricValue value={formatPercent(item.weight.value)} missingReason="Chưa tính được" /></td>
                </tr>
              ))}
              <tr>
                <th scope="row">Tiền mặt</th>
                <td><MetricValue value={formatUsd(allocation.cash.value)} missingReason="Chưa có số dư tiền" /></td>
                <td><MetricValue value={formatPercent(allocation.cash.weight.value)} missingReason="Chưa tính được" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function HoldingsSection({ holdings }: { holdings: Holdings }) {
  return (
    <section className="v2-card v2-section" aria-labelledby="v2-holdings-title">
      <h2 id="v2-holdings-title">Nắm giữ</h2>
      <p className="v2-muted">Tại ngày chốt {holdings.as_of}</p>
      <div className="v2-metric-grid">
        <div className="v2-metric-card">
          <p>Tiền mặt</p>
          <MetricValue value={formatUsd(holdings.cash)} missingReason="Chưa có số dư tiền" />
        </div>
        <div className="v2-metric-card">
          <p>Lãi/lỗ đã thực hiện</p>
          <MetricValue value={formatUsd(holdings.realized_pnl, true)} missingReason="Chưa có dữ liệu" />
        </div>
      </div>
      {holdings.positions.length === 0 ? (
        <EmptyState title="Chưa có vị thế" body="Danh mục chưa có mã nào còn số lượng nắm giữ." />
      ) : (
        <div className="v2-table-wrap">
          <table className="v2-table">
            <caption className="v2-visually-hidden">Vị thế đang nắm giữ</caption>
            <thead>
              <tr>
                <th scope="col">Mã</th>
                <th scope="col">Số lượng</th>
                <th scope="col">Giá vốn bình quân</th>
                <th scope="col">Chi phí gốc</th>
                <th scope="col">Lãi/lỗ đã thực hiện</th>
              </tr>
            </thead>
            <tbody>
              {holdings.positions.map((position) => (
                <tr key={position.symbol}>
                  <th scope="row">{position.symbol}</th>
                  <td><MetricValue value={formatQuantity(position.quantity)} missingReason="Chưa có số lượng" /></td>
                  <td><MetricValue value={formatUsd(position.average_cost)} missingReason="Chưa có giá vốn" /></td>
                  <td><MetricValue value={formatUsd(position.cost_basis)} missingReason="Chưa có chi phí" /></td>
                  <td><MetricValue value={formatUsd(position.realized_pnl, true)} missingReason="Chưa có dữ liệu" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** Nội dung số liệu của một danh mục khi đã tải xong. Tách riêng để kiểm thử không cần mạng. */
export function PortfolioNumbers({
  data,
  holdings,
  period,
  dimension,
  onDimensionChange,
}: {
  data: DashboardData;
  holdings: Holdings;
  period: PeriodChoice;
  dimension: Dimension;
  onDimensionChange: (value: Dimension) => void;
}) {
  return (
    <>
      <OverviewSection valuation={data.valuation} priceStatus={data.priceStatus} />
      <PerformanceSection performance={data.performance} period={period} />
      <AllocationSection allocation={data.allocation} dimension={dimension} onDimensionChange={onDimensionChange} />
      <HoldingsSection holdings={holdings} />
    </>
  );
}

/** Tạo danh mục mới. Tên bắt buộc; mã CSRF lấy từ phiên hiện tại. */
export function CreatePortfolioForm({
  csrfToken,
  onCreated,
}: {
  csrfToken: string | null;
  onCreated: (portfolioId: string) => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [nameError, setNameError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed === "") {
      setNameError("Nhập tên danh mục.");
      return;
    }
    if (csrfToken === null) {
      setSubmitError("Chưa sẵn sàng mã bảo vệ phiên. Tải lại trang rồi thử lại.");
      return;
    }
    setNameError(null);
    setSubmitError(null);
    setSubmitting(true);
    try {
      const created = await createPortfolio({ name: trimmed, description: description.trim() || null }, csrfToken);
      setName("");
      setDescription("");
      onCreated(created.id);
    } catch (error: unknown) {
      setSubmitError(messageWithRequestId(error, "Không tạo được danh mục."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="v2-form" onSubmit={submit} aria-labelledby="v2-create-title" noValidate>
      <h2 id="v2-create-title">Tạo danh mục mới</h2>
      <label className="v2-field">
        <span>Tên danh mục</span>
        <input
          className="v2-input"
          value={name}
          onChange={(event) => setName(event.currentTarget.value)}
          aria-invalid={nameError !== null}
          aria-describedby={nameError !== null ? "v2-create-name-error" : undefined}
        />
      </label>
      {nameError !== null ? <p id="v2-create-name-error" className="v2-field-error">{nameError}</p> : null}
      <label className="v2-field">
        <span>Mô tả (không bắt buộc)</span>
        <textarea className="v2-input" value={description} onChange={(event) => setDescription(event.currentTarget.value)} rows={3} />
      </label>
      {submitError !== null ? <p className="v2-field-error" role="alert">{submitError}</p> : null}
      <button type="submit" className="v2-button" disabled={submitting || csrfToken === null}>
        {submitting ? "Đang tạo…" : "Tạo danh mục"}
      </button>
    </form>
  );
}
