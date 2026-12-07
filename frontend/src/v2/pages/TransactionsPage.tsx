import { EmptyState, Skeleton } from "../components/States";
import { CreatePortfolioForm, ErrorView } from "../portfolio/sections";
import type { PortfolioListState } from "../portfolio/hooks";
import { TransactionsView } from "../transactions/TransactionsView";

export interface TransactionsPageProps {
  portfolios: PortfolioListState;
  selectedId: string | null;
  csrfToken: string | null;
  /** Gọi sau khi ghi giao dịch để danh sách danh mục (số giao dịch) tải lại. */
  onWritten: () => void;
}

/**
 * Trang Giao dịch (L4). Dùng chung danh mục đang chọn và phiên của khung v2 với trang Danh mục.
 * `key` theo mã danh mục để đổi danh mục là remount: form, trang lịch sử và số dư luôn trỏ đúng danh mục.
 */
export function TransactionsPage({ portfolios, selectedId, csrfToken, onWritten }: TransactionsPageProps) {
  // Đã có danh mục thì giữ view đang mở kể cả khi danh sách đang tải lại (sau khi ghi),
  // để thông báo thành công và form không bị unmount.
  if (portfolios.items.length === 0) {
    if (portfolios.loading) {
      return (
        <div className="v2-page">
          <h1>Giao dịch</h1>
          <Skeleton label="Đang tải danh mục" />
        </div>
      );
    }
    if (portfolios.error !== null) {
      return (
        <div className="v2-page">
          <h1>Giao dịch</h1>
          <ErrorView error={portfolios.error} onRetry={portfolios.retry} />
        </div>
      );
    }
    return (
      <div className="v2-page">
        <h1>Giao dịch</h1>
        <EmptyState
          title="Chưa có danh mục"
          body="Tạo danh mục đầu tiên để nạp tiền, mua, bán, rút tiền và xem lịch sử giao dịch."
        />
        <CreatePortfolioForm csrfToken={csrfToken} onCreated={() => portfolios.retry()} />
      </div>
    );
  }

  const selected = portfolios.items.find((item) => item.id === selectedId) ?? portfolios.items[0];
  return (
    <TransactionsView
      key={selected.id}
      portfolioId={selected.id}
      currency={selected.base_currency}
      csrfToken={csrfToken}
      onWritten={onWritten}
    />
  );
}
