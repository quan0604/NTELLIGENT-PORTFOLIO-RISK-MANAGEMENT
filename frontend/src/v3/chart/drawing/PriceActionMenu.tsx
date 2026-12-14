import { useEffect, useRef } from "react";
import type { PriceActionConfig } from "./price-action";

export interface PriceActionMenuProps {
  open: boolean;
  anchorRect: { left: number; right: number; top: number } | null;
  config: PriceActionConfig;
  onToggleLayer: (key: keyof PriceActionConfig) => void;
  onClose: () => void;
}

const LAYERS: readonly { key: keyof PriceActionConfig; label: string; desc: string }[] = [
  { key: "fvg", label: "Vùng chênh lệch giá (FVG)", desc: "Khoảng trống ba nến chưa lấp" },
  { key: "orderBlock", label: "Khối lệnh (Order Block)", desc: "Nến cuối trước xung lực mạnh" },
  { key: "liquidity", label: "Thanh khoản", desc: "Vùng đỉnh/đáy có nhiều lần chạm" },
];

export function PriceActionMenu({
  open,
  anchorRect,
  config,
  onToggleLayer,
  onClose,
}: PriceActionMenuProps) {
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest("[aria-label='Lớp price action tự phát hiện']")) return;
      if (rootRef.current && !rootRef.current.contains(target)) {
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

  if (!open) return null;

  const left = anchorRect ? Math.min(anchorRect.right + 8, Math.max(8, window.innerWidth - 280)) : 56;
  const top = anchorRect ? Math.max(8, Math.min(anchorRect.top - 6, Math.max(8, window.innerHeight - 240))) : 220;

  return (
    <div
      ref={rootRef}
      className="pop flyout open"
      id="paMenu"
      role="dialog"
      aria-label="Lớp price action tự phát hiện"
      style={{ position: "fixed", left, top, width: 268, zIndex: 50 }}
    >
      <div className="gh" style={{ padding: "8px 12px 4px" }}>
        <span>Lớp price action</span>
      </div>
      <div className="list scroll" style={{ maxHeight: 260, padding: "4px 6px 8px" }}>
        {LAYERS.map((layer) => {
          const active = config[layer.key];
          return (
            <button
              key={layer.key}
              type="button"
              role="switch"
              aria-checked={active}
              className="item"
              style={{
                width: "100%",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 8,
                padding: "7px 8px",
                textAlign: "left",
              }}
              onClick={() => onToggleLayer(layer.key)}
            >
              <span>
                <span style={{ display: "block", fontWeight: 500 }}>{layer.label}</span>
                <span className="mut" style={{ fontSize: 11 }}>{layer.desc}</span>
              </span>
              <span className={`chip${active ? " acc" : ""}`}>{active ? "Bật" : "Tắt"}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
