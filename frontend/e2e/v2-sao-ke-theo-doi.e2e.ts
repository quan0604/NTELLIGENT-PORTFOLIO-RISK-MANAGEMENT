import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, type APIRequestContext, type Page } from "@playwright/test";
import { paceApiBucket, test as base } from "./fixtures";
import { provisionB2, type B2ProvisionSummary } from "./provision";

/**
 * B2/T30 trên khung v2: nhập sao kê FX-4, danh sách theo dõi, bộ lọc mã và so sánh chỉ số FX-5.
 * Chỉ chạy khi stack bật VITE_UI_V2 và đặt IPRM_E2E_V2=on.
 * Dữ liệu nạp bằng frontend/e2e/provision-b2.py qua IPRM_E2E_COMPOSE_PROJECT + IPRM_E2E_PROVISION_VIA=host.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const fixtureRoot = resolve(process.cwd(), "..", "docs", "tv3", "v2", "fixtures");
const fx4Csv = resolve(fixtureRoot, "fx4_import.csv");
const fx5 = JSON.parse(readFileSync(resolve(fixtureRoot, "fx5_benchmark.json"), "utf8")) as {
  benchmark: { returns: string[] };
  portfolio_returns: string[];
};

let storageState: Awaited<ReturnType<APIRequestContext["storageState"]>>;
let adminEmail = "";
let provision: B2ProvisionSummary;
let benchmarkPortfolioId = "";

const test = base.extend<{ appPage: Page }>({
  appPage: async ({ browser }, use) => {
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState });
    const page = await context.newPage();
    await use(page);
    await context.close();
  },
});

// FX-5 có ba giai đoạn nạp dữ liệu qua Docker, nên mỗi ca cần nhiều thời gian hơn mặc định.
test.setTimeout(120_000);

test.afterEach(async () => {
  await paceApiBucket(10_000);
});

test.beforeAll(async ({ playwright }) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error("Đặt IPRM_E2E_ADMIN_EMAIL và IPRM_E2E_ADMIN_PASSWORD cho tài khoản quản trị thử nghiệm.");
  }
  adminEmail = email;
  // Nạp dữ liệu B2 dùng chung (FX-5, ABC, 25 mã cho bộ lọc) trước mọi ca.
  provision = provisionB2("main", email, {
    portfolio_returns: fx5.portfolio_returns,
    benchmark_returns: fx5.benchmark.returns,
  });
  const api = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  try {
    const login = await api.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
    expect(login.status(), "đăng nhập API").toBe(200);
    storageState = await api.storageState();
  } finally {
    await api.dispose();
  }
});

async function csrf(page: Page): Promise<string> {
  const reply = await page.request.get("/api/v1/auth/me");
  expect(reply.ok()).toBe(true);
  return ((await reply.json()) as { csrf_token: string }).csrf_token;
}

function writeHeaders(token: string): Record<string, string> {
  return { "X-CSRF-Token": token, "Idempotency-Key": randomUUID(), Origin: origin };
}

async function createPortfolio(page: Page, name: string, baseCurrency: "USD" | "VND"): Promise<string> {
  const reply = await page.request.post("/api/v1/portfolios", {
    headers: { "X-CSRF-Token": await csrf(page), Origin: origin },
    data: { name, base_currency: baseCurrency },
  });
  expect(reply.status(), `tạo danh mục ${name}: ${await reply.text()}`).toBe(201);
  return ((await reply.json()) as { id: string }).id;
}

/** Danh mục USD đúng FX-5: nạp 1000, mua 1 đơn vị BMKFX5 giá 1000 ngày gốc. */
async function createFx5Portfolio(page: Page, day0: string): Promise<string> {
  const portfolioId = await createPortfolio(page, `B2 FX-5 ${Date.now().toString(36)}`, "USD");
  const assets = await page.request.get("/api/v1/assets?q=BMKFX5");
  expect(assets.ok()).toBe(true);
  const body = (await assets.json()) as { items: { id?: string; symbol: string }[] };
  const asset = body.items.find((item) => item.symbol === "BMKFX5" && item.id);
  expect(asset?.id, "có BMKFX5 trong GET /assets").toBeTruthy();
  const token = await csrf(page);
  const deposit = await page.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
    headers: writeHeaders(token),
    data: { type: "deposit", trade_date: day0, amount: "1000.00" },
  });
  expect(deposit.status(), `nạp FX-5: ${await deposit.text()}`).toBe(201);
  const buy = await page.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
    headers: writeHeaders(token),
    data: { type: "buy", trade_date: day0, asset_id: asset?.id, quantity: "1", price: "1000", fee: "0" },
  });
  expect(buy.status(), `mua FX-5: ${await buy.text()}`).toBe(201);
  return portfolioId;
}

async function pickAsset(page: Page, selector: string, symbol: string): Promise<void> {
  await expect(page.locator(`${selector} option`).filter({ hasText: `${symbol} ·` }).first())
    .toBeAttached({ timeout: 15_000 });
  const value = await page.locator(`${selector} option`).evaluateAll((nodes, wanted) => {
    const match = nodes.find((node) => (node.textContent ?? "").split(" · ")[0].trim() === wanted);
    return match ? (match as HTMLOptionElement).value : "";
  }, symbol);
  expect(value, `có option ${symbol}`).not.toBe("");
  await page.locator(selector).selectOption(value);
}

function metricCard(page: Page, label: string) {
  return page.locator(".b2-metric-card").filter({ hasText: label }).first();
}

async function openBenchmark(page: Page, asOf: string): Promise<void> {
  await page.goto(`/#/so-sanh-chi-so?p=${benchmarkPortfolioId}`);
  // Gọi lại cùng URL chỉ đổi hash (không tải lại tài liệu); reload để trạng thái as_of về mặc định.
  await page.reload();
  await expect(page.getByRole("heading", { name: "So sánh chỉ số", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("#b2-benchmark-code")).toHaveValue("SPX", { timeout: 20_000 });
  await page.locator("#b2-benchmark-period").selectOption("ALL");
  await page.locator("#b2-benchmark-asof").fill(asOf);
  await page.getByRole("button", { name: "Áp dụng ngày chốt", exact: true }).click();
  await expect(metricCard(page, "Beta")).toBeVisible({ timeout: 20_000 });
}

test("FX-4 · nhập fx4_import.csv qua form, xem trước 25/5, ghi valid_only và nhập lại 0 dòng", async ({ appPage: page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));

  const portfolioId = await createPortfolio(page, `B2 FX-4 ${Date.now().toString(36)}`, "VND");
  await page.goto(`/#/nhap-sao-ke?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Nhập sao kê", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("#b2-import-template option")).not.toHaveCount(0);

  const upload = page.waitForRequest(
    (request) => request.url().includes(`/portfolios/${portfolioId}/imports`) && request.method() === "POST",
  );
  await page.locator("#b2-import-file").setInputFiles(fx4Csv);
  await page.getByRole("button", { name: "Xem trước tệp", exact: true }).click();
  const request = await upload;
  // Trình duyệt tự đặt Content-Type multipart kèm boundary; client không gửi JSON.
  expect(request.headers()["content-type"]).toContain("multipart/form-data; boundary=");

  const preview = page.locator('section[aria-labelledby="b2-import-preview"]');
  await expect(preview).toBeVisible({ timeout: 20_000 });
  const summary = preview.locator("dl.v2-metrics");
  await expect(summary.getByText("Tổng số dòng").locator("..")).toContainText("30");
  await expect(summary.getByText("Dòng hợp lệ").locator("..")).toContainText("25");
  await expect(summary.getByText("Dòng lỗi").locator("..")).toContainText("5");
  await expect(preview.getByText(/Mẫu tối đa 5 dòng đầu/)).toBeVisible();

  const errorTable = preview.getByRole("table", { name: "Dòng lỗi của lô nhập" });
  await expect(errorTable.locator("tbody tr")).toHaveCount(5);
  const expectedErrors = [
    { row: "26", external: "E026", code: "non_trading_session" },
    { row: "27", external: "E027", code: "unknown_symbol" },
    { row: "28", external: "E028", code: "insufficient_quantity" },
    { row: "29", external: "E029", code: "invalid_quantity" },
    { row: "30", external: "D001", code: "duplicate_external_id" },
  ];
  for (let index = 0; index < expectedErrors.length; index += 1) {
    const cell = errorTable.locator("tbody tr").nth(index);
    await expect(cell).toContainText(expectedErrors[index].row);
    await expect(cell).toContainText(expectedErrors[index].external);
    await expect(cell).toContainText(expectedErrors[index].code);
  }

  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();
  const outcome = page.locator('[aria-label="Kết quả ghi"]');
  await expect(outcome).toContainText("Đã ghi", { timeout: 20_000 });
  await expect(outcome).toContainText("25");
  await expect(outcome).toContainText("500.068.580 VND");

  const history = page.getByRole("table", { name: "Lịch sử nhập sao kê" });
  await expect(history.locator("tbody tr").first()).toContainText("Đã ghi");

  // Đối chiếu API: lô đã ghi đúng 30/25/5.
  const batches = await page.request.get(`/api/v1/portfolios/${portfolioId}/imports`);
  expect(batches.ok()).toBe(true);
  const list = (await batches.json()) as {
    items: { status: string; rows_total: number; rows_ok: number; rows_error: number }[];
  };
  const committed = list.items.find((item) => item.status === "committed");
  expect(committed).toMatchObject({ rows_total: 30, rows_ok: 25, rows_error: 5 });

  // Nhập lại cùng tệp: 0 dòng mới.
  await page.locator("#b2-import-file").setInputFiles([]);
  await page.locator("#b2-import-file").setInputFiles(fx4Csv);
  await page.getByRole("button", { name: "Xem trước tệp", exact: true }).click();
  await expect(preview).toBeVisible({ timeout: 20_000 });
  await expect(summary.getByText("Dòng hợp lệ").locator("..")).toContainText("25");
  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();
  await expect(outcome).toContainText("Đã ghi", { timeout: 20_000 });
  await expect(outcome).toContainText("0 dòng mới");
  await expect(outcome).toContainText("25 dòng đã có");
  await expect(history.locator("tbody tr")).toHaveCount(2);

  expect(errors, "không có lỗi JavaScript trên trang").toEqual([]);
});

test("FX-4 · danh mục giấy báo 403 forbidden khi xác nhận ghi", async ({ appPage: page }) => {
  const portfolios = await page.request.get("/api/v1/portfolios");
  expect(portfolios.ok()).toBe(true);
  const body = (await portfolios.json()) as { items: { id: string; name: string }[] };
  const paper = body.items.find((item) => item.name.includes("danh mục giấy"));
  expect(paper?.id, "có danh mục giấy của nhóm từ seed demo").toBeTruthy();

  await page.goto(`/#/nhap-sao-ke?p=${paper?.id}`);
  await expect(page.getByRole("heading", { name: "Nhập sao kê", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-import-file").setInputFiles(fx4Csv);
  await page.getByRole("button", { name: "Xem trước tệp", exact: true }).click();
  await expect(page.locator('section[aria-labelledby="b2-import-preview"]')).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();

  const failure = page.getByRole("alert").filter({ hasText: "Danh mục giấy" });
  await expect(failure).toContainText("không nhận ghi sao kê", { timeout: 20_000 });
  await expect(failure).toContainText("403 forbidden");
});

test("theo dõi · tạo, đổi tên, thêm/bỏ mã, giá có as_of, xóa danh sách", async ({ appPage: page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));

  const name = `B2 theo dõi ${Date.now().toString(36)}`;
  await page.goto("/#/theo-doi");
  await expect(page.getByRole("heading", { name: "Danh sách theo dõi", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-watchlist-new-name").fill(name);
  await page.getByRole("button", { name: "Tạo danh sách", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: `Đã tạo danh sách “${name}”` })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("heading", { name, level: 2 })).toBeVisible();

  await page.locator("#b2-watchlist-exchange").selectOption("XSTC");
  await pickAsset(page, "#b2-watchlist-asset", "B2NP");
  await page.getByRole("button", { name: "Thêm mã", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Đã thêm B2NP" })).toBeVisible({ timeout: 15_000 });
  await pickAsset(page, "#b2-watchlist-asset", "MSA");
  await page.getByRole("button", { name: "Thêm mã", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Đã thêm MSA" })).toBeVisible({ timeout: 15_000 });

  const quotes = page.getByRole("table", { name: "Giá các mã theo dõi" });
  await expect(quotes.getByRole("row", { name: /B2NP/ })).toContainText("Thiếu giá");
  const msa = quotes.getByRole("row", { name: /MSA/ });
  await expect(msa).toContainText("2026-10-23");
  await expect(msa).toContainText("66.610 VND");
  await expect(msa).toContainText("XSTC");

  const renamed = `${name} đổi`;
  await page.locator("#b2-watchlist-rename").fill(renamed);
  await page.getByRole("button", { name: "Lưu tên", exact: true }).click();
  await expect(page.getByRole("heading", { name: renamed, level: 2 })).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Bỏ B2NP khỏi danh sách", exact: true }).click();
  await expect(quotes.getByRole("row", { name: /B2NP/ })).toHaveCount(0, { timeout: 15_000 });
  await expect(quotes.getByRole("row", { name: /MSA/ })).toBeVisible();

  await page.getByRole("button", { name: "Xóa danh sách", exact: true }).click();
  await page.getByRole("button", { name: "Xác nhận xóa", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: `Đã xóa danh sách “${renamed}”` })).toBeVisible({ timeout: 15_000 });
  await expect(page.locator(".b2-watchlist-button").filter({ hasText: renamed })).toHaveCount(0);

  expect(errors, "không có lỗi JavaScript trên trang").toEqual([]);
});

test("bộ lọc · lọc kết hợp đúng tham số và phân trang", async ({ appPage: page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));

  await page.goto("/#/bo-loc");
  await expect(page.getByRole("heading", { name: "Bộ lọc mã", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-screener-exchange").selectOption("XSTC");
  await page.locator("#b2-screener-type").selectOption("stock");
  await page.locator("#b2-screener-sector").fill("B2 Screener");
  await page.locator("#b2-screener-price-min").fill("20000");
  await page.locator("#b2-screener-price-max").fill("50000");
  await page.locator("#b2-screener-change-days").fill("1");
  await page.locator("#b2-screener-change-min").fill("-100");
  await page.locator("#b2-screener-change-max").fill("100");

  const screenerRequest = page.waitForRequest((request) => request.url().includes("/api/v1/screener?"));
  await page.getByRole("button", { name: "Áp dụng bộ lọc", exact: true }).click();
  const sent = new URL((await screenerRequest).url());
  expect(sent.searchParams.get("exchange")).toBe("XSTC");
  expect(sent.searchParams.get("asset_type")).toBe("stock");
  expect(sent.searchParams.get("sector")).toBe("B2 Screener");
  expect(sent.searchParams.get("price_min")).toBe("20000");
  expect(sent.searchParams.get("price_max")).toBe("50000");
  expect(sent.searchParams.get("change_days")).toBe("1");
  expect(sent.searchParams.get("change_min")).toBe("-100");
  expect(sent.searchParams.get("change_max")).toBe("100");
  expect(sent.searchParams.get("page")).toBe("1");
  expect(sent.searchParams.get("page_size")).toBe("20");

  const table = page.getByRole("table", { name: "Kết quả bộ lọc mã" });
  await expect(table.locator("tbody tr")).toHaveCount(20, { timeout: 20_000 });
  await expect(page.getByText(/25 mã · trang 1 \/ 2/)).toBeVisible();
  const header = table.locator("thead");
  await expect(header).not.toContainText("Điểm");
  await expect(header).not.toContainText("Khuyến nghị");

  await page.getByRole("button", { name: "Trang sau", exact: true }).click();
  await expect(table.locator("tbody tr")).toHaveCount(5, { timeout: 20_000 });
  await expect(page.getByText(/trang 2 \/ 2/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Trang sau", exact: true })).toBeDisabled();

  expect(errors, "không có lỗi JavaScript trên trang").toEqual([]);
});

test("FX-5 · beta 1,20; ca phẳng và dưới 20 cặp hiện đúng lý do", async ({ appPage: page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));

  const asOf = provision.sessions.at(-1);
  expect(asOf, "có ngày chốt FX-5").toBeTruthy();
  benchmarkPortfolioId = await createFx5Portfolio(page, provision.sessions[0]);

  await openBenchmark(page, asOf as string);
  const api = await page.request.get(
    `/api/v1/portfolios/${benchmarkPortfolioId}/benchmark?code=SPX&period=ALL&as_of=${asOf}`,
  );
  expect(api.ok()).toBe(true);
  const expected = (await api.json()) as {
    beta: string;
    alpha: string;
    observations: number;
    converted_currency: string | null;
    is_simulated: boolean;
    status: string;
  };
  expect(expected).toMatchObject({
    beta: "1.20000000",
    alpha: "0.00504000",
    observations: 25,
    converted_currency: null,
    is_simulated: true,
    status: "ok",
  });

  await expect(metricCard(page, "Beta")).toContainText("1,20");
  await expect(metricCard(page, "Alpha (năm hóa)")).toContainText("0,50%");
  await expect(metricCard(page, "Sai số theo dõi")).toContainText("3,55%");
  await expect(metricCard(page, "Tỷ lệ thông tin")).toContainText("0,14");
  await expect(page.getByText(/cùng tiền cơ sở USD/)).toBeVisible();
  await expect(page.getByText("Dữ liệu mô phỏng")).toBeVisible();
  const chart = page.locator('svg[role="img"]');
  await expect(chart).toBeVisible();
  await expect(chart.locator("polyline")).toHaveCount(2);
  const seriesTable = page.locator("details.v2-disclosure").last().locator("table");
  await expect(seriesTable.locator("tbody tr")).toHaveCount(25);

  // Ca chỉ số phẳng: đủ 25 cặp, beta không xác định vì phương sai 0.
  provision = provisionB2("flat", adminEmail, {
    portfolio_returns: fx5.portfolio_returns,
    benchmark_returns: fx5.benchmark.returns,
  });
  const flatApi = await page.request.get(
    `/api/v1/portfolios/${benchmarkPortfolioId}/benchmark?code=SPX&period=ALL&as_of=${asOf}`,
  );
  const flat = (await flatApi.json()) as { beta: string | null; beta_reason: string; observations: number };
  expect(flat.beta).toBeNull();
  expect(flat.beta_reason).toBe("zero_variance");

  await openBenchmark(page, asOf as string);
  await expect(metricCard(page, "Beta")).toContainText("—");
  await expect(metricCard(page, "Beta")).toContainText("phương sai bằng 0");
  await expect(metricCard(page, "Sai số theo dõi")).toContainText("19,12%");
  await expect(page.getByText(/25 cặp quan sát/)).toBeVisible();

  // Ca 19 cặp: thiếu quan sát, alpha/beta không tính.
  provision = provisionB2("short", adminEmail, {
    portfolio_returns: fx5.portfolio_returns,
    benchmark_returns: fx5.benchmark.returns,
  });
  const shortApi = await page.request.get(
    `/api/v1/portfolios/${benchmarkPortfolioId}/benchmark?code=SPX&period=ALL&as_of=${asOf}`,
  );
  const short = (await shortApi.json()) as {
    observations: number;
    status: string;
    beta_reason: string;
  };
  expect(short).toMatchObject({ observations: 19, status: "insufficient_data", beta_reason: "insufficient_observations" });

  await openBenchmark(page, asOf as string);
  await expect(page.getByText(/Chưa đủ 20 cặp quan sát \(hiện có 19 cặp\)/)).toBeVisible({ timeout: 20_000 });
  await expect(metricCard(page, "Beta")).toContainText("tối thiểu 20 cặp");
  await expect(metricCard(page, "Alpha (năm hóa)")).toContainText("tối thiểu 20 cặp");

  expect(errors, "không có lỗi JavaScript trên trang").toEqual([]);
});

test("C1 · nhập sao kê chế độ tất cả hoặc không gì: có dòng lỗi thì ghi 0 dòng", async ({ appPage: page }) => {
  const portfolioId = await createPortfolio(page, `C1 all-or-nothing ${Date.now().toString(36)}`, "VND");
  await page.goto(`/#/nhap-sao-ke?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Nhập sao kê", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("#b2-import-template option")).not.toHaveCount(0);

  await page.locator("#b2-import-file").setInputFiles(fx4Csv);
  await page.getByRole("button", { name: "Xem trước tệp", exact: true }).click();
  const preview = page.locator('section[aria-labelledby="b2-import-preview"]');
  await expect(preview).toBeVisible({ timeout: 20_000 });
  await expect(preview.locator("dl.v2-metrics").getByText("Dòng lỗi").locator("..")).toContainText("5");

  // Đọc tổng sổ: phải HTTP 200 và có trường total kiểu số, nếu không thì so sánh vô nghĩa.
  const ledgerTotal = async (): Promise<number> => {
    const reply = await page.request.get(`/api/v1/portfolios/${portfolioId}/transactions`);
    expect(reply.ok(), "đọc sổ giao dịch thành công").toBe(true);
    const body = await reply.json() as { total?: unknown };
    expect(typeof body.total, "sổ có trường total kiểu số").toBe("number");
    return body.total as number;
  };
  const before = await ledgerTotal();
  expect(before, "danh mục mới chưa có giao dịch").toBe(0);

  await page.getByRole("radio", { name: /Tất cả hoặc không gì/ }).check();
  const commitReply = page.waitForResponse((response) =>
    new URL(response.url()).pathname.endsWith("/commit") && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();
  const commitBody = await (await commitReply).json() as { created?: unknown };
  // Hợp đồng ImportCommitResult (docs/hop-dong/openapi.yaml:7793-7812): lô failed không ghi dòng nào, nên created = 0.
  if (commitBody.created !== undefined) {
    expect(commitBody.created, "lô all_or_nothing thất bại không ghi dòng nào: created = 0").toBe(0);
  }
  const outcome = page.locator('[aria-label="Kết quả ghi"]');
  await expect(outcome).toContainText("Không ghi dòng nào.");
  await expect(outcome.locator("li")).toHaveCount(5);

  // Hai kiểm bất biến chạy TRƯỚC rows_ok: nhãn lịch sử và sổ không đổi.
  const history = page.getByRole("table", { name: "Lịch sử nhập sao kê" });
  await expect(history.locator("tbody tr").first()).toContainText("Ghi thất bại");
  expect(await ledgerTotal(), "sổ không thêm giao dịch nào khi batch all_or_nothing thất bại").toBe(before);

  const batchesReply = await page.request.get(`/api/v1/portfolios/${portfolioId}/imports`);
  expect(batchesReply.ok(), "đọc lịch sử nhập thành công").toBe(true);
  const batches = await batchesReply.json() as {
    items: { status: string; rows_ok: number; rows_error: number }[];
  };
  expect(batches.items[0]).toMatchObject({ status: "failed", rows_error: 5 });
  // rows_ok là số dòng hợp lệ theo lần kiểm gần nhất, không phải số dòng đã ghi (docs/hop-dong/openapi.yaml:7687-7692).
  // Lô failed vẫn có 25 dòng hợp lệ; ví dụ hợp đồng rows_ok: 25 ở openapi.yaml:7740.
  expect(batches.items[0].rows_ok, "rows_ok của lô failed là số dòng hợp lệ theo lần kiểm (hợp đồng openapi.yaml:7687)").toBe(25);
});

test("C1 · xác nhận ghi cùng lô lần hai trả 409 và không nhân đôi giao dịch", async ({ appPage: page }) => {
  const portfolioId = await createPortfolio(page, `C1 commit-twice ${Date.now().toString(36)}`, "VND");
  await page.goto(`/#/nhap-sao-ke?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Nhập sao kê", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.locator("#b2-import-template option")).not.toHaveCount(0);

  await page.locator("#b2-import-file").setInputFiles(fx4Csv);
  await page.getByRole("button", { name: "Xem trước tệp", exact: true }).click();
  await expect(page.locator('section[aria-labelledby="b2-import-preview"]')).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();
  const outcome = page.locator('[aria-label="Kết quả ghi"]');
  await expect(outcome).toContainText("Đã ghi", { timeout: 20_000 });
  await expect(outcome).toContainText("25");

  const repeated = page.waitForResponse((response) =>
    response.request().method() === "POST" && new URL(response.url()).pathname.endsWith("/commit"),
  );
  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();
  expect((await repeated).status(), "lô đã ghi phải trả 409").toBe(409);
  await expect(
    page.locator('[aria-label="Lỗi xác nhận ghi"]'),
    "UI nêu lô đã được ghi trước đó",
  ).toContainText("already_committed");

  const ledger = await (await page.request.get(`/api/v1/portfolios/${portfolioId}/transactions?limit=500`)).json() as {
    total: number;
  };
  expect(ledger.total, "không nhân đôi 25 giao dịch").toBe(25);
});

test("C1 · theo dõi: thêm cùng mã lần hai không nhân bản, đổi tên rỗng bị khóa", async ({ appPage: page }) => {
  const name = `C1 theo dõi ${Date.now().toString(36)}`;
  await page.goto("/#/theo-doi");
  await expect(page.getByRole("heading", { name: "Danh sách theo dõi", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-watchlist-new-name").fill(name);
  await page.getByRole("button", { name: "Tạo danh sách", exact: true }).click();
  await expect(page.getByRole("heading", { name, level: 2 })).toBeVisible({ timeout: 15_000 });

  await page.locator("#b2-watchlist-exchange").selectOption("XSTC");
  for (let attempt = 0; attempt < 2; attempt += 1) {
    await pickAsset(page, "#b2-watchlist-asset", "MSA");
    await page.getByRole("button", { name: "Thêm mã", exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: "Đã thêm MSA" })).toBeVisible({ timeout: 15_000 });
  }
  const quotes = page.getByRole("table", { name: "Giá các mã theo dõi" });
  await expect(quotes.getByRole("row", { name: /MSA/ }), "chỉ một dòng MSA").toHaveCount(1);

  await page.locator("#b2-watchlist-rename").fill("   ");
  await expect(page.getByRole("button", { name: "Lưu tên", exact: true })).toBeDisabled();
  await expect(page.getByRole("heading", { name, level: 2 })).toBeVisible();
});

test("C1 · so sánh chỉ số trước khi đủ 20 cặp hiện lý do, không bịa số", async ({ appPage: page }) => {
  const portfolioId = await createFx5Portfolio(page, provision.sessions[0]);
  const asOf = provision.sessions[5];
  expect(asOf, "có phiên giữa chuỗi FX-5").toBeTruthy();

  const reply = await page.request.get(
    `/api/v1/portfolios/${portfolioId}/benchmark?code=SPX&period=ALL&as_of=${asOf}`,
  );
  expect(reply.ok()).toBe(true);
  const data = (await reply.json()) as { status: string; observations: number; beta: string | null };
  expect(data.status).toBe("insufficient_data");
  expect(data.observations).toBeLessThan(20);
  expect(data.beta).toBeNull();

  benchmarkPortfolioId = portfolioId;
  await openBenchmark(page, asOf as string);
  await expect(page.getByText(`Chưa đủ 20 cặp quan sát (hiện có ${data.observations} cặp)`)).toBeVisible({ timeout: 20_000 });
  await expect(metricCard(page, "Beta")).toContainText("—");
  await expect(metricCard(page, "Beta")).toContainText("tối thiểu 20 cặp");
});
