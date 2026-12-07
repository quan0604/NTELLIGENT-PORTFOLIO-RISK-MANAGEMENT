# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: v2-qa-t10-hieu-suat.e2e.ts >> T10 · Hiệu suất Danh mục v2 hiện thiếu giá của phiên mua với TWR —
- Location: e2e\v2-qa-t10-hieu-suat.e2e.ts:70:1

# Error details

```
Error: UI phải nêu đúng cặp thiếu giá AAPL · 2026-10-12

expect(locator).toBeVisible() failed

Locator: getByText('AAPL · 2026-10-12').first()
Expected: visible
Timeout: 5000ms
Error: element(s) not found

Call log:
  - UI phải nêu đúng cặp thiếu giá AAPL · 2026-10-12 getByText('AAPL · 2026-10-12').first() with timeout 5000ms
  - waiting for getByText('AAPL · 2026-10-12').first()

```

```yaml
- link "Chuyển tới nội dung chính":
  - /url: "#v2-main"
- banner:
  - link "IPRM Không gian đầu tư":
    - /url: "#/khung"
    - strong: IPRM
    - text: Không gian đầu tư
  - search:
    - searchbox "Tìm mã nhanh"
  - text: Chọn danh mục
  - combobox "Chọn danh mục":
    - option "Nhóm lớp V2B5 2026 — danh mục giấy"
    - option "Danh mục đa tiền mẫu 2026"
    - option "Danh mục VN mẫu 2026"
    - option "Danh mục so sánh chỉ số mẫu 2026"
    - option "0 Danh mục đầu mxcsu1re"
    - option "R1 T17 mxcsu1re"
    - option "L4 T17 mxcsu5jcb577"
    - option "L4 T07a mxcsuasg06f1"
    - option "L4 T07b mxcsubjh8709"
    - option "L4 rút mxcsucw391c4"
    - option "L4 trống mxcsucx002c6"
    - option "L4 trang mxcsucxo9552"
    - option "0 Danh mục đầu mxcunvrj"
    - option "R1 T17 mxcunvrj"
    - option "L4 T17 mxcunz04e8c3"
    - option "L4 T07a mxcuo0054f66"
    - option "L4 T07b mxcuo0h5ca3e"
    - option "L4 rút mxcuo133ea4f"
    - option "L4 trống mxcuo13wfa94"
    - option "L4 trang mxcuo14i1305"
    - option "T10 v2 mxcuzddh"
    - option "T10 v2 mxcuzxci" [selected]
  - text: Chọn danh mục để xem số liệu ở mọi mục.
  - button "Thông báo, chưa có thông báo mới"
  - group: Chủ đề
  - button "Tài khoản"
  - button "Đăng xuất"
- complementary "Menu":
  - button "Thu gọn menu" [expanded]
  - navigation "Điều hướng chính":
    - link "Khung và trạng thái":
      - /url: "#/khung?p=f4e6c472-70a2-493c-9829-caaa4ef76808"
    - link "Danh mục":
      - /url: "#/danh-muc?p=f4e6c472-70a2-493c-9829-caaa4ef76808"
    - link "Giao dịch":
      - /url: "#/giao-dich?p=f4e6c472-70a2-493c-9829-caaa4ef76808"
    - link "Rủi ro":
      - /url: "#/rui-ro?p=f4e6c472-70a2-493c-9829-caaa4ef76808"
    - link "Hồ sơ rủi ro":
      - /url: "#/ho-so-rui-ro?p=f4e6c472-70a2-493c-9829-caaa4ef76808"
    - link "Quản trị":
      - /url: "#/quan-tri?p=f4e6c472-70a2-493c-9829-caaa4ef76808"
- main:
  - paragraph: Danh mục · USD
  - heading "T10 v2 mxcuzxci" [level=1]
  - paragraph: Chưa có mô tả.
  - paragraph: 2 giao dịch
  - group "Kỳ hiệu suất":
    - button "Ngày"
    - button "1 tháng"
    - button "3 tháng"
    - button "6 tháng"
    - button "Từ đầu năm"
    - button "1 năm"
    - button "Tất cả" [pressed]
  - link "Xem rủi ro":
    - /url: "#/rui-ro?p=f4e6c472-70a2-493c-9829-caaa4ef76808&period=ALL"
  - text: Ngày chốt
  - textbox "Ngày chốt"
  - text: Lịch định giá và hiệu suất
  - combobox "Lịch định giá và hiệu suất":
    - option "Lịch hợp nhất" [selected]
    - option "Theo sàn chính"
  - button "Áp dụng"
  - region "Tổng quan":
    - heading "Tổng quan" [level=2]
    - term: Chốt phiên
    - definition:
      - time: 2026-10-23
    - term: Nguồn giá định giá
    - definition: Bộ dữ liệu mẫu
    - term: Ngày giá mới nhất
    - definition: 2026-10-23
    - term: Phiên kỳ vọng
    - definition: 2026-12-04
    - status: Kho giá mới có đến 2026-10-23. Phiên kỳ vọng là 2026-12-04.
    - paragraph: Giá trị tài sản ròng (NAV)
    - text: 1.018,00 USD
    - paragraph: Tiền mặt
    - text: 498,00 USD
    - paragraph: Lãi/lỗ đã thực hiện
    - text: 0,00 USD
    - paragraph: Lãi/lỗ chưa thực hiện
    - text: +18,00 USD
  - region "Hiệu suất":
    - heading "Hiệu suất" [level=2]
    - paragraph: "Kỳ 2026-10-12 – 2026-10-23 · Nguồn giá: Bộ dữ liệu mẫu"
    - paragraph: Lợi suất theo thời gian (TWR)
    - text: — Thiếu giá đóng cửa để tính kết quả.
    - paragraph: Nạp/rút ròng
    - text: +1.000,00 USD
    - paragraph: NAV đầu kỳ
    - text: 0,00 USD
    - table "NAV và lợi suất theo ngày trong kỳ":
      - caption: NAV và lợi suất theo ngày trong kỳ
      - rowgroup:
        - row "Ngày NAV Lợi suất ngày":
          - columnheader "Ngày"
          - columnheader "NAV"
          - columnheader "Lợi suất ngày"
      - rowgroup:
        - 'row "2026-10-12 Thiếu dữ liệu: Thiếu giá Thiếu giá Thiếu dữ liệu: Thiếu giá hoặc NAV đầu kỳ Thiếu giá hoặc NAV đầu kỳ"':
          - rowheader "2026-10-12"
          - 'cell "Thiếu dữ liệu: Thiếu giá Thiếu giá"': — Thiếu giá
          - 'cell "Thiếu dữ liệu: Thiếu giá hoặc NAV đầu kỳ Thiếu giá hoặc NAV đầu kỳ"': — Thiếu giá hoặc NAV đầu kỳ
        - 'row "2026-10-13 998,00 USD Thiếu dữ liệu: Thiếu giá hoặc NAV đầu kỳ Thiếu giá hoặc NAV đầu kỳ"':
          - rowheader "2026-10-13"
          - cell "998,00 USD"
          - 'cell "Thiếu dữ liệu: Thiếu giá hoặc NAV đầu kỳ Thiếu giá hoặc NAV đầu kỳ"': — Thiếu giá hoặc NAV đầu kỳ
        - row "2026-10-14 1.008,00 USD +1,00 %":
          - rowheader "2026-10-14"
          - cell "1.008,00 USD"
          - cell "+1,00 %"
        - row "2026-10-15 1.003,00 USD -0,50 %":
          - rowheader "2026-10-15"
          - cell "1.003,00 USD"
          - cell "-0,50 %"
        - row "2026-10-16 1.013,00 USD +1,00 %":
          - rowheader "2026-10-16"
          - cell "1.013,00 USD"
          - cell "+1,00 %"
        - row "2026-10-19 1.018,00 USD +0,49 %":
          - rowheader "2026-10-19"
          - cell "1.018,00 USD"
          - cell "+0,49 %"
        - row "2026-10-20 1.018,00 USD 0,00 %":
          - rowheader "2026-10-20"
          - cell "1.018,00 USD"
          - cell "0,00 %"
        - row "2026-10-21 1.018,00 USD 0,00 %":
          - rowheader "2026-10-21"
          - cell "1.018,00 USD"
          - cell "0,00 %"
        - row "2026-10-22 1.018,00 USD 0,00 %":
          - rowheader "2026-10-22"
          - cell "1.018,00 USD"
          - cell "0,00 %"
        - row "2026-10-23 1.018,00 USD 0,00 %":
          - rowheader "2026-10-23"
          - cell "1.018,00 USD"
          - cell "0,00 %"
  - region "Phân bổ":
    - heading "Phân bổ" [level=2]
    - group "Chiều phân bổ":
      - button "Mã" [pressed]
      - button "Loại"
      - button "Ngành"
      - button "Sàn"
      - button "Tiền tệ"
    - paragraph: Theo mã · tại 2026-10-23
    - table "Giá trị và tỷ trọng theo mã":
      - caption: Giá trị và tỷ trọng theo mã
      - rowgroup:
        - row "Mã Giá trị Tỷ trọng":
          - columnheader "Mã"
          - columnheader "Giá trị"
          - columnheader "Tỷ trọng"
      - rowgroup:
        - row "AAPL 520,00 USD 51,08 %":
          - rowheader "AAPL"
          - cell "520,00 USD"
          - cell "51,08 %"
        - row "Tiền mặt 498,00 USD 48,92 %":
          - rowheader "Tiền mặt"
          - cell "498,00 USD"
          - cell "48,92 %"
  - region "Nắm giữ":
    - heading "Nắm giữ" [level=2]
    - paragraph: Tại ngày chốt 2026-10-23
    - paragraph: Tiền mặt
    - text: 498,00 USD
    - paragraph: Lãi/lỗ đã thực hiện
    - text: 0,00 USD
    - table "Vị thế đang nắm giữ":
      - caption: Vị thế đang nắm giữ
      - rowgroup:
        - row "Mã Số lượng Giá vốn bình quân Chi phí gốc Lãi/lỗ đã thực hiện":
          - columnheader "Mã"
          - columnheader "Số lượng"
          - columnheader "Giá vốn bình quân"
          - columnheader "Chi phí gốc"
          - columnheader "Lãi/lỗ đã thực hiện"
      - rowgroup:
        - row "AAPL 5,00 100,40 USD 502,00 USD 0,00 USD":
          - rowheader "AAPL"
          - cell "5,00"
          - cell "100,40 USD"
          - cell "502,00 USD"
          - cell "0,00 USD"
  - group: Tạo danh mục mới
```

# Test source

```ts
  42  |   const reply = await page.request.get("/api/v1/auth/me");
  43  |   expect(reply.ok()).toBe(true);
  44  |   return ((await reply.json()) as { csrf_token: string }).csrf_token;
  45  | }
  46  | 
  47  | function writeHeaders(token: string): Record<string, string> {
  48  |   return { "X-CSRF-Token": token, "Idempotency-Key": randomUUID(), Origin: origin };
  49  | }
  50  | 
  51  | async function createUsdPortfolio(page: Page, name: string): Promise<string> {
  52  |   const reply = await page.request.post("/api/v1/portfolios", {
  53  |     headers: writeHeaders(await csrf(page)),
  54  |     data: { name, base_currency: "USD" },
  55  |   });
  56  |   expect(reply.status(), `tạo danh mục ${name}: ${await reply.text()}`).toBe(201);
  57  |   const body = (await reply.json()) as { id: string; base_currency: string };
  58  |   expect(body.base_currency).toBe("USD");
  59  |   return body.id;
  60  | }
  61  | 
  62  | async function seedTrade(page: Page, portfolioId: string, trade: Record<string, string>): Promise<void> {
  63  |   const reply = await page.request.post(`/api/v1/portfolios/${portfolioId}/transactions`, {
  64  |     headers: writeHeaders(await csrf(page)),
  65  |     data: trade,
  66  |   });
  67  |   expect(reply.status(), `ghi ${trade.type}: ${await reply.text()}`).toBe(201);
  68  | }
  69  | 
  70  | test("T10 · Hiệu suất Danh mục v2 hiện thiếu giá của phiên mua với TWR —", async ({ appPage: page }) => {
  71  |   const portfolioId = await createUsdPortfolio(page, `T10 v2 ${Date.now().toString(36)}`);
  72  |   // Fixture v1 T10: nạp và mua vào phiên XNYS mở cửa nhưng chưa có close trong gói giá.
  73  |   await seedTrade(page, portfolioId, { type: "deposit", trade_date: seed.unpricedSession, amount: seed.deposit });
  74  |   await seedTrade(page, portfolioId, {
  75  |     type: "buy", trade_date: seed.unpricedSession, symbol: seed.symbol,
  76  |     quantity: seed.buyQuantity, price: seed.buyPrice, fee: seed.buyFee,
  77  |   });
  78  | 
  79  |   // Mở màn Danh mục v2 và lấy as_of từ chính phản hồi định giá của lần tải đầu.
  80  |   const firstValuation = page.waitForResponse((response) =>
  81  |     new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/valuation` &&
  82  |     response.request().method() === "GET",
  83  |   );
  84  |   await page.goto(`/#/danh-muc?p=${portfolioId}`);
  85  |   await expect(page.getByRole("heading", { name: "Hiệu suất", exact: true })).toBeVisible({ timeout: 20_000 });
  86  |   const valuationBody = (await (await firstValuation).json()) as { as_of: string };
  87  |   const asOf = valuationBody.as_of;
  88  | 
  89  |   // Chọn kỳ Tất cả; bắt đúng cặp request định giá + hiệu suất phát sinh từ thao tác này.
  90  |   const secondValuation = page.waitForResponse((response) =>
  91  |     new URL(response.url()).pathname === `/api/v1/portfolios/${portfolioId}/valuation` &&
  92  |     response.request().method() === "GET",
  93  |   );
  94  |   const performanceReply = page.waitForResponse((response) => {
  95  |     const url = new URL(response.url());
  96  |     return url.pathname === `/api/v1/portfolios/${portfolioId}/performance` &&
  97  |       url.searchParams.get("period") === "ALL" &&
  98  |       response.request().method() === "GET";
  99  |   });
  100 |   await page.getByRole("group", { name: "Kỳ hiệu suất" }).getByRole("button", { name: "Tất cả", exact: true }).click();
  101 |   const valuationAfter = (await (await secondValuation).json()) as { as_of: string };
  102 |   const performanceResponse = await performanceReply;
  103 |   const performanceRequestUrl = new URL(performanceResponse.request().url());
  104 |   const performance = (await performanceResponse.json()) as {
  105 |     portfolio_id: string;
  106 |     as_of: string;
  107 |     twr: { value: string | null; reason?: string };
  108 |     missing_prices: { symbol: string; date: string }[];
  109 |     period: { type: string };
  110 |   };
  111 | 
  112 |   console.log(`[T10] valuation.as_of=${asOf} (lần sau: ${valuationAfter.as_of})`);
  113 |   console.log(`[T10] request=${performanceRequestUrl.pathname}${performanceRequestUrl.search}`);
  114 |   console.log(`[T10] response=${JSON.stringify(performance)}`);
  115 | 
  116 |   // 1) Request hiệu suất đúng danh mục, period=ALL, as_of lấy từ phản hồi định giá.
  117 |   expect(performanceRequestUrl.pathname, "đúng danh mục").toBe(`/api/v1/portfolios/${portfolioId}/performance`);
  118 |   expect(performanceRequestUrl.searchParams.get("period")).toBe("ALL");
  119 |   expect(performanceRequestUrl.searchParams.get("as_of"), "as_of lấy từ định giá").toBe(valuationAfter.as_of);
  120 |   expect(performance.as_of).toBe(valuationAfter.as_of);
  121 |   expect(performance.portfolio_id).toBe(portfolioId);
  122 |   expect(performance.period.type).toBe("ALL");
  123 | 
  124 |   // 2) Phản hồi đúng hợp đồng thiếu giá.
  125 |   expect(performance.twr).toMatchObject({ value: null, reason: "missing_prices" });
  126 |   expect(performance.missing_prices).toContainEqual({ symbol: seed.symbol, date: seed.unpricedSession });
  127 | 
  128 |   // 3) UI phần Hiệu suất: chờ đúng dữ liệu kỳ ALL đã render, rồi kiểm TWR — và thông báo cặp thiếu giá.
  129 |   const performanceSection = page.getByRole("region", { name: "Hiệu suất" });
  130 |   const periodStart = (performance as unknown as { period: { start: string } }).period.start;
  131 |   const periodEnd = (performance as unknown as { period: { end: string } }).period.end;
  132 |   await expect(performanceSection).toContainText(`Kỳ ${periodStart} – ${periodEnd}`, { timeout: 15_000 });
  133 |   const twrCard = performanceSection.locator(".v2-metric-card").filter({ hasText: "Lợi suất theo thời gian (TWR)" });
  134 |   await expect(twrCard).toContainText("—");
  135 |   const pair = `${seed.symbol} · ${seed.unpricedSession}`;
  136 |   const pairMatches = page.getByText(pair, { exact: false });
  137 |   const pairCount = await pairMatches.count();
  138 |   const notices = await page.getByRole("status").allInnerTexts();
  139 |   console.log(`[T10] UI: số khớp "${pair}" = ${pairCount}; role=status = ${JSON.stringify(notices)}`);
  140 |   console.log(`[T10] UI TWR: ${await twrCard.innerText()}`);
  141 |   console.log(`[T10] UI phần Hiệu suất: ${await performanceSection.innerText()}`);
> 142 |   await expect(pairMatches.first(), `UI phải nêu đúng cặp thiếu giá ${pair}`).toBeVisible();
      |                                                                               ^ Error: UI phải nêu đúng cặp thiếu giá AAPL · 2026-10-12
  143 | });
  144 | 
```