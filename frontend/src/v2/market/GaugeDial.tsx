import { needleAngle, type Gauge } from "./analysis-model";

const SEGMENTS = [[2, 34, "#a32d2d"], [38, 70, "#f09595"], [74, 106, "#888780"], [110, 142, "#85b7eb"], [146, 178, "#185fa5"]] as const;

function point(angle: number, radius: number): [number, number] {
  const r = Math.PI * (1 - angle / 180);
  return [80 + radius * Math.cos(r), 78 - radius * Math.sin(r)];
}

export function GaugeDial({ title, gauge }: { title: string; gauge: Gauge }) {
  const angle = needleAngle(gauge);
  const label = gauge.label ?? "Chưa đủ dữ liệu";
  const tip = angle === null ? null : point(angle, 50);
  return (
    <figure className="mk-gauge">
      <figcaption>{title}</figcaption>
      <svg viewBox="0 0 160 90" role="img" aria-label={`${title}: ${label}`}>
        {SEGMENTS.map(([from, to, color]) => {
          const [x1, y1] = point(from, 62);
          const [x2, y2] = point(to, 62);
          return <path key={from} d={`M${x1} ${y1} A62 62 0 0 1 ${x2} ${y2}`} fill="none" stroke={color} strokeWidth="9" />;
        })}
        {tip ? <line x1="80" y1="78" x2={tip[0]} y2={tip[1]} stroke="currentColor" strokeWidth="3" strokeLinecap="round" /> : null}
        <circle cx="80" cy="78" r="5" fill="currentColor" />
      </svg>
      <strong>{label}</strong>
      <span className="v2-muted">Giảm {gauge.down} · Trung tính {gauge.neutral} · Tăng {gauge.up}</span>
    </figure>
  );
}
