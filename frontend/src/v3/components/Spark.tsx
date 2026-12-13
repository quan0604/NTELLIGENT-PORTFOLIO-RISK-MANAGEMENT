export function Spark({
  values,
  width = 56,
  height = 22,
  color,
}: {
  values: readonly number[];
  width?: number;
  height?: number;
  color: string;
}) {
  const safe = values.length >= 2 ? values : [0, 0];
  const mn = Math.min(...safe);
  const mx = Math.max(...safe);
  const span = mx - mn || 1;
  const pts = safe
    .map((v, i) => {
      const x = (i / (safe.length - 1)) * width;
      const y = height - 2 - ((v - mn) / span) * (height - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <svg width={width} height={height} aria-hidden="true">
      <polyline points={pts} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" />
    </svg>
  );
}
