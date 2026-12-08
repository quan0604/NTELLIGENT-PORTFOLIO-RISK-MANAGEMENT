import { useEffect, useState } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getAssistantNews, type AssistantNewsItem } from "../../api/assistant";
import { EmptyState } from "../components/States";
import { assistantErrorMessage, safeHttpUrl } from "./assistant-model";

export interface NewsTabProps {
  portfolioId: string;
  asOf: string;
  days?: number;
  enabled?: boolean;
}

export function NewsTab({ portfolioId, asOf, days = 30, enabled = true }: NewsTabProps) {
  const [items, setItems] = useState<AssistantNewsItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [disabled, setDisabled] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    setLoading(true);
    setItems([]);
    setError(null);
    setDisabled(false);
    getAssistantNews(portfolioId, asOf, days, controller.signal).then(
      (result) => {
        if (controller.signal.aborted || result.portfolio_id !== portfolioId) return;
        setItems(result.items);
        setLoading(false);
      },
      (reason: unknown) => {
        if (controller.signal.aborted) return;
        setLoading(false);
        if (reason instanceof ApiError && reason.status === 403 && reason.code === "assistant_disabled") {
          setDisabled(true);
        } else {
          setError(assistantErrorMessage(reason) || messageWithRequestId(reason, "Không tải được tin tức."));
        }
      },
    );
    return () => controller.abort();
  }, [enabled, portfolioId, asOf, days, attempt]);

  if (!enabled) return null;

  if (loading) return <p role="status">Đang tải tin tức…</p>;
  if (disabled) return <p role="status">Trợ lý AI đang tắt. Bật trợ lý trong Hồ sơ để xem tin tức.</p>;
  if (error) {
    return (
      <div>
        <p role="alert" className="v2-field-error">{error}</p>
        <button type="button" className="v2-button v2-button-quiet" onClick={() => setAttempt((value) => value + 1)}>Thử lại</button>
      </div>
    );
  }
  if (items.length === 0) return <EmptyState title="Chưa có tin tức" body="Không có tin phù hợp trong khoảng ngày đang xem." />;

  return (
    <div className="v2-news-list" aria-label="Tin tức danh mục">
      {items.map((item, index) => {
        const href = safeHttpUrl(item.source_url);
        return (
          <article className="v2-news-item" key={item.source_url + ":" + item.published_at + ":" + index}>
            <h3>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{item.title}</a> : item.title}</h3>
            <p>{item.summary}</p>
            <p className="v2-muted">Nguồn: {item.source} · {item.published_at}</p>
            {item.symbols.length > 0 ? <p className="v2-muted">Mã liên quan: {item.symbols.join(", ")}</p> : null}
            {item.is_simulated ? <span className="v2-simulation-badge">Mô phỏng</span> : null}
          </article>
        );
      })}
    </div>
  );
}
