import { useEffect, useState } from "react";
import { messageWithRequestId } from "../../api/client";
import { getAssetNews, type NewsItem } from "../../api/market";
import { EmptyState, ErrorState, Skeleton } from "../components/States";
import { eventTimeText } from "./analysis-model";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; items: NewsItem[] };

/**
 * Tin tức của mã đang xem. Đổi mã thì trang gắn lại `key={assetId}`; rời tab thì cleanup hủy yêu cầu đang chạy,
 * nên phản hồi của mã cũ không ghi đè danh sách mã mới.
 */
export function NewsList({ assetId }: { assetId: string }) {
  const [reloadKey, setReloadKey] = useState(0);
  const [load, setLoad] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setLoad({ status: "loading" });
    getAssetNews(assetId, signal)
      .then((result) => {
        if (!signal.aborted) setLoad({ status: "ready", items: result.items });
      })
      .catch((error: unknown) => {
        if (!signal.aborted) {
          setLoad({ status: "error", message: messageWithRequestId(error, "Kiểm tra kết nối rồi thử lại.") });
        }
      });
    return () => controller.abort();
  }, [assetId, reloadKey]);

  const retry = () => setReloadKey((value) => value + 1);

  if (load.status === "loading") return <Skeleton label="Đang tải tin tức" />;
  if (load.status === "error") {
    return <ErrorState title="Không tải được tin tức" body={load.message} onRetry={retry} />;
  }
  if (load.items.length === 0) {
    return (
      <EmptyState
        title="Chưa có tin cho mã này"
        body="Dữ liệu mẫu chỉ có tin của một số mã, ví dụ MSA."
      />
    );
  }

  return (
    <section className="mk-news" aria-label="Tin tức của mã">
      <ul className="mk-news-list">
        {load.items.map((item) => (
          <li key={item.id} className="mk-card mk-news-item">
            <h3 className="mk-news-title">{item.title}</h3>
            <p className="v2-muted mk-news-meta">
              <span>{item.source}</span> · <time dateTime={item.published_at}>{eventTimeText(item.published_at)}</time>
              {item.is_simulated ? <span className="mk-badge mk-news-badge">Mô phỏng</span> : null}
            </p>
            <p className="mk-news-excerpt">{item.excerpt}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
