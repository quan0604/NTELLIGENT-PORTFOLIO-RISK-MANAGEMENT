# G-UI0 · Ma trận UI ↔ API cập nhật cho nguyên mẫu IPRM v2

**Phiếu:** G-UI0-IMP-02 và IMP-03 · **Nền:** `4f72a2c3ab6e715a4137b09df22adef56e1d12bb` (`main`)
**Hợp đồng đối chiếu:** `docs/hop-dong/openapi.yaml` tại nền (dòng trích dẫn bên dưới).
**Ma trận gốc:** `docs/tv1/v2/ma-tran-truong-ui-api.md` của T22, commit `494c5774270ab42631187c7819d87c5f7f9a35fa` (148 dòng).

Tệp này không thay thế ma trận T22. Nó cập nhật sáu mục T22 nêu trong phiếu (MT-06-04, MT-06-09, MT-06-10, MT-09-01, MT-05-07, MT-08-06), chỉ rõ dòng hợp đồng và quy tắc hiển thị mà nguyên mẫu đã áp dụng, và ánh xạ 11 màn của nguyên mẫu sang màn SCR-V2 và dòng ma trận.

## 1. Sáu mục cập nhật

Cột **Trạng thái cũ** lấy từ ma trận T22 (`494c577`). Cột **Trạng thái G-UI0** là kết luận đối chiếu với hợp đồng tại nền `4f72a2c`. Mọi dòng dưới đây cần QA đối chiếu lại trước khi đổi sang `đã khớp` trong ma trận chính thức.

| ID | Trường / endpoint | Trạng thái cũ (T22) | Căn cứ hợp đồng tại `4f72a2c` | Quy tắc hiển thị trong nguyên mẫu | Trạng thái G-UI0 | Màn nguyên mẫu |
|---|---|---|---|---|---|---|
| **MT-06-04** | `POST /api/v1/portfolios/{portfolio_id}/transactions` · `asset_id`, `symbol`, `exchange` của `Asset` | chờ | `TransactionCreate.asset_id`: bắt buộc với `buy`, `sell`, `stock_dividend` (LĐ-V2-01), dòng 5149. `symbol` chỉ giữ cho client v1, dòng 5146. `Asset.exchange` là bắt buộc, dòng 5093–5125. `listAssets` dòng 609. Mã trùng nhiều sàn trả `422 ambiguous_symbol` (dòng 5133–5150). | Ô **Sàn** đặt trước ô **Mã**. Mã chỉ lọc theo sàn đã chọn. Form gửi `asset_id`. Khi chưa chọn sàn, ô mã hiện “Chọn sàn trước”. Nếu server trả `ambiguous_symbol`, hiện “Mã có ở nhiều sàn, hãy chọn sàn trước”. | Đã đối chiếu OpenAPI và dispatch `TransactionCreateV2` tại nền. Chờ kiểm runtime T27. | 04 |
| **MT-06-09** | `POST /api/v1/portfolios/{portfolio_id}/transactions` · `fx_exchange`: `fx_from`, `fx_to`, `fx_rate`, `amount`, `fee` | chờ | `fx_from` dòng 5152, `fx_to` dòng 5158 (khác `fx_from`), `fx_rate` dòng 5190 (VND cho 1 USD, dương, tối đa 8 chữ số thập phân; VND→USD chia, USD→VND nhân). `amount` và `fee` theo tiền nguồn (dòng 5175, 5179). Tiền đích làm tròn một lần ROUND_HALF_UP: USD 2 lẻ, VND 0 lẻ (dòng 5163). LĐ-V2-02. | Khối **Đổi tiền** gồm tiền nguồn, tiền đích, tỷ giá, số tiền nguồn, phí (tiền nguồn). Tiền đích dự kiến chỉ là số ước tính, được làm tròn đúng một lần. Tỷ giá hiển thị đúng số chữ số API trả, không làm tròn thêm. | Đã đối chiếu OpenAPI và dispatch `TransactionCreateV2` tại nền. Chờ kiểm runtime T27. | 04 |
| **MT-06-10** | Sổ thật `POST /api/v1/portfolios/{portfolio_id}/transactions` · lỗi `409 insufficient_cash` · `details[].shortfall`, `details[].currency` | chờ | `ErrorDetailV2.currency` dòng 4785: với `insufficient_cash` là đồng tiền âm; với `insufficient_quantity` là null. `shortfall` dòng 4764: chuỗi dương, đơn vị theo `currency` (USD 2 lẻ, VND 0 lẻ), dòng 4764–4770. `field` luôn là trường đã gửi (dòng 811). `409` còn có `insufficient_quantity` hoặc xung đột idempotency. `422` là lỗi đầu vào như `ambiguous_symbol` hoặc chi tiết `missing_fx`. LĐ-V2-03. | Khi có cả `shortfall` và `currency`: “Thiếu {shortfall} {currency}” gắn vào `field`. Khi thiếu `currency` (ví dụ phản hồi v1): thông báo chung “Số dư tiền mặt không đủ cho lệnh này”, không đoán số tiền. Với `insufficient_quantity`: “Thiếu {shortfall} cổ phần {symbol}”. | Đã đối chiếu mã nguồn `portfolio_v2._violation_error` và `Violation.to_error_detail`. Chờ kiểm runtime T27. | 04 |
| **MT-09-01** | `GET /portfolios/{id}/imports` · `ImportBatch.file_name`, `created_at` | chờ | `ImportBatchList.items[]` là `ImportBatch` (dòng 7670–7676). `file_name`: tối đa 120 ký tự, không chứa đường dẫn, server bỏ phần đường dẫn (dòng 7618–7625). `created_at`: bắt buộc, `date-time` (dòng 7626). `committed_at` nullable. `created_by_display` là tên hiển thị, không phải mã người dùng. LĐ-V2-04. | Cột **Tệp** hiện `file_name` (không hiện đường dẫn). Cột **Tạo lúc** chuyển timestamp sang `Asia/Ho_Chi_Minh`, ghi `UTC+07:00`. Ca qua ngày: `2026-10-14T18:30:00Z` → `15/10/2026 01:30 (UTC+07:00)`. `committed_at` null hiện “—” kèm “Chưa ghi”. | Đã đối chiếu LĐ-V2-04. DO đã chốt múi giờ hiển thị. | 05 |
| **MT-05-07** | `GET /portfolios/{id}/benchmark` · `BenchmarkAnalytics.alpha`, `alpha_status` | FAIL (QAC-3, QAC-4); IMP-18 sửa về 2 lẻ | `alpha`: chuỗi thập phân hoặc null, là tỷ lệ, không phải phần trăm (dòng 7842). `alpha_status` ∈ `ok`, `undefined`, `insufficient_data`, `missing_prices` (dòng 7883). Ví dụ `alpha: '0.00504000'` (dòng 7924). `status`/`reason` tổng có enum không chứa mọi giá trị đã gặp (F7-11). | Phân biệt ba ca: (a) `alpha` = `"0.00504000"` và `alpha_status = ok` → **0,50%**; (b) `alpha` = `"0.00000000"` và `alpha_status = ok` → **0,00%** (0 là giá trị thật, không “—”); (c) `alpha` = null → **“—”** kèm nhãn theo `alpha_status`. Quy đổi ×100 đúng một lần, làm tròn ROUND_HALF_UP còn 2 chữ số lẻ. Không đọc `status`/`reason` tổng cho alpha. | **đã khớp theo hợp đồng và quy tắc 2 lẻ (IMP-18)**. Còn chờ Leader phê duyệt quy tắc 2 lẻ (T22 mục 10) và TV3 kiểm bằng fixture chuẩn (F7-11). [Fixture xem trước](fixtures/ui-preview-cases.json) có đủ ba ca. | 06 |
| **MT-08-06** | `POST /portfolios/{id}/imports` (202, xem trước) và `GET /portfolios/{id}/imports` (items) · `ImportBatch.sample` | FAIL (QAC-3): nullable sai | `sample` nằm trong danh sách bắt buộc (dòng 7581), `type: array`, không nullable (dòng 7612–7617). Không có `maxItems`. | `sample = []` → “Không có dòng mẫu” (trạng thái rỗng hợp lệ). `sample` null hoặc thiếu → **lỗi hợp đồng**: màn báo “Phản hồi không đúng hợp đồng”, không hiện như danh sách rỗng. Hiện tối đa 20 dòng đầu và ghi “Hiển thị 20 trên N dòng mẫu”. | **đã khớp theo hợp đồng** (không nullable). [Fixture xem trước](fixtures/ui-preview-cases.json) có `[]`, `null`, thiếu trường và 25 phần tử. TV3 vẫn phụ trách kiểm fixture chuẩn (F7-12). | 05 |

**Ghi chú về trạng thái.** Trạng thái ghi kết quả đối chiếu tài liệu và mã nguồn ở SHA nền. Nguyên mẫu dùng dữ liệu mô phỏng. Tại nền, `transactions.py` chọn nhánh v2 theo trường hoặc loại giao dịch, `transaction_v2.py` khai báo `asset_id` và `fx_exchange`, `portfolio_v2.py` trả HTTP 409 cho lỗi số dư và giữ `currency` từ chi tiết nghiệp vụ. Kiểm tương đương luồng v1 thuộc G-UI1. T27/G-UI2 kiểm tích hợp giao dịch v2 qua API thật.

## 2. Ánh xạ 11 màn nguyên mẫu sang màn SCR-V2 và dòng ma trận

| Màn nguyên mẫu | Số | SCR-V2 (wireframe T22) | Dòng ma trận T22 áp dụng (theo tiền tố) |
|---|---|---|---|
| Tổng quan danh mục | 01 | SCR-V2-01, 04, 05 | MT-01-*, MT-04-04/05, MT-05-* |
| Chi tiết danh mục, bảng nắm giữ, biểu đồ | 02 | SCR-V2-03, 05 | MT-03-*, MT-04-*, MT-05-06/07 |
| Bảng giá, theo dõi, bộ lọc | 03 | SCR-V2-10, 11 | MT-10-*, MT-11-* (không có cột điểm hay khuyến nghị) |
| Đặt giao dịch | 04 | SCR-V2-06 | MT-06-04, MT-06-09, MT-06-10 |
| Nhập sao kê và dòng lỗi | 05 | SCR-V2-08, 09 | MT-08-05/06, MT-09-01 |
| So sánh với chỉ số | 06 | SCR-V2-12 | MT-12-*, MT-05-07 |
| Cảnh báo và thông báo | 07 | SCR-V2-13, 14, 15 | MT-13-*, MT-14-*, MT-15-* |
| Giao dịch giấy và xếp hạng | 08 | SCR-V2-16, 17, 18 | MT-16-*, MT-17-*, MT-18-* |
| Báo cáo và tải tệp | 09 | SCR-V2-19 | MT-19-* (`file_size`, `failure_reason` có trong `ReportJob`, dòng 8610–8618) |
| Trợ lý AI, dữ kiện, tin tức | 10 | SCR-V2-07, 20, 21 | MT-07-*, MT-20-*, MT-21-* (`AiSummary.statements[].fact_ids`, `AiNewsItem.summary` có trong schema) |
| Đăng nhập | 11 | Màn đăng nhập v1, vẽ lại | Không có dòng trường riêng; mã lỗi `invalid_credentials`, `too_many_attempts`, `session_expired` |

## 3. Quy tắc chung áp cho mọi trường trong nguyên mẫu

- **Tiền:** VND 0 lẻ, chấm nghìn (`25.037.500 ₫`); USD 2 lẻ (`1.018,00 USD`). Luôn kèm loại tiền.
- **Tỷ lệ/phần trăm:** ratio ×100 đúng một lần; % 2 lẻ, dấu phẩy thập phân.
- **Giá trị không xác định:** “—” kèm lý do. **0 là giá trị thật**, hiện `0` hoặc `0,00` kèm đơn vị.
- **as_of:** mọi số phân tích và bảng giá ghi ngày chốt. Thiếu thì ghi “chưa có ngày chốt”.
- **Nhãn mô phỏng:** theo `is_simulated` trong dữ liệu API, không theo chế độ build (bài học F4).
- **Trợ lý AI:** chỉ có luồng tóm tắt theo mẫu. Câu miễn trừ hiển thị nguyên văn từ `04` mục 3.5 ở SCR-V2-07, 19, 20, 21.
- **Giao dịch giấy:** luôn có nhãn “Mô phỏng”, tách khỏi danh mục thật.

## 4. Điểm cần xác minh tiếp theo

| Mã | Nội dung | Ảnh hưởng | Người quyết |
|---|---|---|---|
| MT-06-04, MT-06-09, MT-06-10 | Đã đọc hợp đồng và nhánh xử lý v2 tại SHA nền. Chưa tự kiểm qua HTTP. | Kiểm ở T27/G-UI2 | TV1 · TV2 |
| MT-05-07 | Quy tắc 2 lẻ cần Leader phê duyệt (T22 mục 10) | Thẻ alpha trong màn 06 | Leader |
| MT-05-07 | Ba ca alpha có fixture xem trước | QA runtime dùng fixture chuẩn (F7-11) | TV3 |
| MT-08-06 | Bốn ca sample có fixture xem trước | QA runtime dùng fixture chuẩn (F7-12) | TV3 |
| MT-09-01 | DO chốt `Asia/Ho_Chi_Minh` (UTC+07:00). Có ca UTC qua ngày trong fixture xem trước. | QA xác nhận cột thời điểm và ngày đổi đúng | QA TESTER |
| Màn 05 | Chế độ ghi: `valid_only` và `all_or_nothing` (dòng 8967–8979). Nguyên mẫu hiện `all_or_nothing` ở trạng thái không khả dụng | Không chặn | Không có |
| MT-17-06…08 | Cutoff phiên giấy (`order_time`, `timezone`, `close_time`, `cutoff_rule`, đều readOnly) có trong schema đơn lệnh giấy (dòng 8420–8445), nhưng ca FX-6 chưa đối chiếu với SHA đóng băng | Màn 08 | TV2 · TV3 |
