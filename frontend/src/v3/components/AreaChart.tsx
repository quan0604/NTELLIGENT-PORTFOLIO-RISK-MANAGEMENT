import { useId } from "react";

export function AreaChart({
  values,
  width = 800,
  height = 260,
  color = "var(--acc)",
  label = "Giá trị tài sản",
}: {
  values: readonly number[];
  width?: number;
  height?: number;
  color?: string;
  label?: string;
}) {
  const rawId = useId();
  const gradId = `area-${rawId.replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const safe = values.length >= 2 ? values : [1, 1];
  const mn = Math.min(...safe);
  const mx = Math.max(...safe);
  const span = mx - mn || 1;
  const points = safe.map((v, i) => [
    (i / (safe.length - 1)) * width,
    height - 8 - ((v - mn) / span) * (height - 24),
  ] as const);
  const path = points
    .map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width="100%"
      height={height}
      preserveAspectRatio="none"
      role="img"
      aria-label={label}
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity={0.28} />
          <stop offset="1" stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      {[0, 1, 2, 3].map((i) => {
        const y = 16 + (i * (height - 24)) / 3;
        return <line key={i} x1={0} x2={width} y1={y} y2={y} stroke="var(--grid)" />;
      })}
      <path d={`${path} L${width} ${height} L0 ${height}Z`} fill={`url(#${gradId})`} />
      <path d={path} fill="none" stroke={color} strokeWidth={2} />
    </svg>
  );
}
