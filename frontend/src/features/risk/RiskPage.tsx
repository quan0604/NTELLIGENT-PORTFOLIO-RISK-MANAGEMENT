import { lazy, Suspense, useEffect, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getRisk, riskPeriods } from "./risk-data";
import type { RiskAnalytics, RiskPeriod } from "./risk-data";
import { RiskContent, RiskError } from "./RiskContent";
import "./risk.css";

const SampleRisk = lazy(() => import("./RiskSamples"));
const sampleEnabled = import.meta.env.VITE_DASHBOARD_DATA_SOURCE === "sample";

interface Props {
  portfolioId: string;
  navigate: (path: string) => void;
}

const loading = <div className="page-card loading-card" role="status">Đang tải dữ liệu rủi ro…</div>;

export function RiskPage({ portfolioId, navigate }: Props) {
  const path = `/portfolios/${encodeURIComponent(portfolioId)}`;

  return (
    <section className="page-section risk-page" aria-labelledby="risk-title">
      <button className="back-link" type="button" onClick={() => navigate(path)}>← Chi tiết danh mục</button>
      <header className="risk-heading">
        <h1 id="risk-title">Rủi ro danh mục</h1>
        <button className="button button-secondary" type="button" onClick={() => navigate(`${path}/dashboard`)}>
          Xem Dashboard
        </button>
      </header>
      {sampleEnabled ? <Suspense fallback={loading}><SampleRisk /></Suspense> : <RiskFromApi portfolioId={portfolioId} />}
    </section>
  );
}

function RiskFromApi({ portfolioId }: { portfolioId: string }) {
  const [period, setPeriod] = useState<RiskPeriod>("ALL");
  const [dateInput, setDateInput] = useState("");
  const [asOf, setAsOf] = useState("");

  return (
    <>
      <div className="risk-filters">
        <label className="field">
          <span>Kỳ tính</span>
          <select value={period} onChange={event => setPeriod(event.currentTarget.value as RiskPeriod)}>
            {Object.entries(riskPeriods).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <form className="risk-date-filter" onSubmit={event => { event.preventDefault(); setAsOf(dateInput); }}>
          <label className="field">
            <span>Ngày chốt tùy chọn</span>
            <input type="date" value={dateInput} onChange={event => setDateInput(event.currentTarget.value)} />
          </label>
          <button className="button button-secondary" type="submit" disabled={dateInput === asOf}>Áp dụng ngày chốt</button>
        </form>
      </div>
      <RiskQuery key={`${period}:${asOf}`} portfolioId={portfolioId} period={period} asOf={asOf} />
    </>
  );
}

function RiskQuery({ portfolioId, period, asOf }: { portfolioId: string; period: RiskPeriod; asOf: string }) {
  const [data, setData] = useState<RiskAnalytics | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getRisk(portfolioId, period, asOf, controller.signal).then(
      response => { if (!controller.signal.aborted) setData(response); },
      (failure: unknown) => {
        if (controller.signal.aborted) return;
        setError(failure instanceof Error ? failure : new Error("Không tải được dữ liệu rủi ro."));
      },
    );
    return () => controller.abort();
  }, [portfolioId, period, asOf, attempt]);

  if (error) {
    return (
      <RiskError
        error={error}
        message={messageWithRequestId(error, "Không tải được dữ liệu rủi ro.")}
        onRetry={error instanceof ApiError && (error.status === 404 || error.status === 422) ? undefined : () => {
          setError(null);
          setAttempt(current => current + 1);
        }}
      />
    );
  }
  return data ? <RiskContent data={data} /> : loading;
}
