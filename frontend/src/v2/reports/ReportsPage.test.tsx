import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ReportsPage } from "./ReportsPage";

describe("trang báo cáo T36", () => {
  it("cho biết danh mục và có lựa chọn kỳ, PDF/XLSX cùng tóm tắt AI", () => {
    const html = renderToStaticMarkup(
      <ReportsPage portfolioId="portfolio-1" portfolioName="FX-3" csrfToken="csrf-test" />,
    );
    expect(html).toContain("Báo cáo");
    expect(html).toContain("FX-3");
    expect(html).toContain('value="month"');
    expect(html).toContain('value="quarter"');
    expect(html).toContain('value="year"');
    expect(html).toContain('value="custom"');
    expect(html).toContain('value="pdf"');
    expect(html).toContain('value="xlsx"');
    expect(html).toContain("Kèm tóm tắt AI");
  });

  it("yêu cầu chọn danh mục trước khi tạo báo cáo", () => {
    const html = renderToStaticMarkup(
      <ReportsPage portfolioId={null} portfolioName={null} csrfToken="csrf-test" />,
    );
    expect(html).toContain("Chọn danh mục trước khi tạo báo cáo.");
  });
});
