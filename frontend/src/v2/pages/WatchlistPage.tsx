import { WatchlistView } from "../watchlist/WatchlistView";

export interface WatchlistPageProps {
  csrfToken: string | null;
}

/** Trang Danh sách theo dõi (T30). Danh sách thuộc người dùng, không phụ thuộc danh mục đang chọn. */
export function WatchlistPage({ csrfToken }: WatchlistPageProps) {
  return <WatchlistView csrfToken={csrfToken} />;
}
