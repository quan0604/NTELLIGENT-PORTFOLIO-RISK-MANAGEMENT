# Ánh xạ FX-1…FX-7, T22 và T24 · T23-IMP-2

**Nguồn đã ghim:**
- T22 ma trận trường UI ↔ API: `bda9f2a6c480e63289448a73832c83f3014c3e92` (`docs/tv1/v2/ma-tran-truong-ui-api.md`).
- T24-IMP-1 fixture/oracle: `8cc9604216812210e378fa55158b75eb9c20ece1` (`docs/tv3/v2/`). Đây là bản tạm; cập nhật khi DO TV3 bàn giao bản thay thế.

## 1. FX-1…FX-7

| Fixture | Ca | Endpoint / trường hợp đồng | Trường chính / số T24 |
|---|---|---|---|
| **FX-1** | Mua/bán cổ phiếu VN có phí, thuế | `createTransaction`, `Transaction`, `Holdings` | `type`, `quantity`, `price`, `fee`, `tax`, `currency`, `average_cost`, `realized_pnl`, `cash`; cash 86.932.500, realized 1.955.000, NAV 104.932.500 |
| **FX-2** | Cổ tức bằng cổ phiếu | `createTransaction` (`type=stock_dividend`), `Holdings` | `type`, `symbol`, `quantity`, `price`, `currency`; qty 1.000, basis 16.024.000, realized 1.480.250 |
| **FX-3** | Danh mục VND có mã Mỹ; tách lãi giá/FX | `getValuation`, `getPerformance`, `getHoldings`, `getFxRates` | `base_currency`, `cash_by_currency`, `cash_total_base`, `fx_rate`, `market_value_base`, `unrealized_price_gain_base`, `unrealized_fx_gain_base`, `missing_fx`; NAV D2 271.950.000, TWR 7,07%, D8 missing_fx |
| **FX-4** | Sao kê 30 dòng, 5 lỗi | `uploadImport`, `commitImport`, `ImportBatch` | `rows_total=30`, `rows_ok=25`, `rows_error=5`, `errors[]`, `sample[]`, reimport 0 |
| **FX-5** | So chỉ số: beta, TE, IR; ca phẳng; dưới 20 cặp | `getBenchmarkAnalytics` | T22 dùng `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return`, `status`, `reason`, `observations`, `twr_portfolio`, `twr_benchmark`, `series`; T24: beta 1,20000000, TE 0,03549648, IR 0,14198591; flat/short đúng trạng thái |
| **FX-6** | Lớp giao dịch giấy 3 người | `createPaperGroup`, `joinPaperGroup`, `createPaperOrder`, `getPaperLeaderboard` | `leaderboard.items[].rank/display_name/twr/mdd/trades`; T24 ranking **B → C → A**, A2 insufficient_cash, B2 invalid_lot_size |
| **FX-7** | Cảnh báo bằng/dưới/trên ngưỡng, chống lặp | `createAlertRule`, `adminEvaluateAlerts`, `listAlertEvents`, `listNotifications` | `kind`, `threshold`, `window_days`, `channels`, `enabled`, `cooldown_hours`, `fired_at`, `value`, `delivery`; W-OVER lặp bị cooldown |

## 2. Quy ước số và tiền

- Số lượng 6 chữ số thập phân; giá 4; tiền 2; VND 0 chữ số thập phân.
- `ROUND_HALF_UP` đúng một lần tại biên API; UI chỉ định dạng.
- `holdings.cash` giữ **chuỗi Decimal** cho client v1; `cash_by_currency`/`cash_total_base` là trường thêm.
- Số quy đổi dùng `amount_base`/`*_base`; số không xác định để `null` kèm `missing_fx`/lý do, không thay bằng 0.

## 3. Trường T22 đã sửa trong T23-IMP-2

| Mã T22 | Trường | Trạng thái |
|---|---|---|
| MT-03-01/03-04/03-21 | `base_currency`, `cash_by_currency[].amount`, `cash_total_base` | Đã có schema + ví dụ USD rỗng, USD có giao dịch, đa tiền tệ, thiếu FX |
| MT-03-20, MT-05-08 | `missing_fx[]` | Đã có ở Holdings/Valuation/Performance/Allocation/Risk |
| MT-07-01/02 | `assistant_enabled`, `assistant_enabled_at` | Đã thêm `PATCH /profile`, mặc định tắt; AI trả 403 `assistant_disabled` khi chưa bật |
| MT-10-03…06 | `quotes[]`, `change_percent`, `as_of`, `price_source`, `is_simulated` | Đã sửa `QuoteList` |
| MT-12-02…08 | `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return`, `twr_*`, `series`, `converted_currency` | Đã sửa `BenchmarkAnalytics` theo FX-5 |
| MT-13-04 | `enabled` | Đã sửa `AlertRule`/request |
| MT-14-01…03 | `fired_at`, `value`, `threshold`, `delivery` | Đã sửa `AlertEvent` |
| MT-18-01…04 | `rank`, `display_name`, `twr`, `mdd`, `trades` | Đã có schema + ví dụ B/C/A |

**Còn chờ:** T24 thay thế từ DO TV3; T22 chốt sau QA TV1. Không tự sửa đáp án T24.
