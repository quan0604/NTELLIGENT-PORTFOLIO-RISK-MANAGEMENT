import { expect } from "@playwright/test";
import type { Holdings, Transaction, TransactionList } from "../src/api/types";
import type { Allocation, Performance, Valuation } from "../src/features/dashboard/dashboard-data";
import {
  apiResponse, attachSafeScreenshot, captureCase, createPortfolio, createUsdPortfolio, fillTrade, json, newYorkToday,
  paceApiBucket, saveTrade, seed, test, trackBrowserErrors,
} from "./fixtures";

const deposit = { type: "deposit", date: seed.depositDate, amount: seed.deposit } as const;
const buy = {
  type: "buy", date: seed.buyDate, quantity: seed.buyQuantity, price: seed.buyPrice, fee: seed.buyFee,
} as const;
const sell = {
  type: "sell", date: seed.sellDate, quantity: seed.sellQuantity, price: seed.sellPrice, fee: seed.sellFee,
} as const;

test.afterEach(async ({ page }, testInfo) => {
  await captureCase(page, testInfo);
  await paceApiBucket(10_000);
});

test("T17-13a/d/e · tạo danh mục, nạp, mua, Dashboard rồi bán", async ({ investor: page }, testInfo) => {
  const errors = trackBrowserErrors(page);
  const path = await createUsdPortfolio(page, "T16 luồng giao dịch");
  await saveTrade(page, deposit);
  await saveTrade(page, buy);

  const positions = page.locator(".holdings-table");
  await expect(page.locator(".transaction-summary-grid")).toContainText("498,00 USD");
  await expect(positions.getByRole("row", { name: /AAPL/ })).toContainText("100,40 USD");
  await expect(page.locator(".history-table tbody tr")).toHaveCount(2);

  // The demo-flow numbers refer to Oct 15; the Dashboard uses the latest seeded close (Oct 19).
  const demoValuation = await page.request.get(`/api/v1${path}/valuation?as_of=${seed.demoAsOf}`);
  expect(demoValuation.ok()).toBe(true);
  expect(await demoValuation.json()).toMatchObject({ as_of: seed.demoAsOf, cash: "498.00", nav: "1003.00" });
  const demoPerformance = await page.request.get(`/api/v1${path}/performance?period=ALL&as_of=${seed.demoAsOf}`);
  expect(demoPerformance.ok()).toBe(true);
  expect(await demoPerformance.json()).toMatchObject({ as_of: seed.demoAsOf, twr: { value: "0.30", unit: "percent" } });
  const demoAllocation = await page.request.get(`/api/v1${path}/allocation?dimension=symbol&as_of=${seed.demoAsOf}`);
  expect(demoAllocation.ok()).toBe(true);
  expect(await demoAllocation.json()).toMatchObject({
    as_of: seed.demoAsOf,
    items: [{ key: seed.symbol, weight: { value: "50.35" } }],
    cash: { weight: { value: "49.65" } },
  });

  const valuationReply = apiResponse(page, `${path}/valuation`);
  void valuationReply.catch(() => undefined);
  await page.getByRole("button", { name: "Xem Dashboard" }).click();
  await expect(page).toHaveURL(`${path}/dashboard`);
  await expect(page.getByRole("heading", { name: "Hiệu suất danh mục" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Kỳ hiệu suất" })).toBeVisible();
  await expect(page.getByText("Số liệu mẫu không lấy từ sổ giao dịch của danh mục này."),
    "Dashboard phải lấy số liệu từ API của danh mục đang kiểm").toHaveCount(0);
  const valuation = await json<Valuation>(await valuationReply);
  expect(valuation.as_of <= newYorkToday(), "ngày chốt mặc định không vượt hôm nay theo giờ New York").toBe(true);
  expect(valuation).toMatchObject({ as_of: seed.latestPricedSession, cash: "498.00", nav: "1018.00" });

  const performanceReply = apiResponse(page, `${path}/performance`, "GET", {
    period: "ALL", as_of: valuation.as_of,
  });
  const allocationReply = apiResponse(page, `${path}/allocation`, "GET", {
    dimension: "symbol", as_of: valuation.as_of,
  });
  await page.getByRole("group", { name: "Kỳ hiệu suất" }).getByRole("button", { name: "Tất cả", exact: true }).click();
  const performance = await json<Performance>(await performanceReply);
  const allocation = await json<Allocation>(await allocationReply);

  expect(performance).toMatchObject({ as_of: valuation.as_of, twr: { value: "1.80", unit: "percent" } });
  expect(allocation).toMatchObject({
    as_of: valuation.as_of,
    items: [{ key: seed.symbol, weight: { value: "51.08" } }],
    cash: { weight: { value: "48.92" } },
  });
  await expect(page.locator(".dashboard-snapshot time")).toHaveText(valuation.as_of);
  await expect(page.locator(".dashboard-nav-card strong")).toHaveText("1.018,00 USD");
  await expect(page.getByLabel("TWR cả kỳ")).toContainText("+1,80%");
  const weights = page.getByRole("list", { name: "Giá trị và tỷ trọng phân bổ" });
  await expect(weights.getByRole("listitem").filter({ hasText: seed.symbol })).toContainText("51,08%");
  await expect(weights.getByRole("listitem").filter({ hasText: "Tiền mặt" })).toContainText("48,92%");

  const dimensions = page.getByRole("group", { name: "Nhóm phân bổ" });
  // Fixture demo giữ mã sàn NASDAQ trong danh mục tài sản. UI giữ khóa API để phân biệt các nhóm.
  for (const [name, dimension, key] of [["Sàn", "exchange", "NASDAQ"], ["Tiền tệ", "currency", "USD"]]) {
    const reply = apiResponse(page, `${path}/allocation`, "GET", { dimension, as_of: valuation.as_of });
    void reply.catch(() => undefined);
    const button = dimensions.getByRole("button", { name, exact: true });
    await button.click();
    const grouped = await json<Allocation>(await reply);
    expect(grouped).toMatchObject({
      dimension, currency: "USD",
      items: [{ key, value: "520.00", weight: { value: "51.08" } }],
      cash: { value: "498.00", weight: { value: "48.92" } },
    });
    expect(grouped.items.reduce((total, item) => total + Number(item.weight.value), Number(grouped.cash.weight.value)))
      .toBeCloseTo(100, 2);
    await expect(button).toHaveAttribute("aria-pressed", "true");
    await expect(weights.getByRole("listitem").filter({ has: page.getByText(key, { exact: true }) }))
      .toContainText("520,00 USD");
    await expect(weights.getByRole("listitem").filter({ hasText: "Tiền mặt" })).toContainText("498,00 USD");
  }

  expect((await page.reload())?.status()).toBe(200);
  await expect(page).toHaveURL(`${path}/dashboard`);
  await expect(page.locator(".dashboard-nav-card strong")).toHaveText("1.018,00 USD");
  await attachSafeScreenshot(page, testInfo, "dashboard-https");

  await page.getByRole("button", { name: /Chi tiết danh mục/ }).click();
  await saveTrade(page, sell);
  const holdingsReply = await page.request.get(`/api/v1${path}/holdings?as_of=${seed.latestSeedDate}`);
  expect(holdingsReply.ok()).toBe(true);
  const holdings = await holdingsReply.json() as Holdings;
  expect(holdings).toMatchObject({ cash: "737.00", realized_pnl: "38.20" });
  expect(Number(holdings.positions[0]?.quantity)).toBe(3);
  await expect(page.locator(".transaction-summary-grid")).toContainText("737,00 USD");
  await expect(page.locator(".transaction-summary-grid")).toContainText("+38,20 USD");
  await expect(positions.getByRole("row", { name: /AAPL/ }).getByRole("cell").first()).toHaveText(/^3(?:,0+)? cổ phần$/);
  await expect(page.locator(".history-table tbody tr")).toHaveCount(3);
  expect(errors).toEqual([]);
});

test("T07 · mất phản hồi sau khi API ghi và gửi lại cùng yêu cầu", async ({ investor: page }) => {
  const path = await createPortfolio(page, "T16 kiểm tra gửi lại");
  await fillTrade(page, deposit);
  const transactionUrl = `**/api/v1${path}/transactions`;
  let sent: { key: string | undefined; payload: string | null; id: string } | undefined;
  let repeatedSameRequest = false;

  await page.route(transactionUrl, async (route) => {
    const request = route.request();
    if (request.method() !== "POST") {
      await route.continue();
      return;
    }

    const response = await route.fetch({ maxRetries: 0, maxRedirects: 0 });
    const key = request.headers()["idempotency-key"];
    const payload = request.postData();
    if (!sent && response.status() === 201) {
      const transaction = await response.json() as Transaction;
      sent = { key, payload, id: transaction.id };
      await route.abort("connectionreset");
      return;
    }

    repeatedSameRequest = Boolean(sent?.key && sent.key === key && sent.payload === payload);
    await route.fulfill({ response });
  });

  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Chưa xác nhận được kết quả");
  await expect(page.getByRole("button", { name: "Tải lại sổ trước khi gửi lại", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Tải lại lịch sử và số dư trước khi gửi lại", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Sổ đã được tải lại");
  await expect(page.locator(".history-table tbody tr")).toHaveCount(1);
  await page.getByRole("checkbox", { name: /Tôi đã rà lịch sử vừa tải lại/ }).check();

  const replayReply = apiResponse(page, `${path}/transactions`, "POST");
  await page.getByRole("button", { name: "Gửi lại cùng yêu cầu", exact: true }).click();
  const replay = await replayReply;
  expect(replay.status()).toBe(201);
  expect(await replay.headerValue("Idempotent-Replayed")).toBe("true");
  expect((await json<Transaction>(replay)).id).toBe(sent?.id);
  expect(repeatedSameRequest).toBe(true);
  await expect(page.getByRole("status").filter({ hasText: "không tạo dòng trùng" })).toBeVisible();
  await expect(page.locator(".history-table tbody tr")).toHaveCount(1);
  const historyReply = await page.request.get(`/api/v1${path}/transactions`);
  expect(historyReply.ok()).toBe(true);
  const history = await historyReply.json() as TransactionList;
  expect(history.total).toBe(1);
  expect(history.items[0]?.id).toBe(sent?.id);
});

test("T07 · danh mục trống, form lỗi và mua ngoài phiên", async ({ investor: page }) => {
  await expect(page.getByRole("heading", { name: "Bạn chưa có danh mục" })).toBeVisible();
  await page.getByRole("button", { name: "＋ Tạo danh mục", exact: true }).click();
  await page.getByRole("button", { name: "Tạo danh mục", exact: true }).click();
  const name = page.locator("#portfolio-name");
  await expect(name).toHaveAttribute("aria-invalid", "true");
  await expect(name).toBeFocused();
  await page.getByRole("button", { name: "Hủy", exact: true }).click();

  const path = await createPortfolio(page, "T16 dữ liệu trống và lỗi nhập");
  const transactionArea = page.getByRole("region", { name: "Giao dịch và nắm giữ" });
  await expect(transactionArea.getByText("Danh mục chưa có giao dịch", { exact: true })).toBeVisible();
  await expect(page.getByText("Chưa có cổ phần đang nắm giữ", { exact: true })).toBeVisible();
  await fillTrade(page, { ...deposit, amount: "" });
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  const amount = page.locator("#transaction-amount");
  await expect(amount).toHaveAttribute("aria-invalid", "true");
  await expect(amount).toBeFocused();
  await page.getByRole("button", { name: "Hủy", exact: true }).click();

  await saveTrade(page, deposit);
  await fillTrade(page, { ...buy, date: seed.nonTradingDay });
  const rejectedTrade = apiResponse(page, `${path}/transactions`, "POST");
  await page.getByRole("button", { name: "Lưu giao dịch", exact: true }).click();
  const response = await rejectedTrade;
  expect(response.status()).toBe(422);
  expect(await response.json()).toMatchObject({
    error: { code: "validation_error", details: [{ field: "trade_date", code: "non_trading_session" }] },
  });
  await expect(page.getByRole("alert")).toContainText("Không lưu được giao dịch");
  await expect(page.locator("#transaction-date")).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator(".history-table tbody tr")).toHaveCount(1);
});

test("T10 · Dashboard hiển thị vị thế có phiên thiếu giá", async ({ investor: page }) => {
  const path = await createUsdPortfolio(page, "T16 phiên thiếu giá");
  // XNYS was open on Oct 12, but the packaged fixture has closes only from Oct 13 onward.
  await saveTrade(page, { ...deposit, date: seed.unpricedSession });
  await saveTrade(page, { ...buy, date: seed.unpricedSession });
  // Bắt phản hồi valuation trước khi bấm để biết ngày chốt API thực sự dùng cho Dashboard.
  const valuationReply = apiResponse(page, `${path}/valuation`);
  await page.getByRole("button", { name: "Xem Dashboard" }).click();
  const valuation = await json<Valuation>(await valuationReply);
  expect(valuation.as_of <= newYorkToday(), "ngày chốt mặc định không vượt hôm nay theo giờ New York").toBe(true);
  expect(valuation.as_of <= seed.latestPricedSession, "dữ liệu fixture mới nhất không vượt ngày chốt mặc định").toBe(true);
  expect(valuation.as_of, "fixture này có phiên XNYS seed ngày 23/10/2026").toBe(seed.latestPricedSession);
  await expect(page.getByRole("group", { name: "Kỳ hiệu suất" })).toBeVisible();
  await expect(page.getByText("Số liệu mẫu không lấy từ sổ giao dịch của danh mục này."),
    "Dashboard phải lấy số liệu từ API của danh mục đang kiểm").toHaveCount(0);
  // Chờ đúng request performance với as_of lấy từ phản hồi valuation ở trên, không dùng ngày cứng.
  const performanceReply = apiResponse(page, `${path}/performance`, "GET", {
    period: "ALL", as_of: valuation.as_of,
  });
  await page.getByRole("group", { name: "Kỳ hiệu suất" }).getByRole("button", { name: "Tất cả", exact: true }).click();
  const performance = await json<Performance>(await performanceReply);
  expect(performance.twr).toMatchObject({ value: null, reason: "missing_prices" });
  expect(performance.missing_prices).toContainEqual({ symbol: seed.symbol, date: seed.unpricedSession });
  await expect(page.getByLabel("TWR cả kỳ")).toContainText("—");
  const notice = page.getByRole("status").filter({ hasText: "Giá thiếu trong kỳ hiệu suất" });
  await expect(notice).toContainText(`${seed.symbol} · ${seed.unpricedSession}`);
});
