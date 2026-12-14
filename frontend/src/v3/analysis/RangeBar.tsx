import { nf } from "../design/format";
import { rangePosition } from "./analysis-model";

export interface RangeBarProps {
  label: string;
  low: number | null;
  high: number | null;
  current: number | null;
  decimals: number;
}

export function RangeBar({ label, low, high, current, decimals }: RangeBarProps) {
  const pos = rangePosition(low, high, current);
  const hasRange = low !== null && high !== null && Number.isFinite(low) && Number.isFinite(high);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ display: "flex", fontSize: 12 }}>
        <span className="mut">{label}</span>
        <span className="grow" />
        <span className="num mut">{hasRange && current !== null ? `${nf(pos, 0)}% biên độ` : "—"}</span>
      </div>
      <div className="rbar">
        <i style={{ left: `${pos}%` }} />
      </div>
      <div style={{ display: "flex", fontSize: 12 }} className="num">
        <span>{low !== null && Number.isFinite(low) ? nf(low, decimals) : "—"}</span>
        <span className="grow" />
        <span>{high !== null && Number.isFinite(high) ? nf(high, decimals) : "—"}</span>
      </div>
    </div>
  );
}
