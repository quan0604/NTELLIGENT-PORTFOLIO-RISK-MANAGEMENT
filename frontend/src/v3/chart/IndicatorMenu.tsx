import { useEffect, useMemo, useRef, useState } from "react";
import type { UserScript } from "../../api/scripts";
import { Icon } from "../design/icons";
import { syncPills } from "../design/motion";
import { INDCAT, type ActiveIndicator, type IndicatorGroup, type IndicatorId } from "./indicators";
import { SCRIPT_TEMPLATES } from "./script/templates";

const CATEGORIES: readonly ("Tất cả" | IndicatorGroup)[] = [
  "Tất cả",
  "Xu hướng",
  "Dao động",
  "Biến động",
  "Khối lượng",
];

export interface IndicatorMenuProps {
  open: boolean;
  anchorRect: { left: number; bottom: number } | null;
  active: readonly ActiveIndicator[];
  savedScripts?: readonly UserScript[];
  savedScriptsLoading?: boolean;
  savedScriptsError?: boolean;
  onToggle: (id: IndicatorId) => void;
  onSelectTemplate: (templateId: string) => void;
  onSelectSavedScript?: (script: UserScript) => void;
  onDeleteSavedScript?: (script: UserScript) => void;
  onRetrySavedScripts?: () => void;
  onOpenScriptEditor: () => void;
  onClose: () => void;
}

export function IndicatorMenu({
  open,
  anchorRect,
  active,
  savedScripts = [],
  savedScriptsLoading = false,
  savedScriptsError = false,
  onToggle,
  onSelectTemplate,
  onSelectSavedScript,
  onDeleteSavedScript,
  onRetrySavedScripts,
  onOpenScriptEditor,
  onClose,
}: IndicatorMenuProps) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<"Tất cả" | IndicatorGroup>("Tất cả");
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => inputRef.current?.focus(), 20);

    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest("[data-act='inds']")) return;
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
      window.clearTimeout(timer);
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown, true);
    };
  }, [open, onClose]);

  useEffect(() => {
    if (open && rootRef.current) {
      syncPills(rootRef.current);
    }
  }, [open, category]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return INDCAT.filter(
      (item) =>
        (category === "Tất cả" || item.cat === category)
        && (item.name + item.full).toLowerCase().includes(q),
    );
  }, [query, category]);

  const activeSet = useMemo(() => new Set(active.map((a) => a.t)), [active]);

  const left = anchorRect
    ? Math.max(8, Math.min(anchorRect.left, (typeof window !== "undefined" ? window.innerWidth : 1440) - 400))
    : 300;
  const top = anchorRect ? anchorRect.bottom + 6 : 80;

  return (
    <div
      ref={rootRef}
      className={open ? "pop flyout open" : "pop flyout"}
      id="flyout"
      data-for="inds"
      aria-hidden={!open}
      style={{ width: 390, left: `${left}px`, top: `${top}px` }}
    >
      {open ? (
        <>
          <div className="search">
            <Icon name="search" size={15} />
            <input
              ref={inputRef}
              id="indq"
              placeholder="Tìm chỉ báo…"
              aria-label="Tìm chỉ báo"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="seg" style={{ margin: "0 8px 6px", display: "flex" }} role="group" aria-label="Nhóm chỉ báo">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                aria-pressed={category === cat}
                style={{ flex: 1, padding: "0 6px" }}
                onClick={() => setCategory(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
          <div className="list scroll" id="indList" role="menu" aria-label="Chỉ báo">
            {filtered.length > 0 ? (
              filtered.map((item, idx) => {
                const isOn = activeSet.has(item.t);
                return (
                  <button
                    key={item.t}
                    type="button"
                    role="menuitem"
                    className="item rise"
                    style={{ "--i": Math.min(idx, 10) } as React.CSSProperties}
                    aria-pressed={isOn}
                    onClick={() => onToggle(item.t)}
                  >
                    <span className="ti" style={{ color: item.color }}>
                      <Icon name={item.pane === "sub" ? "pattern" : "ind"} size={15} />
                    </span>
                    <span style={{ flex: 1, minWidth: 0 }}>
                      <b style={{ fontWeight: 500 }}>{item.name}</b>
                      <span className="mut" style={{ display: "block", fontSize: 12 }}>
                        {item.full} · {item.pane === "sub" ? "khung riêng" : "trên biểu đồ"}
                      </span>
                    </span>
                    {isOn ? (
                      <span className="chip up">
                        <Icon name="check" size={12} /> Đang dùng
                      </span>
                    ) : (
                      <span className="chip">
                        <Icon name="plus" size={12} /> Thêm
                      </span>
                    )}
                  </button>
                );
              })
            ) : (
              <p className="mut" style={{ padding: 12, margin: 0 }}>
                Không thấy chỉ báo phù hợp.
              </p>
            )}
            <div className="gh">
              Script của tôi<em>{savedScripts.length}</em>
            </div>
            {savedScriptsLoading ? (
              <p className="mut" style={{ padding: "6px 12px", margin: 0, fontSize: 12 }}>
                Đang tải script đã lưu…
              </p>
            ) : savedScriptsError ? (
              <div style={{ padding: "6px 12px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                <span className="mut" style={{ fontSize: 12 }}>Không tải được script đã lưu.</span>
                {onRetrySavedScripts ? (
                  <button type="button" className="btn sm ghost" onClick={onRetrySavedScripts}>
                    Thử lại
                  </button>
                ) : null}
              </div>
            ) : savedScripts.length === 0 ? (
              <p className="mut" style={{ padding: "6px 12px", margin: 0, fontSize: 12 }}>
                Chưa có script nào được lưu.
              </p>
            ) : (
              savedScripts.map((scr) => (
                <div key={scr.id} style={{ display: "flex", alignItems: "center", gap: 4 }}>
                  <button
                    type="button"
                    role="menuitem"
                    className="item"
                    style={{ flex: 1, minWidth: 0 }}
                    onClick={() => {
                      onClose();
                      onSelectSavedScript?.(scr);
                    }}
                  >
                    <span className="ti">
                      <Icon name="text" size={15} />
                    </span>
                    <span style={{ flex: 1, minWidth: 0 }}>
                      <b style={{ fontWeight: 500 }}>{scr.name}</b>
                      <span className="mut" style={{ display: "block", fontSize: 12 }}>
                        {scr.kind === "strategy" ? "Chiến lược" : "Chỉ báo"}
                      </span>
                    </span>
                  </button>
                  {onDeleteSavedScript ? (
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label={`Xóa script ${scr.name}`}
                      style={{ flex: "none" }}
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteSavedScript(scr);
                      }}
                    >
                      <Icon name="x" size={13} />
                    </button>
                  ) : null}
                </div>
              ))
            )}
            <div className="gh">
              Script mẫu<em>{SCRIPT_TEMPLATES.length}</em>
            </div>
            {SCRIPT_TEMPLATES.map((tpl) => (
              <button
                key={tpl.id}
                type="button"
                role="menuitem"
                className="item"
                onClick={() => {
                  onClose();
                  onSelectTemplate(tpl.id);
                }}
              >
                <span className="ti">
                  <Icon name="text" size={15} />
                </span>
                <span style={{ flex: 1 }}>
                  <b style={{ fontWeight: 500 }}>{tpl.name}</b>
                  <span className="mut" style={{ display: "block", fontSize: 12 }}>
                    {tpl.kind}
                  </span>
                </span>
              </button>
            ))}
          </div>
          <div className="foot" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            Tối đa 2 khung riêng
            <span className="grow" />
            <button
              type="button"
              className="btn sm ghost"
              onClick={() => {
                onClose();
                onOpenScriptEditor();
              }}
            >
              <Icon name="text" size={13} />
              Viết script
            </button>
          </div>
        </>
      ) : null}
    </div>
  );
}
