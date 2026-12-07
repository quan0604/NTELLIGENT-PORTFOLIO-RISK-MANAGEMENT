import { EmptyState, Skeleton } from "../components/States";
import { CreatePortfolioForm, ErrorView } from "../portfolio/sections";
import type { PortfolioListState } from "../portfolio/hooks";
import { ImportView } from "../imports/ImportView";

export interface ImportPageProps {
  portfolios: PortfolioListState;
  selectedId: string | null;
  csrfToken: string | null;
  onWritten: () => void;
}

/** Trang Nhập sao kê (T30). Dùng chung phiên, CSRF và danh mục đang chọn của khung v2. */
export function ImportPage({ portfolios, selectedId, csrfToken, onWritten }: ImportPageProps) {
  if (portfolios.items.length === 0) {
    if (portfolios.loading) {
      return (
        <div className="v2-page">
          <h1>Nhập sao kê</h1>
          <Skeleton label="Đang tải danh mục" />
        </div>
      );
    }
    if (portfolios.error !== null) {
      return (
        <div className="v2-page">
          <h1>Nhập sao kê</h1>
          <ErrorView error={portfolios.error} onRetry={portfolios.retry} />
        </div>
      );
    }
    return (
      <div className="v2-page">
        <h1>Nhập sao kê</h1>
        <EmptyState
          title="Chưa có danh mục"
          body="Tạo danh mục trước khi nhập sao kê để các dòng được ghi vào đúng sổ."
        />
        <CreatePortfolioForm csrfToken={csrfToken} onCreated={() => portfolios.retry()} />
      </div>
    );
  }

  const selected = portfolios.items.find((item) => item.id === selectedId) ?? portfolios.items[0];
  return (
    <ImportView
      key={selected.id}
      portfolioId={selected.id}
      currency={selected.base_currency}
      csrfToken={csrfToken}
      onWritten={onWritten}
    />
  );
}
