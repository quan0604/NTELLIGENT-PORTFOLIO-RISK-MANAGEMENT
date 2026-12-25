import { useMemo, useState, type PointerEvent } from "react";
import type { InstrumentSeasonality } from "../../api/instruments-analysis";
import { pct } from "../design/format";

export interface SeasonalChartProps {
  symbol: string;
  data: InstrumentSeasonality | null;
  compact?: boolean;
  onMoreSeasonals?: () => void;
}

interface PlottedPoint {
  dayIdx: number;
  label: string;
  value: number;
}

interface PlottedYear {
  year: number;
  color: string;
  isLatest: boolean;
  points: PlottedPoint[];
}

const MONTH_OFFSETS_LEAP = [0, 31, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335] as const;
const MONTH_ENDS_LEAP = [31, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335, 366] as const;
const GRID_MONTHS: readonly { label: string; dayIdx: number }[] = [
  { label: "T1", dayIdx: 1 },
  { label: "T4", dayIdx: 92 },
  { label: "T7", dayIdx: 183 },
  { label: "T10", dayIdx: 275 },
];
const ALL_MONTHS: readonly { label: string; dayIdx: number }[] = [
  { label: "T1", dayIdx: 1 },
  { label: "T2", dayIdx: 32 },
  { label: "T3", dayIdx: 61 },
  { label: "T4", dayIdx: 92 },
  { label: "T5", dayIdx: 122 },
  { label: "T6", dayIdx: 153 },
  { label: "T7", dayIdx: 183 },
  { label: "T8", dayIdx: 214 },
  { label: "T9", dayIdx: 245 },
  { label: "T10", dayIdx: 275 },
  { label: "T11", dayIdx: 306 },
  { label: "T12", dayIdx: 336 },
];

const PRIOR_YEAR_COLORS = ["#10B981", "#F59E0B", "#8B5CF6", "#EC4899"] as const;
const LATEST_YEAR_COLOR = "#2962FF";

export function dayOfYearIndex(isoDate: string): number {
  const parts = isoDate.slice(0, 10).split("-");
  if (parts.length !== 3) return 1;
  const month = Number(parts[1]);
  const day = Number(parts[2]);
  if (!Number.isInteger(month) || !Number.isInteger(day) || month < 1 || month > 12 || day < 1 || day > 31) {
    return 1;
  }
  return Math.min(366, Math.max(1, MONTH_OFFSETS_LEAP[month - 1] + day));
}

function formatDayMonth(isoDate: string): string {
  const parts = isoDate.slice(0, 10).split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}`;
}

function labelForDayIndex(dayIdx: number): string {
  const clamped = Math.min(366, Math.max(1, Math.round(dayIdx)));
  for (let m = 11; m >= 0; m--) {
    if (clamped > MONTH_OFFSETS_LEAP[m]) {
      const d = clamped - MONTH_OFFSETS_LEAP[m];
      return `${String(d).padStart(2, "0")}/${String(m + 1).padStart(2, "0")}`;
    }
  }
  return "01/01";
}

function nearestPoint(points: readonly PlottedPoint[], targetDay: number): PlottedPoint | null {
  if (points.length === 0) return null;
  let best = points[0];
  let bestDist = Math.abs(points[0].dayIdx - targetDay);
  for (let i = 1; i < points.length; i++) {
    const dist = Math.abs(points[i].dayIdx - targetDay);
    if (dist < bestDist) {
      best = points[i];
      bestDist = dist;
    }
  }
  return best;
}

export function SeasonalChart({ symbol, data, compact = false, onMoreSeasonals }: SeasonalChartProps) {
  const [hoverDay, setHoverDay] = useState<number | null>(null);

  const series: PlottedYear[] = useMemo(() => {
    const yearItems = [...(data?.years ?? [])].sort((a, b) => a.year - b.year);
    if (yearItems.length === 0) return [];
    const maxYear = yearItems[yearItems.length - 1].year;
    let priorIdx = 0;

    return yearItems.map((yr) => {
      const isLatest = yr.year === maxYear;
      const color = isLatest ? LATEST_YEAR_COLOR : PRIOR_YEAR_COLORS[priorIdx++ % PRIOR_YEAR_COLORS.length];

      let points: PlottedPoint[] = [];
      if (Array.isArray(yr.points) && yr.points.length > 0) {
        points = yr.points
          .map((p) => {
            const val = Number(p.percent);
            if (!Number.isFinite(val)) return null;
            return { dayIdx: dayOfYearIndex(p.date), label: formatDayMonth(p.date), value: val };
          })
          .filter((p): p is PlottedPoint => p !== null)
          .sort((a, b) => a.dayIdx - b.dayIdx);
      } else if (Array.isArray(yr.monthly) && yr.monthly.length > 0) {
        let acc = 0;
        points = [];
        for (let m = 0; m < yr.monthly.length && m < 12; m++) {
          const raw = yr.monthly[m];
          if (raw === null) continue;
          const val = Number(raw);
          if (!Number.isFinite(val)) continue;
          acc += val;
          points.push({ dayIdx: MONTH_ENDS_LEAP[m], label: `T${m + 1}`, value: acc });
        }
      }

      return { year: yr.year, color, isLatest, points };
    });
  }, [data]);

  const width = compact ? 320 : 780;
  const height = compact ? 150 : 260;
  const padL = compact ? 8 : 16;
  const padR = compact ? 10 : 18;
  const padT = compact ? 10 : 16;
  const padB = compact ? 22 : 26;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  const allVals = series.flatMap((s) => s.points.map((p) => p.value));
  const minVal = Math.min(0, ...allVals);
  const maxVal = Math.max(0.01, ...allVals);
  const span = maxVal - minVal || 1;

  const xAt = (dayIdx: number) => padL + ((dayIdx - 1) / 365) * innerW;
  const yAt = (val: number) => padT + innerH - ((val - minVal) / span) * innerH;
  const zeroY = yAt(0);

  const handlePointerMove = (e: PointerEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width <= 0) return;
    const relX = ((e.clientX - rect.left) / rect.width) * width;
    const ratio = (relX - padL) / innerW;
    const day = Math.min(366, Math.max(1, Math.round(1 + ratio * 365)));
    setHoverDay(day);
  };

  const handlePointerLeave = () => {
    setHoverDay(null);
  };

  const hoverRows = hoverDay === null
    ? []
    : series
        .map((s) => ({ year: s.year, color: s.color, point: nearestPoint(s.points, hoverDay) }))
        .filter((item): item is { year: number; color: string; point: PlottedPoint } => item.point !== null);

  const monthLabels = compact ? GRID_MONTHS : ALL_MONTHS;

  return (
    <div className={compact ? "seasonal-chart seasonal-chart-compact" : "seasonal-chart"} style={{ position: "relative" }}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        height={height}
        role="img"
        aria-label={`Biểu đồ mùa vụ theo ngày của ${symbol}`}
        onPointerMove={handlePointerMove}
        onPointerLeave={handlePointerLeave}
        style={{ display: "block", touchAction: "none" }}
      >
        {/* Horizontal subtle gridlines */}
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = padT + t * innerH;
          return <line key={t} x1={padL} x2={width - padR} y1={y} y2={y} stroke="var(--grid)" strokeWidth={1} />;
        })}

        {/* Vertical gridlines at T1, T4, T7, T10 */}
        {GRID_MONTHS.map((m) => (
          <line
            key={m.label}
            x1={xAt(m.dayIdx)}
            x2={xAt(m.dayIdx)}
            y1={padT}
            y2={height - padB}
            stroke="var(--grid)"
            strokeWidth={1}
          />
        ))}

        {/* Dashed 0% baseline */}
        <line
          x1={padL}
          x2={width - padR}
          y1={zeroY}
          y2={zeroY}
          stroke="var(--line2)"
          strokeDasharray="3 3"
          strokeWidth={1}
        />

        {/* Year curves */}
        {series.map((yr) => {
          if (yr.points.length === 0) return null;
          const d = yr.points
            .map((pt, i) => `${i === 0 ? "M" : "L"}${xAt(pt.dayIdx).toFixed(1)} ${yAt(pt.value).toFixed(1)}`)
            .join(" ");
          const last = yr.points[yr.points.length - 1];
          return (
            <g key={yr.year}>
              <path
                d={d}
                fill="none"
                stroke={yr.color}
                strokeWidth={yr.isLatest ? 2.2 : 1.35}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
              {yr.isLatest && (
                <circle
                  cx={xAt(last.dayIdx)}
                  cy={yAt(last.value)}
                  r={compact ? 3 : 3.5}
                  fill={yr.color}
                  stroke="var(--s1, #fff)"
                  strokeWidth={1.2}
                />
              )}
            </g>
          );
        })}

        {/* Crosshair on hover */}
        {hoverDay !== null && (
          <line
            data-testid="seasonal-crosshair"
            x1={xAt(hoverDay)}
            x2={xAt(hoverDay)}
            y1={padT}
            y2={height - padB}
            stroke="var(--line2)"
            strokeDasharray="2 2"
            strokeWidth={1}
          />
        )}

        {/* X-axis month labels */}
        {monthLabels.map((m) => (
          <text
            key={m.label}
            x={xAt(m.dayIdx)}
            y={height - 6}
            textAnchor={m.dayIdx === 1 ? "start" : "middle"}
            fontSize={compact ? 9.5 : 11}
            fill="var(--mut)"
          >
            {m.label}
          </text>
        ))}
      </svg>

      {hoverDay !== null && hoverRows.length > 0 && (
        <div
          className="seasonal-tooltip"
          role="tooltip"
          style={{
            position: "absolute",
            top: 6,
            left: hoverDay > 190 ? 8 : undefined,
            right: hoverDay > 190 ? undefined : 8,
            background: "var(--s1, var(--s2))",
            border: "1px solid var(--line)",
            borderRadius: 6,
            padding: "6px 8px",
            fontSize: 11,
            pointerEvents: "none",
            zIndex: 5,
            minWidth: 108,
          }}
        >
          <div className="mut" style={{ marginBottom: 4, fontWeight: 600 }}>
            {labelForDayIndex(hoverDay)}
          </div>
          {hoverRows.map((row) => (
            <div key={row.year} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <i style={{ width: 8, height: 2.5, borderRadius: 2, background: row.color }} />
                {row.year}
              </span>
              <span className={row.point.value >= 0 ? "up num" : "dn num"} style={{ fontWeight: 600 }}>
                {pct(row.point.value)}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Legend */}
      {series.length > 0 && (
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: compact ? 8 : 12,
            marginTop: compact ? 4 : 8,
            fontSize: compact ? 10.5 : 12,
            alignItems: "center",
          }}
        >
          {series.map((yr) => (
            <span key={yr.year} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <i
                style={{
                  width: 12,
                  height: yr.isLatest ? 3 : 2,
                  borderRadius: 2,
                  background: yr.color,
                }}
              />
              <span style={{ fontWeight: yr.isLatest ? 600 : 400 }}>{yr.year}</span>
            </span>
          ))}
        </div>
      )}

      {compact && onMoreSeasonals && (
        <button
          type="button"
          className="btn sm"
          onClick={onMoreSeasonals}
          style={{ width: "100%", marginTop: 8, justifyContent: "center" }}
        >
          Xem thêm mùa vụ
        </button>
      )}
    </div>
  );
}
