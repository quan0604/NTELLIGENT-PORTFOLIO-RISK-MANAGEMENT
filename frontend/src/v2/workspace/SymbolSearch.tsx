import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { InstrumentRow } from "../../api/workspace";
import { FlagButton } from "./WatchlistPanel";
import { searchRows } from "./workspace-model";

const KINDS: readonly { value: string; label: string }[] = [
  { value: "all", label: "Tất cả" },
  { value: "crypto", label: "Crypto" },
  { value: "commodity", label: "Hàng hóa" },
  { value: "forex", label: "Forex" },
  { value: "index", label: "Chỉ số" },
  { value: "stock", label: "Cổ phiếu" },
  { value: "etf", label: "ETF" },
];

export interface SymbolSearchProps {
  open: boolean;
  rows: InstrumentRow[];
  flagsEnabled: boolean;
  /** Mã đang có yêu cầu đổi cờ chưa xong; cùng trạng thái với Watchlist. */
  busyIds: ReadonlySet<number>;
  onPick: (row: InstrumentRow) => void;
  onToggleFlag: (row: InstrumentRow) => void;
  onClose: () => void;
}

/**
 * Hộp tìm mã (mở bằng ô mã trên thanh trên hoặc Ctrl+K). ↑ ↓ chọn, Enter chọn mã, Esc đóng.
 * Việc trả focus về nút đã mở do trang Bàn biểu đồ làm, vì nó biết phần tử đó.
 */
export function SymbolSearch({ open, rows, flagsEnabled, busyIds, onPick, onToggleFlag, onClose }: SymbolSearchProps) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("all");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const results = useMemo(() => searchRows(rows, query, kind), [rows, query, kind]);

  // Mỗi lần mở: xóa chữ cũ, đưa con trỏ vào ô tìm.
  useEffect(() => {
    if (!open) return;
    setQuery("");
    setKind("all");
    setActive(0);
    inputRef.current?.focus();
  }, [open]);

  useEffect(() => {
    setActive(0);
  }, [query, kind]);

  if (!open) return null;

  const activeRow = results[active] ?? null;

  function onInputKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index) => Math.min(index + 1, Math.max(results.length - 1, 0)));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => Math.max(index - 1, 0));
    } else if (event.key === "Enter" && activeRow !== null) {
      event.preventDefault();
      onPick(activeRow);
    }
  }

  function onDialogKey(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    }
  }

  return (
    <div className="ws-search-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div role="dialog" aria-label="Tìm mã" className="ws-search" onKeyDown={onDialogKey}>
        <input
          ref={inputRef}
          type="text"
          className="ws-search-input"
          role="combobox"
          aria-expanded="true"
          aria-controls="ws-search-results"
          aria-autocomplete="list"
          aria-activedescendant={activeRow ? `ws-search-opt-${activeRow.id}` : undefined}
          placeholder="Tìm theo mã hoặc tên, ví dụ btc hoặc nvidia"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={onInputKey}
          autoComplete="off"
          aria-label="Tìm mã"
        />
        <div className="ws-group" role="group" aria-label="Lọc theo loại">
          {KINDS.map((option) => (
            <button
              key={option.value}
              type="button"
              className="ws-button ws-button-small"
              aria-pressed={option.value === kind}
              onClick={() => setKind(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
        <div id="ws-search-results" role="listbox" aria-label="Kết quả tìm mã" className="ws-search-list">
          {results.map((row, index) => (
            <div key={row.id} role="presentation" className="ws-search-item">
              <div
                id={`ws-search-opt-${row.id}`}
                role="option"
                aria-selected={index === active}
                className={index === active ? "ws-search-option is-active" : "ws-search-option"}
                onMouseEnter={() => setActive(index)}
                onClick={() => onPick(row)}
              >
                <span className="ws-watch-symbol">{row.symbol}</span>
                <span className="ws-search-name">{row.name}</span>
              </div>
              <FlagButton row={row} enabled={flagsEnabled} busy={busyIds.has(row.id)} onToggle={onToggleFlag} />
            </div>
          ))}
          {results.length === 0 ? <p className="ws-panel-empty">Không có mã khớp.</p> : null}
        </div>
      </div>
    </div>
  );
}
