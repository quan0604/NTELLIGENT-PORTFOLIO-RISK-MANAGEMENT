import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, type BrowserContext, type Page } from "@playwright/test";
import { test } from "./fixtures";
import {
  paperTransactionCount, psql, psqlScript, restorePrices, snapshotPrices, stackConfig, workerOnce,
  type PriceSnapshot, type StackConfig,
} from "./v2-b3-stack";

/**
 * FX-6 trên stack HTTPS thật: ba tài khoản tạo/tham gia nhóm qua UI, đặt lệnh qua UI, worker thật khớp lệnh,
 * rồi đối chiếu trạng thái, phiên, giá, phí/thuế, sổ giao dịch, TWR và xếp hạng với fixture.
 *
 * Điều khiển đồng hồ trong môi trường kiểm thử: lệnh vẫn đi qua API thật (thời điểm thật), sau đó bộ kiểm chỉnh
 * `order_date/order_time` về mốc fixture trước khi chạy worker. Không sửa mã ứng dụng; chỉ dữ liệu stack thử nghiệm.
 *
 * Chạy khi IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT trỏ tới stack; thiếu thì skip.
 */

const fixturePath = resolve(process.cwd(), "..", "docs", "tv3", "v2", "fixtures", "fx6_paper.json");
const answerPath = resolve(process.cwd(), "..", "docs", "tv3", "v2", "fixtures", "answers_v2.json");
const FIX = JSON.parse(readFileSync(fixturePath, "utf8")) as {
  asset: { symbol: string; exchange: string };
  start_cash: string;
  users: Record<string, Array<{ id: string; date: string; time: string; side: string; quantity: string }>>;
};
interface AnswerOrder {
  id: string;
  status: string;
  reason?: string | null;
  fill_session?: string | null;
  fill_price?: string | null;
  fee?: string | null;
  tax?: string | null;
  side?: string;
}

interface AnswerUser {
  twr_display: string;
  mdd_display: string;
  orders: AnswerOrder[];
}

const ANS = (JSON.parse(readFileSync(answerPath, "utf8")) as {
  cases: { "FX-6": { ranking: string[]; filled_counts: Record<string, number>; users: Record<string, AnswerUser> } };
}).cases["FX-6"];

const cfg: StackConfig | null = stackConfig();

function priceScript(): string {
  const rows: Array<[string, number]> = [];
  for (let d = 20; d <= 31; d += 1) rows.push([`2026-10-${d}`, 10000]);
  rows.push(["2026-11-01", 10000]);
  for (const price of [["2026-11-02", 10000], ["2026-11-03", 10100], ["2026-11-04", 10200], ["2026-11-05", 10300], ["2026-11-06", 10400], ["2026-11-09", 10500], ["2026-11-10", 10600], ["2026-11-11", 10700], ["2026-11-12", 10800], ["2026-11-13", 10900]] as Array<[string, number]>) rows.push(price);
  const lines = ["BEGIN;"];
  for (const [day, close] of rows) {
    lines.push(
      `INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency) ` +
      `SELECT id, DATE '${day}', ${close}.00000000, 'fixture', true, 'VND' FROM assets WHERE symbol='${FIX.asset.symbol}' AND exchange='${FIX.asset.exchange}' ` +
      `ON CONFLICT (asset_id, session_date) DO UPDATE SET close=excluded.close, source='fixture', is_simulated=true;`,
    );
  }
  lines.push("COMMIT;");
  return lines.join("\n");
}

function orderUpdates(ids: Map<string, string>): string {
  const values: string[] = [];
  for (const [user, items] of Object.entries(FIX.users)) {
    for (const item of items) {
      const id = ids.get(item.id);
      if (!id) throw new Error(`Thiếu id lệnh ${item.id} (${user}).`);
      values.push(`(${Number(id)}, DATE '${item.date}', TIMESTAMPTZ '${item.date} ${item.time}:00+07')`);
    }
  }
  return `UPDATE paper_orders o SET order_date=v.d, order_time=v.t FROM (VALUES ${values.join(",")}) AS v(id,d,t) WHERE o.id=v.id;`;
}

async function signIn(page: Page, email: string, password: string): Promise<void> {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Chào mừng trở lại" })).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.locator("#v2-auth-password").evaluate((element, value) => {
    const input = element as HTMLInputElement;
    const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (!setValue) throw new Error("Không tìm thấy setter cho ô mật khẩu.");
    setValue.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }, password);
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible({ timeout: 20_000 });
}

async function newUser(context: BrowserContext, origin: string): Promise<{ email: string; password: string }> {
  const email = `b3-fx6-${randomUUID()}@example.com`;
  const password = `Aa1!${randomUUID()}`;
  expect((await context.request.post("/api/v1/auth/register", { data: { email, password }, headers: { Origin: origin } })).status()).toBe(201);
  return { email, password };
}

async function csrfOf(page: Page): Promise<string> {
  const me = await page.request.get("/api/v1/auth/me");
  expect(me.status()).toBe(200);
  return ((await me.json()) as { csrf_token: string }).csrf_token;
}

/** Ảnh chụp giá ABC 20/10–13/11 trước khi FX-6 ghi đè; khôi phục khi xong file. */
let priceSnapshot: PriceSnapshot | null = null;

/**
 * Lý do: provision-b1 chỉ nạp ngày chưa có giá, nên giá FX-6 ở 03/11 và 04/11 chặn giá 25.000/30.000 của B1
 * (đã xác minh trên stack). Khôi phục chỉ đụng dòng trong khoảng FX-6: xóa dòng FX-6 tạo, trả giá gốc cho dòng đã có.
 */
test.afterAll(() => {
  if (cfg && priceSnapshot) restorePrices(cfg, priceSnapshot);
});

test("FX-6 · ba tài khoản, khớp lệnh bằng worker thật và đối chiếu đáp án", async ({ browser, baseURL }) => {
  // Ca gọi nhiều `docker compose exec` (mỗi lần 3–5 s) cộng với UI ba tài khoản; log QA ghi 38–45 s ở mức trần 45 s.
  test.setTimeout(120_000);
  test.skip(!cfg, "Cần IPRM_E2E_PROVISION_VIA=host và IPRM_E2E_COMPOSE_PROJECT cho stack thử nghiệm.");
  const stack = cfg as StackConfig;
  const origin = new URL(baseURL ?? "https://localhost:8443").origin;
  const contexts: BrowserContext[] = [];
  const mk = async () => {
    const context = await browser.newContext({ baseURL: origin, ignoreHTTPSErrors: true });
    contexts.push(context);
    return context;
  };
  try {
    const assetRows = psql(stack, `SELECT id FROM assets WHERE symbol='${FIX.asset.symbol}' AND exchange='${FIX.asset.exchange}' AND is_active`);
    expect(assetRows.length).toBe(1);
    const assetId = assetRows[0];
    priceSnapshot = snapshotPrices(stack, assetId, "2026-10-20", "2026-11-13");
    psqlScript(stack, priceScript());

    const people: Record<string, { page: Page; email: string; password: string; portfolioId?: string }> = {};
    for (const name of ["A", "B", "C", "E"]) {
      const context = await mk();
      const page = await context.newPage();
      const credentials = await newUser(context, origin);
      await signIn(page, credentials.email, credentials.password);
      people[name] = { page, ...credentials };
    }

    // A tạo nhóm qua UI; lưu cặp id nhóm + portfolio_id trong cùng phản hồi.
    const pageA = people.A.page;
    await pageA.goto("/#/nhom-giay");
    await expect(pageA.getByRole("heading", { name: "Nhóm giao dịch giấy" })).toBeVisible();
    await pageA.getByLabel("Tên nhóm").fill(`Lớp FX-6 ${Date.now()}`);
    await pageA.getByLabel("Tiền ban đầu").fill(FIX.start_cash);
    await pageA.getByLabel("Ngày bắt đầu").fill("2026-11-02");
    await pageA.getByLabel("Ngày kết thúc").fill("2026-12-31");
    const creating = pageA.waitForResponse((r) => r.url().endsWith("/paper-groups") && r.request().method() === "POST");
    await pageA.getByRole("button", { name: "Tạo nhóm", exact: true }).click();
    const created = await creating;
    expect(created.status()).toBe(201);
    const group = (await created.json()) as { id: string; join_code: string; portfolio_id: string };
    people.A.portfolioId = group.portfolio_id;
    await expect(pageA.getByText(group.join_code)).toBeVisible();

    // Người ngoài nhóm gọi bảng xếp hạng nhận 404 not_found.
    const outsider = await people.E.page.request.get(`/api/v1/paper-groups/${group.id}/leaderboard`);
    expect(outsider.status()).toBe(404);
    expect(((await outsider.json()) as { error: { code: string } }).error.code).toBe("not_found");

    for (const name of ["B", "C"]) {
      const page = people[name].page;
      await page.goto("/#/nhom-giay");
      await page.getByLabel("Mã tham gia").fill(group.join_code);
      const joining = page.waitForResponse((r) => r.url().endsWith("/paper-groups/join") && r.request().method() === "POST");
      await page.getByRole("button", { name: "Tham gia", exact: true }).click();
      const joined = await joining;
      expect(joined.status()).toBe(200);
      const body = (await joined.json()) as { id: string; portfolio_id: string };
      expect(body.id).toBe(group.id);
      expect(body.portfolio_id).not.toBe(group.portfolio_id);
      people[name].portfolioId = body.portfolio_id;
    }

    // Đặt lệnh qua UI đúng thứ tự fixture; lưu id từ phản hồi POST.
    const orderIds = new Map<string, string>();
    for (const user of ["A", "B", "C"]) {
      const { page, portfolioId } = people[user];
      await page.goto("/#/lenh-giay");
      await expect(page.getByRole("heading", { name: "Lệnh giấy · Mô phỏng" })).toBeVisible();
      const assetSelect = page.getByLabel("Tài sản");
      const option = assetSelect.locator("option").filter({ hasText: `${FIX.asset.symbol} · ${FIX.asset.exchange}` }).first();
      await expect(option).toHaveCount(1);
      await assetSelect.selectOption((await option.getAttribute("value")) ?? assetId);
      for (const item of FIX.users[user]) {
        await page.getByLabel("Loại lệnh").selectOption(item.side);
        await page.getByLabel("Số lượng").fill(item.quantity);
        const placing = page.waitForResponse((r) => r.url().includes(`/portfolios/${portfolioId}/paper-orders`) && r.request().method() === "POST");
        await page.getByRole("button", { name: "Đặt lệnh giấy" }).click();
        const placed = await placing;
        expect(placed.status()).toBe(201);
        const order = (await placed.json()) as { id: string; status: string; reject_reason: string | null };
        orderIds.set(item.id, order.id);
        if (item.id === "B2") {
          expect(order.status).toBe("rejected");
          expect(order.reject_reason).toBe("invalid_lot_size");
        }
      }
      await expect(page.getByText(/Số lượng không đúng quy cách lô \(invalid_lot_size\)/)).toHaveCount(user === "B" ? 1 : 0);
    }

    const before = Object.fromEntries(["A", "B", "C"].map((u) => [u, paperTransactionCount(stack, people[u].portfolioId as string)]));
    expect(before).toEqual({ A: 0, B: 0, C: 0 });

    // Điều khiển thời điểm đặt lệnh theo fixture (chỉ dữ liệu stack thử nghiệm).
    psqlScript(stack, orderUpdates(orderIds));

    // Worker thật: cùng module `app.worker` với dịch vụ worker (đã dừng vòng lặp nền để kiểm soát thời điểm).
    const run1 = workerOnce(stack, "match-paper-orders", "2026-11-13");
    expect(run1.status).toBe("success");
    const after = Object.fromEntries(["A", "B", "C"].map((u) => [u, paperTransactionCount(stack, people[u].portfolioId as string)]));
    expect(after).toEqual(ANS.filled_counts);

    // Đối chiếu từng lệnh qua API và sổ giao dịch (một giao dịch mỗi lệnh khớp; lệnh bị từ chối không thêm dòng).
    for (const user of ["A", "B", "C"]) {
      const pid = people[user].portfolioId as string;
      const listed = (await (await people[user].page.request.get(`/api/v1/portfolios/${pid}/paper-orders`)).json()) as { items: Array<Record<string, unknown>> };
      const byId = new Map(listed.items.map((order) => [String(order.id), order]));
      const expectedFills = ANS.users[user].orders.filter((order) => order.status === "filled");
      const paperRows = psql(stack, `SELECT type, price, fee, tax, trade_date FROM transactions WHERE portfolio_id='${pid}' AND source='paper' AND type IN ('buy','sell') ORDER BY sequence`);
      expect(paperRows.length).toBe(expectedFills.length);
      for (const expected of ANS.users[user].orders) {
        const actual = byId.get(orderIds.get(String(expected.id)) as string);
        expect(actual, `lệnh ${expected.id}`).toBeTruthy();
        if (expected.status === "rejected") {
          expect(actual?.status, expected.id).toBe("rejected");
          expect(actual?.reject_reason, expected.id).toBe(expected.reason);
          expect(actual?.transaction_id, expected.id).toBeNull();
        } else {
          expect(actual?.status, expected.id).toBe("filled");
          expect(actual?.fill_session, expected.id).toBe(expected.fill_session);
          expect(Number(actual?.fill_price), expected.id).toBe(Number(expected.fill_price));
          expect(actual?.transaction_id, expected.id).not.toBeNull();
        }
      }
      const actualFees = paperRows.map((row) => {
        const [type, price, fee, tax, tradeDate] = row.split("|");
        return { type, price: Number(price), fee: Number(fee), tax: Number(tax), trade_date: tradeDate };
      });
      for (const expected of expectedFills) {
        const match = actualFees.find((row) => row.type === expected.side && row.price === Number(expected.fill_price) && row.trade_date === expected.fill_session);
        expect(match, `phí/thuế ${expected.id}`).toBeTruthy();
        expect(match?.fee).toBe(Number(expected.fee));
        expect(match?.tax).toBe(Number(expected.tax));
      }
    }

    // UI hiện trạng thái sau khớp và lý do cạnh lệnh bị từ chối khi khớp (A2 insufficient_cash).
    await pageA.goto("/#/lenh-giay");
    await pageA.getByRole("button", { name: "Cập nhật trạng thái" }).click();
    await expect(pageA.getByText(/Đã khớp/).first()).toBeVisible();
    await expect(pageA.getByText(/Không đủ tiền \(insufficient_cash\)/)).toBeVisible();

    // Bảng xếp hạng UI: chốt đúng ngày fixture, B → C → A, TWR %, MDD, số giao dịch; không có cột nắm giữ.
    await pageA.goto("/#/nhom-giay");
    await expect(pageA.getByRole("heading", { name: "Bảng xếp hạng" })).toBeVisible();
    const boardLoaded = pageA.waitForResponse((r) => r.url().includes(`/paper-groups/${group.id}/leaderboard`) && r.url().includes("as_of=2026-11-13"));
    await pageA.getByLabel("Ngày chốt bảng xếp hạng").fill("2026-11-13");
    expect((await boardLoaded).status()).toBe(200);
    const rows = pageA.locator("tbody tr");
    await expect(rows).toHaveCount(3);
    for (let index = 0; index < ANS.ranking.length; index += 1) {
      const expected = ANS.users[ANS.ranking[index]];
      const cells = rows.nth(index).locator("td");
      expect(await cells.nth(0).innerText()).toBe(String(index + 1));
      expect(await cells.nth(1).innerText()).toBe(ANS.ranking[index]);
      expect(await cells.nth(2).innerText()).toBe(expected.twr_display);
      expect(await cells.nth(3).innerText()).toBe(expected.mdd_display);
      expect(await cells.nth(4).innerText()).toBe(String(ANS.filled_counts[ANS.ranking[index]]));
    }
    await expect(pageA.locator("thead")).not.toContainText("Nắm giữ");

    // Chạy lại cùng as_of không thêm giao dịch.
    const rerun = workerOnce(stack, "match-paper-orders", "2026-11-13");
    expect(rerun.status).toBe("success");
    const again = Object.fromEntries(["A", "B", "C"].map((u) => [u, paperTransactionCount(stack, people[u].portfolioId as string)]));
    expect(again).toEqual(after);

    // Tham gia lặp khi tài khoản có nhiều danh mục: mở đúng danh mục giấy trong cùng nhóm.
    await people.B.page.request.post("/api/v1/portfolios", {
      data: { name: "Danh mục thật của B", base_currency: "VND" },
      headers: { Origin: origin, "X-CSRF-Token": await csrfOf(people.B.page) },
    });
    await people.B.page.goto("/#/nhom-giay");
    await people.B.page.getByLabel("Mã tham gia").fill(group.join_code);
    const againJoin = people.B.page.waitForResponse((r) => r.url().endsWith("/paper-groups/join") && r.request().method() === "POST");
    await people.B.page.getByRole("button", { name: "Tham gia", exact: true }).click();
    expect(((await (await againJoin).json()) as { portfolio_id: string }).portfolio_id).toBe(people.B.portfolioId);
    await people.B.page.getByRole("link", { name: "Đặt lệnh giấy" }).click();
    await expect(people.B.page.getByText("danh mục mô phỏng")).toBeVisible();

    // Người ngoài có con trỏ nhóm cũ: thu hồi thành viên phía máy chủ, UI nhận 404 và hiện thông báo chung.
    const userIds = psql(stack, `SELECT u.id FROM users u JOIN paper_group_members m ON m.user_id=u.id WHERE m.group_id='${group.id}' AND u.email='${people.B.email}'`);
    expect(userIds.length).toBe(1);
    psqlScript(stack, `DELETE FROM paper_group_members WHERE group_id='${group.id}' AND user_id='${userIds[0]}';`);
    await people.B.page.goto("/#/lenh-giay");
    await people.B.page.goto("/#/nhom-giay");
    await expect(people.B.page.getByText("Không tìm thấy nhóm.")).toBeVisible();
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});
