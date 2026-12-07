import { expect, test as base, type APIRequestContext } from "@playwright/test";

/**
 * B1/T27 · QA đối chiếu kỳ vọng (lời giải tay trong hồ sơ) → API thật.
 * Bổ sung cho các ca UI chính thức: dựng đúng chuỗi giao dịch của FX-1/FX-2/FX-3 và trùng symbol
 * qua API, khẳng định các con số và đơn vị; in phản hồi để đối chiếu trong biên bản.
 */

const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://localhost:8443").origin;

interface Api {
  request: APIRequestContext;
  csrf: string;
}

const test = base.extend<{ api: Api }>({
  api: async ({}, use) => {
    if (!shared) throw new Error("Chưa đăng nhập API dùng chung.");
    await use(shared);
  },
});

let shared: Api | null = null;

test.beforeAll(async ({ playwright }) => {
  const request = await playwright.request.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
  const email = process.env.IPRM_E2E_ADMIN_EMAIL;
  const password = process.env.IPRM_E2E_ADMIN_PASSWORD;
  if (!email || !password) throw new Error("Thiếu IPRM_E2E_ADMIN_EMAIL/PASSWORD.");
  const login = await request.post("/api/v1/auth/login", { data: { email, password }, headers: { Origin: origin } });
  expect(login.status()).toBe(200);
  const { csrf_token: csrf } = (await (await request.get("/api/v1/auth/me")).json()) as { csrf_token: string };
  shared = { request, csrf };
});

test.afterAll(async () => {
  await shared?.request.dispose();
});

let key = 0;
function headers(api: Api): Record<string, string> {
  key += 1;
  return { "X-CSRF-Token": api.csrf, "Idempotency-Key": `qa-b1-${Date.now()}-${key}`, Origin: origin };
}

async function createPortfolio(api: Api, currency: "USD" | "VND", prefix: string): Promise<string> {
  const reply = await api.request.post("/api/v1/portfolios", {
    headers: headers(api),
    data: { name: `${prefix} ${Date.now().toString(36)}`, base_currency: currency },
  });
  expect(reply.status(), await reply.text()).toBe(201);
  return ((await reply.json()) as { id: string }).id;
}

async function post(api: Api, portfolioId: string, body: Record<string, unknown>): Promise<unknown> {
  const reply = await api.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, { headers: headers(api), data: body });
  expect(reply.status(), `${body.type}: ${await reply.text()}`).toBe(201);
  return reply.json();
}

async function assetId(api: Api, symbol: string, exchange: string): Promise<string> {
  const reply = await api.request.get(`/api/v1/assets?q=${encodeURIComponent(symbol)}`);
  expect(reply.ok()).toBe(true);
  const body = (await reply.json()) as { items: { id: string; symbol: string; exchange: string }[] };
  const asset = body.items.find((item) => item.symbol === symbol && item.exchange === exchange);
  expect(asset, `${symbol}@${exchange}`).toBeTruthy();
  return asset!.id;
}

async function valuation(api: Api, id: string, asOf: string): Promise<Record<string, any>> {
  const reply = await api.request.get(`/api/v1/portfolios/${id}/valuation?as_of=${asOf}`);
  expect(reply.ok(), await reply.text()).toBe(true);
  return reply.json() as Promise<Record<string, any>>;
}

async function holdings(api: Api, id: string, asOf: string): Promise<Record<string, any>> {
  const reply = await api.request.get(`/api/v1/portfolios/${id}/holdings?as_of=${asOf}`);
  expect(reply.ok(), await reply.text()).toBe(true);
  return reply.json() as Promise<Record<string, any>>;
}

function num(value: unknown): number {
  return Number(value);
}

test("B1 QA · FX-1 mua bán VND: phí/thuế, tiền mặt, giá vốn, lãi và NAV khớp lời giải tay", async ({ api }) => {
  const id = await createPortfolio(api, "VND", "QA FX1");
  const abc = await assetId(api, "ABC", "XSTC");
  await post(api, id, { type: "deposit", trade_date: "2026-11-02", amount: "100000000", currency: "VND" });
  await post(api, id, { type: "buy", trade_date: "2026-11-03", asset_id: abc, quantity: "1000", price: "25000" });
  await post(api, id, { type: "sell", trade_date: "2026-11-04", asset_id: abc, quantity: "400", price: "30000" });
  const v = await valuation(api, id, "2026-11-04");
  const h = await holdings(api, id, "2026-11-04");
  console.log(`[B1-QA] FX-1 valuation=${JSON.stringify({ as_of: v.as_of, nav: v.nav, cash: v.cash, realized_pnl: v.realized_pnl, unrealized_pnl: v.unrealized_pnl })}`);
  console.log(`[B1-QA] FX-1 position=${JSON.stringify(h.positions?.[0])}`);
  expect(num(v.nav)).toBe(104_932_500);
  expect(num(v.cash)).toBe(86_932_500);
  expect(num(v.realized_pnl)).toBe(1_955_000);
  expect(num(v.unrealized_pnl)).toBe(2_977_500);
  expect(num(h.positions[0].cost_basis)).toBe(15_022_500);
});

test("B1 QA · FX-2 cổ tức cổ phiếu DIV: asset_id, nắm giữ, giá vốn, lãi và NAV khớp lời giải tay", async ({ api }) => {
  const id = await createPortfolio(api, "VND", "QA FX2");
  const div = await assetId(api, "DIV", "XSTC");
  await post(api, id, { type: "deposit", trade_date: "2026-11-02", amount: "50000000", currency: "VND" });
  await post(api, id, { type: "buy", trade_date: "2026-11-03", asset_id: div, quantity: "1000", price: "20000" });
  await post(api, id, { type: "stock_dividend", trade_date: "2026-11-04", asset_id: div, quantity: "250" });
  await post(api, id, { type: "sell", trade_date: "2026-11-04", asset_id: div, quantity: "250", price: "22000" });
  const list = (await (await api.request.get(`/api/v1/portfolios/${id}/transactions`)).json()) as {
    items: { type: string; symbol: string | null; exchange_mic?: string | null; exchange?: string | null }[];
  };
  const dividend = list.items.find((item) => item.type === "stock_dividend");
  const v = await valuation(api, id, "2026-11-04");
  const h = await holdings(api, id, "2026-11-04");
  console.log(`[B1-QA] FX-2 dividend=${JSON.stringify(dividend)}`);
  console.log(`[B1-QA] FX-2 valuation=${JSON.stringify({ as_of: v.as_of, nav: v.nav, cash: v.cash, realized_pnl: v.realized_pnl, unrealized_pnl: v.unrealized_pnl })}`);
  console.log(`[B1-QA] FX-2 position=${JSON.stringify(h.positions?.[0])}`);
  expect(dividend, "lịch sử có dòng cổ tức cổ phiếu").toBeTruthy();
  expect(dividend!.symbol).toBe("DIV");
  expect(dividend!.exchange_mic ?? dividend!.exchange).toBe("XSTC");
  expect(num(v.nav)).toBe(57_456_250);
  expect(num(v.cash)).toBe(35_456_250);
  expect(num(v.realized_pnl)).toBe(1_480_250);
  expect(num(v.unrealized_pnl)).toBe(5_976_000);
  expect(num(h.positions[0].quantity)).toBe(1000);
  expect(num(h.positions[0].cost_basis)).toBe(16_024_000);
});

test("B1 QA · FX-3 đổi ngoại tệ: số dư theo đồng tiền, cash_total_base, NAV, lãi giá/FX, missing_fx 11-11", async ({ api }) => {
  const id = await createPortfolio(api, "VND", "QA FX3");
  const xyz = await assetId(api, "XYZ", "XNYS");
  await post(api, id, { type: "deposit", trade_date: "2026-11-02", amount: "254000000", currency: "VND" });
  await post(api, id, { type: "fx_exchange", trade_date: "2026-11-02", fx_from: "VND", fx_to: "USD", amount: "254000000", fx_rate: "25400", fee: "0" });
  await post(api, id, { type: "buy", trade_date: "2026-11-02", asset_id: xyz, quantity: "50", price: "100" });

  const d1 = await valuation(api, id, "2026-11-02");
  const d2 = await valuation(api, id, "2026-11-03");
  const d8 = await valuation(api, id, "2026-11-11");
  console.log(`[B1-QA] FX-3 D1=${JSON.stringify({ as_of: d1.as_of, nav: d1.nav, cash_total_base: d1.cash_total_base })}`);
  console.log(`[B1-QA] FX-3 D2=${JSON.stringify({ as_of: d2.as_of, nav: d2.nav, cash_by_currency: d2.cash_by_currency, cash_total_base: d2.cash_total_base, price_gain: d2.unrealized_price_gain_base, fx_gain: d2.unrealized_fx_gain_base, cash_fx_gain: d2.cash_fx_gain_base })}`);
  console.log(`[B1-QA] FX-3 D8=${JSON.stringify({ as_of: d8.as_of, data_status: d8.data_status, nav: d8.nav, cash_total_base: d8.cash_total_base, missing_fx: d8.missing_fx })}`);

  expect(num(d1.nav)).toBe(254_000_000);
  expect(num(d2.nav)).toBe(271_950_000);
  expect(num(d2.cash_total_base)).toBe(129_500_000);
  const usd = (d2.cash_by_currency as { currency: string; amount: string }[]).find((item) => item.currency === "USD");
  expect(usd, "số dư USD").toBeTruthy();
  expect(num(usd!.amount)).toBe(5000);
  expect(num(d2.unrealized_price_gain_base)).toBe(12_950_000);
  expect(num(d2.unrealized_fx_gain_base)).toBe(2_500_000);
  expect(num(d2.cash_fx_gain_base)).toBe(2_500_000);

  expect(d8.data_status).toBe("missing_fx");
  expect(d8.nav).toBeNull();
  expect(d8.cash_total_base).toBeNull();
  expect(d8.missing_fx).toContainEqual({ base: "USD", quote: "VND", date: "2026-11-11" });
});

test("B1 QA · cùng symbol hai sàn: hai asset_id từ /assets, payload đúng id, lịch sử tách sàn", async ({ api }) => {
  const nyse = await assetId(api, "DUP", "XNYS");
  const nasdaq = await assetId(api, "DUP", "XNAS");
  expect(nyse).not.toBe(nasdaq);
  const id = await createPortfolio(api, "USD", "QA DUP");
  await post(api, id, { type: "deposit", trade_date: "2026-10-14", amount: "1000.00" });
  await post(api, id, { type: "buy", trade_date: "2026-10-14", asset_id: nyse, quantity: "1", price: "100", fee: "0.00" });
  await post(api, id, { type: "buy", trade_date: "2026-10-14", asset_id: nasdaq, quantity: "1", price: "100", fee: "0.00" });
  const list = (await (await api.request.get(`/api/v1/portfolios/${id}/transactions`)).json()) as {
    items: { symbol: string | null; exchange_mic?: string | null; exchange?: string | null; asset_id?: string | null }[];
  };
  const dupRows = list.items.filter((item) => item.symbol === "DUP");
  console.log(`[B1-QA] DUP ids=${JSON.stringify({ nyse, nasdaq })} rows=${JSON.stringify(dupRows)}`);
  expect(dupRows).toHaveLength(2);
  const exchanges = dupRows.map((item) => item.exchange_mic ?? item.exchange).sort();
  expect(exchanges).toEqual(["XNAS", "XNYS"]);
  const ids = dupRows.map((item) => item.asset_id).sort();
  expect(ids).toEqual([nyse, nasdaq].sort());
});
