import { useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { createPortfolio } from "../../api/resources";
import type { CashBalance, Currency, Holdings, Portfolio } from "../../api/types";
import {
  AllocationValidationError,
  dimensions,
  periods,
  type Allocation,
  type CarriedPrice,
  type DashboardData,
  type Dimension,
  type MissingPrice,
  type PeriodChoice,
  type Performance,
  type Valuation,
} from "../../features/dashboard/dashboard-data";
import { dimensionLabels, getPerformanceView, reasonText } from "../../features/dashboard/dashboard-view";
import { isSharedStatus } from "../status";
import { EmptyState, ErrorState, HttpStatusState, MetricValue } from "../components/States";
import { formatMoney, formatPercent, formatQuantity, formatUnitPrice } from "./format";
import { priceNotice, type PriceStatusView } from "./priceNotice";

export const periodLabels: Record<PeriodChoice, string> = {
  "1D": "Ngày", "1M": "1 tháng", "3M": "3 tháng", "6M": "6 tháng",
  "YTD": "Từ đầu năm", "1Y": "1 năm", "ALL": "Tất cả",
};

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
  if (error instanceof AllocationValidationError) {
    return <ErrorState title="Không tải được phân bổ" body={messageWithRequestId(error, error.message)} onRetry={onRetry} />;
  }
  if (error instanceof ApiError && error.status === 422) {
    const detail = error.details.find((item) => item.field === "primary_exchange");
    if (detail || error.code === "primary_exchange_required") {
      return <ErrorState title="Kiểm tra sàn chính" body={detail?.message ?? error.message} />;
    }
  }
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

function MissingPrices({
  prices, total, title, titleId,
}: {
  prices: MissingPrice[];
  total: number;
  title: string;
  titleId: string;
}) {
  if (total === 0) return null;
  return (
    <section className="v2-card" aria-labelledby={titleId}>
      <h3 id={titleId}>{title}</h3>
      <ul className="v2-list">
        {prices.map((price) => (
          <li key={`${price.symbol}:${price.date}`}>{price.symbol} · {price.date}</li>
        ))}
      </ul>
      {total > prices.length ? <p className="v2-muted">Còn {total - prices.length} cặp mã/phiên khác.</p> : null}
    </section>
  );
}

const missingFx = "Thiếu tỷ giá để quy đổi tiền mặt";

function MissingFxBlock({
  items,
  title,
  titleId,
}: {
  items: { base: string; quote: string; date: string }[];
  title: string;
  titleId: string;
}) {
  if (items.length === 0) return null;
  return (
    <section className="v2-card" aria-labelledby={titleId}>
      <h3 id={titleId}>{title}</h3>
      <ul className="v2-list">
        {items.map((item) => (
          <li key={`${item.base}:${item.quote}:${item.date}`}>
            {item.base}/{item.quote} · <time dateTime={item.date}>{item.date}</time>
          </li>
        ))}
      </ul>
      <p className="v2-muted">Các giá trị quy đổi liên quan hiển thị — cho đến khi có tỷ giá.</p>
    </section>
  );
}

function CashBreakdown({ balances, baseCurrency }: { balances?: CashBalance[]; baseCurrency: Currency }) {
  if (!balances?.length) return null;
  return (
    <ul aria-label="Số dư theo đồng tiền" className="v2-list">
      {balances.map(({ currency, amount, amount_base }) => (
        <li key={currency}>
          {formatMoney(amount, currency)}
          {amount_base === null
            ? ` · — ${missingFx.toLowerCase()}`
            : amount_base === undefined
              ? ""
              : ` · ${formatMoney(amount_base, baseCurrency)} quy đổi`}
        </li>
      ))}
    </ul>
  );
}

function CarriedPrices({ prices, positions }: { prices?: CarriedPrice[]; positions: Valuation["positions"] }) {
  if (!prices?.length) return null;
  return (
    <details className="v2-disclosure">
      <summary>Giá phiên trước ({prices.length})</summary>
      <ul className="v2-list">
        {prices.map(({ symbol, exchange, date, price_date, close }) => {
          const currency = positions.find((position) => position.symbol === symbol && position.exchange === exchange)?.currency;
          const displayPrice = currency ? formatMoney(close, currency) : (formatQuantity(close) ?? close);
          return (
            <li key={`${symbol}:${exchange}:${date}`}>
              {symbol} ({exchange}) · Phiên {date}: {displayPrice} · <time dateTime={price_date}>{price_date}</time>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

function CalendarLabel({ calendar, primaryExchange }: { calendar?: "union" | "primary"; primaryExchange?: string | null }) {
  if (calendar === undefined) return null;
  return <p className="v2-muted">Lịch: {calendar === "primary" ? primaryExchange : "Hợp nhất"}</p>;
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
      <CalendarLabel calendar={valuation.calendar} primaryExchange={valuation.primary_exchange} />
      <PriceStatusBlock status={priceStatus} />
      <CarriedPrices prices={valuation.carry_forward} positions={valuation.positions} />
      <MissingPrices
        prices={valuation.missing_prices}
        total={valuation.missing_prices_total}
        title="Giá thiếu tại ngày chốt"
        titleId="v2-valuation-missing-prices-title"
      />
      <MissingFxBlock
        items={valuation.missing_fx ?? []}
        title="Thiếu tỷ giá tại ngày chốt"
        titleId="v2-valuation-missing-fx-title"
      />
      <div className="v2-metric-grid">
        <div className="v2-metric-card">
          <p>Giá trị tài sản ròng (NAV)</p>
          <MetricValue value={formatMoney(valuation.nav, valuation.currency)} missingReason={reason} />
        </div>
        <div className="v2-metric-card">
          <p>{valuation.cash_total_base === undefined ? "Tiền mặt" : "Tiền mặt quy đổi"}</p>
          <MetricValue
            value={formatMoney(valuation.cash_total_base === undefined ? valuation.cash : valuation.cash_total_base, valuation.currency)}
            missingReason={valuation.cash_total_base === null ? missingFx : "Chưa có số dư tiền"}
          />
          <CashBreakdown balances={valuation.cash_by_currency} baseCurrency={valuation.base_currency ?? valuation.currency} />
        </div>
        <div className="v2-metric-card">
          <p>Lãi/lỗ đã thực hiện</p>
          <MetricValue value={formatMoney(valuation.realized_pnl, valuation.currency, true)} missingReason="Chưa có dữ liệu" />
        </div>
        <div className="v2-metric-card">
          <p>Lãi/lỗ chưa thực hiện</p>
          <MetricValue
            value={formatMoney(valuation.unrealized_pnl, valuation.currency, true)}
            missingReason={valuation.unrealized_pnl === null ? reason : "Chưa có dữ liệu"}
          />
        </div>
        {valuation.unrealized_price_gain_base !== undefined ? (
          <div className="v2-metric-card">
            <p>Lãi do giá (quy đổi)</p>
            <MetricValue
              value={formatMoney(valuation.unrealized_price_gain_base, valuation.base_currency ?? valuation.currency, true)}
              missingReason={valuation.data_reason === "missing_fx" ? reasonText.missing_fx : "Thiếu giá đóng cửa"}
            />
          </div>
        ) : null}
        {valuation.unrealized_fx_gain_base !== undefined ? (
          <div className="v2-metric-card">
            <p>Lãi do tỷ giá vị thế</p>
            <MetricValue
              value={formatMoney(valuation.unrealized_fx_gain_base, valuation.base_currency ?? valuation.currency, true)}
              missingReason={reasonText.missing_fx}
            />
          </div>
        ) : null}
        {valuation.cash_fx_gain_base !== undefined ? (
          <div className="v2-metric-card">
            <p>Lãi tỷ giá tiền mặt</p>
            <MetricValue
              value={formatMoney(valuation.cash_fx_gain_base, valuation.base_currency ?? valuation.currency, true)}
              missingReason={reasonText.missing_fx}
            />
          </div>
        ) : null}
      </div>
    </section>
  );
}

export function PerformanceSection({
  performance, period, positions = [],
}: { performance: Performance; period: PeriodChoice; positions?: Valuation["positions"] }) {
  const view = getPerformanceView(performance, period);
  const periodText = view.start === view.end ? view.end : `${view.start} – ${view.end}`;
  return (
    <section className="v2-card v2-section" aria-labelledby="v2-performance-title">
      <h2 id="v2-performance-title">Hiệu suất</h2>
      <p className="v2-muted">Kỳ {periodText} · Nguồn giá: {sourceLabel(performance.price_source)}</p>
      <CalendarLabel calendar={performance.calendar} primaryExchange={performance.primary_exchange} />
      <CarriedPrices prices={performance.carry_forward} positions={positions} />
      <div className="v2-metric-grid">
        <div className="v2-metric-card">
          <p>{period === "1D" ? "Lợi suất ngày" : "Lợi suất theo thời gian (TWR)"}</p>
          <MetricValue value={formatPercent(view.value, true)} missingReason={view.reason ?? "Chưa đủ dữ liệu"} />
        </div>
        <div className="v2-metric-card">
          <p>Nạp/rút ròng</p>
          <MetricValue value={formatMoney(view.flow, performance.currency, true)} missingReason="Chưa có dữ liệu dòng tiền" />
        </div>
        <div className="v2-metric-card">
          <p>NAV đầu kỳ</p>
          <MetricValue value={formatMoney(performance.baseline?.nav, performance.currency)} missingReason="Chưa có NAV đầu kỳ" />
        </div>
      </div>
      <MissingPrices
        prices={performance.missing_prices}
        total={performance.missing_prices_total}
        title="Giá thiếu trong kỳ hiệu suất"
        titleId="v2-performance-missing-prices-title"
      />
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
                  <td><MetricValue value={formatMoney(point.nav, performance.currency)} missingReason={performance.data_reason === "missing_fx" ? reasonText.missing_fx : "Thiếu giá"} /></td>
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
                <td><MetricValue value={formatMoney(item.value, allocation.currency)} missingReason={allocation.data_reason === "missing_fx" ? reasonText.missing_fx : "Thiếu giá đóng cửa"} /></td>
                <td><MetricValue value={formatPercent(item.weight.value)} missingReason={item.value === null ? "Thiếu dữ liệu" : "Chưa tính được"} /></td>
              </tr>
            ))}
            <tr>
              <th scope="row">Tiền mặt</th>
              <td><MetricValue value={formatMoney(allocation.cash.value, allocation.currency)} missingReason={missingFx} /></td>
              <td><MetricValue value={formatPercent(allocation.cash.weight.value)} missingReason="Chưa tính được" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <MissingFxBlock
        items={allocation.missing_fx ?? []}
        title="Thiếu tỷ giá trong phân bổ"
        titleId="v2-allocation-missing-fx-title"
      />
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
          <p>{holdings.cash_total_base === undefined ? "Tiền mặt" : "Tiền mặt quy đổi"}</p>
          <MetricValue
            value={formatMoney(holdings.cash_total_base === undefined ? holdings.cash : holdings.cash_total_base, holdings.currency)}
            missingReason={holdings.cash_total_base === null ? missingFx : "Chưa có số dư tiền"}
          />
          <CashBreakdown balances={holdings.cash_by_currency} baseCurrency={holdings.base_currency ?? holdings.currency} />
        </div>
        <div className="v2-metric-card">
          <p>Lãi/lỗ đã thực hiện</p>
          <MetricValue value={formatMoney(holdings.realized_pnl, holdings.currency, true)} missingReason="Chưa có dữ liệu" />
        </div>
      </div>
      <MissingFxBlock
        items={holdings.missing_fx ?? []}
        title="Thiếu tỷ giá tại ngày chốt"
        titleId="v2-holdings-missing-fx-title"
      />
      {holdings.positions.length === 0 ? (
        <EmptyState title="Chưa có vị thế" body="Danh mục chưa có mã nào còn số lượng nắm giữ." />
      ) : (
        <div className="v2-table-wrap">
          <table className="v2-table">
            <caption className="v2-visually-hidden">Vị thế đang nắm giữ</caption>
            <thead>
              <tr>
                <th scope="col">Mã / Sàn</th>
                <th scope="col">Số lượng</th>
                <th scope="col">Tiền</th>
                <th scope="col">Tỷ giá</th>
                <th scope="col">Giá vốn bình quân</th>
                <th scope="col">Chi phí gốc</th>
                <th scope="col">Giá trị quy đổi</th>
                <th scope="col">Lãi do giá</th>
                <th scope="col">Lãi do tỷ giá</th>
                <th scope="col">Lãi/lỗ đã thực hiện</th>
              </tr>
            </thead>
            <tbody>
              {holdings.positions.map((position) => {
                const base = holdings.base_currency ?? holdings.currency;
                return (
                  <tr key={`${position.symbol}:${position.exchange ?? ""}`}>
                    <th scope="row">
                      {position.symbol}
                      {position.exchange ? <small className="v2-muted"> · {position.exchange}</small> : null}
                    </th>
                    <td><MetricValue value={formatQuantity(position.quantity)} missingReason="Chưa có số lượng" /></td>
                    <td>{position.currency ?? holdings.currency}</td>
                    <td>
                      <MetricValue
                        value={position.fx_rate ? formatQuantity(position.fx_rate) : null}
                        missingReason="Không dùng tỷ giá"
                      />
                    </td>
                    <td><MetricValue value={formatUnitPrice(position.average_cost, position.currency ?? holdings.currency)} missingReason="Chưa có giá vốn" /></td>
                    <td><MetricValue value={formatMoney(position.cost_basis, position.currency ?? holdings.currency)} missingReason="Chưa có chi phí" /></td>
                    <td><MetricValue value={formatMoney(position.market_value_base, base)} missingReason={holdings.data_status === "missing_fx" ? reasonText.missing_fx : "Thiếu giá đóng cửa"} /></td>
                    <td><MetricValue value={formatMoney(position.unrealized_price_gain_base, base, true)} missingReason={holdings.data_status === "missing_fx" ? reasonText.missing_fx : "Thiếu giá đóng cửa"} /></td>
                    <td><MetricValue value={formatMoney(position.unrealized_fx_gain_base, base, true)} missingReason={reasonText.missing_fx} /></td>
                    <td><MetricValue value={formatMoney(position.realized_pnl, base, true)} missingReason="Chưa có dữ liệu" /></td>
                  </tr>
                );
              })}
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
      <PerformanceSection performance={data.performance} period={period} positions={data.valuation.positions} />
      {data.valuation.calendar === "primary" ? (
        <p className="v2-muted">Phân bổ và nắm giữ dùng lịch mặc định của API tại ngày chốt hiển thị ở từng mục.</p>
      ) : null}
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
  const [baseCurrency, setBaseCurrency] = useState<"USD" | "VND">("USD");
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
      const created = await createPortfolio(
        { name: trimmed, description: description.trim() || null, base_currency: baseCurrency },
        csrfToken,
      );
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
          id="v2-create-name"
          className="v2-input"
          value={name}
          onChange={(event) => setName(event.currentTarget.value)}
          aria-invalid={nameError !== null}
          aria-describedby={nameError !== null ? "v2-create-name-error" : undefined}
        />
      </label>
      {nameError !== null ? <p id="v2-create-name-error" className="v2-field-error">{nameError}</p> : null}
      <label className="v2-field">
        <span>Tiền cơ sở</span>
        <select
          id="v2-create-base-currency"
          className="v2-input"
          value={baseCurrency}
          onChange={(event) => setBaseCurrency(event.currentTarget.value === "VND" ? "VND" : "USD")}
        >
          <option value="USD">USD · đô la Mỹ</option>
          <option value="VND">VND · đồng Việt Nam</option>
        </select>
        <small className="v2-field-help">
          Tiền cơ sở cố định cho danh mục mới. Giá trị quy đổi, NAV và lãi/lỗ hiển thị theo tiền này.
        </small>
      </label>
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
