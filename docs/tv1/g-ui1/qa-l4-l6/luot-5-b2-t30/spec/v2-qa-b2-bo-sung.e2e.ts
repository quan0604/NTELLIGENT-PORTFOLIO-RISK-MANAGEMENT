import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";

/**
 * B2/T30 · QA bổ sung (ngoài 5 ca chính thức):
 *  - FX-4 mức API: chi tiết lỗi 26–30, valid_only, nhập lại, all_or_nothing thất bại giữ sổ, 404 ngoài quyền.
 *  - FX-5 mức API: in số liệu chuẩn/phẳng/ngắn.
 *  - Theo dõi: phản hồi giá cũ không ghi đè danh sách mới.
 *  - Bộ lọc: chuẩn hóa vi-VN, về trang 1, lỗi đúng trường, cột dữ liệu thị trường.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;
const repoRoot = process.env.IPRM_E2E_REPO_ROOT ?? resolve(process.cwd(), "..");
const fixtureRoot = resolve(process.cwd(), "..", "docs", "tv3", "v2", "fixtures");
const fx4Csv = resolve(fixtureRoot, "fx4_import.csv");
const fx5 = JSON.parse(readFileSync(resolve(fixtureRoot, "fx5_benchmark.json"), "utf8")) as {
  benchmark: { returns: string[] };
  portfolio_returns: string[];
};

interface Api {
  request: APIRequestContext;
  csrf: string;
  email: string;
  password: string;
}

let shared: Api | null = null;
let storage: Awaited<ReturnType<APIRequestContext["storageState"]>>;

const test = base.extend<{ api: Api; appPage: Page }>({
  api: async ({}, use) => {
    if (!shared) throw new Error("Chưa đăng nhập API dùng chung.");
    await use(shared);
  },
  appPage: async ({ browser }, use) => {
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true, storageState: storage });
    const page = await context.newPage();
    await use(page);
    await context.close();
  },
});

test.beforeAll(async ({ playwright }) => {
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) throw new Error("Thiếu IPRM_E2E_ADMIN_EMAIL/PASSWORD.");
  const request = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const login = await request.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
  expect(login.status()).toBe(200);
  const { csrf_token: csrf } = (await (await request.get("/api/v1/auth/me")).json()) as { csrf_token: string };
  shared = { request, csrf, email, password };
  storage = await request.storageState();
});

test.afterAll(async () => {
  await shared?.request.dispose();
});

let keyCounter = 0;
function writeHeaders(api: Api): Record<string, string> {
  keyCounter += 1;
  return { "X-CSRF-Token": api.csrf, "Idempotency-Key": `qa-b2-${Date.now()}-${keyCounter}`, Origin: origin };
}

async function createPortfolio(api: Api, currency: "USD" | "VND", prefix: string): Promise<string> {
  const reply = await api.request.post("/api/v1/portfolios", {
    headers: writeHeaders(api),
    data: { name: `${prefix} ${Date.now().toString(36)}`, base_currency: currency },
  });
  expect(reply.status(), await reply.text()).toBe(201);
  return ((await reply.json()) as { id: string }).id;
}

async function upload(api: Api, portfolioId: string): Promise<Record<string, any>> {
  const reply = await api.request.post(`/api/v1/portfolios/${portfolioId}/imports`, {
    headers: { "X-CSRF-Token": api.csrf, Origin: origin },
    multipart: {
      template_id: "1",
      file: { name: "fx4_import.csv", mimeType: "text/csv", buffer: readFileSync(fx4Csv) },
    },
  });
  expect(reply.status(), await reply.text()).toBe(202);
  return reply.json() as Promise<Record<string, any>>;
}

async function commit(api: Api, portfolioId: string, batchId: string, mode: "valid_only" | "all_or_nothing") {
  const reply = await api.request.post(`/api/v1/portfolios/${portfolioId}/imports/${batchId}/commit`, {
    headers: { ...writeHeaders(api), "Content-Type": "application/json" },
    data: { mode },
  });
  expect(reply.status(), await reply.text()).toBe(200);
  return reply.json() as Promise<Record<string, any>>;
}

async function txTotal(api: Api, portfolioId: string): Promise<number> {
  const reply = await api.request.get(`/api/v1/portfolios/${portfolioId}/transactions`);
  expect(reply.ok()).toBe(true);
  return ((await reply.json()) as { total: number }).total;
}

test("B2 QA · FX-4 API: lỗi 26–30, valid_only, nhập lại, all_or_nothing giữ sổ, 404 ngoài quyền", async ({ api, request }) => {
  const portfolioId = await createPortfolio(api, "VND", "QA B2 FX4");
  const batch = await upload(api, portfolioId);
  console.log(`[B2-QA] FX-4 preview=${JSON.stringify({ rows_total: batch.rows_total, rows_ok: batch.rows_ok, rows_error: batch.rows_error, sample: batch.sample?.length })}`);
  const errors = (batch.errors as { row: number; external_id: string; field: string; code: string; message: string }[]);
  console.log(`[B2-QA] FX-4 errors=${JSON.stringify(errors.map((e) => ({ row: e.row, external_id: e.external_id, field: e.field, code: e.code })))}`);
  expect(batch.rows_total).toBe(30);
  expect(batch.rows_ok).toBe(25);
  expect(batch.rows_error).toBe(5);
  expect(batch.sample.length).toBeLessThanOrEqual(5);
  expect(errors.map((e) => ({ row: e.row, external_id: e.external_id, field: e.field, code: e.code }))).toEqual([
    { row: 26, external_id: "E026", field: "trade_date", code: "non_trading_session" },
    { row: 27, external_id: "E027", field: "symbol", code: "unknown_symbol" },
    { row: 28, external_id: "E028", field: "quantity", code: "insufficient_quantity" },
    { row: 29, external_id: "E029", field: "quantity", code: "invalid_quantity" },
    { row: 30, external_id: "D001", field: "external_id", code: "duplicate_external_id" },
  ]);

  const first = await commit(api, portfolioId, batch.id, "valid_only");
  console.log(`[B2-QA] FX-4 commit1=${JSON.stringify({ status: first.status, created: first.created, existing: first.existing, reimport_new: first.reimport_new, final_cash: first.final_cash })}`);
  expect(first).toMatchObject({ status: "committed", created: 25, existing: 0, reimport_new: 0, final_cash: "500068580" });
  expect(await txTotal(api, portfolioId)).toBe(25);

  const againBatch = await upload(api, portfolioId);
  const again = await commit(api, portfolioId, againBatch.id, "valid_only");
  console.log(`[B2-QA] FX-4 commit2=${JSON.stringify({ status: again.status, created: again.created, existing: again.existing, final_cash: again.final_cash })}`);
  expect(again).toMatchObject({ status: "committed", created: 0, existing: 25 });
  expect(await txTotal(api, portfolioId)).toBe(25);

  // all_or_nothing với lô có 5 dòng lỗi: thất bại, sổ giữ nguyên.
  const strictPortfolio = await createPortfolio(api, "VND", "QA B2 strict");
  const strictBatch = await upload(api, strictPortfolio);
  const before = await txTotal(api, strictPortfolio);
  const strict = await commit(api, strictPortfolio, strictBatch.id, "all_or_nothing");
  const after = await txTotal(api, strictPortfolio);
  console.log(`[B2-QA] FX-4 all_or_nothing=${JSON.stringify({ status: strict.status, created: strict.created, errors: strict.errors?.length, before, after })}`);
  expect(strict.status).toBe("failed");
  expect(strict.created).toBe(0);
  expect(strict.errors).toHaveLength(5);
  expect(before).toBe(0);
  expect(after).toBe(0);

  // 404 khi tài khoản khác truy cập lô/danh mục ngoài quyền.
  const emailB = `qa-b2-b-${Date.now()}@example.com`;
  const passwordB = `Aa7!qaB2${Date.now()}x`;
  expect((await request.post("/api/v1/auth/register", { headers: { Origin: origin }, data: { email: emailB, password: passwordB } })).status()).toBe(201);
  expect((await request.post("/api/v1/auth/login", { headers: { Origin: origin }, data: { email: emailB, password: passwordB } })).status()).toBe(200);
  const csrfB = ((await (await request.get("/api/v1/auth/me")).json()) as { csrf_token: string }).csrf_token;
  const listB = await request.get(`/api/v1/portfolios/${strictPortfolio}/imports`);
  expect(listB.status()).toBe(404);
  expect(((await listB.json()) as { error: { code: string } }).error.code).toBe("not_found");
  const commitB = await request.post(`/api/v1/portfolios/${strictPortfolio}/imports/${strictBatch.id}/commit`, {
    headers: { "X-CSRF-Token": csrfB, Origin: origin, "Content-Type": "application/json" },
    data: { mode: "valid_only" },
  });
  console.log(`[B2-QA] 404 ngoài quyền: list=${listB.status()} commit=${commitB.status()}`);
  expect(commitB.status()).toBe(404);
});

function provision(stage: "main" | "flat" | "short"): { sessions: string[] } {
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  if (!project) throw new Error("Thiếu IPRM_E2E_COMPOSE_PROJECT.");
  const compose = process.env.IPRM_E2E_COMPOSE_FILE ?? "deploy/compose.yaml";
  const script = readFileSync(resolve(repoRoot, "frontend", "e2e", "provision-b2.py"));
  const output = execFileSync(
    "docker",
    ["compose", "-p", project, "-f", compose, "exec", "-T",
      "-e", `B2_STAGE=${stage}`, "-e", `B2_EMAIL=${shared!.email}`,
      "-e", `B2_PORTFOLIO_RETURNS=${JSON.stringify(fx5.portfolio_returns)}`,
      "-e", `B2_BENCHMARK_RETURNS=${JSON.stringify(fx5.benchmark.returns)}`,
      "backend", "python", "-"],
    { cwd: repoRoot, input: script, encoding: "utf8", timeout: 120_000 },
  );
  const line = output.trim().split("\n").filter(Boolean).at(-1) ?? "{}";
  return JSON.parse(line) as { sessions: string[] };
}

test("B2 QA · FX-5 API: chuẩn, phẳng, 19 cặp — in số liệu và lý do", async ({ api }) => {
  const summary = provision("main");
  const day0 = summary.sessions[0];
  const asOf = summary.sessions.at(-1)!;
  const portfolioId = await createPortfolio(api, "USD", "QA B2 FX5");
  const assets = await api.request.get("/api/v1/assets?q=BMKFX5");
  const items = ((await assets.json()) as { items: { id?: string; symbol: string }[] }).items;
  const asset = items.find((item) => item.symbol === "BMKFX5" && item.id);
  expect(asset?.id, "BMKFX5").toBeTruthy();
  for (const body of [
    { type: "deposit", trade_date: day0, amount: "1000.00" },
    { type: "buy", trade_date: day0, asset_id: asset!.id, quantity: "1", price: "1000", fee: "0" },
  ]) {
    const reply = await api.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, { headers: writeHeaders(api), data: body });
    expect(reply.status(), await reply.text()).toBe(201);
  }
  const benchmark = async () => {
    const reply = await api.request.get(`/api/v1/portfolios/${portfolioId}/benchmark?code=SPX&period=ALL&as_of=${asOf}`);
    expect(reply.ok(), await reply.text()).toBe(true);
    return reply.json() as Promise<Record<string, any>>;
  };
  const main = await benchmark();
  console.log(`[B2-QA] FX-5 main=${JSON.stringify({ beta: main.beta, alpha: main.alpha, observations: main.observations, status: main.status, converted_currency: main.converted_currency, is_simulated: main.is_simulated, series: main.series?.length })}`);
  expect(main).toMatchObject({ beta: "1.20000000", alpha: "0.00504000", observations: 25, status: "ok", converted_currency: null, is_simulated: true });

  provision("flat");
  const flat = await benchmark();
  console.log(`[B2-QA] FX-5 flat=${JSON.stringify({ beta: flat.beta, beta_reason: flat.beta_reason, observations: flat.observations, status: flat.status })}`);
  expect(flat.beta).toBeNull();
  expect(flat.beta_reason).toBe("zero_variance");
  expect(flat.observations).toBe(25);

  provision("short");
  const short = await benchmark();
  console.log(`[B2-QA] FX-5 short=${JSON.stringify({ beta: short.beta, beta_reason: short.beta_reason, alpha: short.alpha, alpha_reason: short.alpha_reason, observations: short.observations, status: short.status })}`);
  expect(short).toMatchObject({ observations: 19, status: "insufficient_data", beta_reason: "insufficient_observations" });
  provision("main");
});

test("B2 QA · theo dõi: phản hồi giá cũ không ghi đè danh sách mới", async ({ api, appPage: page }) => {
  const suffix = Date.now().toString(36);
  const createList = async (name: string) => {
    const reply = await api.request.post("/api/v1/watchlists", { headers: writeHeaders(api), data: { name } });
    expect(reply.status(), await reply.text()).toBe(201);
    return ((await reply.json()) as { id: string }).id;
  };
  const addItem = async (listId: string, symbol: string) => {
    const assets = await api.request.get(`/api/v1/assets?q=${symbol}`);
    const items = ((await assets.json()) as { items: { id?: string; symbol: string }[] }).items;
    const asset = items.find((item) => item.symbol === symbol && item.id);
    expect(asset?.id, `${symbol} id`).toBeTruthy();
    const reply = await api.request.post(`/api/v1/watchlists/${listId}/items`, {
      headers: writeHeaders(api), data: { asset_id: asset!.id },
    });
    expect(reply.status(), await reply.text()).toBe(201);
  };
  const listA = await createList(`QA cũ ${suffix}`);
  const listB = await createList(`QA mới ${suffix}`);
  await addItem(listA, "MSA");
  await addItem(listB, "B2S01");

  // Giữ phản hồi quotes của A lại 1,2 giây trong khi người dùng chuyển sang B.
  await page.route(`**/api/v1/watchlists/${listA}/quotes`, async (route) => {
    const response = await route.fetch();
    await new Promise((resolveDelay) => setTimeout(resolveDelay, 1200));
    try {
      await route.fulfill({ response });
    } catch {
      // Yêu cầu đã bị hủy khi đổi danh sách — không ghi đè là đúng kỳ vọng.
    }
  });

  await page.goto("/#/theo-doi");
  await expect(page.getByRole("heading", { name: "Danh sách theo dõi", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator(".b2-watchlist-button").filter({ hasText: `QA cũ ${suffix}` }).click();
  await page.locator(".b2-watchlist-button").filter({ hasText: `QA mới ${suffix}` }).click();

  const quotes = page.getByRole("table", { name: "Giá các mã theo dõi" });
  await expect(quotes.getByRole("row", { name: /B2S01/ })).toBeVisible({ timeout: 20_000 });
  // Chờ phản hồi A (đến muộn) rồi khẳng định bảng vẫn là dữ liệu của B.
  await page.waitForTimeout(1600);
  await expect(quotes.getByRole("row", { name: /B2S01/ })).toBeVisible();
  await expect(quotes.getByRole("row", { name: /MSA/ })).toHaveCount(0);
});

test("B2 QA · bộ lọc: chuẩn hóa vi-VN, về trang 1, lỗi đúng trường, cột dữ liệu thị trường", async ({ appPage: page }) => {
  await page.goto("/#/bo-loc");
  await expect(page.getByRole("heading", { name: "Bộ lọc mã", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-screener-exchange").selectOption("XSTC");
  await page.locator("#b2-screener-sector").fill("B2 Screener");
  await page.locator("#b2-screener-price-min").fill("20.000");
  await page.locator("#b2-screener-price-max").fill("50.000");
  await page.locator("#b2-screener-change-days").fill("1");
  await page.locator("#b2-screener-change-min").fill("-1,5");
  await page.locator("#b2-screener-change-max").fill("1,5");

  const firstRequest = page.waitForRequest((request) => request.url().includes("/api/v1/screener?"));
  await page.getByRole("button", { name: "Áp dụng bộ lọc", exact: true }).click();
  const first = new URL((await firstRequest).url());
  console.log(`[B2-QA] screener vi-VN=${JSON.stringify({ price_min: first.searchParams.get("price_min"), price_max: first.searchParams.get("price_max"), change_min: first.searchParams.get("change_min"), change_max: first.searchParams.get("change_max"), page: first.searchParams.get("page") })}`);
  expect(first.searchParams.get("price_min")).toBe("20000");
  expect(first.searchParams.get("price_max")).toBe("50000");
  expect(first.searchParams.get("change_min")).toBe("-1.5");
  expect(first.searchParams.get("change_max")).toBe("1.5");
  expect(first.searchParams.get("page")).toBe("1");

  const table = page.getByRole("table", { name: "Kết quả bộ lọc mã" });
  await expect(table.locator("tbody tr")).toHaveCount(20, { timeout: 20_000 });
  const headers = (await table.locator("thead th").allInnerTexts()).map((text) => text.trim());
  console.log(`[B2-QA] screener headers=${JSON.stringify(headers)}`);
  for (const expected of ["Giá", "Tiền", "Thay đổi", "Ngày chốt"]) expect(headers).toContain(expected);
  expect(headers).not.toContain("Điểm");
  expect(headers).not.toContain("Khuyến nghị");

  // Sang trang 2 rồi đổi bộ lọc: phải quay về trang 1.
  await page.getByRole("button", { name: "Trang sau", exact: true }).click();
  await expect(page.getByText(/trang 2 \/ 2/)).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-screener-price-min").fill("21.000");
  const resetRequest = page.waitForRequest((request) => request.url().includes("/api/v1/screener?"));
  await page.getByRole("button", { name: "Áp dụng bộ lọc", exact: true }).click();
  const reset = new URL((await resetRequest).url());
  console.log(`[B2-QA] screener reset page=${reset.searchParams.get("page")} price_min=${reset.searchParams.get("price_min")}`);
  expect(reset.searchParams.get("page")).toBe("1");
  expect(reset.searchParams.get("price_min")).toBe("21000");

  // 422: price_min > price_max → lỗi nêu đúng trường price_min.
  await page.locator("#b2-screener-price-min").fill("50.000");
  await page.locator("#b2-screener-price-max").fill("20.000");
  await page.getByRole("button", { name: "Áp dụng bộ lọc", exact: true }).click();
  const errorBox = page.getByRole("alert");
  await expect(errorBox).toContainText("Bộ lọc chưa hợp lệ", { timeout: 20_000 });
  await expect(errorBox).toContainText("price_min");
  console.log(`[B2-QA] screener 422=${await errorBox.innerText()}`);
});

test("B2 QA · FX-4 UI all_or_nothing: lô có dòng lỗi báo thất bại, sổ giữ nguyên", async ({ api, appPage: page }) => {
  const portfolioId = await createPortfolio(api, "VND", "QA B2 strict UI");
  await page.goto(`/#/nhap-sao-ke?p=${portfolioId}`);
  await expect(page.getByRole("heading", { name: "Nhập sao kê", exact: true })).toBeVisible({ timeout: 20_000 });
  await page.locator("#b2-import-file").setInputFiles(fx4Csv);
  await page.getByRole("button", { name: "Xem trước tệp", exact: true }).click();
  await expect(page.locator('section[aria-labelledby="b2-import-preview"]')).toBeVisible({ timeout: 20_000 });
  await page.getByRole("radio", { name: /Tất cả hoặc không gì/ }).check();
  await page.getByRole("button", { name: "Xác nhận ghi", exact: true }).click();
  const outcome = page.locator('[aria-label="Kết quả ghi"]');
  await expect(outcome).toContainText("Không ghi dòng nào", { timeout: 20_000 });
  await expect(outcome).toContainText("Dòng 26");
  const total = await txTotal(api, portfolioId);
  console.log(`[B2-QA] all_or_nothing UI: sổ sau khi báo thất bại = ${total}`);
  expect(total).toBe(0);
});
