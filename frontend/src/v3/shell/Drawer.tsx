import type { ReactNode } from "react";
import { Icon } from "../design/icons";

export function Drawer({ open, title, children, footer, onClose }: { open: boolean; title: string; children: ReactNode; footer?: ReactNode; onClose: () => void }) {
  return <>
    <button className={`scrim${open ? " open" : ""}`} type="button" aria-label="Đóng ngăn thông tin" aria-hidden={!open} tabIndex={open ? 0 : -1} onClick={onClose} />
    <aside className={`drawer${open ? " open" : ""}`} role="dialog" aria-modal="true" aria-label={title} aria-hidden={!open} inert={!open}>
      <header className="drawer-h"><h2>{title}</h2><div className="grow" /><button className="icon-btn" type="button" aria-label="Đóng" onClick={onClose}><Icon name="x" /></button></header>
      <div className="drawer-b">{children}</div>{footer ? <footer className="drawer-f">{footer}</footer> : null}
    </aside>
  </>;
}
