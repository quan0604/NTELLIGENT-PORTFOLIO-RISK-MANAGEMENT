import type { NewsItem } from "../../api/market";
import { Icon } from "../design/icons";
import { formatUtcOffsetLabel, useTimeZone } from "../design/timezone";

export interface NewsTabProps {
  items: NewsItem[];
  loading: boolean;
  error: boolean;
  onRetry: () => void;
}

function formatPublishedAt(iso: string, timeZone: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  const formatted = dt.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  });
  return `${formatted} ${formatUtcOffsetLabel(timeZone, dt)}`;
}

export function NewsTab({ items, loading, error, onRetry }: NewsTabProps) {
  const { timeZone } = useTimeZone();
  if (error) {
    return (
      <section className="card">
        <div className="card-b" style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className="dn">Không tải được tin tức cho mã này.</span>
          <button type="button" className="btn sm" onClick={onRetry}>Thử lại</button>
        </div>
      </section>
    );
  }

  if (loading && items.length === 0) {
    return <section className="card"><div className="card-b mut">Đang tải tin tức…</div></section>;
  }

  if (items.length === 0) {
    return <section className="card"><div className="card-b mut">Chưa có tin tức nào cho mã này.</div></section>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {items.map((item) => {
        const aiSummary = (item as NewsItem & { summary_text?: string | null }).summary_text?.trim();
        return (
          <article key={item.id} className="card news">
            <div className="card-b" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div style={{ display: "flex", gap: 8, fontSize: 12 }} className="mut">
                <span>{item.source}</span>
                <span>·</span>
                <span>{formatPublishedAt(item.published_at, timeZone)}</span>
              </div>
              <h3 style={{ margin: 0, fontSize: 15 }}>{item.title}</h3>
              {item.excerpt ? (
                <p className="mut" style={{ margin: 0, fontSize: 13 }}>{item.excerpt}</p>
              ) : null}
              {aiSummary ? (
                <div className="aisum">
                  <Icon name="spark" size={14} />
                  <span><b>Tóm tắt AI:</b> {aiSummary}</span>
                </div>
              ) : null}
            </div>
          </article>
        );
      })}
      <p className="mut" style={{ fontSize: 12.5, margin: "4px 0 0" }}>
        Tin và tóm tắt là dữ liệu minh họa. Tóm tắt AI không phải khuyến nghị đầu tư.
      </p>
    </div>
  );
}
