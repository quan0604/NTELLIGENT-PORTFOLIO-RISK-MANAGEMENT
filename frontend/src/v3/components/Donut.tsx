import { nf } from "../design/format";
import type { SectorSlice } from "../pages/overview-model";

export function Donut({
  slices,
  size = 160,
}: {
  slices: readonly SectorSlice[];
  size?: number;
}) {
  const r = size / 2 - 12;
  const cx = size / 2;
  const total = slices.reduce((sum, item) => sum + Math.max(0, item.value), 0);
  const cash = slices.find((item) => item.label === "Tiền mặt")?.value ?? 0;
  const investedPct = total > 0 ? 100 - (cash / total) * 100 : 0;

  let angle = -Math.PI / 2;
  const arcs = total > 0
    ? slices
        .filter((item) => item.value > 0)
        .map((item) => {
          const da = (item.value / total) * Math.PI * 2;
          const x1 = cx + r * Math.cos(angle);
          const y1 = cx + r * Math.sin(angle);
          angle += da;
          const x2 = cx + r * Math.cos(angle);
          const y2 = cx + r * Math.sin(angle);
          return { item, da, x1, y1, x2, y2 };
        })
    : [];

  return (
    <svg width={size} height={size} role="img" aria-label="Phân bổ theo ngành">
      {arcs.map(({ item, da, x1, y1, x2, y2 }) =>
        da >= Math.PI * 2 - 1e-6 ? (
          <circle
            key={item.label}
            cx={cx}
            cy={cx}
            r={r}
            stroke={item.color}
            strokeWidth={18}
            fill="none"
          />
        ) : (
          <path
            key={item.label}
            d={`M${x1} ${y1}A${r} ${r} 0 ${da > Math.PI ? 1 : 0} 1 ${x2} ${y2}`}
            stroke={item.color}
            strokeWidth={18}
            fill="none"
          />
        ),
      )}
      <text x="50%" y="47%" textAnchor="middle" fill="var(--mut)" fontSize={11}>
        Cổ phiếu
      </text>
      <text
        x="50%"
        y="60%"
        textAnchor="middle"
        fill="var(--tx)"
        fontSize={16}
        fontWeight={600}
        fontFamily="var(--mono)"
      >
        {nf(investedPct, 0)}%
      </text>
    </svg>
  );
}
