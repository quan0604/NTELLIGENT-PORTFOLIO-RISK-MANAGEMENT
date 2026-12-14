import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Gauge } from "./Gauge";

describe("Gauge", () => {
  it("renders SVG with role=img, accessible aria-label, and needle angle attribute", () => {
    const html = renderToStaticMarkup(<Gauge label="Tổng hợp" score={1} verdict="Tăng mạnh" />);
    expect(html).toContain('role="img"');
    expect(html).toContain('aria-label="Tổng hợp: Tăng mạnh"');
    expect(html).toContain('data-angle="90.0"');
  });
});
