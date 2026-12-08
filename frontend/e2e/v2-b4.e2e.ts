import { createHash, randomBytes, randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { psql, stackConfig } from "./v2-b3-stack";

/** B4 FX-3/FX-8 browser checks; run on the HTTPS v2 stack with IPRM_AI_PROVIDER=stub. */
const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const DISCLAIMER = "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.";

type AssistantFact = {
  id: string;
  label?: string;
  name?: string;
  value: string | number | null;
  unit?: string;
  source?: string;
  as_of?: string;
  date?: string;
};

type AssistantSummary = {
  id: string;
  portfolio_id: string;
  as_of: string;
  disclaimer: string;
  guard_status: string;
  cached: boolean;
  output: {
    headline: string;
    statements: Array<{ text: string; fact_ids: string[] }>;
    facts: AssistantFact[];
    data_gaps: Array<{ text: string }>;
  };
};

type ReportJob = {
  id: string;
  portfolio_id: string;
  period_kind: "month" | "quarter" | "year" | "custom";
  period_start: string;
  period_end: string;
  format: "pdf" | "xlsx";
  status: "queued" | "running" | "done" | "failed";
  file_sha256: string | null;
  file_size: number | null;
  failure_reason?: string | null;
};

function provisionB4(): void {
  const config = stackConfig();
  if (!config) throw new Error("Cần IPRM_E2E_PROVISION_VIA=host và một project Docker cô lập cho B4.");
  const script = readFileSync(resolve(config.repoRoot, "frontend", "e2e", "provision-b4.py"));
  execFileSync(
    "docker",
    ["compose", "-p", config.project, "-f", config.composeFile, "exec", "-T", "backend", "python", "-"],
    { cwd: config.repoRoot, input: script, encoding: "utf8", timeout: 120_000 },
  );
}

function provisionB4Fx3Full(cleanup = false): void {
  const config = stackConfig();
  if (!config) throw new Error("Cần IPRM_E2E_PROVISION_VIA=host và một project Docker cô lập cho B4.");
  const script = readFileSync(resolve(config.repoRoot, "frontend", "e2e", "provision-b4-fx3-full.py"));
  const args = ["compose", "-p", config.project, "-f", config.composeFile, "exec", "-T"];
  if (cleanup) args.push("-e", "B4_FX3_FULL_CLEANUP=1");
  args.push("backend", "python", "-");
  execFileSync("docker", args, {
    cwd: config.repoRoot,
    input: script,
    encoding: "utf8",
    timeout: 120_000,
  });
}

function runB4WorkerOnce(job: string): void {
  const config = stackConfig();
  if (!config) throw new Error("Thiếu project Docker để chạy worker báo cáo.");
  execFileSync(
    "docker",
    ["compose", "-p", config.project, "-f", config.composeFile, "run", "--rm", "--no-deps", "-T", "worker", "python", "-m", "app.worker", "--once", "--job", job],
    { cwd: config.repoRoot, encoding: "utf8", timeout: 180_000, stdio: ["ignore", "pipe", "pipe"] },
  );
}

test.beforeAll(() => provisionB4());

async function newV2Investor(page: Page): Promise<void> {
  const email = `b4-${randomUUID()}@example.com`;
  const password = `Aa7!${randomBytes(18).toString("hex")}`;
  const fillSecret = async (selector: string) => {
    await page.locator(selector).evaluate((element, value) => {
      const input = element as HTMLInputElement;
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
      if (!setter) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
      setter.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }, password);
  };

  await page.goto("/");
  await page.getByRole("button", { name: "Đăng ký", exact: true }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await fillSecret("#v2-auth-password");
  await fillSecret("#v2-auth-confirmation");
  await page.getByRole("button", { name: "Tạo tài khoản", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Tạo tài khoản thành công." })).toBeVisible();
  await fillSecret("#v2-auth-password");
  const loginPromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/auth/login" && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  const login = await loginPromise;
  expect(login.status(), `Đăng nhập UI trả HTTP ${login.status()}`).toBe(200);
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
}

async function createVndPortfolio(page: Page, prefix: string): Promise<string> {
  await page.goto("/#/danh-muc");
  const nameInput = page.locator("#v2-create-name");
  const disclosure = page.locator("details.v2-disclosure > summary");
  await Promise.race([
    nameInput.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
    disclosure.waitFor({ state: "visible", timeout: 20_000 }).catch(() => null),
  ]);
  if (!(await nameInput.isVisible())) await disclosure.click();
  await expect(nameInput).toBeVisible({ timeout: 20_000 });
  const name = `${prefix} ${Date.now().toString(36)}`;
  await page.locator("#v2-create-name").fill(name);
  await page.locator("#v2-create-base-currency").selectOption("VND");
  await page.getByRole("button", { name: "Tạo danh mục", exact: true }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible({ timeout: 20_000 });
  const id = new URL(page.url()).hash.match(/[?&]p=([^&]+)/)?.[1];
  expect(id, "danh mục mới phải đang được chọn").toBeTruthy();
  return decodeURIComponent(id!);
}

async function createFx3Ledger(page: Page, portfolioId: string, exchange: "XNYS" | "XNAS" = "XNYS"): Promise<void> {
  const session = await page.request.get("/api/v1/auth/me");
  expect(session.ok()).toBe(true);
  const me = await session.json() as { csrf_token: string };
  const assetsReply = await page.request.get("/api/v1/assets?q=XYZ");
  expect(assetsReply.ok()).toBe(true);
  const assets = await assetsReply.json() as { items: Array<{ id: string; symbol: string; exchange: string }> };
  const xyz = assets.items.find((item) => item.symbol === "XYZ" && item.exchange === exchange);
  expect(xyz, `fixture FX-3 yêu cầu XYZ trên ${exchange}`).toBeTruthy();

  const headers = { "X-CSRF-Token": me.csrf_token, Origin: origin };
  const path = `/api/v1/portfolios/${portfolioId}/transactions`;
  for (const body of [
    { type: "deposit", trade_date: "2026-11-02", currency: "VND", amount: "254000000" },
    { type: "fx_exchange", trade_date: "2026-11-02", fx_from: "VND", fx_to: "USD", amount: "254000000", fee: "0", fx_rate: "25400" },
    { type: "buy", trade_date: "2026-11-02", asset_id: xyz!.id, quantity: "50", price: "100" },
  ]) {
    const response = await page.request.post(path, { headers, data: body });
    expect(response.status(), `POST transactions: ${await response.text()}`).toBe(201);
  }
}

async function createAndDownloadMonthReport(
  page: Page,
  portfolioId: string,
  format: "pdf" | "xlsx",
  evidencePrefix?: string,
) {
  await page.goto(`/#/bao-cao?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Báo cáo", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("form.v2-report-form input[type=month]").fill("2026-11");
  await page.locator("form.v2-report-form select").nth(1).selectOption(format);
  await page.getByLabel("Kèm tóm tắt AI").uncheck();

  const createdPromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/reports` &&
    response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  const created = await createdPromise;
  expect(created.status(), "API thật tiếp nhận yêu cầu báo cáo").toBe(202);
  const input = created.request().postDataJSON() as Record<string, unknown>;
  expect(input).toMatchObject({
    period_kind: "month",
    period_start: "2026-11-01",
    period_end: "2026-11-30",
    format,
    include_ai_summary: false,
  });
  const initial = await created.json() as ReportJob;
  const row = page.locator("article.v2-report-job").filter({ hasText: "2026-11-01 — 2026-11-30" }).filter({ hasText: format.toUpperCase() });
  await expect(row.getByRole("status")).toHaveText("Đang chờ", { timeout: 10_000 });

  runB4WorkerOnce("build-reports");
  await expect(row.getByRole("status")).toHaveText("Hoàn tất", { timeout: 30_000 });
  await expect(row.locator("code")).toHaveText(/^[0-9a-f]{64}$/);

  const detailReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/reports/${initial.id}`);
  expect(detailReply.ok()).toBe(true);
  const job = await detailReply.json() as ReportJob;
  expect(job).toMatchObject({
    id: initial.id,
    portfolio_id: portfolioId,
    period_kind: "month",
    period_start: "2026-11-01",
    period_end: "2026-11-30",
    format,
    status: "done",
  });
  expect(job.file_sha256).toMatch(/^[0-9a-f]{64}$/);

  const downloadPromise = page.waitForEvent("download");
  await row.getByRole("button", { name: "Tải tệp", exact: true }).click();
  const download = await downloadPromise;
  const localPath = await download.path();
  expect(localPath).toBeTruthy();
  const artifactPath = test.info().outputPath(`fx3-month-${format}.${format}`);
  await download.saveAs(artifactPath);
  const bytes = readFileSync(artifactPath);
  const sha256 = createHash("sha256").update(bytes).digest("hex");
  expect(sha256).toBe(job.file_sha256);
  expect(bytes.length).toBe(job.file_size);
  if (evidencePrefix) {
    const config = stackConfig();
    if (!config) throw new Error("Thiếu stack fixture để lưu tệp báo cáo làm bằng chứng.");
    const evidenceDir = resolve(config.repoRoot, "docs", "tv1", "b4-evidence");
    mkdirSync(evidenceDir, { recursive: true });
    writeFileSync(resolve(evidenceDir, `${evidencePrefix}-${format}.${format}`), bytes);
  }
  await test.info().attach(`FX3-month-${format}`, {
    body: bytes,
    contentType: format === "pdf" ? "application/pdf" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });
  return { job, sha256, byteLength: bytes.length, initialStatus: initial.status };
}

test("FX-3 · báo cáo tháng đủ dữ liệu PDF/XLSX đối chiếu API và SHA qua UI", async ({ page }) => {
  provisionB4Fx3Full();
  try {
    const fixtureConfig = stackConfig();
    if (!fixtureConfig) throw new Error("Thiếu stack fixture để kiểm số dòng giá và FX.");
    const fixtureCounts = psql(fixtureConfig, `SELECT
      (SELECT count(*) FROM price_history p JOIN assets a ON a.id=p.asset_id
       WHERE a.symbol='XYZ' AND a.exchange='XNAS' AND p.session_date BETWEEN '2026-11-01' AND '2026-11-30'
       AND p.source='fixture' AND p.is_simulated IS TRUE)
      || '|' ||
      (SELECT count(*) FROM fx_rates f WHERE f.base='USD' AND f.quote='VND'
       AND f.rate_date BETWEEN '2026-11-01' AND '2026-11-30' AND f.source='fixture' AND f.is_simulated IS TRUE)`);
    expect(fixtureCounts, "fixture phải có giá và FX trên đủ 20 phiên").toEqual(["20|20"]);
    const b1Rates = psql(fixtureConfig, `SELECT string_agg(to_char(rate_date,'YYYY-MM-DD') || '=' || rate::numeric(12,0)::text, ',' ORDER BY rate_date)
      FROM fx_rates WHERE base='USD' AND quote='VND' AND rate_date IN ('2026-11-02','2026-11-03')`);
    expect(b1Rates, "giữ nguyên hai tỷ giá dùng chung của B1").toEqual(["2026-11-02=25400,2026-11-03=25900"]);

    await newV2Investor(page);
    const portfolioId = await createVndPortfolio(page, "B4 FX3 full");
    await createFx3Ledger(page, portfolioId, "XNAS");

    const openingReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/valuation?as_of=2026-11-01`);
    expect(openingReply.ok()).toBe(true);
    const opening = await openingReply.json() as Record<string, unknown>;
    expect(opening).toMatchObject({ as_of: "2026-10-30", base_currency: "VND", nav: "0" });

    const monthEndReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/valuation?as_of=2026-11-30`);
    expect(monthEndReply.ok()).toBe(true);
    const monthEnd = await monthEndReply.json() as Record<string, unknown>;
    expect(monthEnd).toMatchObject({
      as_of: "2026-11-30",
      base_currency: "VND",
      data_status: "ok",
      nav: "284900000",
      cash_total_base: "129500000",
      cash_by_currency: [{ currency: "USD", amount: "5000.00", amount_base: "129500000" }],
      positions_value: "155400000",
      realized_pnl: "0",
      unrealized_pnl: "30900000",
      unrealized_price_gain_base: "25900000",
      unrealized_fx_gain_base: "2500000",
      cash_fx_gain_base: "2500000",
    });

    const performanceReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/performance?as_of=2026-11-30&period=1M`);
    expect(performanceReply.ok()).toBe(true);
    const performance = await performanceReply.json() as Record<string, unknown>;
    expect(performance).toMatchObject({
      data_status: "ok",
      twr: { value: "12.17", unit: "percent", status: "ok", observations: 19 },
      net_cash_flow_total: "254000000",
    });

    const riskReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/risk?as_of=2026-11-30&period=1M`);
    expect(riskReply.ok()).toBe(true);
    const risk = await riskReply.json() as Record<string, unknown>;
    expect(risk).toMatchObject({
      data_status: "ok",
      metrics: {
        volatility: { value: null, status: "insufficient_data", observations: 19 },
        sharpe: { value: null, status: "insufficient_data", observations: 19 },
        max_drawdown: { value: "0.00", status: "ok", observations: 20 },
      },
    });

    const allocationReplies = await Promise.all(
      ["symbol", "sector", "exchange", "currency"].map(async (dimension) => {
        const response = await page.request.get(`/api/v1/portfolios/${portfolioId}/allocation?dimension=${dimension}&as_of=2026-11-30`);
        expect(response.ok(), `allocation ${dimension}`).toBe(true);
        return [dimension, await response.json()] as const;
      }),
    );
    const allocations = Object.fromEntries(allocationReplies);
    const allocationLabels: Record<string, string> = {
      symbol: "XYZ",
      sector: "Technology",
      exchange: "XNAS",
      currency: "USD",
    };
    for (const [dimension, label] of Object.entries(allocationLabels)) {
      expect(allocations[dimension]).toMatchObject({
        nav: "284900000",
        items: [{ label, value: "155400000", weight: { value: "54.55", unit: "percent" } }],
        cash: { value: "129500000", weight: { value: "45.45", unit: "percent" } },
      });
    }

    const benchmarkReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/benchmark?code=VNINDEX&period=1M&as_of=2026-11-30`);
    expect(benchmarkReply.ok()).toBe(true);
    const benchmark = await benchmarkReply.json() as Record<string, unknown>;
    expect(benchmark).toMatchObject({ benchmark: "VNINDEX", as_of: "2026-11-30", status: "insufficient_data", observations: 0 });

    const transactionsReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/transactions?limit=500`);
    expect(transactionsReply.ok()).toBe(true);
    const transactions = await transactionsReply.json() as {
      items: Array<{
        trade_date: string;
        type: string;
        symbol: string | null;
        quantity: string | null;
        price: string | null;
        amount: string | null;
        fee: string;
        tax: string;
        fx_rate: string | null;
        fx_to: string | null;
        fx_to_amount: string | null;
      }>;
    };
    expect(transactions.items.map(({ trade_date, type, symbol, quantity, price, amount, fee, tax, fx_rate, fx_to, fx_to_amount }) => ({
      trade_date, type, symbol, quantity, price, amount, fee, tax, fx_rate, fx_to, fx_to_amount,
    }))).toEqual([
      { trade_date: "2026-11-02", type: "deposit", symbol: null, quantity: null, price: null, amount: "254000000", fee: "0", tax: "0", fx_rate: null, fx_to: null, fx_to_amount: null },
      { trade_date: "2026-11-02", type: "fx_exchange", symbol: null, quantity: null, price: null, amount: "254000000", fee: "0", tax: "0", fx_rate: "25400.00000000", fx_to: "USD", fx_to_amount: "10000.00" },
      { trade_date: "2026-11-02", type: "buy", symbol: "XYZ", quantity: "50", price: "100.00", amount: null, fee: "0.00", tax: "0.00", fx_rate: null, fx_to: null, fx_to_amount: null },
    ]);

    const pdf = await createAndDownloadMonthReport(page, portfolioId, "pdf", "fx3-full-month");
    const xlsx = await createAndDownloadMonthReport(page, portfolioId, "xlsx", "fx3-full-month");
    expect(pdf.initialStatus).toBe("queued");
    expect(xlsx.initialStatus).toBe("queued");

    const evidence = {
      portfolioId,
      period: { period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", as_of: "2026-11-30", base_currency: "VND" },
      fixture: { symbol: "XYZ", exchange: "XNAS", session_count: 20, price_count: 20, fx_count: 20, source: "fixture", is_simulated: true },
      opening,
      monthEnd,
      performance,
      risk,
      allocations,
      benchmark,
      transactions,
      reports: { pdf, xlsx },
    };
    const config = stackConfig();
    if (!config) throw new Error("Thiếu stack fixture để lưu snapshot API.");
    const evidenceDir = resolve(config.repoRoot, "docs", "tv1", "b4-evidence");
    mkdirSync(evidenceDir, { recursive: true });
    const evidenceJson = JSON.stringify(evidence, null, 2);
    writeFileSync(resolve(evidenceDir, "fx3-full-month-api.json"), evidenceJson);
    test.info().annotations.push({ type: "FX-3 full", description: evidenceJson });
    await test.info().attach("fx3-full-month-api.json", { body: evidenceJson, contentType: "application/json" });
  } finally {
    provisionB4Fx3Full(true);
    const fixtureConfig = stackConfig();
    if (!fixtureConfig) throw new Error("Thiếu stack fixture để xác nhận đã dọn dữ liệu FX-3 full.");
    const cleanupCounts = psql(fixtureConfig, `SELECT
      (SELECT count(*) FROM price_history p JOIN assets a ON a.id=p.asset_id
       WHERE a.symbol='XYZ' AND a.exchange='XNAS' AND p.session_date BETWEEN '2026-11-01' AND '2026-11-30')
      || '|' ||
      (SELECT count(*) FROM price_history p JOIN assets a ON a.id=p.asset_id
       WHERE a.symbol='XYZ' AND a.exchange='XNYS' AND p.session_date BETWEEN '2026-11-01' AND '2026-11-30')
      || '|' ||
      (SELECT count(*) FROM fx_rates f WHERE f.base='USD' AND f.quote='VND' AND f.rate_date BETWEEN '2026-11-01' AND '2026-11-30')`);
    expect(cleanupCounts, "cleanup phải giữ nguyên ca gốc và B1").toEqual(["0|8|2"]);
  }
});

test("FX-3 · báo cáo tháng PDF/XLSX nhận job, hoàn tất và SHA khớp tệp tải qua UI", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "B4 FX3");
  await createFx3Ledger(page, portfolioId);

  const openingReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/valuation?as_of=2026-11-01`);
  expect(openingReply.ok()).toBe(true);
  const opening = await openingReply.json() as Record<string, unknown>;
  expect(opening).toMatchObject({ as_of: "2026-10-30", base_currency: "VND", nav: "0" });
  const startReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/valuation?as_of=2026-11-02`);
  expect(startReply.ok()).toBe(true);
  const valuationStart = await startReply.json() as Record<string, unknown>;
  expect(valuationStart).toMatchObject({ as_of: "2026-11-02", base_currency: "VND", nav: "254000000" });
  const valuationReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/valuation?as_of=2026-11-03`);
  expect(valuationReply.ok()).toBe(true);
  const valuation = await valuationReply.json() as Record<string, unknown>;
  expect(valuation).toMatchObject({
    as_of: "2026-11-03",
    base_currency: "VND",
    nav: "271950000",
    unrealized_pnl: "17950000",
    unrealized_price_gain_base: "12950000",
    unrealized_fx_gain_base: "2500000",
    cash_fx_gain_base: "2500000",
  });
  const monthEndReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/valuation?as_of=2026-11-30`);
  expect(monthEndReply.ok()).toBe(true);
  const valuationMonthEnd = await monthEndReply.json() as Record<string, unknown>;
  expect(valuationMonthEnd).toMatchObject({ as_of: "2026-11-30", data_status: "missing_fx", nav: null });
  const performanceReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/performance?as_of=2026-11-03&period=ALL`);
  expect(performanceReply.ok()).toBe(true);
  const performance = await performanceReply.json() as { as_of: string; twr: { value: string | null } };
  expect(performance.as_of).toBe("2026-11-03");
  expect(performance.twr.value).toBe("7.07");
  const monthPerformanceReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/performance?as_of=2026-11-30&period=1M`);
  expect(monthPerformanceReply.ok()).toBe(true);
  const monthPerformance = await monthPerformanceReply.json() as Record<string, unknown>;
  const benchmarkReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/benchmark?code=VNINDEX&period=1M&as_of=2026-11-30`);
  expect(benchmarkReply.ok()).toBe(true);
  const benchmark = await benchmarkReply.json() as Record<string, unknown>;
  expect(benchmark).toMatchObject({ benchmark: "VNINDEX", as_of: "2026-11-30", status: "insufficient_data", observations: 0 });
  const transactionsReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/transactions?limit=500`);
  expect(transactionsReply.ok()).toBe(true);
  const transactions = await transactionsReply.json() as {
    items: Array<{
      trade_date: string;
      type: string;
      symbol: string | null;
      quantity: string | null;
      price: string | null;
      amount: string | null;
      fee: string;
      tax: string;
    }>;
  };
  expect(transactions.items.map(({ trade_date, type, symbol, quantity, price, amount, fee, tax }) => ({
    trade_date, type, symbol, quantity, price, amount, fee, tax,
  }))).toEqual([
    { trade_date: "2026-11-02", type: "deposit", symbol: null, quantity: null, price: null, amount: "254000000", fee: "0", tax: "0" },
    { trade_date: "2026-11-02", type: "fx_exchange", symbol: null, quantity: null, price: null, amount: "254000000", fee: "0", tax: "0" },
    { trade_date: "2026-11-02", type: "buy", symbol: "XYZ", quantity: "50", price: "100.00", amount: null, fee: "0.00", tax: "0.00" },
  ]);

  const pdf = await createAndDownloadMonthReport(page, portfolioId, "pdf");
  const xlsx = await createAndDownloadMonthReport(page, portfolioId, "xlsx");
  expect(pdf.initialStatus).toBe("queued");
  expect(xlsx.initialStatus).toBe("queued");
  test.info().annotations.push({
    type: "FX-3",
    description: JSON.stringify({ portfolioId, opening, monthStart: valuationStart, fixtureD2: valuation, d2Twr: performance.twr.value, monthEnd: valuationMonthEnd, monthPerformance, benchmark, transactions, pdf, xlsx }),
  });
  await test.info().attach("fx3-month-api.json", {
    body: JSON.stringify({
      portfolioId,
      opening,
      month: { period_start: "2026-11-01", period_end: "2026-11-30", as_of: "2026-11-30", valuation: valuationMonthEnd, performance: monthPerformance },
      fixtureD1: valuationStart,
      fixtureD2: { valuation, performance: performance.twr },
      benchmark,
      transactions,
      reports: { pdf, xlsx },
    }, null, 2),
    contentType: "application/json",
  });
});

test("FX-8 · mặc định tắt, lưu bật qua Hồ sơ, tóm tắt có dữ kiện, feedback và tin mô phỏng", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "B4 FX8");
  await createFx3Ledger(page, portfolioId);

  const meReply = await page.request.get("/api/v1/auth/me");
  expect(meReply.ok()).toBe(true);
  const me = await meReply.json() as { user: { id: string }; csrf_token: string };
  const config = stackConfig();
  if (!config) throw new Error("Thiếu stack fixture để đọc trạng thái đã lưu.");
  expect(psql(config, `SELECT assistant_enabled FROM users WHERE id='${me.user.id}'`)[0]).toBe("f");

  await page.goto(`/#/danh-muc?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-03");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-03", { exact: false })).toBeVisible({ timeout: 20_000 });
  const summaryTab = page.getByRole("tab", { name: "Tóm tắt" });
  const newsTab = page.getByRole("tab", { name: "Tin tức" });
  await expect(summaryTab).toHaveAttribute("tabindex", "0");
  await expect(newsTab).toHaveAttribute("tabindex", "-1");
  await summaryTab.focus();
  await summaryTab.press("ArrowRight");
  await expect(newsTab).toHaveAttribute("aria-selected", "true");
  await expect(newsTab).toBeFocused();
  await expect(page.getByRole("status").filter({ hasText: "Trợ lý AI đang tắt." })).toBeVisible({ timeout: 10_000 });
  await newsTab.press("ArrowLeft");
  await expect(summaryTab).toHaveAttribute("aria-selected", "true");
  await expect(summaryTab).toBeFocused();

  await page.goto("/#/ho-so-rui-ro");
  await expect(page.getByRole("heading", { name: "Hồ sơ rủi ro", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("status").filter({ hasText: "Trạng thái đã lưu chưa được tải từ máy chủ." })).toBeVisible();
  await page.getByLabel("Bật trợ lý AI").check();
  const settingPromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/profile" && response.request().method() === "PATCH",
  );
  await page.getByRole("button", { name: "Lưu lựa chọn", exact: true }).click();
  const settingResponse = await settingPromise;
  expect(settingResponse.status()).toBe(200);
  const setting = await settingResponse.json() as { assistant_enabled: boolean };
  expect(setting.assistant_enabled).toBe(true);
  await expect(page.getByRole("status").filter({ hasText: "Máy chủ xác nhận đã lưu: trợ lý AI đang bật." })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("status").filter({ hasText: "Trạng thái đã lưu chưa được tải từ máy chủ." })).toBeVisible();
  await expect(page.getByLabel("Bật trợ lý AI")).not.toBeChecked();
  expect(psql(config, `SELECT assistant_enabled FROM users WHERE id='${me.user.id}'`)[0]).toBe("t");
  const profileRead = await page.request.get("/api/v1/profile");
  expect([404, 405]).toContain(profileRead.status());

  await page.goto(`/#/danh-muc?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-03");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-03", { exact: false })).toBeVisible({ timeout: 20_000 });

  const summaryPromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/assistant/summary` && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Tạo tóm tắt", exact: true }).click();
  const summaryResponse = await summaryPromise;
  expect(summaryResponse.status()).toBe(200);
  const summary = await summaryResponse.json() as AssistantSummary;
  expect(summary).toMatchObject({ portfolio_id: portfolioId, as_of: "2026-11-03" });
  expect(summary.disclaimer).toBe(DISCLAIMER);
  const summaryPanel = page.getByRole("tabpanel", { name: "Tóm tắt" });
  await expect(page.getByRole("heading", { name: summary.output.headline, exact: true })).toBeVisible();
  await expect(summaryPanel.getByText(DISCLAIMER, { exact: true })).toBeVisible();
  for (const [index, statement] of summary.output.statements.entries()) {
    const disclosure = page.locator("details.v2-assistant-statement").nth(index);
    await expect(disclosure.locator("summary")).toHaveText(statement.text);
    await disclosure.locator("summary").click();
    for (const factId of statement.fact_ids) {
      const fact = summary.output.facts.find((item) => item.id === factId);
      if (!fact) {
        await expect(disclosure).toContainText(`Không tìm thấy dữ kiện: ${factId}`);
      } else {
        await expect(disclosure).toContainText(String(fact.value ?? "Chưa có giá trị"));
        if (fact.unit) await expect(disclosure).toContainText(fact.unit);
        if (fact.source) await expect(disclosure).toContainText(fact.source);
        await expect(disclosure).toContainText(fact.as_of ?? fact.date ?? summary.as_of);
      }
    }
  }

  const usageReply = await page.request.get("/api/v1/assistant/usage");
  expect(usageReply.ok()).toBe(true);
  const usage = await usageReply.json() as { remaining: number; limit: number };
  await expect(page.getByRole("status").filter({ hasText: `Lượt còn lại: ${usage.remaining}/${usage.limit} hôm nay.` })).toBeVisible();

  const feedbackPromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/assistant/feedback" && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Hữu ích", exact: true }).click();
  const feedbackResponse = await feedbackPromise;
  expect([200, 201]).toContain(feedbackResponse.status());
  expect(feedbackResponse.request().postDataJSON()).toEqual({ summary_id: summary.id, rating: "up" });
  const feedbackBody = await feedbackResponse.json() as { accepted: boolean };
  expect(feedbackBody.accepted).toBe(true);
  await expect(page.getByRole("status").filter({ hasText: "Đã ghi nhận phản hồi." })).toBeVisible();

  const newsPromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/assistant/news` &&
    new URL(response.url()).searchParams.get("as_of") === "2026-11-03",
  );
  await page.getByRole("tab", { name: "Tin tức", exact: true }).click();
  const newsResponse = await newsPromise;
  expect(newsResponse.ok()).toBe(true);
  const news = await newsResponse.json() as { items: Array<{ title: string; summary: string; source: string; source_url: string; is_simulated: boolean }> };
  expect(news.items.length).toBeGreaterThan(0);
  for (const item of news.items) {
    const article = page.locator("article.v2-news-item").filter({ hasText: item.title });
    await expect(article).toContainText(item.summary);
    await expect(article).toContainText(item.source);
    await expect(article.locator("a")).toHaveAttribute("href", item.source_url);
    await expect(article.locator("a")).toHaveAttribute("rel", "noopener noreferrer");
    if (item.is_simulated) await expect(article.getByText("Mô phỏng", { exact: true })).toBeVisible();
  }
  await expect(page.getByRole("tabpanel", { name: "Tin tức" }).getByText(DISCLAIMER, { exact: true })).toBeVisible();

  test.info().annotations.push({
    type: "FX-8",
    description: JSON.stringify({
      portfolioId,
      assistantEnabledResponse: setting.assistant_enabled,
      reloadDbState: "true",
      profileReadStatus: profileRead.status(),
      summary: {
        id: summary.id,
        as_of: summary.as_of,
        guard_status: summary.guard_status,
        cached: summary.cached,
        disclaimer: summary.disclaimer,
        output: summary.output,
      },
      usage,
      feedback: { status: feedbackResponse.status(), accepted: feedbackBody.accepted, request: feedbackResponse.request().postDataJSON() },
      news: {
        count: news.items.length,
        items: news.items.map(({ title, source, source_url, is_simulated }) => ({ title, source, source_url, is_simulated })),
      },
    }),
  });
});

test("B4 đổi danh mục · phản hồi Tin tức đến muộn của danh mục cũ không ghi đè", async ({ page }) => {
  await newV2Investor(page);
  const firstPortfolio = await createVndPortfolio(page, "B4 stale A");
  await createFx3Ledger(page, firstPortfolio);
  const secondPortfolio = await createVndPortfolio(page, "B4 stale B");
  const me = await page.request.get("/api/v1/auth/me");
  const { csrf_token: csrf } = await me.json() as { csrf_token: string };
  const enabled = await page.request.patch("/api/v1/profile", {
    headers: { "X-CSRF-Token": csrf, Origin: origin },
    data: { assistant_enabled: true },
  });
  expect(enabled.status()).toBe(200);

  await page.goto(`/#/danh-muc?p=${encodeURIComponent(firstPortfolio)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-03");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-03", { exact: false })).toBeVisible({ timeout: 20_000 });

  let caughtRequest: () => void = () => {};
  const caught = new Promise<void>((resolve) => { caughtRequest = resolve; });
  let releaseResponse: () => void = () => {};
  const gate = new Promise<void>((resolve) => { releaseResponse = resolve; });
  await page.route(`**/api/v1/portfolios/${firstPortfolio}/assistant/news**`, async (route) => {
    const response = await route.fetch();
    caughtRequest();
    await gate;
    try { await route.fulfill({ response }); } catch { /* phản hồi cũ bị hủy khi rời danh mục */ }
  });
  await page.getByRole("tab", { name: "Tin tức", exact: true }).click();
  await caught;

  await page.goto(`/#/danh-muc?p=${encodeURIComponent(secondPortfolio)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-03");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-03", { exact: false })).toBeVisible({ timeout: 20_000 });
  await page.getByRole("tab", { name: "Tin tức", exact: true }).click();
  await expect(page.getByText("Chưa có tin tức", { exact: true })).toBeVisible({ timeout: 20_000 });
  releaseResponse();
  await page.waitForTimeout(250);
  await expect(page.getByText("Chưa có tin tức", { exact: true })).toBeVisible();
  await expect(page.locator("article.v2-news-item")).toHaveCount(0);
});

test("B4 đổi phiên · lỗi lưu và phản hồi hồ sơ cũ không ghi đè tài khoản mới", async ({ page }) => {
  await newV2Investor(page);
  await page.goto("/#/ho-so-rui-ro");
  await expect(page.getByRole("heading", { name: "Hồ sơ rủi ro", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Bật trợ lý AI").check();
  await page.route("**/api/v1/profile", async (route) => {
    if (route.request().method() !== "PATCH") return route.continue();
    await route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "ai_unavailable", message: "Không lưu được lựa chọn." } }),
    });
  });
  await page.getByRole("button", { name: "Lưu lựa chọn", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Không lưu được lựa chọn.");
  await page.unroute("**/api/v1/profile");

  let fetchedResponse: () => void = () => {};
  const fetched = new Promise<void>((resolve) => { fetchedResponse = resolve; });
  let releaseResponse: () => void = () => {};
  const gate = new Promise<void>((resolve) => { releaseResponse = resolve; });
  await page.route("**/api/v1/profile", async (route) => {
    if (route.request().method() !== "PATCH") return route.continue();
    const response = await route.fetch();
    fetchedResponse();
    await gate;
    try { await route.fulfill({ response }); } catch { /* phiên A đã rời trang */ }
  });
  await page.getByRole("button", { name: "Lưu lựa chọn", exact: true }).click();
  await fetched;
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible({ timeout: 20_000 });

  await newV2Investor(page);
  await page.goto("/#/ho-so-rui-ro");
  await expect(page.getByRole("status").filter({ hasText: "Trạng thái đã lưu chưa được tải từ máy chủ." })).toBeVisible({ timeout: 20_000 });
  releaseResponse();
  await page.waitForTimeout(250);
  await expect(page.getByRole("status").filter({ hasText: "Trạng thái đã lưu chưa được tải từ máy chủ." })).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Máy chủ xác nhận" })).toHaveCount(0);
});

test("B4 lỗi báo cáo · 422 gắn trường, 429 khóa nút theo Retry-After", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "B4 report errors");
  await page.goto(`/#/bao-cao?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Báo cáo", exact: true })).toBeVisible({ timeout: 20_000 });

  await page.locator("form.v2-report-form select").nth(0).selectOption("custom");
  await page.getByLabel("Ngày bắt đầu", { exact: true }).fill("2026-11-10");
  await page.getByLabel("Ngày kết thúc", { exact: true }).fill("2026-11-11");
  await page.route(`**/api/v1/portfolios/${portfolioId}/reports`, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 422,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "invalid_period", message: "Kỳ không hợp lệ.", details: [{ field: "period_end", code: "period_mismatch", message: "Ngày kết thúc chưa đúng kỳ." }] } }),
    });
  });
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  await expect(page.getByText("Ngày kết thúc chưa đúng kỳ.", { exact: true })).toBeVisible();
  await expect(page.locator("form.v2-report-form input[type=date]").nth(1)).toHaveAttribute("aria-invalid", "true");

  await page.unroute(`**/api/v1/portfolios/${portfolioId}/reports`);
  await page.locator("form.v2-report-form select").nth(0).selectOption("month");
  await page.route(`**/api/v1/portfolios/${portfolioId}/reports`, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 429,
      headers: { "Retry-After": "60" },
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "rate_limited", message: "Vượt hạn mức.", retry_after_seconds: 60 } }),
    });
  });
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Thử lại sau khoảng 1 phút." })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đang chờ hạn mức" })).toBeDisabled();
});

test("B4 poll · queued → running → done và failed qua phản hồi kiểm soát", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "B4 poll");
  await page.goto(`/#/bao-cao?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Báo cáo", exact: true })).toBeVisible({ timeout: 20_000 });

  const firstId = randomUUID();
  const secondId = randomUUID();
  const fakeJob = (id: string, format: "pdf" | "xlsx", status: ReportJob["status"], extra: Partial<ReportJob> = {}): ReportJob => ({
    id,
    portfolio_id: portfolioId,
    period_kind: "month",
    period_start: "2026-11-01",
    period_end: "2026-11-30",
    format,
    status,
    file_sha256: status === "done" ? "a".repeat(64) : null,
    file_size: status === "done" ? 123 : null,
    ...extra,
  });
  await page.route(`**/api/v1/portfolios/${portfolioId}/reports`, async (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: { items: [] } });
    const body = route.request().postDataJSON() as { format: "pdf" | "xlsx" };
    const id = body.format === "pdf" ? firstId : secondId;
    return route.fulfill({ status: 202, json: fakeJob(id, body.format, "queued") });
  });
  let pollCount = 0;
  await page.route(`**/api/v1/portfolios/${portfolioId}/reports/${firstId}`, async (route) => {
    pollCount += 1;
    if (pollCount === 1) return route.fulfill({ json: fakeJob(firstId, "pdf", "running") });
    return route.fulfill({ json: fakeJob(firstId, "pdf", "done") });
  });
  await page.route(`**/api/v1/portfolios/${portfolioId}/reports/${secondId}`, async (route) => {
    return route.fulfill({ json: fakeJob(secondId, "xlsx", "failed", { failure_reason: "missing_fx" }) });
  });

  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  const first = page.locator("article.v2-report-job").filter({ hasText: "2026-11-01 — 2026-11-30" }).filter({ hasText: "PDF" });
  await expect(first.getByRole("status")).toHaveText("Đang chờ");
  await expect(first.getByRole("status")).toHaveText("Đang tạo", { timeout: 5_000 });
  await expect(first.getByRole("status")).toHaveText("Hoàn tất", { timeout: 5_000 });

  await page.locator("form.v2-report-form select").nth(1).selectOption("xlsx");
  await page.getByRole("button", { name: "Tạo báo cáo", exact: true }).click();
  const failed = page.locator("article.v2-report-job").filter({ hasText: "2026-11-01 — 2026-11-30" }).filter({ hasText: "XLSX" });
  await expect(failed.getByRole("status")).toHaveText("Thất bại", { timeout: 5_000 });
  await expect(failed).toContainText("Báo cáo thiếu tỷ giá tại ngày chốt.");
});

test("B4 trợ lý lỗi · tóm tắt xử lý 429, 503 và 422 từ phản hồi kiểm soát", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "B4 AI errors");
  await createFx3Ledger(page, portfolioId);
  const me = await page.request.get("/api/v1/auth/me");
  const { csrf_token: csrf } = await me.json() as { csrf_token: string };
  const enabled = await page.request.patch("/api/v1/profile", {
    headers: { "X-CSRF-Token": csrf, Origin: origin },
    data: { assistant_enabled: true },
  });
  expect(enabled.status()).toBe(200);
  await page.goto(`/#/danh-muc?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-03");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-03", { exact: false })).toBeVisible({ timeout: 20_000 });

  const responses = [
    { status: 429, body: { error: { code: "ai_quota_exceeded", message: "Hết lượt." } }, text: "Đã dùng hết lượt trợ lý AI hôm nay." },
    { status: 503, body: { error: { code: "ai_unavailable", message: "Tạm dừng." } }, text: "Trợ lý AI tạm thời chưa sẵn sàng. Thử lại sau." },
    { status: 422, body: { error: { code: "ai_output_rejected", message: "Không an toàn." } }, text: "Không thể xác nhận đầu ra theo quy tắc an toàn. Không hiển thị tóm tắt này." },
  ];
  await page.route(`**/api/v1/portfolios/${portfolioId}/assistant/summary`, async (route) => {
    const next = responses.shift();
    if (!next) return route.continue();
    await route.fulfill({ status: next.status, contentType: "application/json", body: JSON.stringify(next.body) });
  });
  for (const expected of [
    "Đã dùng hết lượt trợ lý AI hôm nay. Hạn mức được làm mới vào ngày mai.",
    "Trợ lý AI tạm thời chưa sẵn sàng. Thử lại sau.",
    "Không thể xác nhận đầu ra theo quy tắc an toàn. Không hiển thị tóm tắt này.",
  ]) {
    await page.getByRole("button", { name: "Tạo tóm tắt", exact: true }).click();
    await expect(page.getByRole("alert")).toHaveText(expected);
  }
});

test("C1 · báo cáo thuộc tài khoản khác trả 404 cho cả danh sách và tệp", async ({ page, browser }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "C1 report owner");
  const me = (await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string };
  const created = await page.request.post(`/api/v1/portfolios/${portfolioId}/reports`, {
    headers: { Origin: origin, "X-CSRF-Token": me.csrf_token },
    data: { period_kind: "month", period_start: "2026-11-01", period_end: "2026-11-30", format: "pdf", include_ai_summary: false },
  });
  expect(created.status(), `tạo job: ${await created.text()}`).toBe(202);
  const job = (await created.json()) as ReportJob;

  const contextB = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const pageB = await contextB.newPage();
  try {
    const account = { email: `c1-report-b-${randomUUID()}@example.com`, password: `Aa7!${randomBytes(18).toString("hex")}` };
    expect((await pageB.request.post("/api/v1/auth/register", { data: account, headers: { Origin: origin } })).status()).toBe(201);
    expect((await pageB.request.post("/api/v1/auth/login", { data: account, headers: { Origin: origin } })).status()).toBe(200);

    const list = await pageB.request.get(`/api/v1/portfolios/${portfolioId}/reports`);
    expect(list.status(), "danh sách báo cáo của danh mục người khác phải 404").toBe(404);
    const file = await pageB.request.get(`/api/v1/portfolios/${portfolioId}/reports/${job.id}/file`);
    expect(file.status(), "tải tệp báo cáo của người khác phải 404").toBe(404);
    expect(((await file.json()) as { error: { code: string } }).error.code).toBe("not_found");
  } finally {
    await contextB.close();
  }
});

test("C1 · tóm tắt AI khi thiếu dữ liệu nêu dữ liệu còn thiếu, giữ câu miễn trừ", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "C1 AI gaps");
  await createFx3Ledger(page, portfolioId);
  const me = (await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string };
  const enabled = await page.request.patch("/api/v1/profile", {
    headers: { Origin: origin, "X-CSRF-Token": me.csrf_token },
    data: { assistant_enabled: true },
  });
  expect(enabled.status()).toBe(200);

  await page.goto(`/#/danh-muc?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-30");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-30", { exact: false }))
    .toBeVisible({ timeout: 20_000 });

  const reply = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/assistant/summary` &&
    response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Tạo tóm tắt", exact: true }).click();
  const response = await reply;
  expect(response.status(), "thiếu dữ liệu vẫn trả tóm tắt kèm khoảng trống").toBe(200);
  const summary = (await response.json()) as AssistantSummary;
  expect(summary.output.data_gaps.length, "phải nêu ít nhất một khoảng trống dữ liệu").toBeGreaterThan(0);

  await expect(page.getByRole("heading", { name: "Dữ liệu còn thiếu" })).toBeVisible();
  for (const gap of summary.output.data_gaps.slice(0, 3)) {
    await expect(page.getByText(gap.text, { exact: true })).toBeVisible();
  }
  await expect(page.getByText(DISCLAIMER, { exact: true })).toBeVisible();
});

test("C1 · tin tức từ chối days ngoài 1..30 và tab vẫn tải được với days hợp lệ", async ({ page }) => {
  await newV2Investor(page);
  const portfolioId = await createVndPortfolio(page, "C1 news bounds");
  const me = (await (await page.request.get("/api/v1/auth/me")).json()) as { csrf_token: string };
  expect((await page.request.patch("/api/v1/profile", {
    headers: { Origin: origin, "X-CSRF-Token": me.csrf_token },
    data: { assistant_enabled: true },
  })).status()).toBe(200);

  for (const days of [0, 31]) {
    const bad = await page.request.get(`/api/v1/portfolios/${portfolioId}/assistant/news?as_of=2026-11-03&days=${days}`);
    expect(bad.status(), `days=${days} phải 422`).toBe(422);
    expect(((await bad.json()) as { error: { code: string } }).error.code).toBe("validation_error");
  }
  const good = await page.request.get(`/api/v1/portfolios/${portfolioId}/assistant/news?as_of=2026-11-03&days=30`);
  expect(good.status()).toBe(200);
  expect(Array.isArray(((await good.json()) as { items: unknown[] }).items)).toBe(true);

  await page.goto(`/#/danh-muc?p=${encodeURIComponent(portfolioId)}`);
  await expect(page.getByRole("heading", { name: "Tóm tắt AI", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Ngày chốt", { exact: true }).fill("2026-11-03");
  await page.getByRole("button", { name: "Áp dụng", exact: true }).click();
  await expect(page.locator(".v2-assistant-card .v2-section-head").getByText("Ngày chốt 2026-11-03", { exact: false }))
    .toBeVisible({ timeout: 20_000 });
  await page.getByRole("tab", { name: "Tin tức", exact: true }).click();
  await expect(page.getByRole("tabpanel", { name: "Tin tức" })).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByRole("tabpanel", { name: "Tin tức" }).getByText(DISCLAIMER, { exact: true })).toBeVisible();
});
