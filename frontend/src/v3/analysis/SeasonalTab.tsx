import type { InstrumentSeasonality, InstrumentSeasonalityYears } from "../../api/instruments-analysis";
import { pct } from "../design/format";
import { SeasonalChart } from "./SeasonalChart";

export interface SeasonalTabProps {
  symbol: string;
  years: InstrumentSeasonalityYears;
  onYearsChange: (years: InstrumentSeasonalityYears) => void;
  data: InstrumentSeasonality | null;
  loading: boolean;
  error: boolean;
  onRetry: () => void;
}

const YEAR_OPTIONS: readonly InstrumentSeasonalityYears[] = [2, 3, 5];
const MONTHS = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12"] as const;

export function SeasonalTab({
  symbol,
  years,
  onYearsChange,
  data,
  loading,
  error,
  onRetry,
}: SeasonalTabProps) {
  const yearItems = data?.years ?? [];

  return (
    <>
      <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 12, flexWrap: "wrap" }}>
        <div className="seg" role="group" aria-label="Số năm hiển thị">
          {YEAR_OPTIONS.map((yr) => (
            <button
              key={yr}
              type="button"
              data-seg=""
              aria-pressed={years === yr}
              onClick={() => onYearsChange(yr)}
            >
              {yr} năm
            </button>
          ))}
        </div>
      </div>

      {error ? (
        <section className="card">
          <div className="card-b" style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span className="dn">Không tải được dữ liệu mùa vụ.</span>
            <button type="button" className="btn sm" onClick={onRetry}>Thử lại</button>
          </div>
        </section>
      ) : loading && !data ? (
        <section className="card"><div className="card-b mut">Đang tải dữ liệu mùa vụ…</div></section>
      ) : (
        <>
          <section className="card">
            <div className="card-b">
              <SeasonalChart symbol={symbol} data={data} compact={false} />
            </div>
          </section>

          <section className="card" style={{ marginTop: 12, overflowX: "auto" }}>
            <table className="tbl">
              <caption className="sr">Biến động theo tháng</caption>
              <thead>
                <tr>
                  <th>Năm</th>
                  {MONTHS.map((m) => (
                    <th key={m} className="r">{m}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {yearItems.map((yr) => (
                  <tr key={yr.year}>
                    <td><b>{yr.year}</b></td>
                    {MONTHS.map((m, idx) => {
                      const raw = yr.monthly[idx] ?? null;
                      const val = raw !== null ? Number(raw) : null;
                      const valid = val !== null && Number.isFinite(val);
                      const bg = valid
                        ? `color-mix(in srgb,${val >= 0 ? "var(--up)" : "var(--dn)"} ${Math.min(60, Math.abs(val) * 9)}%,transparent)`
                        : "transparent";
                      return (
                        <td key={m} className="r num heat" style={{ background: bg }}>
                          {valid ? pct(val) : "—"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </>
  );
}
