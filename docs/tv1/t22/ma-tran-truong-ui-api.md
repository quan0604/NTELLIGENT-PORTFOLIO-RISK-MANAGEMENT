# T22 · Ma trận trường UI ↔ API v2

**Mốc đối chiếu** `f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e`. Endpoint dưới đây bắt đầu bằng `/api/v1`. `{portfolio_id}` là danh mục đang chọn, trừ lệnh giấy dùng `portfolio_id` do nhóm giấy trả về. `?` trong cột trường nghĩa là có thể vắng mặt. `null` nghĩa là khóa có thể mang giá trị null. Tham chiếu [OpenAPI](../../hop-dong/openapi.yaml), [ví dụ v2](../../hop-dong/mau/v2.json) và [wireframe](wireframe-v2.md).

**Kiểm lại ngày 2026-12-10 tại `542cd1d` (`main`).** `docs/hop-dong/openapi.yaml` và `frontend/src` không đổi so với `f7f4cb7` (kiểm bằng `git diff`), nên mốc đối chiếu vẫn đúng cho hợp đồng và UI. Chênh lệch giữa hồ sơ và UI nằm ở [wireframe](wireframe-v2.md#chênh-lệch-wireframe-và-ui-thực-tế). Các điểm chờ quyết định nằm ở [README](README.md#việc-chờ-quyết-định).

## Danh mục, phân tích, giao dịch và hồ sơ

| ID | Ô/vùng giao diện | Thao tác API | Trường và quy tắc |
| --- | --- | --- | --- |
| MT-01-01 | Danh sách/chọn | `GET /portfolios` | `items[].id` khóa lựa chọn, `items[].name` tên, `items[].base_currency` tiền cơ sở. |
| MT-02-01 | Tên, mô tả, tiền cơ sở | `POST /portfolios` | `name` chuỗi, `description` chuỗi hoặc null, `base_currency` enum USD/VND. Dùng `id` phía phản hồi khi mở danh mục. |
| MT-03-01 | Chốt sổ, tiền mặt, lãi/lỗ | `GET /portfolios/{portfolio_id}/holdings` | `as_of` theo ngày dương lịch, `currency`, `realized_pnl`, `cash` tương thích v1, `cash_by_currency[].{currency,amount,amount_base}`, `cash_total_base` có thể null nếu thiếu FX, `missing_fx` các tỷ giá thiếu. |
| MT-03-02 | Bảng nắm giữ | `GET /portfolios/{portfolio_id}/holdings` | `positions[].{symbol,exchange,currency,quantity,average_cost,cost_basis}`. Mã hiện cùng sàn. Tiền từng vị thế theo tiền niêm yết. |
| MT-04-01 | Ngày chốt | `GET /portfolios/{portfolio_id}/valuation` · `GET /portfolios/{portfolio_id}/performance` · `GET /portfolios/{portfolio_id}/allocation` | `as_of` query tùy chọn, `as_of` response là phiên XNYS đã dùng. Xem quy tắc #89 bên dưới. |
| MT-04-02 | NAV, lãi/lỗ, FX và tiền mặt | `GET /portfolios/{portfolio_id}/valuation` | `nav`, `cash_total_base`, `realized_pnl`, `unrealized_pnl`, `unrealized_price_gain_base?`, `unrealized_fx_gain_base?`, `cash_fx_gain_base?` theo tiền cơ sở. `cash_by_currency[]` giữ số gốc. Dùng `data_status`, `data_reason`, `missing_prices`, `missing_fx?` cho trạng thái số liệu. `missing_prices[]` là `MissingPrice` (`openapi.yaml:5661`) có `reason` (`missing_prices`, `missing_close`; :5673). UI chưa hiện `reason` (`sections.tsx:124-141`). |
| MT-04-03 | Kỳ và hiệu suất | `GET /portfolios/{portfolio_id}/performance` | Query `period`, `as_of`. Response `period`, `baseline.nav`, `series[].{date,nav,daily_return}` và chỉ số `twr.{value,status,reason}`. Giá trị null giữ khoảng trống theo ngày. `data_status`, `data_reason` (null, `no_transactions`, `no_nav_baseline`, `missing_prices`, `missing_fx`; `openapi.yaml:6238`). Giao diện chỉ ánh xạ `missing_fx` (`sections.tsx:345`); lý do hiện qua `twr.reason`, chưa có thông báo cấp phản hồi. `missing_prices[].reason` như MT-04-02. |
| MT-04-04 | Cách nhóm, bảng phân bổ | `GET /portfolios/{portfolio_id}/allocation` | Query `dimension`, `as_of`. Hiển thị `items[].{label,value,weight}`, `cash` và `data_reason`. `missing_prices[].reason` (`MissingPrice`, `openapi.yaml:6559`) chưa hiện trên UI. Giao diện phân biệt lỗi ngày tương lai `in_future`, ngày không hợp lệ và nhóm sai qua `details`. |
| MT-04-05 | Ngày giá mới nhất, nguồn và mô phỏng | `GET /prices/status` · các endpoint phân tích trên | Hiện ngày giá mới nhất từ `latest_session_date` (null khi kho trống) và phiên kỳ vọng từ `expected_session_date`. Hiện thông báo kho chưa có dữ liệu hoặc chưa tới phiên kỳ vọng khi `is_stale=true`. Ngày giá mới nhất toàn kho có thể sau `as_of` phân tích. Biểu đồ và thẻ dùng `price_source`, `is_simulated` của số liệu tương ứng. |
| MT-05-01 | Biến động, Sharpe, MDD | `GET /portfolios/{portfolio_id}/risk` | Query `period`, `as_of`. Response `metrics.{volatility,sharpe,max_drawdown}.{value,unit,status,reason,observations}`, `as_of`, `period`. |
| MT-05-02 | Tập trung, tương quan, thiếu giá/FX | `GET /portfolios/{portfolio_id}/risk` | `concentration`, `correlation`, `missing_prices`, `missing_fx?`, `data_status`, `data_reason`. Lý do của từng số dùng trường `reason` trên số đó. `missing_prices[]` là `MissingPrice` có `reason` (`openapi.yaml:5673`, dùng trong `RiskAnalytics` tại :6961); UI chưa hiện (`RiskView.tsx:144-155`). |
| MT-05-07 | Alpha | `GET /portfolios/{portfolio_id}/benchmark` | Dùng cùng `alpha`, `alpha_status`, `alpha_reason?` như MT-12-03. Mô tả quy tắc phần trăm ở đó. |
| MT-06-01 | Loại, ngày và ô theo loại | `POST /portfolios/{portfolio_id}/transactions` | `type`, `trade_date`, `quantity?`, `price?`, `amount?`, `fee?`, `tax?`, `currency?`. Chuẩn hóa từ đầu vào vi-VN thành chuỗi thập phân đúng hợp đồng. Giao dịch ghi dùng `Idempotency-Key`. |
| MT-06-04 | Chọn sàn, rồi chọn tài sản | `GET /assets` · `GET /exchanges` · `POST /portfolios/{portfolio_id}/transactions` | `Asset.id` bắt buộc từ #82, là chuỗi khóa. `Asset.{symbol,name,exchange,currency}` tạo nhãn. Gửi `asset_id` đúng `Asset.id` cho lệnh v2 cần tài sản. Kiểu UI khai `Asset.id` tùy chọn (`frontend/src/api/types.ts:151-153`), lệch hợp đồng bắt buộc; xem [chênh lệch](wireframe-v2.md#chênh-lệch-wireframe-và-ui-thực-tế). `Exchange.{mic,name,currency}` cho bộ chọn. Đổi sàn bỏ lựa chọn cũ. `symbol` còn hỗ trợ tương thích v1, mã trùng sàn có thể trả `ambiguous_symbol`. |
| MT-06-05 | Lịch và biểu phí | `GET /exchanges/{mic}/sessions` · `GET /fee-schedules` | `items[].session_date` kiểm ngày phiên, `items[].{exchange_mic,broker_code,effective_from,buy_fee_rate,sell_fee_rate,sell_tax_rate,min_fee}` theo biểu phí phù hợp. Phí/thuế lúc nhập là ước tính. |
| MT-06-09 | Đổi tiền | `POST /portfolios/{portfolio_id}/transactions` | `type=fx_exchange`, `fx_from`, `fx_to`, `fx_rate` tính theo VND/USD, `amount` và `fee` theo tiền nguồn. Dự kiến tiền đích làm tròn một lần ROUND_HALF_UP sau đổi: USD 2 lẻ, VND 0 lẻ. |
| MT-06-10 | Lỗi ghi gắn ô nhập | `POST /portfolios/{portfolio_id}/transactions` | `error.details[].{field,code,shortfall,currency}`. `409 insufficient_cash` dùng số thiếu và tiền nếu có. `insufficient_quantity` dùng số lượng, `currency=null`. `422` dùng mã chi tiết như `missing_fx` và `ambiguous_symbol`. |
| MT-06-11 | Lịch sử | `GET /portfolios/{portfolio_id}/transactions` | `items[].{id,trade_date,type,symbol,exchange_mic,currency,quantity,price,amount,fee,tax}` và `offset`, `limit`, `total`. Sàn là `exchange_mic` (`Transaction`, `openapi.yaml:5463`), không có `exchange`; `History.tsx:109` đọc `exchange_mic`. Dùng đơn vị của từng dòng. |
| MT-07-01 | Hồ sơ rủi ro | `GET /profile/risk` · `PUT /profile/risk` | `goal`, `horizon_years`, `volatility_tolerance`, `loss_tolerance_pct`, `liquidity_need`, `investment_style`. Response thêm `risk_category`, `updated_at`. |
| MT-07-02 | Trạng thái và nút lưu AI | `GET /profile` · `PATCH /profile` | GET (#86) trả `assistant_enabled` boolean và `assistant_enabled_at` timestamp hoặc null. PATCH gửi `assistant_enabled` với bảo vệ CSRF, dùng phản hồi xác nhận. Tài khoản mới mặc định `false`. Timestamp thuộc hợp đồng và chưa có ô riêng trong thẻ. |

### Ngày chốt sau #89

`AsOf` trong OpenAPI và `resolve_as_of` trong [dịch vụ phân tích](../../../backend/app/services/analytics.py) quy định ngày mặc định theo `min(latest_session_date, ngày hiện tại New York)`, sau đó lùi về phiên XNYS gần nhất không sau mốc. Kho trống dùng ngày hiện tại New York làm mốc. Với ngày tường minh, server kiểm định dạng, biên dưới và ngày tương lai. Yêu cầu hợp lệ rơi vào ngày nghỉ lùi về phiên trước. Một phiên XNYS tường minh thiếu giá vẫn giữ ngày đó và trả trạng thái thiếu. Dùng `valuation.as_of` làm date chuẩn khi điều phối các truy vấn liên quan. `HoldingsAsOf` là ngày dương lịch. Múi giờ chuẩn là `America/New_York`.

## Nhập sao kê, theo dõi, bộ lọc và so sánh

| ID | Ô/vùng giao diện | Thao tác API | Trường và quy tắc |
| --- | --- | --- | --- |
| MT-08-01 | Mẫu và tệp | `GET /import-templates` · `POST /portfolios/{portfolio_id}/imports` | `items[].{code,name}`. Gửi multipart `template_code` và `file`. API trả 202 với lô xem trước, `ImportBatch.id` dùng làm `batch_id` trên tuyến commit. |
| MT-08-05 | Tổng và lỗi theo dòng | `POST /portfolios/{portfolio_id}/imports` · `POST /portfolios/{portfolio_id}/imports/{batch_id}/commit` | `rows_total`, `rows_ok`, `rows_error`. `errors[].{row,field,code,message,external_id?}`. FX-4/#74 bổ sung mã giao dịch `external_id` đã cắt khoảng trắng khi dòng có mã. Dòng thiếu mã hiện “—” ở bảng lỗi. |
| MT-08-06 | Bảng mẫu | `POST /portfolios/{portfolio_id}/imports` · `GET /portfolios/{portfolio_id}/imports` | `sample` là mảng bắt buộc, `[]` là mẫu rỗng hợp lệ. Thiết kế quy định phản hồi null/thiếu là lỗi hợp đồng. Cột mẫu theo khóa thật của dòng. Số dòng: hợp đồng không giới hạn số phần tử (`sample` không có `maxItems`, `openapi.yaml:7698`); ứng dụng cắt 5 dòng (`backend/app/services/imports.py:588`, caption `frontend/src/v2/imports/ImportView.tsx:61`). Nguyên mẫu G-UI0 hiện 20 dòng; xem [chênh lệch](wireframe-v2.md#chênh-lệch-wireframe-và-ui-thực-tế). |
| MT-08-07 | Chế độ và kết quả ghi | `POST /portfolios/{portfolio_id}/imports/{batch_id}/commit` | `mode`: `valid_only` hoặc `all_or_nothing`. `{status,created,existing,reimport_new,final_cash,errors?}`. `final_cash` theo tiền danh mục. Khi `status=failed` hiện “Không ghi dòng nào”. Lịch sử hiện “Ghi thất bại”. |
| MT-09-01 | Lịch sử | `GET /portfolios/{portfolio_id}/imports` | `items[].{id,file_name,template_code,created_at,committed_at,rows_total,rows_ok,rows_error,status}`. Tệp đã làm sạch. Thời điểm theo Asia/Ho_Chi_Minh. Bảng chỉ đọc, dùng `id` làm khóa dòng. |
| MT-10-01 | Danh sách theo dõi | `GET /watchlists` · `POST /watchlists` · `PATCH /watchlists/{watchlist_id}` · `DELETE /watchlists/{watchlist_id}` | `name` nhập và hiện, `id` khóa danh sách. Giới hạn tối đa 10 danh sách trên tài khoản. |
| MT-10-02 | Sàn, mã và thao tác | `GET /assets` · `POST /watchlists/{watchlist_id}/items` · `DELETE /watchlists/{watchlist_id}/items` | Sàn theo `Asset.exchange`, nhãn mã theo `Asset.symbol`. Thêm bằng `asset_id` trong body, bỏ bằng `asset_id` trong query. Giới hạn tối đa 100 mã mỗi danh sách. |
| MT-10-03 | Giá và thay đổi | `GET /watchlists/{watchlist_id}/quotes` | `quotes[].{symbol,exchange,as_of,close,change_percent,price_source,is_simulated}`. Ghép bằng `symbol` và `exchange` sau khi bỏ khoảng trắng đầu/cuối và đổi sang chữ hoa. Khi thiếu sàn ở một phía, giao diện so theo mã (hành vi của `quoteForItem`, `frontend/src/v2/watchlist/watchlist-model.ts:23-31`; mâu thuẫn với SRS UC-V2-04, xem [việc chờ quyết định](README.md#việc-chờ-quyết-định)). Dùng tiền của tài sản để định dạng giá khi bản ghi giá không kèm đơn vị. |
| MT-11-01 | Các bộ lọc | `GET /screener` | Query `exchange`, `asset_type`, `sector`, `price_min`, `price_max`, `change_days`, `change_min`, `change_max`, `sort`, `page`, `page_size`. |
| MT-11-02 | Bảng dữ liệu | `GET /screener` | `items[].{symbol,exchange,currency,close,change_percent}` và phân trang `total`, `page`, `page_size`. Giá theo tiền trả về cho mỗi dòng. Cột ngày đọc `items[].as_of` khi API có gửi trường mở rộng này, hiện “—” nếu vắng. `ScreenerItem` hiện chưa khai báo `as_of`. |
| MT-12-01 | Chọn chỉ số, kỳ, ngày | `GET /benchmarks` · `GET /portfolios/{portfolio_id}/benchmark` | `items[].{code,name,currency}` chọn mã chỉ số. Gửi `code`, `period` và `as_of` khi có. |
| MT-12-02 | Biểu đồ và ghi chú | `GET /portfolios/{portfolio_id}/benchmark` | `series[].{date,portfolio_index,benchmark_index}`, `as_of`, `period`, `base_currency`, `converted_currency` (null khi cùng tiền), `observations`, `is_simulated?`. |
| MT-12-03 | Beta, alpha, TE, IR, lợi suất vượt kỳ | `GET /portfolios/{portfolio_id}/benchmark` | Các giá trị thập phân hoặc null là `beta`, `alpha`, `tracking_error`, `information_ratio`, `excess_return`. Mỗi giá trị đi với `*_status` và `*_reason?` tương ứng (đủ năm khóa trong phần dưới). Beta và IR là tỷ lệ, alpha/TE/lợi suất vượt kỳ đổi ×100 và hiện 2 lẻ. |

**Lý do từng chỉ số (#74, T39/FX-5).** `beta_reason`, `alpha_reason`, `tracking_error_reason`, `information_ratio_reason`, `excess_return_reason` là trường bổ sung tương thích ngược, nhận `zero_variance` khi phương sai bằng 0, `insufficient_observations` khi thiếu cặp và null khi không có lý do của chỉ số đó. Khi khóa vắng hoặc null và giá trị trống, dùng `*_status` của chính chỉ số để giải thích, ví dụ thiếu giá hoặc dưới 20 cặp. `status`/`reason` cấp phản hồi dùng cho thông báo chung.

## Cảnh báo, thông báo, giao dịch giấy

| ID | Ô/vùng giao diện | Thao tác API | Trường và quy tắc |
| --- | --- | --- | --- |
| MT-13-01 | Đặt quy tắc | `GET /alert-rules` · `POST /alert-rules` · `PATCH /alert-rules/{rule_id}` · `DELETE /alert-rules/{rule_id}` | `kind`, `threshold`, `window_days?`, `channels`, `portfolio_id?`, `asset_id?`, `cooldown_hours`, `enabled`. Giao diện nhập loại, ngưỡng, kênh và dùng ID danh mục/tài sản theo loại. `cooldown_hours=24` được gửi lúc tạo. `window_days` là tham số hợp đồng. Dòng quy tắc định danh bởi `id`. |
| MT-14-01 | Lịch sử kích hoạt | `GET /alert-rules/{rule_id}/events` | `items[].{id,rule_id,fired_at,value,threshold,status,delivery}`. Schema cũng có `session_date`/`observed_value`. |
| MT-15-01 | Chuông và đã đọc | `GET /notifications` · `POST /notifications/{notification_id}/read` | `items[].{id,title,body,created_at,read_at,link?}`, `read_at=null` là chưa đọc. Dùng `id` khi đánh dấu. |
| MT-16-01 | Tạo và tham gia nhóm | `POST /paper-groups` · `POST /paper-groups/join` | Tạo bằng `{name,start_cash,currency,start_date,end_date}`, nhập mã `join_code` khi tham gia. Response `{id,join_code,portfolio_id,...}`. `id` cho xếp hạng. `portfolio_id` của chính người gọi cho lệnh. Join lặp cùng nhóm giữ nguyên ID danh mục. |
| MT-17-01 | Mã, bên, số lượng | `GET /assets` · `GET /exchanges/{mic}/sessions` · `GET /fee-schedules` · `POST /portfolios/{portfolio_id}/paper-orders` | Mã từ `Asset.id`, nhãn mã/sàn, `lot_size` và lịch/biểu phí để dự kiến. Lệnh gửi `asset_id`, `side`, `quantity`. Giá nhập chỉ ước tính phí tại UI. |
| MT-17-06 | Cutoff và phiên | `POST /portfolios/{portfolio_id}/paper-orders` · `GET /portfolios/{portfolio_id}/paper-orders` | `order_time`, `timezone`, `close_time`, `cutoff_rule` do API xác định. T31/#70 xác lập quy tắc phiên thường XSTC và kiểm quy cách lô, bước giá, biên độ của giá khớp. |
| MT-17-09 | Dòng lệnh và lỗi | `GET /portfolios/{portfolio_id}/paper-orders` | `items[].{id,asset_id,side,quantity,status,reject_reason,fill_session,fill_price,transaction_id}`. Sai lô giữ lượng gốc, `status=rejected`, `reject_reason=invalid_lot_size`, trường khớp là null. |
| MT-18-01 | Bảng xếp hạng | `GET /paper-groups/{group_id}/leaderboard` | `as_of`, `items[].{rank,display_name,twr,mdd,trades,unit}`. Schema khai báo `unit=percent` cho TWR/MDD. Giao diện hiện chuỗi API trả, giá trị null hiện “Thiếu dữ liệu”. NAV theo phiên của thành viên chờ quyết định công khai. |

## Báo cáo và trợ lý

| ID | Ô/vùng giao diện | Thao tác API | Trường và quy tắc |
| --- | --- | --- | --- |
| MT-19-01 | Kỳ, định dạng, kèm AI | `POST /portfolios/{portfolio_id}/reports` | `period_kind`, `period_start`, `period_end`, `format` PDF/XLSX, `include_ai_summary` mặc định không chọn trên UI. `429 rate_limited` dùng `Retry-After` khi có. |
| MT-19-02 | Tác vụ, lỗi, tải | `GET /portfolios/{portfolio_id}/reports` · `GET /portfolios/{portfolio_id}/reports/{job_id}` · `GET /portfolios/{portfolio_id}/reports/{job_id}/file` | `id` tác vụ, `period_kind`, `period_start`, `period_end`, `format`, `status`, `failure_reason?`, `file_sha256?`. `file_size?` theo byte có trong schema. Chỉ tải khi `done` và dùng đúng chủ sở hữu. |
| MT-19-03 | Metadata trong PDF/XLSX | `GET /portfolios/{portfolio_id}/reports/{job_id}/file` | Khối đầu tệp ghi tên danh mục, kỳ, ngày chốt, tiền cơ sở, nguồn giá, mô phỏng, phiên bản, định dạng. #86 tổng hợp `price_source` từ định giá đầu kỳ/cuối kỳ và hiệu suất. Có nhiều nguồn hiện `mixed`, trống hiện “không có”. Nhãn mô phỏng là “Có” khi ít nhất một trong ba phản hồi có `is_simulated=true`. Metadata xuất hiện trong nội dung tệp. |
| MT-20-01 | Hạn mức | `GET /assistant/usage` | `usage_date`, `used`, `limit`, `remaining`. Hiện `remaining/limit` ngay trên thao tác tạo, làm mới sau khi tạo. `429 ai_quota_exceeded` giải thích hết lượt. |
| MT-20-02 | Tạo và đọc tóm tắt | `POST /portfolios/{portfolio_id}/assistant/summary` | Gửi `as_of` và `period`. Hiện `output.headline`, `output.statements[].text` với `fact_ids` nối `output.facts[].id` (giá trị/đơn vị/nguồn/ngày), `output.data_gaps` và ngày chốt phản hồi. `disclaimer` có trong API. Giao diện dùng câu cố định đồng nội dung bên dưới khối. |
| MT-20-03 | Phản hồi và lỗi | `POST /assistant/feedback` · `POST /portfolios/{portfolio_id}/assistant/summary` | Phản hồi `summary_id` và `rating` (`up`/`down`). Tạo tóm tắt xử lý `403 assistant_disabled`, `422 ai_output_rejected`, `429 ai_quota_exceeded`, `503 ai_unavailable`. `AiFeedbackRequest` (`openapi.yaml:9094`) có `reason` tùy chọn, nullable (:9108); UI không gửi (`AssistantCard.tsx:177` chỉ gửi `summary_id`, `rating`). |
| MT-21-01 | Tin tức | `GET /portfolios/{portfolio_id}/assistant/news` | `as_of`, `days`. `items[].{title,summary,symbols,source,published_at,source_url,is_simulated}` và `as_of` phản hồi. `symbols[]` hiển thị trong mục Mã liên quan. Câu miễn trừ đặt cuối panel. |

## Đối chiếu các PR đã tích hợp

| PR và mốc merge | Nội dung áp vào ma trận |
| --- | --- |
| #68 `26b455d` | Báo cáo lấy hiệu suất/so sánh theo kỳ. |
| #69 `cfe0dae` · #76 `7d7ddbc` | Xử lý đầu ra trợ lý, kiểm ý định, luồng báo cáo kèm AI. |
| #70 `4262a15` | Giao dịch giấy và quy tắc XSTC/T31. |
| #71–#72, #74–#75 | Bằng chứng QĐ-9 và T39. Hợp đồng bổ sung năm `*_reason` và `external_id`. Đối chiếu mẫu FX-4/FX-5. |
| #77–#81, #83–#85 | Màn L1–L6 và B1–B4 hiện trên main. Lát giao diện dùng hợp đồng hiện tại trong ma trận trên. |
| #82 `81bac96` | `GET /assets` bắt buộc khóa `id`. |
| #86 `eb8b4bd` | `GET /profile` và metadata nguồn giá báo cáo. |
| #89 `3412020` | Mặc định `as_of` giới hạn theo ngày New York. |
| #90 `5b1794d` | Healthcheck worker uvicorn mặc định 30 giây. PR vận hành, không thêm trường UI/API. |

[Fixture tham chiếu T39](../../tv3/v2/nghiem-thu/t39-backend-chot/README.md) · [Kết quả đo QĐ-9](../../tv3/v2/nghiem-thu/qd9-chot-v2.md).
