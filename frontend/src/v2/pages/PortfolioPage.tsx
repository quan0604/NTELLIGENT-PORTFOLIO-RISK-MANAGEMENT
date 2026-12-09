import { useState, type FormEvent } from "react";
import { EmptyState, Skeleton } from "../components/States";
import type { Portfolio } from "../../api/types";
import type { CalendarOptions, Dimension, PeriodChoice } from "../../features/dashboard/dashboard-data";
import { usePortfolioData, type PortfolioListState } from "../portfolio/hooks";
import { riskHref } from "../risk/riskQuery";
import { apiPeriod } from "../../features/dashboard/dashboard-data";
import { AssistantCard } from "../assistant/AssistantCard";
import {
  CreatePortfolioForm,
  ErrorView,
  PeriodControl,
  PortfolioHeader,
  PortfolioNumbers,
} from "../portfolio/sections";
import "../portfolio/portfolio.css";

export interface PortfolioPageProps {
  portfolios: PortfolioListState;
  selectedId: string | null;
  csrfToken: string | null;
  userId?: string | null;
  onCreated: (portfolioId: string) => void;
}

/** Trang Danh mục (L3). Danh sách và ô chọn dùng chung với thanh trên; số liệu lấy theo danh mục đang chọn. */
export function PortfolioPage({ portfolios, selectedId, csrfToken, userId, onCreated }: PortfolioPageProps) {
  if (portfolios.loading) {
    return (
      <div className="v2-page">
        <h1>Danh mục</h1>
        <Skeleton label="Đang tải danh mục" />
      </div>
    );
  }
  if (portfolios.error !== null) {
    return (
      <div className="v2-page">
        <h1>Danh mục</h1>
        <ErrorView error={portfolios.error} onRetry={portfolios.retry} />
      </div>
    );
  }
  if (portfolios.items.length === 0) {
    return (
      <div className="v2-page">
        <h1>Danh mục</h1>
        <EmptyState
          title="Chưa có danh mục"
          body="Tạo danh mục đầu tiên để xem tổng quan, nắm giữ, hiệu suất và phân bổ."
        />
        <CreatePortfolioForm csrfToken={csrfToken} onCreated={onCreated} />
      </div>
    );
  }

  const selected = portfolios.items.find((item) => item.id === selectedId) ?? portfolios.items[0];
  return (
    <div className="v2-page">
      <PortfolioDetail key={(userId ?? "anonymous") + ":" + selected.id} portfolio={selected} userId={userId ?? null} csrfToken={csrfToken} />
      <details className="v2-disclosure">
        <summary>Tạo danh mục mới</summary>
        <CreatePortfolioForm csrfToken={csrfToken} onCreated={onCreated} />
      </details>
    </div>
  );
}

function PortfolioDetail({ portfolio, userId, csrfToken }: { portfolio: Portfolio; userId: string | null; csrfToken: string | null }) {
  const [period, setPeriod] = useState<PeriodChoice>("1M");
  const [dimension, setDimension] = useState<Dimension>("symbol");
  const [calendar, setCalendar] = useState<CalendarOptions>({ calendar: "union" });
  const [mode, setMode] = useState<CalendarOptions["calendar"]>("union");
  const [exchange, setExchange] = useState("");
  const [asOf, setAsOf] = useState("");
  const [calendarError, setCalendarError] = useState(false);
  const data = usePortfolioData(portfolio.id, period, dimension, calendar);

  function applyCalendar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const primaryExchange = exchange.trim().toUpperCase();
    if (mode === "primary" && primaryExchange === "") {
      setCalendarError(true);
      return;
    }
    setCalendarError(false);
    setCalendar(mode === "primary" ? { calendar: mode, primaryExchange, asOf } : { calendar: mode, asOf });
  }

  return (
    <>
      <PortfolioHeader portfolio={portfolio} />
      <div className="v2-controls">
        <PeriodControl period={period} onChange={setPeriod} />
        {/* Đường vào Rủi ro (T13): giữ ID danh mục và kỳ đang xem ở đây. */}
        <a className="v2-button v2-button-quiet" href={riskHref(portfolio.id, period)}>Xem rủi ro</a>
      </div>
      <form className="v2-controls" onSubmit={applyCalendar}>
        <label className="v2-field">
          <span>Ngày chốt</span>
          <input className="v2-input" type="date" value={asOf}
            onChange={(event) => setAsOf(event.currentTarget.value)} />
        </label>
        <label className="v2-field">
          <span>Lịch định giá và hiệu suất</span>
          <select className="v2-input" value={mode} onChange={(event) => {
            setMode(event.currentTarget.value === "primary" ? "primary" : "union");
            setCalendarError(false);
          }}>
            <option value="union">Lịch hợp nhất</option>
            <option value="primary">Theo sàn chính</option>
          </select>
        </label>
        {mode === "primary" ? (
          <label className="v2-field">
            <span>Mã sàn chính (MIC)</span>
            <input className="v2-input" placeholder="XSTC hoặc XNYS" value={exchange}
              aria-invalid={calendarError} aria-describedby={calendarError ? "v2-calendar-error" : undefined}
              onChange={(event) => { setExchange(event.currentTarget.value); setCalendarError(false); }} />
            {calendarError ? <small id="v2-calendar-error" role="alert">Nhập mã sàn chính.</small> : null}
          </label>
        ) : null}
        <button type="submit" className="v2-button">Áp dụng</button>
      </form>
      {data.loading ? (
        <Skeleton label="Đang tải số liệu danh mục" />
      ) : data.error !== null ? (
        <ErrorView error={data.error} onRetry={data.retry} />
      ) : data.dashboard !== null && data.holdings !== null ? (
        <PortfolioNumbers
          data={data.dashboard}
          holdings={data.holdings}
          period={period}
          dimension={dimension}
          onDimensionChange={setDimension}
        />
      ) : null}
      <AssistantCard key={(userId ?? "anonymous") + ":" + portfolio.id} portfolioId={portfolio.id}
        period={apiPeriod(period)} asOf={data.dashboard?.valuation.as_of ?? asOf} csrfToken={csrfToken} />
    </>
  );
}
