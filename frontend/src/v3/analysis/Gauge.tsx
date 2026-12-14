import { useEffect, useState } from "react";
import { gaugeAngle } from "./analysis-model";

export interface GaugeProps {
  label: string;
  score: number;
  verdict: string;
}

const SEGMENTS: readonly [string, number, number][] = [
  ["var(--dn)", -90, -54],
  ["color-mix(in srgb,var(--dn) 55%,var(--s3))", -54, -18],
  ["var(--line2)", -18, 18],
  ["color-mix(in srgb,var(--up) 55%,var(--s3))", 18, 54],
  ["var(--up)", 54, 90],
];

function arcPath(a0: number, a1: number): string {
  const r = 62;
  const cx = 80;
  const cy = 80;
  const pt = (deg: number) => [
    cx + r * Math.sin((deg * Math.PI) / 180),
    cy - r * Math.cos((deg * Math.PI) / 180),
  ];
  const [x0, y0] = pt(a0 + 1.5);
  const [x1, y1] = pt(a1 - 1.5);
  return `M${x0.toFixed(2)} ${y0.toFixed(2)}A${r} ${r} 0 0 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
}

export function Gauge({ label, score, verdict }: GaugeProps) {
  const target = gaugeAngle(score);
  const [angle, setAngle] = useState(-90);

  useEffect(() => {
    setAngle(-90);
    let raf2 = 0;
    const raf1 = window.requestAnimationFrame(() => {
      raf2 = window.requestAnimationFrame(() => {
        setAngle(target);
      });
    });
    return () => {
      window.cancelAnimationFrame(raf1);
      if (raf2) window.cancelAnimationFrame(raf2);
    };
  }, [target, label, verdict]);

  const tone = score > 0.15 ? "up" : score < -0.15 ? "dn" : "tx2";

  return (
    <div className="gauge">
      <svg viewBox="0 0 160 96" width="100%" height="96" role="img" aria-label={`${label}: ${verdict}`}>
        {SEGMENTS.map(([color, a, b]) => (
          <path
            key={`${a}-${b}`}
            d={arcPath(a, b)}
            stroke={color}
            strokeWidth={9}
            fill="none"
            strokeLinecap="round"
          />
        ))}
        <g className="needle" data-angle={target.toFixed(1)} style={{ transform: `rotate(${angle}deg)` }}>
          <line x1="80" y1="80" x2="80" y2="30" stroke="var(--tx)" strokeWidth="2.5" strokeLinecap="round" />
        </g>
        <circle cx="80" cy="80" r="5" fill="var(--tx)" />
      </svg>
      <div className="mut" style={{ fontSize: 12 }}>{label}</div>
      <div className={tone} style={{ fontWeight: 600, fontSize: 15 }}>{verdict}</div>
    </div>
  );
}
