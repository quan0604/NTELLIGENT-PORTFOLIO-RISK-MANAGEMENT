import { useEffect, useRef, useState } from "react";
import { apiRequest, messageWithRequestId } from "../../api/client";
import { formatViDateTime, localizeAlertText } from "../format/vi-labels";
import { Icon } from "./icons";

interface Notification { id: string; title: string; body: string; read_at: string | null; created_at: string }
interface NotificationList { items: Notification[]; unread_count?: number }

/** Sự kiện làm đổi trạng thái đóng/mở của hộp thông báo. */
export type BellEvent =
  | { kind: "toggle" }
  | { kind: "escape"; focusInside: boolean }
  | { kind: "outside" };

/**
 * Trạng thái hộp sau một sự kiện. Chuông bật/tắt; Esc chỉ đóng khi đang mở và chỉ đưa focus về chuông
 * nếu focus đang nằm trong hộp; bấm ra ngoài đóng mà không đổi focus.
 */
export function nextBellState(open: boolean, event: BellEvent): { open: boolean; focusButton: boolean } {
  switch (event.kind) {
    case "toggle":
      return { open: !open, focusButton: false };
    case "escape":
      return { open: false, focusButton: open && event.focusInside };
    case "outside":
      return { open: false, focusButton: false };
  }
}

/**
 * Sự kiện do nơi khác phát (bàn biểu đồ khi backend xác nhận cảnh báo mới) để chuông tải lại /notifications.
 * Chuông chỉ đọc lại từ máy chủ, không tự thêm thông báo phía client.
 */
export const NOTIFICATIONS_CHANGED_EVENT = "iprm:notifications-changed";

export function notifyNotificationsChanged(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED_EVENT));
}

/** Mặc định đóng. Component được khóa theo người dùng và hủy các lần đọc còn treo khi unmount. */
export function NotificationsBell({ csrfToken }: { csrfToken: string | null }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<NotificationList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const alive = useRef(false);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; };
  }, []);
  useEffect(() => {
    const onChanged = () => setVersion((value) => value + 1);
    window.addEventListener(NOTIFICATIONS_CHANGED_EVENT, onChanged);
    return () => window.removeEventListener(NOTIFICATIONS_CHANGED_EVENT, onChanged);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    apiRequest<NotificationList>("/notifications", { signal: controller.signal }).then(
      (result) => { if (!controller.signal.aborted) setData(result); },
      (reason: unknown) => { if (!controller.signal.aborted) setError(messageWithRequestId(reason, "Không tải được thông báo.")); },
    );
    return () => controller.abort();
  }, [version]);

  // Khi đang mở: bấm ra ngoài hoặc Esc ở bất kỳ đâu trên trang đều đóng hộp.
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target;
      const inside = target instanceof Node && (root.current?.contains(target) ?? false);
      if (!inside) setOpen(nextBellState(true, { kind: "outside" }).open);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      const focusInside = root.current?.contains(document.activeElement) ?? false;
      const next = nextBellState(true, { kind: "escape", focusInside });
      setOpen(next.open);
      if (next.focusButton) button.current?.focus();
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  async function markRead(id: string) {
    if (!csrfToken || busy) return;
    setBusy(id);
    setError(null);
    try {
      const updated = await apiRequest<Notification>(`/notifications/${encodeURIComponent(id)}/read`, { method: "POST", csrfToken });
      if (!alive.current) return;
      setData((previous) => previous ? {
        ...previous,
        items: previous.items.map((item) => item.id === id ? updated : item),
        unread_count: previous.unread_count === undefined ? undefined : Math.max(0, previous.unread_count - (previous.items.some((item) => item.id === id && !item.read_at) && updated.read_at ? 1 : 0)),
      } : previous);
      // The action button disappears once read; keep keyboard focus inside the bell.
      button.current?.focus();
      setVersion((value) => value + 1);
    } catch (reason) {
      if (alive.current) setError(messageWithRequestId(reason, "Không đánh dấu được thông báo."));
    } finally {
      if (alive.current) setBusy(null);
    }
  }
  const count = data?.unread_count;
  const label = count === undefined ? "Thông báo" : `Thông báo, ${count} chưa đọc`;
  return <div ref={root} className="v2-menu">
    <button ref={button} type="button" className="v2-icon-button" aria-label={label} aria-expanded={open} aria-controls="v2-notifications" onClick={() => setOpen((value) => nextBellState(value, { kind: "toggle" }).open)}><Icon name="bell" />{count !== undefined && count > 0 ? <span aria-hidden="true">{count}</span> : null}</button>
    <div id="v2-notifications" className="v2-menu-panel" hidden={!open}>
      <h2>Thông báo</h2>
      {error ? <div role="alert">{error} <button type="button" onClick={() => setVersion((value) => value + 1)}>Thử lại</button></div> : null}
      {!data && !error ? <p role="status">Đang tải thông báo…</p> : null}
      {data?.items.length === 0 ? <p>Chưa có thông báo.</p> : null}
      {data?.items.map((item) => <article key={item.id}><strong>{localizeAlertText(item.title)}</strong><p>{localizeAlertText(item.body)}</p><time dateTime={item.created_at}>{formatViDateTime(item.created_at)}</time>{item.read_at ? <span> Đã đọc</span> : <button type="button" disabled={busy !== null || !csrfToken} onClick={() => { void markRead(item.id); }}>Đánh dấu đã đọc</button>}</article>)}
    </div>
  </div>;
}
