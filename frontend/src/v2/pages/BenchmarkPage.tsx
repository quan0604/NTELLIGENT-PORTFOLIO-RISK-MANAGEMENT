import { EmptyState, Skeleton } from "../components/States";
import { CreatePortfolioForm, ErrorView } from "../portfolio/sections";
import type { PortfolioListState } from "../portfolio/hooks";
import { BenchmarkView } from "../benchmark/BenchmarkView";

export interface BenchmarkPageProps {
  portfolios: PortfolioListState;
  selectedId: string | null;
  csrfToken: string | null;
  onCreated: (portfolioId: string) => void;
  onPortfolioRetry: () => void;
}

/** Trang So sánh chỉ số (T30), tách khỏi nội dung Danh mục của B1. */
export function BenchmarkPage({
  portfolios,
  selectedId,
  csrfToken,
  onCreated,
  onPortfolioRetry,
}: BenchmarkPageProps) {
  if (portfolios.loading) {
    return (
      <div className="v2-page">
        <h1>So sánh chỉ số</h1>
        <Skeleton label="Đang tải danh mục" />
      </div>
    );
  }
  if (portfolios.error !== null) {
    return (
      <div className="v2-page">
        <h1>So sánh chỉ số</h1>
        <ErrorView error={portfolios.error} onRetry={onPortfolioRetry} />
      </div>
    );
  }
  if (portfolios.items.length === 0) {
    return (
      <div className="v2-page">
        <h1>So sánh chỉ số</h1>
        <EmptyState
          title="Chưa có danh mục"
          body="Tạo danh mục trước khi so sánh với chỉ số tham chiếu."
        />
        <CreatePortfolioForm csrfToken={csrfToken} onCreated={onCreated} />
      </div>
    );
  }

  const selected = portfolios.items.find((item) => item.id === selectedId) ?? portfolios.items[0];
  return <BenchmarkView key={selected.id} portfolioId={selected.id} baseCurrency={selected.base_currency} />;
}
