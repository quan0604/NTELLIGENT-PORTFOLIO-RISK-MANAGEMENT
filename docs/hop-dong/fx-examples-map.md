# Bảng ánh xạ fixture/ca → operationId → JSON Path · T23-IMP-4

**T24-IMP-3:** `52f90f02b0f536a9b25aac1990217f2888685570` · **T22-IMP-6:** `53fc811966a0d46e532f2d18eb6e0d49aa137bce`
**Ví dụ:** `docs/hop-dong/mau/v2.json` tại SHA bàn giao T23-IMP-4. “T24” = số lấy từ fixture/oracle T24; “minh họa” = ví dụ hợp đồng dựng để kiểm schema, không phải đáp án T24.

| Fixture/ca | operationId · tên ví dụ | JSON Path | Giá trị / đơn vị / trạng thái | Nguồn |
|---|---|---|---|---|
| F-03 · VND | `getValuation · đa tiền tệ` | `cash_total_base` | `37700000` · VND 0 lẻ | minh họa |
| F-03 · VND | `getValuation · đa tiền tệ` | `cash_by_currency[1].amount_base` | `25000000` · VND 0 lẻ | minh họa |
| F-03 · zero | `getHoldings · USD rỗng` | `cash_total_base` | `"0.00"` · USD; `data_status=ok` | minh họa (quyết định T22-IMP-5) |
| F-03 · missing FX | `getHoldings · thiếu FX` | `cash_total_base` | `null`; `data_status=missing_fx`; `amount_base=null` | minh họa (quyết định T22-IMP-5) |
| FX-1 | `createTransaction · FX-1 VND` | `fee` · `tax` | `37500` · `0` · VND | minh họa theo T24 FX-1 |
| FX-2 | `createTransaction · FX-2 cổ tức cổ phiếu` | `type` · `quantity` | `stock_dividend` · `100.000000` | minh họa theo T24 FX-2 |
| FX-3 · lãi FX tiền mặt | `getValuation · FX-3 lãi FX tiền mặt` | `unrealized_fx_gain_base` | `2500000` · VND | T24 FX-3 |
| FX-3 · lãi giá | cùng ví dụ | `unrealized_price_gain_base` | `12950000` · VND | T24 FX-3 |
| FX-3 · NAV D2 | cùng ví dụ | `nav` | `271950000` · VND | T24 FX-3 |
| FX-3 · primary | `getValuation · calendar primary` | `carry_forward[0]` | `XYZ/XNYS/2026-11-03`, `price_date=2026-11-02`, `close=100.0000` | T24 FX-3 |
| FX-3 · sàn mở thiếu close | cùng ví dụ | `missing_prices[0].reason` | `missing_prices` tại `2026-11-04` | T24 FX-3 |
| FX-3 · thiếu sàn chính | `getValuation · thiếu sàn chính` | `error.code` | `primary_exchange_required` · 422 | T24 FX-3 + hợp đồng |
| FX-4 · lần đầu | `uploadImport · FX-4` | `rows_total/rows_ok/rows_error` | `30/25/5` | T24 FX-4 |
| FX-4 · 5 mã lỗi | cùng ví dụ | `errors[].code` | `non_trading_session`, `unknown_symbol`, `insufficient_quantity`, `invalid_quantity`, `duplicate_external_id` | T24 FX-4 |
| FX-4 · nhập lại | `commitImport · FX-4 nhập lại 0 dòng mới` | `created` · `existing` | `0` · `25` | T24 FX-4 |
| FX-5 · phẳng | `getBenchmarkAnalytics · FX-5 phẳng` | `status/reason/observations` | `undefined/zero_variance/25` | T24 FX-5 |
| FX-5 · 19 cặp | `getBenchmarkAnalytics · FX-5 19 cặp` | `status/reason/observations` | `insufficient_data/insufficient_observations/19` | T24 FX-5 |
| FX-6 · C 4 lệnh | `getPaperLeaderboard · thành công` | `items[1].trades` · `twr` · `mdd` | `4` · `0.07` · `0.00` (percent) | T24 FX-6 |
| FX-7 · kích hoạt/lặp | `listAlertEvents · FX-7` | `items[].status/delivery` | `sent/in_app`, `suppressed/null`, `sent/email` | T24 FX-7 |
| MIC/board VN | `listAssets · MIC/board Việt Nam` | `exchange/board/lot_size` | `XSTC/HSX/100` | minh họa theo T24 FX-6 |

**Lưu ý:** các ví dụ “minh họa” chỉ để khóa schema/định dạng, không thay đáp án T24. Khi T24-IMP-4 bàn giao, cập nhật SHA và rà lại bảng này.
