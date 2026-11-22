# Ánh xạ FX-1…FX-7 và trường T22 · T23

**Trạng thái:** T24/T22 chưa bàn giao SHA và fixture tại thời điểm T23. Bảng này là hợp đồng làm việc để TV3/TV1 rà khi có đầu vào; không thay thế đáp án T24.

## 1. FX-1…FX-7

| Fixture | Ca | Endpoint / trường hợp đồng | Trường chính |
|---|---|---|---|
| **FX-1** | Mua/bán cổ phiếu VN có phí, thuế | `createTransaction`, `Transaction`, `Holdings` | `type`, `quantity`, `price`, `fee`, `tax`, `currency`, `average_cost`, `realized_pnl`, `cash` |
| **FX-2** | Cổ tức bằng cổ phiếu | `createTransaction` (`type=stock_dividend`), `Holdings` | `type`, `symbol`, `quantity`, `price`, `currency` |
| **FX-3** | Danh mục VND có mã Mỹ; tách lãi giá/FX | `getValuation`, `getPerformance`, `getHoldings`, `getFxRates` | `base_currency`, `cash_by_currency`, `cash_total_base`, `fx_rate`, `market_value_base`, `unrealized_price_gain_base`, `unrealized_fx_gain_base`, `missing_fx` |
| **FX-4** | Sao kê 30 dòng, 5 lỗi | `uploadImport`, `commitImport`, `ImportBatch` | `rows_total`, `rows_ok`, `rows_error`, `errors[]`, `sample[]`, `file_sha256` |
| **FX-5** | So chỉ số: beta, TE, IR; ca phẳng; dưới 20 cặp | `getBenchmarkAnalytics` | `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return`, `series`, `observations` |
| **FX-6** | Lớp giao dịch giấy 3 người | `createPaperGroup`, `joinPaperGroup`, `createPaperOrder`, `getPaperLeaderboard` | `start_cash`, `join_code`, `side`, `quantity`, `status`, `fill_price`, `rank`, `twr`, `mdd` |
| **FX-7** | Cảnh báo bằng/dưới/trên ngưỡng, chống lặp | `createAlertRule`, `adminEvaluateAlerts`, `listAlertEvents`, `listNotifications` | `kind`, `threshold`, `window_days`, `channels`, `cooldown_hours`, `status`, `dedupe_key` |

## 2. Quy ước số

- Số lượng 6 chữ số thập phân; giá 4; tiền 2; VND 0 chữ số thập phân.
- `ROUND_HALF_UP` đúng một lần tại biên API.
- `null` kèm `status`/`reason`; không thay bằng 0.
- `holdings.cash` giữ **chuỗi Decimal** cho client v1; `cash_by_currency` và `cash_total_base` là trường thêm.

## 3. Ma trận trường T22

T22 chưa có SHA/ma trận. Khi TV1 bàn giao, đối chiếu từng trường UI với các schema:
- danh mục: `base_currency`, `kind`, `cash_by_currency`, `cash_total_base`;
- thị trường: `exchange`, `currency`, `lot_size`, `tick_rule_id`;
- nhập: `ImportBatch.errors`, `sample`, `status`;
- chỉ số: `BenchmarkAnalytics` metric + `observations`;
- cảnh báo: `AlertRule`, `AlertEvent`, `Notification`;
- giấy: `PaperGroup`, `PaperOrder`, `Leaderboard`;
- báo cáo/AI: `ReportJob`, `AiSummary`, `AiUsage`, `disclaimer`.

**Phát hiện mở:** T22/T24 chưa có SHA; bảng ánh xạ sẽ được đóng băng sau khi TV1/TV3 bàn giao. Không tự suy ra đáp án T24.
