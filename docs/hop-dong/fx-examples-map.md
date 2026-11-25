# Bảng ánh xạ fixture/ca → operationId → JSON Path · T23-IMP-7

**T24-IMP-6:** `8c83e275ad7271bc10da5ac00c3a24786eaf2888` (gốc QAC: `1117aa6`) · **T22-IMP-10:** `92a3218776955553d184f27285340451e28d38f9`
**Ví dụ:** `docs/hop-dong/mau/v2.json` tại SHA bàn giao T23-IMP-7. “T24” = số lấy từ fixture/oracle T24; “minh họa” = ví dụ hợp đồng dựng để kiểm schema, không phải đáp án T24.

| Fixture/ca | operationId · tên ví dụ | JSON Path | Giá trị / đơn vị / trạng thái | Nguồn |
|---|---|---|---|---|
| F-03 · VND | `getValuation · đa tiền tệ` | `cash_total_base` | `37700000` · VND 0 lẻ | minh họa |
| F-03 · VND | `getValuation · đa tiền tệ` | `cash_by_currency[1].amount_base` | `25000000` · VND 0 lẻ | minh họa |
| F-03 · zero | `getHoldings · USD rỗng` | `cash_total_base` | `"0.00"` · USD; `data_status=ok` | minh họa (quyết định T22-IMP-5) |
| F-03 · missing FX | `getHoldings · thiếu FX` | `cash_total_base` | `null`; `data_status=missing_fx`; `amount_base=null` | minh họa (quyết định T22-IMP-5) |
| FX-1 | `createTransaction · FX-1 VND` | `fee` · `tax` | `37500` · `0` · VND | minh họa theo T24 FX-1 |
| FX-2 | `createTransaction · FX-2 cổ tức cổ phiếu` | `type` · `quantity` | `stock_dividend` · `100.000000` | minh họa theo T24 FX-2 |
| FX-3 · lãi FX tiền mặt | `getValuation · FX-3 lãi FX tiền mặt` | `cash_fx_gain_base` | `2500000` · VND | T24 FX-3 |
| FX-3 · lãi FX vị thế | cùng ví dụ | `unrealized_fx_gain_base` | `2500000` · VND | T24 FX-3 |
| FX-3 · lãi giá | cùng ví dụ | `unrealized_price_gain_base` | `12950000` · VND | T24 FX-3 |
| FX-3 · NAV D2 | cùng ví dụ | `nav` | `271950000` · VND | T24 FX-3 |
| FX-3 · primary | `getValuation · calendar primary` | `carry_forward[0]` | `XYZ/XNYS/2026-11-03`, `price_date=2026-11-02`, `close=100.0000` | T24 FX-3 |
| FX-3 · sàn mở thiếu close | cùng ví dụ | `missing_prices[0].reason` | `missing_prices` tại `2026-11-04` | T24 FX-3 |
| FX-3 · thiếu sàn chính | `getValuation · thiếu sàn chính` | `error.code` | `primary_exchange_required` · 422 | T24 FX-3 + hợp đồng |
| FX-4 · lần đầu | `uploadImport · FX-4` | `rows_total/rows_ok/rows_error` | `30/25/5` | T24 FX-4 |
| FX-4 · 5 mã lỗi | cùng ví dụ | `errors[].code` | `non_trading_session`, `unknown_symbol`, `insufficient_quantity`, `invalid_quantity`, `duplicate_external_id` | T24 FX-4 |
| FX-4 · nhập lại | `commitImport · FX-4 nhập lại 0 dòng mới` | `created` · `existing` | `0` · `25` | T24 FX-4 |
| FX-5 · phẳng | `getBenchmarkAnalytics · FX-5 phẳng` | `status/reason/observations` · `tracking_error/tracking_error_status` · `beta_status/information_ratio_status` | `ok/null/25` · TE `0.00000000/ok` · beta và IR `undefined` do `zero_variance` | T24 FX-5 |
| FX-5 · 19 cặp | `getBenchmarkAnalytics · FX-5 19 cặp` | `status/reason/observations` | `insufficient_data/insufficient_observations/19` | T24 FX-5 |
| FX-6 · C 4 lệnh | `getPaperLeaderboard · thành công` | `items[1].trades` · `twr` · `mdd` | `4` · `0.07` · `0.00` (percent) | T24 FX-6 |
| FX-7 · kích hoạt/lặp | `listAlertEvents · FX-7` | `items[].status/delivery` | `sent/in_app`, `suppressed/null`, `sent/email` | T24 FX-7 |
| MIC/board VN | `listAssets · MIC/board Việt Nam` | `exchange/board/lot_size` | `XSTC/HOSE/100` | minh họa theo T24 FX-6 |

**Lưu ý:** các ví dụ “minh họa” chỉ để khóa schema/định dạng, không thay đáp án T24. Khi T24-IMP-4 bàn giao, cập nhật SHA và rà lại bảng này.

| FX-1 · average_cost | `getHoldings · FX-1 average_cost` | `positions[0].average_cost` | `25037.5000` · VND/đơn vị | T24 FX-1 |
| FX-3 · tuổi tỷ giá 5 ngày | `getValuation · FX-3 age 5 ngày` | `fx_rate_date/fx_age_days/usd_vnd` | `2026-11-03/5/25900.0000` · ok | T24 FX-3 |
| FX-3 · tuổi tỷ giá 6 ngày | `getValuation · FX-3 age 6 ngày` | `missing_fx[0]` | `USD/VND/2026-11-09` · missing_fx | T24 FX-3 |
| FX-4 · tiền cuối | `commitImport · FX-4 nhập lại 0 dòng mới` | `final_cash/reimport_new` | `500068580` · `0` | T24 FX-4 |
| FX-7 · 9 bật/2 chặn | `listAlertEvents · FX-7` | `items[].status` | 9 `sent`, 2 `suppressed` (1 `email_failed`) | T24 FX-7 |

## Delta FX-6 cutoff · T24-IMP-5

Nguồn delta: 86d91ded1c52284bed045ec0f67e831124d7627a, tree 04d9a4948f7673713cb72555c98cb54dfc01ad2f. Nguồn 1117aa6 ở trên giữ để truy vết hồi quy trước delta.

| Ca ngày 2026-11-03 | operationId | response.cutoff_rule | response.fill_session | response.fill_price |
|---|---|---|---|---|
| 14:44 | createPaperOrder | current_session | 2026-11-03 | 10100 VND |
| 14:45 | createPaperOrder | next_session | 2026-11-04 | 10200 VND |
| 14:46 | createPaperOrder | next_session | 2026-11-04 | 10200 VND |

Máy chủ ghi response.order_time khi chấp nhận lệnh, có offset ISO 8601. response.timezone = Asia/Ho_Chi_Minh và response.close_time = 14:45 trong fixture XSTC mô phỏng. response.order_date là ngày địa phương. Hợp đồng planned cho T32. Ba ca đứng riêng với bảng xếp hạng A/B/C.

## F-02 · đối chiếu bốn dòng T22-QAC-2

| Dòng | operationId · ví dụ | JSON path | Giá trị | Nguồn |
|---|---|---|---|---|
| MT-08-02 · batch_id | `uploadImport · thành công` | `response.id` (dùng làm `{batch_id}` của commit) | `batch-1` | T23 `mau/v2.json` |
| MT-16-03 · join_code | `createPaperGroup · thành công` và `joinPaperGroup · thành công` | `response.join_code` | `ABC12345` | T23 `mau/v2.json` |
| MT-16-04 · portfolio_id sau join | `joinPaperGroup` · `joinPaperGroup · thành công` / `join lặp nhóm A` | `response.portfolio_id` | `portfolio-paper-member-A` | T23 `mau/v2.json`; caller-scoped, join lặp cùng ID |
| MT-17-05 · invalid_lot_size | `createPaperOrder · FX-6 B2 sai lô 150/lô 100` | `response.status` · `response.reject_reason` | `rejected` · `invalid_lot_size` | T24 `86d91de` FX-6 B2 + T23 `mau/v2.json` |

**Ghi chú MT-16-04.** `PaperGroup.portfolio_id` là danh mục giấy của chính người gọi và gắn với
`PaperGroup.id` của nhóm trong cùng phản hồi: `createPaperGroup` trả danh mục chủ nhóm,
`joinPaperGroup` trả danh mục thành viên. Join lặp cùng nhóm trả cùng `portfolio_id`; nhiều nhóm
trả các ID khác nhau; không trả danh mục của thành viên khác và không chọn danh mục mới nhất của
nhóm khác. `getPortfolio`/paper-orders kiểm quyền sở hữu; người ngoài nhận 404.

**Ghi chú MT-17-05.** T24 FX-6 và `PaperOrder.status/reject_reason` coi sai lô là lệnh bị từ chối
được lưu (`201`, `status=rejected`), không phải lỗi request `422`; câu “422 invalid_lot_size” trong
SRS T22 là mô tả cũ, TV1 cần sửa theo hợp đồng này. Ca B2 mua `150` với lô `100` giữ nguyên quantity
`150`, `fill_session`/`fill_price`/`transaction_id` null và không phát sinh khớp lệnh.
