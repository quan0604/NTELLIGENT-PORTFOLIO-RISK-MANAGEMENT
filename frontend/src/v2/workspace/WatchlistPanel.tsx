import { useState } from "react";
import type { InstrumentRow } from "../../api/workspace";
import type { WatchRow } from "./live-model";
import { filterByTab, groupInstruments, type WatchTab } from "./workspace-model";

const TABS: readonly { value: WatchTab; label: string }[] = [
  { value: "all", label: "Tất cả" },
  { value: "gainers", label: "Tăng" },
  { value: "losers", label: "Giảm" },
];

export interface WatchlistPanelProps {
  /** Null khi đang tải danh mục. Dòng có `flash` thì ô giá nháy đúng một lần theo chiều giá. */
  rows: WatchRow[] | null;
  error: string | null;
  activeId: number | null;
  /** Thao tác ghi cần CSRF; thiếu thì nút cờ bị khóa. */
  flagsEnabled: boolean;
  /** Mã đang có yêu cầu đổi cờ chưa xong; nút cờ của mã đó hiện trạng thái bận. */
  busyIds: ReadonlySet<number>;
  notice: string | null;
  onPick: (row: InstrumentRow) => void;
  onToggleFlag: (row: InstrumentRow) => void;
}

/** Danh sách theo dõi: tab Tất cả/Tăng/Giảm, nhóm theo loại, cờ yêu thích trên từng dòng. */
export function WatchlistPanel({
  rows,
  error,
  activeId,
  flagsEnabled,
  busyIds,
  notice,
  onPick,
  onToggleFlag,
}: WatchlistPanelProps) {
  const [tab, setTab] = useState<WatchTab>("all");

  return (
    <section className="ws-panel ws-watch" aria-label="Danh sách theo dõi">
      <h2 className="ws-panel-title">Danh sách theo dõi</h2>
      <div className="ws-group" role="group" aria-label="Lọc danh sách">
        {TABS.map((option) => (
          <button
            key={option.value}
            type="button"
            className="ws-button ws-button-small"
            aria-pressed={option.value === tab}
            onClick={() => setTab(option.value)}
          >
            {option.label}
          </button>
        ))}
      </div>
      {notice ? <p className="ws-notice" role="alert">{notice}</p> : null}
      <div className="ws-panel-scroll">
        {error ? <p className="ws-state-error" role="alert">{error}</p> : null}
        {!error && rows === null ? <p className="ws-panel-empty">Đang tải danh mục…</p> : null}
        {!error && rows !== null ? (
          <WatchGroups
            rows={rows}
            tab={tab}
            activeId={activeId}
            flagsEnabled={flagsEnabled}
            busyIds={busyIds}
            onPick={onPick}
            onToggleFlag={onToggleFlag}
          />
        ) : null}
      </div>
    </section>
  );
}

function WatchGroups({
  rows,
  tab,
  activeId,
  flagsEnabled,
  busyIds,
  onPick,
  onToggleFlag,
}: {
  rows: WatchRow[];
  tab: WatchTab;
  activeId: number | null;
  flagsEnabled: boolean;
  busyIds: ReadonlySet<number>;
  onPick: (row: InstrumentRow) => void;
  onToggleFlag: (row: InstrumentRow) => void;
}) {
  if (tab !== "all") {
    const shown = filterByTab(rows, tab);
    if (shown.length === 0) return <p className="ws-panel-empty">Không có mã nào ở mục này.</p>;
    return (
      <WatchList
        rows={shown}
        groupKey={tab}
        activeId={activeId}
        flagsEnabled={flagsEnabled}
        busyIds={busyIds}
        onPick={onPick}
        onToggleFlag={onToggleFlag}
      />
    );
  }
  const groups = groupInstruments(rows);
  if (groups.length === 0) return <p className="ws-panel-empty">Chưa có mã nào trong danh mục.</p>;
  return (
    <>
      {groups.map((group) => (
        <div key={group.key} className="ws-group-block">
          <h3 className="ws-group-title">{group.label}</h3>
          <WatchList
            rows={group.rows}
            groupKey={group.key}
            activeId={activeId}
            flagsEnabled={flagsEnabled}
            busyIds={busyIds}
            onPick={onPick}
            onToggleFlag={onToggleFlag}
          />
        </div>
      ))}
    </>
  );
}

function WatchList({
  rows,
  groupKey,
  activeId,
  flagsEnabled,
  busyIds,
  onPick,
  onToggleFlag,
}: {
  rows: WatchRow[];
  groupKey: string;
  activeId: number | null;
  flagsEnabled: boolean;
  busyIds: ReadonlySet<number>;
  onPick: (row: InstrumentRow) => void;
  onToggleFlag: (row: InstrumentRow) => void;
}) {
  return (
    <ul className="ws-watch-list">
      {rows.map((row) => (
        <li key={`${groupKey}:${row.id}`} className="ws-watch-item">
          <button
            type="button"
            className="ws-watch-pick"
            aria-current={row.id === activeId ? "true" : undefined}
            onClick={() => onPick(row)}
          >
            <span className="ws-watch-symbol">{row.symbol}</span>
            <span
              key={row.flash?.seq ?? 0}
              className={row.flash ? `ws-watch-last ws-flash ws-flash-${row.flash.dir}` : "ws-watch-last"}
            >
              {row.last === null ? "—" : formatLast(row.last, row.price_decimals)}
            </span>
            <ChangeText value={row.day_change_pct} />
          </button>
          <FlagButton row={row} enabled={flagsEnabled} busy={busyIds.has(row.id)} onToggle={onToggleFlag} />
        </li>
      ))}
    </ul>
  );
}

/**
 * Nút cờ yêu thích. Trạng thái bật/tắt đọc từ `row.flagged` của danh mục dùng chung.
 * Khi mã đang bận (`busy`) nút bị khóa và báo `aria-busy`, nên không gửi thêm yêu cầu cho mã đó.
 */
export function FlagButton({
  row,
  enabled,
  busy = false,
  onToggle,
}: {
  row: InstrumentRow;
  enabled: boolean;
  busy?: boolean;
  onToggle: (row: InstrumentRow) => void;
}) {
  const label = row.flagged ? `Bỏ cờ ${row.symbol}` : `Gắn cờ ${row.symbol}`;
  return (
    <button
      type="button"
      className={row.flagged ? "ws-flag is-on" : "ws-flag"}
      aria-pressed={row.flagged}
      aria-label={label}
      aria-busy={busy}
      title={busy ? `Đang lưu cờ ${row.symbol}…` : label}
      disabled={!enabled || busy}
      onClick={() => onToggle(row)}
    >
      ★
    </button>
  );
}

export function ChangeText({ value }: { value: string | null }) {
  if (value === null) return <span className="ws-watch-change">—</span>;
  const number = Number(value);
  const tone = number > 0 ? "ws-up" : number < 0 ? "ws-down" : "";
  const text = `${number > 0 ? "+" : ""}${number.toFixed(2)}%`;
  return <span className={`ws-watch-change ${tone}`.trim()}>{text}</span>;
}

function formatLast(value: string, digits: number): string {
  return Number(value).toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
