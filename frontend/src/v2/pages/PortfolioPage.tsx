import { useState } from "react";
import { EmptyState, Skeleton } from "../components/States";
import type { Portfolio } from "../../api/types";
import type { Dimension, PeriodChoice } from "../../features/dashboard/dashboard-data";
import { usePortfolioData, type PortfolioListState } from "../portfolio/hooks";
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
  onCreated: (portfolioId: string) => void;
}

/** Trang Danh mục (L3). Danh sách và ô chọn dùng chung với thanh trên; số liệu lấy theo danh mục đang chọn. */
export function PortfolioPage({ portfolios, selectedId, csrfToken, onCreated }: PortfolioPageProps) {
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
      <PortfolioDetail portfolio={selected} />
      <details className="v2-disclosure">
        <summary>Tạo danh mục mới</summary>
        <CreatePortfolioForm csrfToken={csrfToken} onCreated={onCreated} />
      </details>
    </div>
  );
}

function PortfolioDetail({ portfolio }: { portfolio: Portfolio }) {
  const [period, setPeriod] = useState<PeriodChoice>("1M");
  const [dimension, setDimension] = useState<Dimension>("symbol");
  const data = usePortfolioData(portfolio.id, period, dimension);

  return (
    <>
      <PortfolioHeader portfolio={portfolio} />
      <div className="v2-controls">
        <PeriodControl period={period} onChange={setPeriod} />
      </div>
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
    </>
  );
}
