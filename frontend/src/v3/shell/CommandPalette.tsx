import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { InstrumentRow } from "../../api/workspace";
import type { RouteId } from "../router";
import { Icon } from "../design/icons";
import { pct } from "../design/format";
import { PALETTE_TABS, paletteItems, type PaletteRole, type PaletteTab, type PaletteItem } from "./palette-model";

function kindLabel(kind: string): string {
  const labels: Record<string, string> = { crypto: "Crypto", commodity: "Hàng hóa", forex: "Forex", index: "Chỉ số", stock: "Cổ phiếu", etf: "ETF" };
  return labels[kind.toLocaleLowerCase("vi-VN")] ?? kind;
}

export function CommandPalette({
  open,
  instruments,
  role,
  onClose,
  onNavigate,
  onToggleFlag,
  onAction,
}: {
  open: boolean;
  instruments: readonly InstrumentRow[];
  role: PaletteRole;
  onClose: () => void;
  onNavigate: (route: RouteId, params?: Record<string, string>) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
  onAction: (action: "assistant" | "script") => void;
}) {
  const [query, setQuery] = useState("");
  const [tab, setTab] = useState<PaletteTab>("all");
  const [selected, setSelected] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const items = useMemo(() => paletteItems({ instruments, query, tab, role }), [instruments, query, tab, role]);

  useEffect(() => {
    if (!open) {
      setQuery("");
      setTab("all");
      setSelected(0);
      return;
    }
    const frame = requestAnimationFrame(() => inputRef.current?.focus());
    return () => cancelAnimationFrame(frame);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onWindowKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onWindowKeyDown);
    return () => window.removeEventListener("keydown", onWindowKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (selected >= items.length) setSelected(Math.max(0, items.length - 1));
  }, [items.length, selected]);

  const close = () => onClose();
  const execute = (item: PaletteItem | undefined) => {
    if (!item) return;
    if (item.type === "instrument") onNavigate("bieu-do", { s: item.instrument.symbol });
    else if (item.type === "page") onNavigate(item.route);
    else onAction(item.action);
    close();
  };

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") { event.preventDefault(); close(); }
    else if (event.key === "ArrowDown") { event.preventDefault(); setSelected((index) => items.length ? (index + 1) % items.length : 0); }
    else if (event.key === "ArrowUp") { event.preventDefault(); setSelected((index) => items.length ? (index - 1 + items.length) % items.length : 0); }
    else if (event.key === "Enter") { event.preventDefault(); execute(items[selected]); }
    else if (event.altKey && event.key.toLowerCase() === "f") {
      event.preventDefault();
      const item = items[selected];
      if (item?.type === "instrument") onToggleFlag(item.instrument);
    }
  };

  return <>
    <button className={`scrim${open ? " open" : ""}`} type="button" aria-label="Đóng bảng lệnh" aria-hidden={!open} tabIndex={open ? 0 : -1} onClick={close} />
    <section className={`palette${open ? " open" : ""}`} role="dialog" aria-modal="true" aria-labelledby="pal-title" aria-hidden={!open} inert={!open} onKeyDown={onKeyDown}>
      <h2 id="pal-title" className="sr">Bảng lệnh</h2>
      <div className="pal-in">
        <Icon name="search" size={18} />
        <input ref={inputRef} type="search" placeholder="Tìm mã, màn hình hoặc lệnh" value={query} onChange={(event) => { setQuery(event.currentTarget.value); setSelected(0); }} aria-label="Tìm mã, màn hình hoặc lệnh" aria-activedescendant={items[selected] ? `palette-item-${items[selected].key.replace(/[^a-zA-Z0-9_-]/g, "-")}` : undefined} />
        <kbd>ESC</kbd>
      </div>
      <div className="pal-tabs" role="tablist" aria-label="Loại kết quả">
        {PALETTE_TABS.map((item) => <button key={item.id} id={`palette-tab-${item.id}`} type="button" role="tab" aria-selected={tab === item.id} onClick={() => { setTab(item.id); setSelected(0); }}>{item.label}</button>)}
      </div>
      <div className="pal-list scroll" role="listbox" aria-label="Kết quả bảng lệnh">
        {items.map((item, index) => {
          const id = `palette-item-${item.key.replace(/[^a-zA-Z0-9_-]/g, "-")}`;
          return <div
            id={id}
            className={`pal-row${selected === index ? " hl" : ""}`}
            style={item.type === "instrument" ? undefined : { gridTemplateColumns: "32px 1fr auto" }}
            role="option"
            aria-selected={selected === index}
            key={item.key}
            onMouseEnter={() => setSelected(index)}
            onClick={() => execute(item)}
          >
            <span className="badge-ic">{item.type === "instrument" ? item.instrument.symbol.slice(0, 2) : <Icon name={item.type === "page" ? "file" : item.action === "assistant" ? "spark" : "text"} size={16} />}</span>
            <span><strong>{item.label}</strong><small className="mut" style={{ display: "block", fontSize: 12.5 }}>{item.type === "instrument" ? item.instrument.name : item.subtitle ?? (item.type === "action" ? item.action === "assistant" ? "Ctrl J · mở khung trò chuyện" : "Viết chỉ báo hoặc chiến lược" : "Mở màn hình")}</small></span>
            {item.type === "instrument" ? <><span className="chip">{kindLabel(item.instrument.kind)}</span><span className={`num${Number(item.instrument.day_change_pct ?? 0) < 0 ? " dn" : " up"}`} style={{ textAlign: "right", fontSize: 12.5 }}>{item.instrument.day_change_pct === null ? "—" : pct(Number(item.instrument.day_change_pct))}</span><button className={`flag${item.instrument.flagged ? " just" : ""}`} type="button" aria-label={`${item.instrument.flagged ? "Bỏ" : "Thêm"} ${item.instrument.symbol} khỏi yêu thích`} aria-pressed={item.instrument.flagged} onClick={(event) => { event.stopPropagation(); onToggleFlag(item.instrument); }}><Icon name="flag" size={14} /></button></> : <kbd>Enter</kbd>}
          </div>;
        })}
        {items.length === 0 ? <div className="state" role="status"><h3>Không tìm thấy kết quả</h3><p>Thử mã hoặc tên khác.</p></div> : null}
      </div>
      <footer className="pal-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> chọn</span><span><kbd>Enter</kbd> mở</span><span><kbd>Alt F</kbd> gắn cờ</span><span><kbd>Esc</kbd> đóng</span></footer>
    </section>
  </>;
}
