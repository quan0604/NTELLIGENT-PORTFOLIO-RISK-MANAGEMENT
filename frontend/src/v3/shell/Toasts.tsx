import { Icon } from "../design/icons";

export interface ToastItem { id: string; title: string; body?: string; tone?: "normal" | "warn" }

export function Toasts({ items, onDismiss }: { items: readonly ToastItem[]; onDismiss: (id: string) => void }) {
  return <div className="toasts" aria-live="polite" aria-relevant="additions text">
    {items.map((item) => <div className={`toast${item.tone === "warn" ? " warn" : ""}`} role="status" key={item.id}>
      <span className="ti"><Icon name={item.tone === "warn" ? "warn" : "check"} size={18} /></span>
      <div><strong>{item.title}</strong>{item.body ? <div className="mut">{item.body}</div> : null}</div>
      <button className="icon-btn" type="button" aria-label="Đóng thông báo" onClick={() => onDismiss(item.id)}><Icon name="x" size={15} /></button>
    </div>)}
  </div>;
}
