import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { nf } from "../design/format";
import { Icon } from "../design/icons";

export interface ContextMenuProps {
  open: boolean;
  x: number;
  y: number;
  symbol: string;
  price: number | null;
  priceDigits: number;
  onClose: () => void;
  onAddAlert: (price: number | null) => void;
  onAskAssistant: () => void;
  onDrawHorizontalLine: (price: number | null) => void;
  onResetView: () => void;
}

export function ContextMenu({
  open,
  x,
  y,
  symbol,
  price,
  priceDigits,
  onClose,
  onAddAlert,
  onAskAssistant,
  onDrawHorizontalLine,
  onResetView,
}: ContextMenuProps) {
  const menuRef = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number }>({ left: x, top: y });

  useLayoutEffect(() => {
    if (!open) return;
    const el = menuRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const maxLeft = Math.max(8, window.innerWidth - rect.width - 8);
    const maxTop = Math.max(8, window.innerHeight - rect.height - 8);
    setPos({
      left: Math.max(8, Math.min(x, maxLeft)),
      top: Math.max(8, Math.min(y, maxTop)),
    });
  }, [open, x, y, symbol, price]);

  useEffect(() => {
    if (!open) return;
    const firstBtn = menuRef.current?.querySelector<HTMLButtonElement>("button[role='menuitem']:not(:disabled)");
    firstBtn?.focus();

    const onPointerDown = (event: PointerEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        onClose();
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        onClose();
      }
    };
    window.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown, true);
    return () => {
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown, true);
    };
  }, [open, onClose]);

  const handleMenuKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const items = Array.from(
      menuRef.current?.querySelectorAll<HTMLButtonElement>("button[role='menuitem']:not(:disabled)") ?? [],
    );
    if (items.length === 0) return;
    const idx = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "ArrowDown") {
      event.preventDefault();
      items[(idx + 1) % items.length]?.focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      items[(idx - 1 + items.length) % items.length]?.focus();
    } else if (event.key === "Home") {
      event.preventDefault();
      items[0]?.focus();
    } else if (event.key === "End") {
      event.preventDefault();
      items[items.length - 1]?.focus();
    }
  };

  const formattedPrice = price !== null && Number.isFinite(price) ? nf(price, priceDigits) : null;

  return (
    <div
      ref={menuRef}
      className={open ? "pop menu open" : "pop menu"}
      id="ctx"
      role="menu"
      aria-label={`Menu ngữ cảnh ${symbol}`}
      aria-hidden={!open}
      style={{ left: `${pos.left}px`, top: `${pos.top}px` }}
      onKeyDown={handleMenuKeyDown}
    >
      {open ? (
        <>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              onClose();
              onAddAlert(price);
            }}
          >
            <Icon name="bell" size={16} />
            {formattedPrice ? `Thêm cảnh báo tại ${formattedPrice}` : `Thêm cảnh báo ${symbol}`}
            <kbd className="k">Alt A</kbd>
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              onClose();
              onAskAssistant();
            }}
          >
            <Icon name="spark" size={16} />
            {`Hỏi trợ lý về ${symbol}`}
          </button>
          <button
            type="button"
            role="menuitem"
            disabled={price === null}
            onClick={() => {
              onClose();
              onDrawHorizontalLine(price);
            }}
          >
            <Icon name="line" size={16} />
            {formattedPrice ? `Vẽ đường ngang tại ${formattedPrice}` : "Vẽ đường ngang"}
          </button>
          <div style={{ height: 1, background: "var(--line)", margin: "6px 4px" }} role="separator" />
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              onClose();
              onResetView();
            }}
          >
            <Icon name="refresh" size={16} />
            Đưa biểu đồ về mặc định
          </button>
        </>
      ) : null}
    </div>
  );
}
