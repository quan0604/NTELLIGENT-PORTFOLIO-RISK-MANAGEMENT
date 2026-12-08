import { useEffect, useRef, useState } from "react";
import { apiRequest, messageWithRequestId } from "../../api/client";
import { Icon } from "./icons";

interface Notification { id: string; title: string; body: string; read_at: string | null; created_at: string }
interface NotificationList { items: Notification[]; unread_count?: number }

/** The component is keyed by the current user and aborts outstanding reads on unmount. */
export function NotificationsBell({ csrfToken }: { csrfToken: string | null }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<NotificationList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const button = useRef<HTMLButtonElement>(null);
  const alive = useRef(false);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; };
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
  return <div className="v2-menu" onKeyDown={(event) => { if (event.key === "Escape" && open) { setOpen(false); button.current?.focus(); } }}>
    <button ref={button} type="button" className="v2-icon-button" aria-label={label} aria-expanded={open} aria-controls="v2-notifications" onClick={() => setOpen((value) => !value)}><Icon name="bell" />{count !== undefined && count > 0 ? <span aria-hidden="true">{count}</span> : null}</button>
    <div id="v2-notifications" className="v2-menu-panel" hidden={!open}>
      <h2>Thông báo</h2>
      {error ? <div role="alert">{error} <button type="button" onClick={() => setVersion((value) => value + 1)}>Thử lại</button></div> : null}
      {!data && !error ? <p role="status">Đang tải thông báo…</p> : null}
      {data?.items.length === 0 ? <p>Chưa có thông báo.</p> : null}
      {data?.items.map((item) => <article key={item.id}><strong>{item.title}</strong><p>{item.body}</p><time dateTime={item.created_at}>{item.created_at}</time>{item.read_at ? <span> Đã đọc</span> : <button type="button" disabled={busy !== null || !csrfToken} onClick={() => { void markRead(item.id); }}>Đánh dấu đã đọc</button>}</article>)}
    </div>
  </div>;
}
