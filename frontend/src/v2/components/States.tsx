import type { ReactNode } from "react";
import { statusCopy, type SharedStatus } from "../status";

/** Khung xương khi đang tải. Có nhãn cho trình đọc màn hình; chuyển động tắt khi người dùng yêu cầu. */
export function Skeleton({ label = "Đang tải dữ liệu" }: { label?: string }) {
  return (
    <div className="v2-skeleton" role="status" aria-busy="true" aria-live="polite">
      <span className="v2-visually-hidden">{label}…</span>
      <span className="v2-skeleton-bar v2-skeleton-bar-title" aria-hidden="true" />
      <span className="v2-skeleton-bar" aria-hidden="true" />
      <span className="v2-skeleton-bar v2-skeleton-bar-short" aria-hidden="true" />
    </div>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <section className="v2-state v2-state-empty">
      <h3 className="v2-state-title">{title}</h3>
      <p className="v2-state-body">{body}</p>
      {action ? <div className="v2-state-action">{action}</div> : null}
    </section>
  );
}

export function ErrorState({
  title,
  body,
  code,
  onRetry,
  retryLabel = "Thử lại",
  retryDisabled = false,
}: {
  title: string;
  body: string;
  /** Mã trạng thái hiển thị nhỏ, ví dụ "HTTP 429". */
  code?: string;
  onRetry?: () => void;
  retryLabel?: string;
  retryDisabled?: boolean;
}) {
  return (
    <section className="v2-state v2-state-error" role="alert">
      {code ? <p className="v2-state-code">{code}</p> : null}
      <h3 className="v2-state-title">{title}</h3>
      <p className="v2-state-body">{body}</p>
      {onRetry ? (
        <div className="v2-state-action">
          <button type="button" className="v2-button" onClick={onRetry} disabled={retryDisabled}>
            {retryLabel}
          </button>
        </div>
      ) : null}
    </section>
  );
}

/** Trạng thái HTTP chung, nội dung lấy từ status.ts (bảng 401…503). */
export function HttpStatusState({
  status,
  retryAfter,
  onRetry,
}: {
  status: SharedStatus;
  retryAfter?: string | null;
  onRetry?: () => void;
}) {
  const copy = statusCopy(status, retryAfter);
  const wait = copy.retryAfterSeconds !== null && copy.retryAfterSeconds > 0 ? copy.retryAfterSeconds : 0;
  return (
    <ErrorState
      title={copy.title}
      body={copy.body}
      code={`HTTP ${status}`}
      onRetry={copy.retryable ? onRetry : undefined}
      retryDisabled={wait > 0}
    />
  );
}

/**
 * Giá trị hiển thị. Thiếu (null/undefined/chuỗi rỗng) thì hiện "—" kèm lý do.
 * Giá trị 0 thực vẫn hiện "0", không bị coi là thiếu.
 */
export function MetricValue({
  value,
  unit,
  missingReason,
}: {
  value: string | number | null | undefined;
  unit?: string;
  missingReason: string;
}) {
  const missing = value === null || value === undefined || value === "";
  if (missing) {
    return (
      <span className="v2-metric v2-metric-missing">
        <span aria-label={`Thiếu dữ liệu: ${missingReason}`}>—</span>
        <small className="v2-metric-reason">{missingReason}</small>
      </span>
    );
  }
  return (
    <span className="v2-metric">
      <span>{String(value)}</span>
      {unit ? <small className="v2-metric-unit"> {unit}</small> : null}
    </span>
  );
}
