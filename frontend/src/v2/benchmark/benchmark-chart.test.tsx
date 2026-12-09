import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { BenchmarkChart } from "./BenchmarkChart";

function series(count: number) {
  return Array.from({ length: count }, (_, index) => ({
    date: `2026-10-${String(index + 1).padStart(2, "0")}`,
    portfolio_index: (1 + index * 0.001).toFixed(2),
    benchmark_index: (1 + index * 0.0005).toFixed(2),
  }));
}

describe("biểu đồ so sánh chỉ số", () => {
  it("vẽ hai chuỗi trên cùng trục và có bảng dữ liệu thay thế", () => {
    const html = renderToStaticMarkup(
      <BenchmarkChart series={series(25)} portfolioLabel="Chỉ số danh mục" benchmarkLabel="S&P 500 (SPX)" />,
    );
    expect(html).toContain('class="b2-line-portfolio"');
    expect(html).toContain('class="b2-line-benchmark"');
    expect(html).toContain("Bảng dữ liệu hai chuỗi");
    expect(html).toContain("2026-10-01");
    expect(html.match(/<tr>/g)).toHaveLength(26); // 1 hàng tiêu đề + 25 điểm
  });

  it("dưới hai điểm thì nói rõ chưa đủ để vẽ", () => {
    const html = renderToStaticMarkup(
      <BenchmarkChart series={series(1)} portfolioLabel="Danh mục" benchmarkLabel="SPX" />,
    );
    expect(html).toContain("Chưa đủ điểm");
  });
});
