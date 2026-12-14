import type { InstrumentSeasonality, InstrumentSeasonalityYears } from "../../api/instruments-analysis";
import { pct } from "../design/format";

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
const SERIES_COLORS = ["var(--mut)", "#7C9CFF", "var(--acc)", "#F59E0B", "#EC4899"] as const;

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
  const cumSeries = yearItems.map((yr) => {
    let acc = 0;
    return yr.monthly.map((raw) => {
      if (raw === null) return null;
      const val = Number(raw);
      if (!Number.isFinite(val)) return null;
      acc += val;
      return { cum: acc, mo: val };
    });
  });

  const allCum = cumSeries.flatMap((arr) => arr.filter((p): p is { cum: number; mo: number } => p !== null).map((p) => p.cum));
  const minCum = Math.min(0, ...allCum);
  const maxCum = Math.max(0.01, ...allCum);
  const xAt = (i: number) => 20 + i * (740 / 11);
  const yAt = (v: number) => 200 - ((v - minCum) / (maxCum - minCum || 1)) * 180;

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
        <span className="grow" />
        {yearItems.map((yr, idx) => (
          <span key={yr.year} style={{ display: "inline-flex", gap: 6, alignItems: "center", fontSize: 12.5 }}>
            <i style={{ width: 14, height: 3, borderRadius: 2, background: SERIES_COLORS[idx % SERIES_COLORS.length] }} />
            {yr.year}
          </span>
        ))}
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
              <svg
                viewBox="0 0 780 220"
                width="100%"
                height="240"
                role="img"
                aria-label={`Biến động cộng dồn theo tháng của ${symbol} trong ${years} năm`}
              >
                {[0, 1, 2, 3].map((i) => (
                  <line key={i} x1="0" x2="780" y1={20 + i * 60} y2={20 + i * 60} stroke="var(--grid)" />
                ))}
                <line x1="0" x2="780" y1={yAt(0)} y2={yAt(0)} stroke="var(--line2)" strokeDasharray="3 3" />
                {cumSeries.map((series, yi) => {
                  const pts = series
                    .map((p, i) => (p ? `${xAt(i).toFixed(1)} ${yAt(p.cum).toFixed(1)}` : null))
                    .filter((s): s is string => s !== null);
                  if (pts.length === 0) return null;
                  const d = pts.map((pt, i) => `${i === 0 ? "M" : "L"}${pt}`).join(" ");
                  return (
                    <path
                      key={yearItems[yi]?.year ?? yi}
                      className="draw"
                      d={d}
                      fill="none"
                      stroke={SERIES_COLORS[yi % SERIES_COLORS.length]}
                      strokeWidth={yi === yearItems.length - 1 ? 2.4 : 1.6}
                      pathLength={1}
                    />
                  );
                })}
                {MONTHS.map((m, i) => (
                  <text key={m} x={xAt(i)} y="216" textAnchor="middle" fontSize="11" fill="var(--mut)">
                    {m}
                  </text>
                ))}
              </svg>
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
