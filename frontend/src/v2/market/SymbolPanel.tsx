import type { ReactNode } from "react";
import type { AssetSummary } from "../../api/market";

const PRICE_FORMAT = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const PERCENT_FORMAT = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const COUNT_FORMAT = new Intl.NumberFormat("vi-VN");

/** Giá dạng chuỗi từ API; thiếu thì hiện gạch, không đoán số. */
export function formatPrice(text: string | null | undefined): string {
  if (text === null || text === undefined) return "—";
  const value = Number(text);
  return Number.isFinite(value) ? PRICE_FORMAT.format(value) : "—";
}

/** Phần trăm đã có dấu: "+0,49%". */
export function formatPercent(text: string | null | undefined): string {
  if (text === null || text === undefined) return "—";
  const value = Number(text);
  if (!Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${PERCENT_FORMAT.format(value)}%`;
}

export function formatCount(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : COUNT_FORMAT.format(value);
}

const PERFORMANCE_LABELS: readonly [keyof AssetSummary["performance"], string][] = [
  ["1W", "1 tuần"],
  ["1M", "1 tháng"],
  ["3M", "3 tháng"],
  ["6M", "6 tháng"],
  ["YTD", "Đầu năm"],
  ["1Y", "1 năm"],
];

export interface WatchedSymbol {
  asset_id: string;
  symbol: string;
}

/** Cột phải: danh sách theo dõi (mã đang xem được tô) và thông tin mã. */
export function SymbolPanel({
  summary,
  watched,
  watchError = false,
  currentId,
  onPick,
  children,
}: {
  summary: AssetSummary | null;
  watched: readonly WatchedSymbol[];
  /** Tải danh sách theo dõi lỗi: ghi rõ thay vì báo nhầm là chưa có mã. */
  watchError?: boolean;
  currentId: string;
  onPick: (assetId: string) => void;
  /** Thẻ thêm ở cuối cột phải. */
  children?: ReactNode;
}) {
  return (
    <aside className="mk-side" aria-label="Danh sách theo dõi và thông tin mã">
      <section className="mk-card" aria-labelledby="mk-watch-title">
        <h2 id="mk-watch-title" className="mk-card-title">Danh sách theo dõi</h2>
        {watchError ? (
          <p className="v2-muted" role="status">Không tải được danh sách theo dõi.</p>
        ) : watched.length === 0 ? (
          <p className="v2-muted">Chưa có mã trong danh sách theo dõi.</p>
        ) : (
          <ul className="mk-watch-list">
            {watched.map((item) => {
              const active = item.asset_id === currentId;
              return (
                <li key={item.asset_id}>
                  <button
                    type="button"
                    className={active ? "mk-watch-item is-active" : "mk-watch-item"}
                    aria-current={active ? "true" : undefined}
                    onClick={() => onPick(item.asset_id)}
                  >
                    {item.symbol}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {summary !== null ? (
        <section className="mk-card" aria-labelledby="mk-info-title">
          <h2 id="mk-info-title" className="mk-card-title">Thông tin mã</h2>
          <dl className="mk-facts">
            <dt>Khối lượng</dt>
            <dd>{formatCount(summary.volume)}</dd>
            <dt>Trung bình 30 phiên</dt>
            <dd>{formatCount(summary.avg_volume_30)}</dd>
            <dt>Giá đóng ngày {summary.last_date ?? "—"}</dt>
            <dd>{formatPrice(summary.last_close)}</dd>
          </dl>
          <dl className="mk-facts mk-performance">
            {PERFORMANCE_LABELS.map(([key, label]) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd className={percentTone(summary.performance[key])}>{formatPercent(summary.performance[key])}</dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}
      {children}
    </aside>
  );
}

/** Lớp màu tăng/giảm; giá trị 0 hoặc thiếu thì không tô. */
export function percentTone(text: string | null | undefined): string {
  if (text === null || text === undefined) return "";
  const value = Number(text);
  if (value > 0) return "mk-up";
  if (value < 0) return "mk-down";
  return "";
}
