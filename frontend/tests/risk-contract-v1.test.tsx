import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, messageWithRequestId } from "../src/api/client";
import { RiskContent, RiskError } from "../src/features/risk/RiskContent";
import { getRisk } from "../src/features/risk/risk-data";
import type { RiskAnalytics, RiskMetric, RiskPeriod } from "../src/features/risk/risk-data";
import { examples } from "../../docs/hop-dong/mau/rui-ro.json";

// Bộ hợp đồng của giao diện v1 (RiskContent/RiskError), khôi phục theo origin/main và hồ sơ QA F3.
// Bộ tương đương cho giao diện v2 nằm ở risk-contract.test.tsx; cả hai cùng chạy trong npm test.
const responseExamples = examples.filter(example => example.status === 200);
const errorExamples = examples.filter(example => example.status !== 200);
const metricNames = ["Volatility", "Sharpe", "Mức sụt giảm tối đa (MDD)"];

afterEach(() => {
  vi.unstubAllGlobals();
});

function formatExpected(value: string | null, unit: RiskMetric["unit"]): string {
  if (value === null) return "—";
  return `${value.replace(".", ",")}${unit === "percent" ? "%" : ""}`;
}

describe("T13 · ví dụ getRisk từ OpenAPI (giao diện v1)", () => {
  it("bao phủ cả 22 ca trong tài liệu hợp đồng", () => {
    expect(responseExamples).toHaveLength(18);
    expect(errorExamples).toHaveLength(4);
  });

  it.each(responseExamples)("hiện đúng $name", ({ response }) => {
    const data = response as RiskAnalytics;
    const html = renderToStaticMarkup(<RiskContent data={data} />);
    const cards = html.match(/<article class="page-card risk-metric"[^>]*>.*?<\/article>/g) ?? [];
    expect(cards).toHaveLength(3);
    expect(html).toContain(`<time dateTime="${data.as_of}">${data.as_of}</time>`);
    expect(html).toContain(data.period.start);
    expect(html).toContain(data.period.end);

    [data.metrics.volatility, data.metrics.sharpe, data.metrics.max_drawdown].forEach((metric, index) => {
      expect(cards[index]).toContain(metricNames[index]);
      expect(cards[index]).toContain(`data-status="${metric.status}"`);
      expect(cards[index]).toContain(`<strong>${formatExpected(metric.value, metric.unit)}</strong>`);
      expect(cards[index]).toContain(`<dt>Số quan sát</dt><dd>${metric.observations ?? "—"}</dd>`);
      expect(cards[index]).toContain(`dateTime="${metric.as_of}"`);
      if (metric.value === null) expect(cards[index]).toMatch(/<p>[^<]+<\/p>/);
    });

    const { concentration, correlation } = data;
    const position = concentration.largest_position_symbol;
    expect(html).toContain(`Vị thế lớn nhất${position ? ` · ${position}` : ""}`);
    for (const weight of [concentration.largest_position, concentration.cash_weight]) {
      expect(html).toContain(`<strong>${formatExpected(weight.value, weight.unit)}</strong>`);
    }
    for (const entry of [...concentration.by_symbol, ...concentration.by_sector]) {
      const label = "symbol" in entry ? entry.symbol : entry.sector === "unclassified" ? "Chưa phân loại" : entry.sector;
      expect(html).toContain(`<tr data-status="${entry.status}"><th scope="row">${label}</th><td>${formatExpected(entry.value, entry.unit)}`);
    }

    for (const cell of correlation.matrix.flat()) {
      const value = formatExpected(cell.value, cell.unit);
      expect(html).toContain(`aria-label="${cell.pair.join(" / ")} · ${value} · ${cell.observations} cặp quan sát`);
      if (cell.status === "insufficient_data") expect(html).toContain("Thiếu mẫu");
      if (cell.status === "undefined") expect(html).toContain("Phương sai 0");
    }

    if (correlation.symbols_total > correlation.symbols.length) {
      expect(html).toContain(`Hiển thị ${correlation.symbols.length} / ${correlation.symbols_total} mã đang nắm giữ`);
    }
    if (data.data_status === "missing_prices") {
      expect(html).toContain(`Thiếu giá đóng cửa tại ${data.missing_prices_total} cặp mã và phiên`);
      for (const missing of data.missing_prices) {
        expect(html).toContain(`${missing.symbol} · <time dateTime="${missing.date}">${missing.date}</time>`);
      }
    }
    if (data.data_status === "no_data") expect(html).toContain("Chưa có giao dịch tính đến ngày chốt.");
    if (concentration.cash_weight.reason === "no_positions") expect(html).toContain("NAV bằng 0 tại ngày chốt.");
  });

  it.each(errorExamples)("hiện đúng lỗi API $name", async ({ response, status }) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(response, { status })));
    let error: unknown;
    try {
      await getRisk("p-1", "ALL", "");
    } catch (failure) {
      error = failure;
    }
    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    const html = renderToStaticMarkup(
      <RiskError error={apiError} message={messageWithRequestId(apiError, "Chưa tải được.")} />,
    );
    expect(apiError.status).toBe(status);
    expect(apiError.code).toBe(response.error?.code);
    expect(html).toContain('role="alert"');
    expect(html).toContain(response.error?.message);
    expect(html).toContain(response.error?.request_id);
    for (const detail of response.error?.details ?? []) expect(html).toContain(detail.message);
  });
});

describe("T13 · nhãn ngành chưa phân loại (v1)", () => {
  it("đổi khóa unclassified của hợp đồng thành Chưa phân loại", () => {
    const data = responseExamples[0].response as RiskAnalytics;
    const html = renderToStaticMarkup(<RiskContent data={data} />);
    expect(data.concentration.by_sector.map(entry => entry.sector)).toContain("unclassified");
    expect(html).toContain('<th scope="row">Chưa phân loại</th>');
    expect(html).not.toContain('<th scope="row">unclassified</th>');
  });
});

describe("T13 · tải rủi ro danh mục (v1)", () => {
  it("giữ ngày chọn, hiển thị ngày thực trả về và mã hóa ID", async () => {
    const example = examples.find(item => item.tinh_huong === "thu_bay");
    expect(example).toBeDefined();
    const data = { ...example?.response, portfolio_id: "p/a" } as RiskAnalytics;
    const fetchMock = vi.fn().mockResolvedValue(Response.json(data));
    const { signal } = new AbortController();
    vi.stubGlobal("fetch", fetchMock);

    const result = await getRisk("p/a", data.period.type, "2026-10-17", signal);

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/v1/portfolios/p%2Fa/risk?period=${data.period.type}&as_of=2026-10-17`,
      expect.objectContaining({ method: "GET", credentials: "include", signal }),
    );
    expect(result.as_of).toBe("2026-10-16");
  });

  it("bỏ tham số ngày khi để trống và từ chối dữ liệu lẫn danh mục", async () => {
    const data = responseExamples[0].response as RiskAnalytics;
    const fetchMock = vi.fn().mockResolvedValue(Response.json(data));
    vi.stubGlobal("fetch", fetchMock);
    const period: RiskPeriod = data.period.type;

    await expect(getRisk("p-1", period, "")).rejects.toThrow("không khớp danh mục");
    expect(fetchMock).toHaveBeenCalledWith(`/api/v1/portfolios/p-1/risk?period=${period}`, expect.anything());
  });
});
