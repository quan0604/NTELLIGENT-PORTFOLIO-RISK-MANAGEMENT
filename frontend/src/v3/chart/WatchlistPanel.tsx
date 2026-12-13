import type { InstrumentRow } from "../../api/workspace";
import { filterByTab, groupInstruments, type WatchTab } from "../../v2/workspace/workspace-model";
import { Spark } from "../components/Spark";
import { arrow, nf, pct } from "../design/format";
import { Icon } from "../design/icons";

export interface WatchlistPanelProps {
  instruments: InstrumentRow[];
  selectedSymbol: string | null;
  tab: WatchTab;
  onSelectSymbol: (symbol: string) => void;
  onToggleFlag: (instrument: InstrumentRow) => void;
}

export function WatchlistPanel({
  instruments,
  selectedSymbol,
  tab,
  onSelectSymbol,
  onToggleFlag,
}: WatchlistPanelProps) {
  const rows = filterByTab(instruments, tab);
  const groups =
    tab === "all"
      ? groupInstruments(rows).map((g) => ({ key: g.key, label: g.label.toLocaleUpperCase("vi-VN"), rows: g.rows }))
      : rows.length > 0
        ? [{ key: tab, label: tab === "gainers" ? "ĐANG TĂNG" : "ĐANG GIẢM", rows }]
        : [];

  return (
    <div className="scroll" style={{ flex: 1 }}>
      {groups.length === 0 ? (
        <p className="mut" style={{ padding: 16, margin: 0 }}>
          {tab === "losers" ? "Không có mã nào đang giảm hôm nay." : "Chưa có mã phù hợp."}
        </p>
      ) : (
        groups.map((grp) => (
          <div key={grp.key}>
            <div className="grp">
              {grp.key === "favorite" ? (
                <span style={{ color: "var(--dn)" }}>
                  <Icon name="flag" size={12} />
                </span>
              ) : null}
              {grp.label}
            </div>
            {grp.rows.map((row) => {
              const chg = row.day_change_pct !== null ? Number(row.day_change_pct) : null;
              const hasChg = chg !== null && Number.isFinite(chg);
              const isUp = hasChg ? chg >= 0 : true;
              const lastNum = row.last !== null ? Number(row.last) : null;
              const hasLast = lastNum !== null && Number.isFinite(lastNum);
              const hasSpark = Array.isArray(row.spark) && row.spark.length >= 2;
              const active = selectedSymbol !== null && row.symbol === selectedSymbol;

              return (
                <div
                  key={`${grp.key}-${row.id}`}
                  className="wl-row"
                  role="button"
                  tabIndex={0}
                  data-sym={row.symbol}
                  aria-current={active ? "true" : undefined}
                  onClick={() => onSelectSymbol(row.symbol)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelectSymbol(row.symbol);
                    }
                  }}
                >
                  <button
                    type="button"
                    className="flag"
                    aria-pressed={row.flagged}
                    aria-label={`${row.flagged ? "Bỏ" : "Thêm"} ${row.symbol} khỏi yêu thích`}
                    onClick={(e) => {
                      e.stopPropagation();
                      onToggleFlag(row);
                    }}
                  >
                    <Icon name="flag" size={13} />
                  </button>
                  <span style={{ minWidth: 0 }}>
                    <span className="nm">{row.symbol}</span>
                    <span className="sub">
                      {row.is_live ? "● " : ""}
                      {row.name}
                    </span>
                  </span>
                  {hasSpark ? (
                    <Spark
                      values={row.spark!}
                      width={56}
                      height={22}
                      color={isUp ? "var(--up)" : "var(--dn)"}
                    />
                  ) : (
                    <span
                      className="mut num"
                      aria-label="Chưa có dữ liệu biểu đồ"
                      style={{ width: 56, textAlign: "center", fontSize: 12 }}
                    >
                      —
                    </span>
                  )}
                  <span>
                    <span className="px num">{hasLast ? nf(lastNum!, row.price_decimals) : "—"}</span>
                    <span className={`chg num ${hasChg ? (isUp ? "up" : "dn") : ""}`}>
                      {hasChg ? `${arrow(chg!)} ${pct(chg!)}` : "—"}
                    </span>
                  </span>
                </div>
              );
            })}
          </div>
        ))
      )}
    </div>
  );
}
