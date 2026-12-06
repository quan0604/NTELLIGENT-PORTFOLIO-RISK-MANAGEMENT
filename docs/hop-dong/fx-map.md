# Ánh xạ FX-1…FX-7, T22-IMP-10 và T24-IMP-5 · T23-IMP-7

**Nguồn đã ghim:**
- T22-IMP-10: `92a3218776955553d184f27285340451e28d38f9` (`docs/tv1/v2/ma-tran-truong-ui-api.md` và bộ ca).
- T24-IMP-5: `86d91ded1c52284bed045ec0f67e831124d7627a` (`docs/tv3/v2/`); T24-IMP-4 `1117aa6` giữ làm mốc QAC-2.
- T23-IMP-6: SHA bàn giao ở `BAN-GIAO-T23-IMP-6.md`.
- Bảng ánh xạ chi tiết: `fx-examples-map.md`.

## 1. FX-1…FX-7

| Fixture | Ca | Endpoint / trường hợp đồng | Trường chính / số T24 |
|---|---|---|---|
| **FX-1** | Mua/bán cổ phiếu VN có phí, thuế | `createTransaction`, `Transaction`, `Holdings` | `type`, `quantity`, `price`, `fee`, `tax`, `currency`, `average_cost`, `realized_pnl`, `cash`; cash 86.932.500, realized 1.955.000, NAV 104.932.500 |
| **FX-2** | Cổ tức bằng cổ phiếu | `createTransaction` (`type=stock_dividend`), `Holdings` | `type`, `symbol`, `quantity`, `price`, `currency`; qty 1.000, basis 16.024.000, realized 1.480.250 |
| **FX-3** | Danh mục VND có mã Mỹ; tách lãi giá/FX | `getValuation`, `getPerformance`, `getHoldings`, `getFxRates` | `base_currency`, `cash_by_currency`, `cash_total_base`, `fx_rate`, `market_value_base`, `unrealized_price_gain_base`, `unrealized_fx_gain_base`, `missing_fx`; NAV D2 271.950.000, TWR 7,07%, D8 missing_fx. `calendar=union|primary`; `primary_exchange`; `carry_forward`; `missing_prices[].reason`; 422 `primary_exchange_required` |
| **FX-4** | Sao kê 30 dòng, 5 lỗi | `uploadImport`, `commitImport`, `ImportBatch` | `rows_total=30`, `rows_ok=25`, `rows_error=5`, `errors[]`, `sample[]`, reimport 0 |
| **FX-5** | So chỉ số: beta, TE, IR; ca phẳng; dưới 20 cặp | `getBenchmarkAnalytics` | `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return`, `status`, `reason`, `observations`, `twr_portfolio`, `twr_benchmark`, `series`; beta 1,20000000, TE 0,03549648, IR 0,14198591 |
| **FX-6** | Lớp giao dịch giấy 3 người | `createPaperGroup`, `joinPaperGroup`, `createPaperOrder`, `getPaperLeaderboard` | `leaderboard.items[].rank/display_name/twr/mdd/trades`; B → C → A; A2 insufficient_cash, B2 invalid_lot_size |
| **FX-7** | Cảnh báo bằng/dưới/trên ngưỡng, chống lặp | `createAlertRule`, `adminEvaluateAlerts`, `listAlertEvents`, `listNotifications` | `kind`, `threshold`, `window_days`, `channels`, `enabled`, `cooldown_hours`, `fired_at`, `value`, `delivery`; W-OVER lặp bị cooldown |

## 2. Tiền mặt / thiếu FX (T22-IMP-5)

- `holdings.cash` giữ **chuỗi Decimal** cho client v1. Với danh mục một tiền tệ, đây là số dư; với đa tiền tệ, đây là trường kế thừa **không phải tổng quy đổi** — tổng là `cash_total_base`.
- Thiếu FX: giữ `cash_by_currency[].amount`; `amount_base=null`; `cash_total_base=null`; `data_status=missing_fx`; `missing_fx[]` có `base/quote/date`.
- Số dư thực bằng 0: `cash="0.00"`, `cash_total_base="0.00"`, `data_status=ok`; không dùng null.
- Ba ca T22-IMP-5: thiếu FX đúng → PASS; số dư 0 → PASS; thiếu FX trả sai tổng (`0.00`) → bị bắt. Bằng chứng `t22-cases.txt`.

## 2b. F-03 · Định dạng VND và bảng ví dụ

- VND: chuỗi Decimal **0 chữ số thập phân**, kể cả `"0"`; USD: 2 chữ số; `null` khi thiếu FX.
- Schema dùng `MoneyV2`/`MoneyV2OrNull` cho các trường tiền cơ sở; checker `kiem_tra_mau.py` kiểm động theo `currency`/`base_currency`.
- Ca dương/âm: VND 2 lẻ bị bắt; USD thiếu 2 lẻ bị bắt; số dư 0 `"0.00"` khác tổng thiếu FX `null`.
- Bảng `fixture/case → operationId → JSON Path → giá trị/đơn vị/trạng thái` ở `fx-examples-map.md`, ghi rõ nguồn T24 hay minh họa.
- MIC/board VN: `Asset.board` (`HSX`/`HNX`/`UPCoM`), ví dụ `XSTC/HSX/100`.

## 3. AI, Risk và mã lỗi

- `AiSummary.disclaimer` dùng **nguyên văn** 04 §3.5: “Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại trước khi ra quyết định.”
- `createAiSummary` có 422 `ai_output_rejected` (guardrail thất bại), 429/503, 403 `assistant_disabled`.
- `getRisk · thiếu dữ liệu` có null/status/reason (`no_data`, `no_transactions`).
- `updatePortfolio` nhận `base_currency` để trả 422 `base_currency_locked` khi đã có giao dịch (hành vi dự kiến; runtime chưa có kiểm, hiện chỉ sửa tên/mô tả).
- `createWatchlist` 422 `watchlist_limit_reached` (10 danh sách); `addWatchlistItem` 422 `watchlist_symbol_limit_reached` (100 mã).
- `PATCH /profile` bật/tắt AI, mặc định tắt; 403 `assistant_disabled` khi chưa bật.

## 4. FX-3 `calendar=union|primary`

| Trường | Quy tắc |
|---|---|
| `calendar=union` | Hợp phiên các sàn đang nắm; đặc tả yêu cầu carry-forward khi sàn nghỉ, nhưng runtime hiện chưa carry-forward (báo `missing_prices`): mục mở, PR riêng sau #57, chờ DO TV3/Leader |
| `calendar=primary` | Chỉ phiên của `primary_exchange`; mã sàn khác carry-forward khi sàn nghỉ; missing khi sàn mở thiếu close |
| `primary_exchange` thiếu | 422 `primary_exchange_required` mọi trạng thái (danh mục trống, chỉ tiền, một sàn); không suy sàn từ vị thế (DO TV3) |
| `carry_forward[]` | `symbol`, `exchange`, `date`, `price_date`, `close` |
| `missing_prices[]` | `symbol`, `exchange`, `date`, `reason` (`missing_prices`/`missing_close`) |

Tham số `calendar`/`primary_exchange` đã triển khai (`x-status: implemented`) trên đường v2; `calendar=primary` luôn đi đường v2. Mã `primary_exchange_required` đã có runtime. `union` chưa carry-forward: mục mở.

## 5. F5-05 · FX-6 thiếu `timezone`/`close_time`

T24-IMP-4 `fx6_paper.json` vẫn chỉ có `calendar: "VN"`, chưa có `timezone`/`close_time`. **Chuyển DO TV3** bổ sung để chốt quy tắc “sau giờ đóng cửa”; T23 không tự thêm đáp án.

## 6. Còn chờ

- Leader/TV1 chốt mặc định tài khoản cũ bỏ `base_currency`, tên trường AI, mã lỗi khóa tiền cơ sở và giới hạn watchlist.
- T24 thay thế (nếu có) và T24-QAC-1; T22 QA TV1.
- Chủ dự án ủy quyền push để có CI run URL đúng SHA.

## Delta FX-6 cutoff · T24-IMP-5

Nguồn delta: 86d91ded1c52284bed045ec0f67e831124d7627a, tree 04d9a4948f7673713cb72555c98cb54dfc01ad2f. Nguồn 1117aa6 ở trên giữ để truy vết hồi quy trước delta.

| Ca ngày 2026-11-03 | operationId | response.cutoff_rule | response.fill_session | response.fill_price |
|---|---|---|---|---|
| 14:44 | createPaperOrder | current_session | 2026-11-03 | 10100 VND |
| 14:45 | createPaperOrder | next_session | 2026-11-04 | 10200 VND |
| 14:46 | createPaperOrder | next_session | 2026-11-04 | 10200 VND |

Máy chủ ghi response.order_time khi chấp nhận lệnh, có offset ISO 8601. response.timezone = Asia/Ho_Chi_Minh và response.close_time = 14:45 trong fixture XSTC mô phỏng. response.order_date là ngày địa phương. Hợp đồng planned cho T32. Ba ca đứng riêng với bảng xếp hạng A/B/C.
