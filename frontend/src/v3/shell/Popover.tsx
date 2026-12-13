import type { ReactNode } from "react";

export function Popover({ open, label, children, className = "" }: { open: boolean; label: string; children: ReactNode; className?: string }) {
  return <div className={`pop${open ? " open" : ""}${className ? ` ${className}` : ""}`} role="region" aria-label={label} aria-hidden={!open} inert={!open}>{children}</div>;
}
