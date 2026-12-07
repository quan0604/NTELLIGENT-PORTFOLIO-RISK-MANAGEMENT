import { useState, type FormEvent } from "react";
import { riskPeriods, type RiskPeriod } from "../../features/risk/risk-data";
import { EmptyState, Skeleton } from "../components/States";
import { useRiskAnalytics } from "../risk/riskQuery";
import { RiskFailure, RiskReport } from "../risk/RiskView";

export interface RiskPageProps {
  /** Danh mục cần xem: ID trên hash nếu có, nếu không thì danh mục đang chọn của shell. Null khi chưa có. */
  portfolioId: string | null;
  portfoliosLoading: boolean;
  /** Kỳ mở đầu, lấy từ kỳ đang xem ở Danh mục. */
  initialPeriod: RiskPeriod;
}

/** Trang Rủi ro danh mục (L5, T13). Số liệu lấy từ getRisk; không tự tính lại chỉ số nào ở phía giao diện. */
export function RiskPage({ portfolioId, portfoliosLoading, initialPeriod }: RiskPageProps) {
  if (portfolioId === null) {
    return (
      <div className="v2-page">
        <h1>Rủi ro danh mục</h1>
        {portfoliosLoading ? (
          <Skeleton label="Đang tải danh mục" />
        ) : (
          <EmptyState title="Chưa có danh mục" body="Tạo danh mục ở mục Danh mục để xem rủi ro." />
        )}
      </div>
    );
  }
  // Đổi danh mục hoặc kỳ mở đầu thì dựng lại toàn bộ màn, không giữ trạng thái của lựa chọn cũ.
  return <RiskScreen key={`${portfolioId}:${initialPeriod}`} portfolioId={portfolioId} initialPeriod={initialPeriod} />;
}

function RiskScreen({ portfolioId, initialPeriod }: { portfolioId: string; initialPeriod: RiskPeriod }) {
  const [period, setPeriod] = useState<RiskPeriod>(initialPeriod);
  const [dateInput, setDateInput] = useState("");
  const [asOf, setAsOf] = useState("");
  const { view, retry } = useRiskAnalytics(portfolioId, period, asOf);

  function applyDate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAsOf(dateInput);
  }

  return (
    <div className="v2-page risk-page">
      <header className="v2-page-head">
        <p><a className="v2-button v2-button-quiet" href={`#/danh-muc?p=${encodeURIComponent(portfolioId)}`}>← Chi tiết danh mục</a></p>
        <h1>Rủi ro danh mục</h1>
      </header>

      <div className="v2-controls">
        <label className="v2-field">
          <span>Kỳ tính</span>
          <select className="v2-input" value={period} onChange={(event) => setPeriod(event.currentTarget.value as RiskPeriod)}>
            {(Object.keys(riskPeriods) as RiskPeriod[]).map((value) => (
              <option key={value} value={value}>{riskPeriods[value]}</option>
            ))}
          </select>
        </label>
        <form className="v2-controls" onSubmit={applyDate}>
          <label className="v2-field">
            <span>Ngày chốt tùy chọn</span>
            <input className="v2-input" type="date" value={dateInput} onChange={(event) => setDateInput(event.currentTarget.value)} />
          </label>
          <button type="submit" className="v2-button" disabled={dateInput === asOf}>Áp dụng ngày chốt</button>
        </form>
      </div>

      {view.status === "loading" ? <Skeleton label="Đang tải dữ liệu rủi ro" /> : null}
      {view.status === "error" ? <RiskFailure error={view.error} onRetry={retry} /> : null}
      {view.status === "ready" ? <RiskReport key={view.keyId} data={view.data} /> : null}
    </div>
  );
}
