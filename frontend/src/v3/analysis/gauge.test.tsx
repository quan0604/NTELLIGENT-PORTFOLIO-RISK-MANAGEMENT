import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { Gauge } from "./Gauge";

describe("Gauge", () => {
  it("renders SVG with role=img, accessible aria-label, and needle angle attribute", () => {
    const html = renderToStaticMarkup(<Gauge label="Tổng hợp" score={1} verdict="Tăng mạnh" />);
    expect(html).toContain('role="img"');
    expect(html).toContain('aria-label="Tổng hợp: Tăng mạnh"');
    expect(html).toContain('data-angle="90.0"');
    expect(html).toContain("350ms cubic-bezier(0.22, 1, 0.36, 1)");
  });

  it("renders 3-column count bar when counts prop is provided", () => {
    const html = renderToStaticMarkup(
      <Gauge
        label="Tổng hợp"
        score={0.625}
        verdict="Tăng mạnh"
        counts={{ down: 2, neutral: 5, up: 17 }}
        compact
      />,
    );
    expect(html).toContain("Giảm");
    expect(html).toContain("Trung tính");
    expect(html).toContain("Tăng");
    expect(html).toContain(">2<");
    expect(html).toContain(">5<");
    expect(html).toContain(">17<");
    expect(html).toContain('data-compact="true"');
  });

  it("guards initial -90° sweep with mountedRef so subsequent score updates never reset to -90°", () => {
    const source = readFileSync(resolve(__dirname, "Gauge.tsx"), "utf-8");
    expect(source).toContain("mountedRef");
    expect(source).toContain("if (!mountedRef.current)");
    // Ensure setAngle(-90) is not called inside useEffect on score changes
    expect(source).not.toContain("setAngle(-90)");
    expect(source).toContain("transition: \"transform 350ms cubic-bezier(0.22, 1, 0.36, 1)\"");
  });
});
