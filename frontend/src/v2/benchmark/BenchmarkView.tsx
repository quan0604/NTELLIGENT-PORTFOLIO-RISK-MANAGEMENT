import { useEffect, useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getBenchmarkAnalytics, getBenchmarks } from "../../api/resources";
import type { Benchmark, BenchmarkAnalytics, Currency } from "../../api/types";
import { EmptyState, ErrorState, MetricValue, Skeleton } from "../components/States";
import {
  BENCHMARK_PERIODS,
  benchmarkCurrencyNote,
  benchmarkReasonText,
  benchmarkStatusNotice,
  formatRatePercent,
  formatRatio,
  periodLabel,
  type BenchmarkPeriod,
} from "./benchmark-model";
import { BenchmarkChart } from "./BenchmarkChart";
import "../b2.css";

export interface BenchmarkViewProps {
  portfolioId: string;
  baseCurrency: Currency;
}

interface BenchmarkState {
  loading: boolean;
  items: Benchmark[];
  error: unknown;
}

interface AnalyticsState {
  key: string;
  status: "loading" | "ready" | "error";
  data: BenchmarkAnalytics | null;
  error: unknown;
}

function preferredCode(items: Benchmark[], baseCurrency: Currency): string {
  const wanted = baseCurrency === "VND" ? "VNINDEX" : "SPX";
  return (items.find((item) => item.code === wanted) ?? items[0])?.code ?? "";
}

function analyticsError(error: unknown): string {
  if (error instanceof ApiError && error.status === 422) {
    const detail = error.details[0];
    if (detail) return `Không tính được chỉ số: ${detail.message} (${detail.code})`;
  }
  return messageWithRequestId(error, "Không tải được phân tích chỉ số tham chiếu.");
}

export function BenchmarkView({ portfolioId, baseCurrency }: BenchmarkViewProps) {
  const [benchmarks, setBenchmarks] = useState<BenchmarkState>({ loading: true, items: [], error: null });
  const [benchmarkAttempt, setBenchmarkAttempt] = useState(0);
  const [code, setCode] = useState("");
  const [period, setPeriod] = useState<BenchmarkPeriod>("1Y");
  const [dateInput, setDateInput] = useState("");
  const [asOf, setAsOf] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [load, setLoad] = useState<AnalyticsState | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setBenchmarks((previous) => ({ ...previous, loading: true, error: null }));
    getBenchmarks(controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setBenchmarks({ loading: false, items: result.items, error: null });
        setCode((current) => current || preferredCode(result.items, baseCurrency));
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setBenchmarks({ loading: false, items: [], error });
      },
    );
    return () => controller.abort();
  }, [benchmarkAttempt, baseCurrency]);

  const key = JSON.stringify([portfolioId, code, period, asOf, attempt]);

  useEffect(() => {
    if (code === "") return;
    const controller = new AbortController();
    setLoad({ key, status: "loading", data: null, error: null });
    getBenchmarkAnalytics(portfolioId, { code, period, asOf: asOf || undefined }, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setLoad({ key, status: "ready", data, error: null });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setLoad({ key, status: "error", data: null, error });
      },
    );
    return () => controller.abort();
  }, [key, code, portfolioId, period, asOf]);

  const current = load !== null && load.key === key ? load : null;
  const selected = benchmarks.items.find((item) => item.code === code) ?? null;
  const benchmarkLabel = selected ? `${selected.name} (${selected.code})` : code;

  function applyDate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAsOf(dateInput);
  }

  return (
    <div className="v2-page b2-page">
      <header className="v2-page-head">
        <h1>So sánh chỉ số</h1>
        <p className="v2-muted">
          So sánh danh mục với chỉ số tham chiếu: hai chuỗi trên cùng trục thời gian, beta, alpha, sai số theo dõi,
          tỷ lệ thông tin và lợi suất vượt. Số liệu lấy nguyên từ API, không tính lại trên giao diện.
        </p>
      </header>

      {benchmarks.loading ? <Skeleton label="Đang tải danh sách chỉ số" /> : null}
      {benchmarks.error !== null ? (
        <ErrorState
          title="Không tải được danh sách chỉ số"
          body={analyticsError(benchmarks.error)}
          onRetry={() => setBenchmarkAttempt((value) => value + 1)}
        />
      ) : null}
      {!benchmarks.loading && benchmarks.error === null && benchmarks.items.length === 0 ? (
        <EmptyState title="Chưa có chỉ số tham chiếu" body="Chưa có chỉ số nào để so sánh." />
      ) : null}

      {benchmarks.error === null && benchmarks.items.length > 0 ? (
        <>
          <section className="v2-panel" aria-labelledby="b2-benchmark-controls">
            <h2 id="b2-benchmark-controls">Chọn chỉ số</h2>
            <div className="b2-filter-grid">
              <label className="v2-field">
                <span className="v2-label">Chỉ số tham chiếu</span>
                <select
                  id="b2-benchmark-code"
                  className="v2-select"
                  value={code}
                  onChange={(event) => setCode(event.currentTarget.value)}
                >
                  {benchmarks.items.map((item) => (
                    <option key={item.code} value={item.code}>
                      {item.name} · {item.currency}
                    </option>
                  ))}
                </select>
              </label>
              <label className="v2-field">
                <span className="v2-label">Kỳ</span>
                <select
                  id="b2-benchmark-period"
                  className="v2-select"
                  value={period}
                  onChange={(event) => setPeriod(event.currentTarget.value as BenchmarkPeriod)}
                >
                  {BENCHMARK_PERIODS.map((item) => (
                    <option key={item.value} value={item.value}>{item.label}</option>
                  ))}
                </select>
              </label>
              <form className="b2-inline-form" onSubmit={applyDate}>
                <label className="v2-field">
                  <span className="v2-label">Ngày chốt tùy chọn</span>
                  <input
                    id="b2-benchmark-asof"
                    className="v2-input"
                    type="date"
                    value={dateInput}
                    onChange={(event) => setDateInput(event.currentTarget.value)}
                  />
                </label>
                <button type="submit" className="v2-button" disabled={dateInput === asOf}>
                  Áp dụng ngày chốt
                </button>
              </form>
            </div>
          </section>

          {current === null || current.status === "loading" ? (
            <Skeleton label="Đang tải phân tích chỉ số" />
          ) : current.status === "error" ? (
            <ErrorState
              title="Không tải được phân tích chỉ số"
              body={analyticsError(current.error)}
              onRetry={() => setAttempt((value) => value + 1)}
            />
          ) : current.data !== null ? (
            <BenchmarkPanel
              data={current.data}
              benchmarkLabel={benchmarkLabel}
              portfolioLabel="Chỉ số danh mục"
            />
          ) : null}
        </>
      ) : null}
    </div>
  );
}

function BenchmarkPanel({
  data,
  benchmarkLabel,
  portfolioLabel,
}: {
  data: BenchmarkAnalytics;
  benchmarkLabel: string;
  portfolioLabel: string;
}) {
  const notice = benchmarkStatusNotice(data);
  return (
    <>
      <section className="v2-panel" aria-labelledby="b2-benchmark-summary">
        <div className="b2-section-head">
          <h2 id="b2-benchmark-summary">Chỉ số so sánh</h2>
          <div className="b2-actions">
            <span className="b2-badge">Kỳ {periodLabel(data.period.type)}</span>
            <span className="b2-badge">Ngày chốt {data.as_of}</span>
            {data.is_simulated ? <span className="b2-badge">Dữ liệu mô phỏng</span> : null}
          </div>
        </div>
        <p className="v2-muted">
          {benchmarkLabel} · {data.period.start} – {data.period.end} · {data.observations} cặp quan sát
        </p>
        {notice !== null ? (
          <p className="v2-notice v2-notice-warn" role="status">{notice}</p>
        ) : null}
        <dl className="v2-metrics">
          <div className="b2-metric-card">
            <dt>Beta</dt>
            <dd>
              <MetricValue
                value={formatRatio(data.beta)}
                missingReason={benchmarkReasonText(data.beta_reason, data.beta_status)}
              />
            </dd>
          </div>
          <div className="b2-metric-card">
            <dt>Alpha (năm hóa)</dt>
            <dd>
              <MetricValue
                value={formatRatePercent(data.alpha, 2)}
                missingReason={benchmarkReasonText(data.alpha_reason, data.alpha_status)}
              />
            </dd>
          </div>
          <div className="b2-metric-card">
            <dt>Sai số theo dõi</dt>
            <dd>
              <MetricValue
                value={formatRatePercent(data.tracking_error, 2)}
                missingReason={benchmarkReasonText(data.tracking_error_reason, data.tracking_error_status)}
              />
            </dd>
          </div>
          <div className="b2-metric-card">
            <dt>Tỷ lệ thông tin</dt>
            <dd>
              <MetricValue
                value={formatRatio(data.information_ratio)}
                missingReason={benchmarkReasonText(data.information_ratio_reason, data.information_ratio_status)}
              />
            </dd>
          </div>
          <div className="b2-metric-card">
            <dt>Lợi suất vượt kỳ</dt>
            <dd>
              <MetricValue
                value={formatRatePercent(data.excess_return, 4, true)}
                missingReason={benchmarkReasonText(data.excess_return_reason, data.excess_return_status)}
              />
            </dd>
          </div>
          <div className="b2-metric-card">
            <dt>Lợi suất tích lũy danh mục</dt>
            <dd>
              <MetricValue
                value={formatRatePercent(data.twr_portfolio, 2, true)}
                missingReason="Chưa tính được TWR danh mục."
              />
            </dd>
          </div>
          <div className="b2-metric-card">
            <dt>Lợi suất tích lũy chỉ số</dt>
            <dd>
              <MetricValue
                value={formatRatePercent(data.twr_benchmark, 2, true)}
                missingReason="Chưa tính được TWR chỉ số."
              />
            </dd>
          </div>
        </dl>
        <p className="b2-note">{benchmarkCurrencyNote(data)}</p>
      </section>

      <section className="v2-panel" aria-labelledby="b2-benchmark-chart">
        <h2 id="b2-benchmark-chart">Hai chuỗi trên cùng trục thời gian</h2>
        <BenchmarkChart series={data.series} portfolioLabel={portfolioLabel} benchmarkLabel={benchmarkLabel} />
      </section>
    </>
  );
}
