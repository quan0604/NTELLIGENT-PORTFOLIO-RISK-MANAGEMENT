import { useEffect, useRef, useState } from "react";
import { gaugeAngle } from "./analysis-model";

export interface GaugeCounts {
  down: number;
  neutral: number;
  up: number;
}

export interface GaugeProps {
  label: string;
  score: number;
  verdict: string;
  counts?: GaugeCounts;
  compact?: boolean;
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

export function Gauge({ label, score, verdict, counts, compact = false }: GaugeProps) {
  const target = gaugeAngle(score);
  const [angle, setAngle] = useState(-90);
  const mountedRef = useRef(false);

  useEffect(() => {
    if (!mountedRef.current) {
      mountedRef.current = true;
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
    }
    setAngle(target);
  }, [target]);

  const tone = score > 0.15 ? "up" : score < -0.15 ? "dn" : "tx2";
  const svgHeight = compact ? 80 : 96;

  return (
    <div className={compact ? "gauge gauge-compact" : "gauge"} data-compact={compact ? "true" : undefined}>
      <svg viewBox="0 0 160 96" width="100%" height={svgHeight} role="img" aria-label={`${label}: ${verdict}`}>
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
        <g
          className="needle"
          data-angle={target.toFixed(1)}
          style={{
            transform: `rotate(${angle}deg)`,
            transformOrigin: "80px 80px",
            transition: "transform 350ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          <line x1="80" y1="80" x2="80" y2="30" stroke="var(--tx)" strokeWidth="2.5" strokeLinecap="round" />
        </g>
        <circle cx="80" cy="80" r="5" fill="var(--tx)" />
      </svg>
      <div className="mut" style={{ fontSize: compact ? 11 : 12 }}>{label}</div>
      <div className={tone} style={{ fontWeight: 600, fontSize: compact ? 14 : 15 }}>{verdict}</div>
      {counts && (
        <div
          className="gauge-counts"
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
            gap: 4,
            marginTop: compact ? 6 : 8,
            fontSize: compact ? 11 : 12,
            textAlign: "center",
          }}
        >
          <div>
            <div className="mut" style={{ fontSize: 10 }}>Giảm</div>
            <div className="dn" style={{ fontWeight: 600 }}>{counts.down}</div>
          </div>
          <div>
            <div className="mut" style={{ fontSize: 10 }}>Trung tính</div>
            <div className="tx2" style={{ fontWeight: 600 }}>{counts.neutral}</div>
          </div>
          <div>
            <div className="mut" style={{ fontSize: 10 }}>Tăng</div>
            <div className="up" style={{ fontWeight: 600 }}>{counts.up}</div>
          </div>
        </div>
      )}
    </div>
  );
}
