/** Tiện ích dùng chung cho ca Playwright màn hình rủi ro T13 (T16-IMP-2). */
import { expect, type Page } from "@playwright/test";
import type { RiskAnalytics, RiskMetric } from "../src/features/risk/risk-data";

/** Nhãn lý do đúng như giao diện phải hiện khi giá trị là null (hợp đồng T14). */
export const reasonLabels: Record<string, string> = {
  insufficient_observations: "Chưa đủ 20 quan sát hợp lệ.",
  missing_prices: "Thiếu giá đóng cửa để tính kết quả.",
  zero_variance: "Chuỗi dữ liệu có phương sai bằng 0.",
  no_nav_baseline: "Chưa có NAV gốc dương để tính kết quả.",
  no_positions: "Chưa có vị thế để tính tỷ trọng hoặc tương quan.",
  no_transactions: "Chưa có giao dịch tính đến ngày chốt.",
};

export function formatValue(metric: Pick<RiskMetric, "value" | "unit">): string {
  if (metric.value === null) return "—";
  return metric.value.replace(".", ",") + (metric.unit === "percent" ? "%" : "");
}

export function sectorLabelFor(sector: string): string {
  return sector === "unclassified" ? "Chưa phân loại" : sector;
}

export async function fetchRisk(
  page: Page,
  portfolioPath: string,
  period: string,
  asOf: string,
): Promise<RiskAnalytics> {
  const reply = await page.request.get(`/api/v1${portfolioPath}/risk?period=${period}&as_of=${asOf}`);
  expect(reply.ok(), `getRisk trả HTTP ${reply.status()}`).toBe(true);
  return await reply.json() as RiskAnalytics;
}

/** Đặt kỳ và ngày chốt trên bộ lọc, chờ dữ liệu mới hiện xong. */
export async function applyRiskFilter(page: Page, period: string, asOf: string) {
  await page.selectOption(".risk-filters select", period);
  await page.fill(".risk-date-filter input[type=date]", asOf);
  await page.getByRole("button", { name: "Áp dụng ngày chốt" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Đang tải dữ liệu rủi ro" })).toHaveCount(0);
  await expect(page.locator(".risk-summary time").first()).toHaveText(asOf);
}

function metricCard(page: Page, title: string) {
  return page.locator("article.risk-metric").filter({ has: page.getByRole("heading", { name: title, exact: true }) });
}

async function expectMetricCard(page: Page, title: string, metric: RiskMetric) {
  const card = metricCard(page, title);
  await expect(card).toHaveAttribute("data-status", metric.status);
  await expect(card.locator("strong")).toHaveText(formatValue(metric));
  await expect(card.getByText("Số quan sát")).toBeVisible();
  await expect(card.locator("dl div", { hasText: "Số quan sát" }).locator("dd")).toHaveText(String(metric.observations ?? "—"));
  await expect(card.locator("dl div", { hasText: "Phiên chốt" }).locator("time")).toHaveText(metric.as_of);
  if (metric.value === null) {
    await expect(card).toContainText(reasonLabels[metric.reason ?? ""] ?? "Chưa xác định.");
  }
}

/**
 * Đối chiếu toàn bộ màn hình với phản hồi getRisk cùng kỳ và `as_of`:
 * ba thẻ chỉ số, vị thế lớn nhất, tiền mặt, hai bảng tỷ trọng, heatmap và danh sách thiếu giá.
 */
export async function expectRiskScreenMatchesApi(page: Page, api: RiskAnalytics) {
  await expect(page.getByRole("heading", { name: "Rủi ro danh mục" })).toBeVisible();
  await expect(page.locator(".risk-summary")).toContainText(api.as_of);
  await expect(page.locator(".risk-summary")).toContainText(
    api.period.start === api.period.end ? api.period.end : `${api.period.start} – ${api.period.end}`,
  );

  await expectMetricCard(page, "Volatility", api.metrics.volatility);
  await expectMetricCard(page, "Sharpe", api.metrics.sharpe);
  await expectMetricCard(page, "Mức sụt giảm tối đa (MDD)", api.metrics.max_drawdown);

  const { concentration, correlation } = api;
  const largest = page.locator(".risk-weights > div").first();
  await expect(largest).toContainText(
    concentration.largest_position_symbol ? `Vị thế lớn nhất · ${concentration.largest_position_symbol}` : "Vị thế lớn nhất",
  );
  await expect(largest.locator("strong")).toHaveText(formatValue(concentration.largest_position));
  const cash = page.locator(".risk-weights > div").nth(1);
  await expect(cash.locator("strong")).toHaveText(formatValue(concentration.cash_weight));

  const symbolTable = page.locator(".risk-weight-tables .risk-weight-table").first();
  const sectorTable = page.locator(".risk-weight-tables .risk-weight-table").nth(1);
  await expect(symbolTable.locator("tbody tr")).toHaveCount(Math.max(concentration.by_symbol.length, 1));
  await expect(sectorTable.locator("tbody tr")).toHaveCount(Math.max(concentration.by_sector.length, 1));
  for (const row of concentration.by_symbol.slice(0, 25)) {
    const line = symbolTable.locator("tbody tr").filter({ has: page.getByRole("rowheader", { name: row.symbol, exact: true }) });
    await expect(line).toContainText(formatValue(row));
  }
  for (const row of concentration.by_sector.slice(0, 25)) {
    const label = sectorLabelFor(row.sector);
    const line = sectorTable.locator("tbody tr").filter({ has: page.getByRole("rowheader", { name: label, exact: true }) });
    await expect(line).toContainText(formatValue(row));
  }
  if (concentration.by_sector.some(row => row.sector === "unclassified")) {
    await expect(sectorTable).toContainText("Chưa phân loại");
    await expect(sectorTable).not.toContainText("unclassified");
  }

  if (correlation.symbols.length > 0) {
    await expect(page.locator("table.risk-heatmap thead th")).toHaveCount(correlation.symbols.length + 1);
    await expect(page.locator("table.risk-heatmap tbody tr")).toHaveCount(correlation.symbols.length);
    if (correlation.symbols_total > correlation.symbols.length) {
      await expect(page.getByText(
        `Hiển thị ${correlation.symbols.length} / ${correlation.symbols_total} mã đang nắm giữ.`,
      )).toBeVisible();
    }
    const columns = correlation.symbols.slice(0, 4);
    for (const row of correlation.matrix.slice(0, 3)) {
      for (const cell of row.slice(0, columns.length)) {
        const value = formatValue(cell);
        await expect(
          page.getByRole("button", {
            name: `${cell.pair.join(" / ")} · ${value} · ${cell.observations} cặp quan sát${cell.reason ? ` · ${reasonLabels[cell.reason] ?? ""}` : ""}`,
          }),
        ).toBeVisible();
        if (cell.value === null && cell.reason) {
          await expect(page.locator("table.risk-heatmap")).toContainText(
            cell.reason === "zero_variance" ? "Phương sai 0" : "Thiếu mẫu",
          );
        }
      }
    }
  } else {
    await expect(page.locator("table.risk-heatmap")).toHaveCount(0);
    await expect(page.locator(".risk-panel").filter({ hasText: "Tương quan Pearson" })).toContainText(
      reasonLabels[correlation.reason ?? "no_positions"] ?? "",
    );
  }

  if (api.data_status === "missing_prices") {
    await expect(page.locator(".risk-missing summary")).toHaveText(
      `Thiếu giá đóng cửa tại ${api.missing_prices_total} cặp mã và phiên`,
    );
    await page.locator(".risk-missing summary").click();
    for (const missing of api.missing_prices.slice(0, 10)) {
      await expect(page.locator(".risk-missing")).toContainText(`${missing.symbol} · ${missing.date}`);
    }
    await page.locator(".risk-missing summary").click();
  }
  if (api.data_reason === "no_transactions") {
    await expect(page.getByText(reasonLabels.no_transactions)).toBeVisible();
  }
  if (api.concentration.cash_weight.reason === "no_positions" && api.concentration.cash_weight.value === null) {
    await expect(page.locator(".risk-panel").filter({ hasText: "Tập trung vốn" })).toContainText("NAV bằng 0 tại ngày chốt.");
  }
}

const csrfByPage = new WeakMap<Page, Promise<string>>();

/** Đọc CSRF một lần cho mỗi trang/phiên thay vì gọi lại /auth/me trước từng lượt ghi. */
function csrfFor(page: Page): Promise<string> {
  let cached = csrfByPage.get(page);
  if (!cached) {
    cached = (async () => {
      const session = await page.request.get("/api/v1/auth/me");
      expect(session.ok()).toBe(true);
      return (await session.json() as { csrf_token: string }).csrf_token;
    })();
    csrfByPage.set(page, cached);
    cached.catch(() => csrfByPage.delete(page));
  }
  return cached;
}

/** Gửi giao dịch qua API thật (dùng cho ca cần nhiều dòng, tránh 21 lượt biểu mẫu). */
export async function postTransaction(
  page: Page,
  portfolioPath: string,
  payload: Record<string, unknown>,
  origin: string,
) {
  const csrf = await csrfFor(page);
  const idempotencyKey = `t16-${Math.random().toString(36).slice(2, 12)}`;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    // Giữ nhịp dưới api_by_ip (120r/m = 2 req/s) khi gửi liên tiếp 22 giao dịch trên cùng IP.
    await page.waitForTimeout(550);
    const reply = await page.request.post(`/api/v1${portfolioPath}/transactions`, {
      headers: { "X-CSRF-Token": csrf, "Idempotency-Key": idempotencyKey, Origin: origin },
      data: payload,
    });
    if (reply.status() === 429 && attempt < 2) {
      const retryHeader = Number(reply.headers()["retry-after"]);
      const waitSeconds = Number.isFinite(retryHeader) && retryHeader > 0 ? Math.min(retryHeader, 10) : 5;
      await page.waitForTimeout(waitSeconds * 1000 + 250);
      continue;
    }
    expect(reply.status(), `POST giao dịch: ${await reply.text()}`).toBe(201);
    return;
  }
}
