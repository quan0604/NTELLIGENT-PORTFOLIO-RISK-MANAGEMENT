import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { messageWithRequestId } from "../../api/client";
import {
  cancelPriceAlert,
  createPriceAlert,
  getAlertLog,
  listPriceAlerts,
  updatePriceAlert,
  type PriceAlert,
} from "../../api/workspace";
import { notifyNotificationsChanged } from "../components/NotificationsBell";
import {
  alertErrorMessage,
  createTriggerTracker,
  emailStatusLabel,
  formatAlertLine,
  formatPriceText,
  formatUtcTime,
  normalizeTargetPrice,
  sourceLabel,
  type TriggerTracker,
} from "./alert-model";
import { RESYNC_MIN_GAP_MS, canResync } from "./live-model";

/** Làm mới danh sách cảnh báo định kỳ, kể cả khi không có sự kiện từ luồng trực tiếp. */
export const ALERT_REFRESH_MS = 10_000;
/** Thời gian toast tự tắt. Toast không thay thế thông báo trong chuông. */
export const TOAST_MS = 8_000;

export interface PriceAlertFeed {
  /** null trước lần tải thành công đầu tiên. */
  active: PriceAlert[] | null;
  triggered: PriceAlert[] | null;
  log: PriceAlert[] | null;
  /** Lỗi của lần tải gần nhất. Dữ liệu đã tải vẫn được giữ. */
  error: string | null;
  toasts: PriceAlert[];
  busyId: number | null;
  actionError: string | null;
  reload(): void;
  /** Làm mới sớm khi có quote của mã đang có cảnh báo; có chặn tần suất. */
  nudge(instrumentId: number): void;
  cancel(alert: PriceAlert): void;
  dismissToast(id: number): void;
  clearActionError(): void;
}

/**
 * Dữ liệu cảnh báo của trang: đang chạy, đã kích hoạt và nhật ký. Mỗi lần tải lấy cả ba.
 * Lần tải trước bị hủy khi có lần mới hoặc khi đổi phiên/rời trang. Lỗi giữ dữ liệu cũ.
 * Cảnh báo mới được backend xác nhận (theo id) hiện toast một lần và làm mới chuông.
 */
export function usePriceAlertFeed(csrf: string | null): PriceAlertFeed {
  const [active, setActive] = useState<PriceAlert[] | null>(null);
  const [triggered, setTriggered] = useState<PriceAlert[] | null>(null);
  const [log, setLog] = useState<PriceAlert[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toasts, setToasts] = useState<PriceAlert[]>([]);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const alive = useRef(false);
  const readRef = useRef<AbortController | null>(null);
  const trackerRef = useRef<TriggerTracker>(createTriggerTracker());
  const lastNudge = useRef<number | null>(null);
  const instrumentsWithActive = useRef<ReadonlySet<number>>(new Set());
  const busyRef = useRef(false);
  const timers = useRef(new Map<number, number>());

  const dismissToast = useCallback((id: number) => {
    const timer = timers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
    setToasts((previous) => previous.filter((item) => item.id !== id));
  }, []);

  const load = useCallback(() => {
    readRef.current?.abort();
    const controller = new AbortController();
    readRef.current = controller;
    const { signal } = controller;
    Promise.all([listPriceAlerts("active", signal), listPriceAlerts("triggered", signal), getAlertLog(signal)]).then(
      ([activeRows, triggeredRows, logRows]) => {
        if (signal.aborted || !alive.current) return;
        readRef.current = null;
        setActive(activeRows);
        setTriggered(triggeredRows);
        setLog(logRows);
        setError(null);
        instrumentsWithActive.current = new Set(activeRows.map((row) => row.instrument_id));
        const fresh = trackerRef.current.observe(triggeredRows);
        if (fresh.length === 0) return;
        setToasts((previous) => [...previous, ...fresh]);
        for (const alert of fresh) {
          const timer = window.setTimeout(() => dismissToast(alert.id), TOAST_MS);
          timers.current.set(alert.id, timer);
        }
        notifyNotificationsChanged();
      },
      (reason: unknown) => {
        if (signal.aborted || !alive.current) return;
        readRef.current = null;
        setError(messageWithRequestId(reason, "Không tải được cảnh báo."));
      },
    );
  }, [dismissToast]);

  // Đổi phiên: dữ liệu và bộ theo dõi của phiên cũ bỏ đi, lần đọc còn treo bị hủy.
  useEffect(() => {
    alive.current = true;
    trackerRef.current = createTriggerTracker();
    setActive(null);
    setTriggered(null);
    setLog(null);
    setToasts([]);
    setActionError(null);
    load();
    const interval = window.setInterval(load, ALERT_REFRESH_MS);
    return () => {
      alive.current = false;
      window.clearInterval(interval);
      readRef.current?.abort();
      readRef.current = null;
      for (const timer of timers.current.values()) window.clearTimeout(timer);
      timers.current.clear();
    };
  }, [csrf, load]);

  const nudge = useCallback(
    (instrumentId: number) => {
      if (!instrumentsWithActive.current.has(instrumentId)) return;
      const now = Date.now();
      if (!canResync(lastNudge.current, now, RESYNC_MIN_GAP_MS)) return;
      lastNudge.current = now;
      load();
    },
    [load],
  );

  const cancel = useCallback(
    (alert: PriceAlert) => {
      if (csrf === null || busyRef.current) return;
      busyRef.current = true;
      setBusyId(alert.id);
      setActionError(null);
      cancelPriceAlert(alert.id, csrf).then(
        () => {
          busyRef.current = false;
          if (!alive.current) return;
          setBusyId(null);
          load();
        },
        (reason: unknown) => {
          busyRef.current = false;
          if (!alive.current) return;
          setBusyId(null);
          setActionError(alertErrorMessage(reason));
        },
      );
    },
    [csrf, load],
  );

  return {
    active,
    triggered,
    log,
    error,
    toasts,
    busyId,
    actionError,
    reload: load,
    nudge,
    cancel,
    dismissToast,
    clearActionError: () => setActionError(null),
  };
}

type AlertTab = "active" | "triggered" | "log";

const TABS: { id: AlertTab; label: string }[] = [
  { id: "active", label: "Đang chạy" },
  { id: "triggered", label: "Đã kích hoạt" },
  { id: "log", label: "Nhật ký" },
];

export function AlertsPanel({
  feed,
  canWrite,
  onEdit,
}: {
  feed: PriceAlertFeed;
  canWrite: boolean;
  onEdit: (alert: PriceAlert) => void;
}) {
  const [tab, setTab] = useState<AlertTab>("active");
  const writesOpen = canWrite && feed.busyId === null;

  return (
    <section className="ws-panel ws-alerts" aria-label="Cảnh báo">
      <h2 className="ws-panel-title">Cảnh báo</h2>
      <div className="ws-tabs" role="tablist" aria-label="Loại cảnh báo">
        {TABS.map((item) => (
          <button
            key={item.id}
            id={`ws-alerts-tab-${item.id}`}
            type="button"
            role="tab"
            className="ws-tab"
            aria-selected={tab === item.id}
            aria-controls="ws-alerts-body"
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div id="ws-alerts-body" role="tabpanel" aria-labelledby={`ws-alerts-tab-${tab}`} className="ws-alerts-body">
        {feed.error !== null ? (
          <p className="ws-alert-error" role="alert">
            {feed.error} <button type="button" className="ws-button ws-button-small" onClick={feed.reload}>Thử lại</button>
          </p>
        ) : null}
        {feed.actionError !== null ? (
          <p className="ws-alert-error" role="alert">
            {feed.actionError} <button type="button" className="ws-button ws-button-small" onClick={feed.clearActionError}>Đóng</button>
          </p>
        ) : null}

        {tab === "active" ? <ActiveList feed={feed} writesOpen={writesOpen} canWrite={canWrite} onEdit={onEdit} /> : null}
        {tab === "triggered" ? <TriggeredList rows={feed.triggered} error={feed.error} /> : null}
        {tab === "log" ? <LogList rows={feed.log} error={feed.error} /> : null}
      </div>

      <div className="ws-toast-stack">
        {feed.toasts.map((item) => (
          <div key={item.id} className="ws-toast" role="status">
            <span>
              Cảnh báo đã kích hoạt: {formatAlertLine(item)}
              {item.triggered_price !== null ? `, giá ${formatPriceText(item.triggered_price)}` : ""}
            </span>
            <button type="button" className="ws-toast-close" aria-label="Đóng thông báo" onClick={() => feed.dismissToast(item.id)}>
              ×
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}

function ListState({ rows, error, empty }: { rows: PriceAlert[] | null; error: string | null; empty: string }) {
  if (rows === null) return error === null ? <p className="ws-panel-empty">Đang tải cảnh báo…</p> : null;
  if (rows.length === 0) return <p className="ws-panel-empty">{empty}</p>;
  return null;
}

function ActiveList({
  feed,
  writesOpen,
  canWrite,
  onEdit,
}: {
  feed: PriceAlertFeed;
  writesOpen: boolean;
  canWrite: boolean;
  onEdit: (alert: PriceAlert) => void;
}) {
  const rows = feed.active;
  const placeholder = <ListState rows={rows} error={feed.error} empty="Chưa có cảnh báo đang chạy. Chuột phải trục giá hoặc bấm Alt+A trên biểu đồ để đặt." />;
  if (rows === null || rows.length === 0) return placeholder;
  return (
    <ul className="ws-alert-list">
      {rows.map((alert) => {
        const line = formatAlertLine(alert);
        return (
          <li key={alert.id} className="ws-alert-row">
            <div className="ws-alert-main">
              <strong>{line}</strong>
              <span className="ws-alert-meta">{sourceLabel(alert.source)}</span>
            </div>
            <div className="ws-alert-actions">
              <button
                type="button"
                className="ws-button ws-button-small"
                disabled={!writesOpen}
                aria-label={`Sửa cảnh báo ${line}`}
                onClick={() => onEdit(alert)}
              >
                Sửa
              </button>
              <button
                type="button"
                className="ws-button ws-button-small"
                disabled={!writesOpen}
                aria-label={`Hủy cảnh báo ${line}`}
                onClick={() => feed.cancel(alert)}
              >
                {feed.busyId === alert.id ? "Đang hủy…" : "Hủy"}
              </button>
            </div>
          </li>
        );
      })}
      {!canWrite ? <li className="ws-panel-empty">Chưa có phiên làm việc, chưa sửa hoặc hủy được.</li> : null}
    </ul>
  );
}

function TriggeredList({ rows, error }: { rows: PriceAlert[] | null; error: string | null }) {
  if (rows === null || rows.length === 0) {
    return <ListState rows={rows} error={error} empty="Chưa có cảnh báo nào đã kích hoạt." />;
  }
  return (
    <ul className="ws-alert-list">
      {rows.map((alert) => (
        <li key={alert.id} className="ws-alert-row">
          <div className="ws-alert-main">
            <strong>{formatAlertLine(alert)}</strong>
            <span className="ws-alert-meta">
              {alert.triggered_at !== null ? formatUtcTime(alert.triggered_at) : "—"}
              {alert.triggered_price !== null ? ` · giá ${formatPriceText(alert.triggered_price)}` : ""}
            </span>
          </div>
          <span className="ws-alert-email">{emailStatusLabel(alert.email_status)}</span>
        </li>
      ))}
    </ul>
  );
}

function LogList({ rows, error }: { rows: PriceAlert[] | null; error: string | null }) {
  if (rows === null || rows.length === 0) {
    return <ListState rows={rows} error={error} empty="Nhật ký trống." />;
  }
  return (
    <ul className="ws-alert-list ws-log-list">
      {rows.map((alert) => (
        <li key={alert.id} className="ws-log-row">
          <time dateTime={alert.triggered_at ?? alert.created_at}>{formatUtcTime(alert.triggered_at ?? alert.created_at)}</time>
          <span>{formatAlertLine(alert)}</span>
          <span className="ws-alert-meta">{sourceLabel(alert.source)}</span>
          <span className="ws-alert-email">{emailStatusLabel(alert.email_status)}</span>
        </li>
      ))}
    </ul>
  );
}

/** Đích của hộp thoại: đặt mới với giá khởi điểm, hoặc sửa một cảnh báo đang chạy. `token` để nhận biết đúng hộp. */
export type AlertDialogTarget =
  | { token: number; mode: "create"; instrumentId: number; symbol: string; initial: string }
  | { token: number; mode: "edit"; alert: PriceAlert };

/** Hộp đặt, sửa hoặc hủy cảnh báo. Mỗi lần ghi bị chặn cho đến khi xong; Esc đóng khi không đang ghi. */
export function AlertDialog({
  target,
  csrf,
  onSaved,
  onClose,
}: {
  target: AlertDialogTarget;
  csrf: string | null;
  onSaved: () => void;
  onClose: () => void;
}) {
  const initial = target.mode === "create" ? target.initial : target.alert.target_price;
  const title = target.mode === "create" ? `Cảnh báo giá ${target.symbol}` : `Sửa cảnh báo ${formatAlertLine(target.alert)}`;
  const [value, setValue] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const alive = useRef(false);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  function finish(run: () => Promise<unknown>) {
    if (busyRef.current) return;
    if (csrf === null) {
      setError("Chưa có phiên làm việc, chưa lưu được. Tải lại trang rồi thử lại.");
      return;
    }
    busyRef.current = true;
    setBusy(true);
    setError(null);
    run().then(
      () => {
        busyRef.current = false;
        if (alive.current) onSaved();
      },
      (reason: unknown) => {
        busyRef.current = false;
        if (alive.current) {
          setBusy(false);
          setError(alertErrorMessage(reason));
        }
      },
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const normalized = normalizeTargetPrice(value);
    if (normalized === null) {
      setError("Giá đích phải là số dương, tối đa 8 chữ số thập phân.");
      return;
    }
    finish(() =>
      target.mode === "create"
        ? createPriceAlert(target.instrumentId, normalized, csrf ?? "")
        : updatePriceAlert(target.alert.id, normalized, csrf ?? ""),
    );
  }

  function cancelAlert() {
    if (target.mode !== "edit") return;
    const id = target.alert.id;
    finish(() => cancelPriceAlert(id, csrf ?? ""));
  }

  return (
    <div className="ws-dialog-backdrop">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="ws-alert-dialog-title"
        className="ws-dialog"
        onKeyDown={(event) => {
          if (event.key === "Escape" && !busyRef.current) {
            event.stopPropagation();
            onClose();
          }
        }}
      >
        <h2 id="ws-alert-dialog-title" className="ws-dialog-title">{title}</h2>
        <form onSubmit={submit}>
          <label className="ws-dialog-field">
            <span>Giá đích</span>
            <input
              className="ws-search-input"
              inputMode="decimal"
              autoFocus
              value={value}
              disabled={busy}
              onChange={(event) => setValue(event.target.value)}
              aria-describedby="ws-alert-dialog-hint"
            />
          </label>
          <p id="ws-alert-dialog-hint" className="ws-dialog-hint">
            Hướng và nguồn do máy chủ xác định theo giá hiện tại. Khi giá chạm mức, cảnh báo xuất hiện trong chuông và nhật ký.
          </p>
          {error !== null ? <p className="ws-alert-error" role="alert">{error}</p> : null}
          <div className="ws-dialog-actions">
            {target.mode === "edit" ? (
              <button type="button" className="ws-button" disabled={busy} onClick={cancelAlert}>
                Hủy cảnh báo
              </button>
            ) : null}
            <button type="button" className="ws-button" disabled={busy} onClick={onClose}>
              Đóng
            </button>
            <button type="submit" className="ws-button" disabled={busy || csrf === null}>
              {target.mode === "create" ? "Đặt cảnh báo" : "Lưu giá"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
