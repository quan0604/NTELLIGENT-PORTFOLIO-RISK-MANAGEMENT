# G-UI0 · Ma trận UI ↔ API cập nhật cho nguyên mẫu IPRM v2

**Phiếu:** G-UI0-IMP-02 và IMP-03 · **Nền:** `4f72a2c3ab6e715a4137b09df22adef56e1d12bb` (`main`)
**Hợp đồng đối chiếu:** `docs/hop-dong/openapi.yaml` tại nền (dòng trích dẫn bên dưới).
**Dòng trích dẫn:** số dòng trong mục 1 và mục 5 đo theo `openapi.yaml` tại `4f72a2c` (9119 dòng). Tại `542cd1d`, file có 9265 dòng. Bảng ánh xạ sang dòng hiện tại ở mục 1.1.
**Ma trận gốc:** `docs/tv1/v2/ma-tran-truong-ui-api.md` tại commit `494c5774270ab42631187c7819d87c5f7f9a35fa` (148 dòng). Nay nằm ở `docs/tv1/t22/ma-tran-truong-ui-api.md`.

Tệp này không thay thế ma trận T22. Nó cập nhật sáu mục T22 nêu trong phiếu (MT-06-04, MT-06-09, MT-06-10, MT-09-01, MT-05-07, MT-08-06), chỉ rõ dòng hợp đồng và quy tắc hiển thị mà nguyên mẫu đã áp dụng, và ánh xạ 11 màn của nguyên mẫu sang màn SCR-V2 và dòng ma trận.

## Đối chiếu với ứng dụng v2 ở mốc C3

[Ma trận T22](../t22/ma-tran-truong-ui-api.md) ghim `main` tại `f7f4cb7e1284cbd9a32fabf2285fe92e3cb0de2e`. Dùng các quy tắc hiện tại khi kiểm ứng dụng hoặc hợp đồng. Phần phiếu IMP bên dưới ghi quyết định và bằng chứng ở thời điểm thiết kế nguyên mẫu.

| Màn G-UI0 | Khi đối chiếu ứng dụng hiện tại |
| --- | --- |
| 01–02 · Tổng quan/Chi tiết | #89 giới hạn mốc `as_of` phân tích theo hôm nay New York rồi chọn phiên XNYS. Ngày giá mới nhất toàn kho có thể khác ngày chốt trả về. |
| 03–04 · Theo dõi/Giao dịch | #82 có `Asset.id` bắt buộc, dùng làm `asset_id`. Sàn/mã/tiền hiện theo `exchange`, `symbol`, `currency` của tài sản. |
| 05 · Nhập sao kê | #74 bổ sung `errors[].external_id` tùy dòng. Ứng dụng hỗ trợ cả `valid_only` và `all_or_nothing`; lô thất bại của chế độ thứ hai có nhãn lịch sử “Ghi thất bại”. |
| 06 · So sánh | #74 bổ sung năm trường `*_reason` cho từng chỉ số. Alpha dùng `alpha_reason` cùng `alpha_status`; giá trị có đơn vị phần trăm 2 chữ số lẻ. |
| 08 · Giao dịch giấy | T31 kiểm phiên thường XSTC. Bảng hạng đọc các cột theo hợp đồng hiện hành. Quyền công khai NAV theo phiên chờ Chủ dự án quyết định. |
| 09 · Báo cáo | #86 lấy nguồn giá và nhãn mô phỏng từ định giá hai đầu kỳ và hiệu suất để ghi trong tệp. Tùy chọn kèm AI tác động nội dung tệp; vị trí câu miễn trừ theo wireframe T22. |
| 10 · AI | #86 dùng `GET /profile` để tải trạng thái đã lưu. Trong [wireframe T22](../t22/wireframe-v2.md#câu-miễn-trừ-và-hạn-mức), xem vị trí hạn mức từ API và câu miễn trừ theo từng vùng thực tế. |

## 1. Sáu mục cập nhật

Cột **Trạng thái cũ** lấy từ ma trận T22 (`494c577`). Cột **Trạng thái G-UI0** là kết luận đối chiếu với hợp đồng tại nền `4f72a2c`. Mọi dòng dưới đây cần QA đối chiếu lại trước khi đổi sang `đã khớp` trong ma trận chính thức.

| ID | Trường / endpoint | Trạng thái cũ (T22) | Căn cứ hợp đồng tại `4f72a2c` | Quy tắc hiển thị trong nguyên mẫu | Trạng thái G-UI0 | Màn nguyên mẫu |
|---|---|---|---|---|---|---|
| **MT-06-04** | `POST /api/v1/portfolios/{portfolio_id}/transactions` · `asset_id`, `symbol`, `exchange` của `Asset` | chờ | `TransactionCreate.asset_id`: bắt buộc với `buy`, `sell`, `stock_dividend` (LĐ-V2-01), dòng 5149. `symbol` chỉ giữ cho client v1, dòng 5146. `Asset.exchange` là bắt buộc, dòng 5093–5125. `listAssets` dòng 609. Mã trùng nhiều sàn trả `422 ambiguous_symbol` (dòng 5133–5150). | Ô **Sàn** đặt trước ô **Mã**. Mã chỉ lọc theo sàn đã chọn. Form gửi `asset_id`. Khi chưa chọn sàn, ô mã hiện “Chọn sàn trước”. Nếu server trả `ambiguous_symbol`, hiện “Mã có ở nhiều sàn, hãy chọn sàn trước”. | Đã đối chiếu OpenAPI và dispatch `TransactionCreateV2` tại nền. Chờ kiểm runtime T27. | 04 |
| **MT-06-09** | `POST /api/v1/portfolios/{portfolio_id}/transactions` · `fx_exchange`: `fx_from`, `fx_to`, `fx_rate`, `amount`, `fee` | chờ | `fx_from` dòng 5152, `fx_to` dòng 5158 (khác `fx_from`), `fx_rate` dòng 5190 (VND cho 1 USD, dương, tối đa 8 chữ số thập phân; VND→USD chia, USD→VND nhân). `amount` và `fee` theo tiền nguồn (dòng 5175, 5179). Tiền đích làm tròn một lần ROUND_HALF_UP: USD 2 lẻ, VND 0 lẻ (dòng 5163). LĐ-V2-02. | Khối **Đổi tiền** gồm tiền nguồn, tiền đích, tỷ giá, số tiền nguồn, phí (tiền nguồn). Tiền đích dự kiến chỉ là số ước tính, được làm tròn đúng một lần. Tỷ giá hiển thị đúng số chữ số API trả, không làm tròn thêm. | **Kết quả A (tĩnh, G-UI0): đã khớp.** Trường, đơn vị phí (tiền nguồn) và quy tắc làm tròn (ROUND_HALF_UP, USD 2 lẻ, VND 0 lẻ) đối chiếu hợp đồng, `check.py` đạt (mục 5.2). **Kết quả B (tương tác và API): chưa kiểm**, chuyển T27/G-UI2, chờ Leader xác nhận phạm vi. | 04 |
| **MT-06-10** | Sổ thật `POST /api/v1/portfolios/{portfolio_id}/transactions` · lỗi `409 insufficient_cash` · `details[].shortfall`, `details[].currency` | chờ | `ErrorDetailV2.currency` dòng 4785: với `insufficient_cash` là đồng tiền âm; với `insufficient_quantity` là null. `shortfall` dòng 4764: chuỗi dương, đơn vị theo `currency` (USD 2 lẻ, VND 0 lẻ), dòng 4764–4770. `field` luôn là trường đã gửi (dòng 811). `409` còn có `insufficient_quantity` hoặc xung đột idempotency. `422` là lỗi đầu vào như `ambiguous_symbol` hoặc chi tiết `missing_fx`. LĐ-V2-03. | Khi có cả `shortfall` và `currency`: “Thiếu {shortfall} {currency}” gắn vào `field`. Khi thiếu `currency` (ví dụ phản hồi v1): thông báo chung “Số dư tiền mặt không đủ cho lệnh này”, không đoán số tiền. Với `insufficient_quantity`: “Thiếu {shortfall} cổ phần {symbol}”. | Đã đối chiếu mã nguồn `portfolio_v2._violation_error` và `Violation.to_error_detail`. Chờ kiểm runtime T27. Đã đối chiếu IMP-11 (mục 5.7): `details[].field` là `quantity` cho lệnh mua và `amount` cho rút, đổi tiền. Hợp đồng ghi `field` chỉ cho biết ô nhập nào hiện lỗi. TV2 xác nhận hành vi backend. | 04 |
| **MT-09-01** | `GET /portfolios/{id}/imports` · `ImportBatch.file_name`, `created_at` | chờ | `ImportBatchList.items[]` là `ImportBatch` (dòng 7670–7676). `file_name`: tối đa 120 ký tự, không chứa đường dẫn, server bỏ phần đường dẫn (dòng 7618–7625). `created_at`: bắt buộc, `date-time` (dòng 7626). `committed_at` nullable. `created_by_display` là tên hiển thị, không phải mã người dùng. LĐ-V2-04. | Cột **Tệp** hiện `file_name` (không hiện đường dẫn). Cột **Tạo lúc** chuyển timestamp sang `Asia/Ho_Chi_Minh`, ghi `UTC+07:00`. Ca qua ngày: `2026-10-14T18:30:00Z` → `15/10/2026 01:30 (UTC+07:00)`. `committed_at` null hiện “—” và “Chưa ghi” trong cùng ô (`vn_ts(None)` trong `build.py`). | Đã đối chiếu LĐ-V2-04. Leader xác nhận múi giờ hiển thị trong hồ sơ 48. | 05 |
| **MT-05-07** | `GET /portfolios/{id}/benchmark` · `BenchmarkAnalytics.alpha`, `alpha_status` | FAIL (QAC-3, QAC-4); IMP-18 sửa về 2 lẻ | `alpha`: chuỗi thập phân hoặc null, là tỷ lệ, không phải phần trăm (dòng 7842). `alpha_status` ∈ `ok`, `undefined`, `insufficient_data`, `missing_prices` (dòng 7883). Ví dụ `alpha: '0.00504000'` (dòng 7924). `status`/`reason` tổng có enum không chứa mọi giá trị đã gặp (F7-11). | Phân biệt ba ca: (a) `alpha` = `"0.00504000"` và `alpha_status = ok` → **0,50%**; (b) `alpha` = `"0.00000000"` và `alpha_status = ok` → **0,00%** (0 là giá trị thật, không “—”); (c) `alpha` = null → **“—”** kèm nhãn theo `alpha_status`. Quy đổi ×100 đúng một lần, làm tròn ROUND_HALF_UP còn 2 chữ số lẻ. Không đọc `status`/`reason` tổng cho alpha. | **đã khớp theo hợp đồng và quy tắc 2 lẻ (IMP-18)**. Leader đã duyệt quy tắc 2 lẻ (hồ sơ 29, xác nhận lại ở hồ sơ 48). TV3 kiểm bằng fixture chuẩn (F7-11) trước verdict. [Fixture xem trước](fixtures/ui-preview-cases.json) có đủ ba ca. | 06 |
| **MT-08-06** | `POST /portfolios/{id}/imports` (202, xem trước) và `GET /portfolios/{id}/imports` (items) · `ImportBatch.sample` | FAIL (QAC-3): nullable sai | `sample` nằm trong danh sách bắt buộc (dòng 7581), `type: array`, không nullable (dòng 7612–7617). Không có `maxItems`. | `sample = []` → “Không có dòng mẫu” (trạng thái rỗng hợp lệ). `sample` null hoặc thiếu → **lỗi hợp đồng**: màn báo “Phản hồi không đúng hợp đồng”, không hiện như danh sách rỗng. Nguyên mẫu hiện tối đa 20 dòng đầu và ghi “Hiển thị 20 trên N dòng mẫu” (`src/build.py:734, 780`). **Ứng dụng hiện 5 dòng** (`backend/app/services/imports.py:588`, `frontend/src/v2/imports/ImportView.tsx:61`). Chênh lệch nằm trong [wireframe T22](../t22/wireframe-v2.md#chênh-lệch-wireframe-và-ui-thực-tế) và [việc chờ quyết định](../t22/README.md#việc-chờ-quyết-định). | **đã khớp theo hợp đồng** (không nullable). Số dòng hiển thị là quy tắc của nguyên mẫu, khác ứng dụng (5). [Fixture xem trước](fixtures/ui-preview-cases.json) có `[]`, `null`, thiếu trường và 25 phần tử. TV3 vẫn phụ trách kiểm fixture chuẩn (F7-12). | 05 |

### 1.1 Dòng trích dẫn sau khi hợp đồng đổi

Các số dòng trong mục 1 và mục 5 trỏ vào `openapi.yaml` tại `4f72a2c`. Bảng dưới ánh xạ từng số sang dòng ở `542cd1d` bằng so khớp khối dòng giữa hai phiên bản. Cột “nội dung đổi nhẹ” nghĩa là dòng đã đổi chữ, cần đọc lại trước khi trích. Các số hồ sơ như “hồ sơ 29” không nằm trong bảng.

| Dòng cũ (`4f72a2c`) | Dòng hiện tại (`542cd1d`) | Nội dung tại dòng hiện tại |
| --- | --- | --- |
| 609 | 609 | /api/v1/assets: |
| 811 | 812 | description: "Giao dịch không được ghi vì một trong hai lý do (nội dung đổi nhẹ) |
| 820 | 821 | insufficient_cash_buy: |
| 845 | 846 | transaction_id: null |
| 3839 | 3824 | với lot size 100 trả 201, status: rejected, reject_reason: i (nội dung đổi nhẹ) |
| 4764 | 4810 | shortfall: |
| 4770 | 4816 | description: Mã chứng khoán liên quan, dùng cho insufficient (nội dung đổi nhẹ) |
| 4785 | 4831 | description: 'Với insufficient_cash, đồng tiền bị âm; đơn vị (nội dung đổi nhẹ) |
| 5093 | 5139 | Asset: |
| 5125 | 5176 | type: |
| 5133 | 5184 | TransactionCreate: |
| 5146 | 5197 | symbol: |
| 5149 | 5200 | asset_id: |
| 5150 | 5201 | type: string |
| 5152 | 5203 | fx_from: |
| 5158 | 5209 | fx_to: |
| 5163 | 5214 | description: 'Hợp đồng v2 (LĐ-V2-02): đồng tiền đích của fx_ (nội dung đổi nhẹ) |
| 5164 | 5215 | quantity: |
| 5171 | 5222 | description: USD trên một đơn vị, lớn hơn 0, phần nguyên tối (nội dung đổi nhẹ) |
| 5175 | 5226 | description: 'USD, lớn hơn 0, phần nguyên tối đa 12 chữ số, (nội dung đổi nhẹ) |
| 5179 | 5230 | description: 'USD, từ 0, phần nguyên tối đa 12 chữ số, tối đ (nội dung đổi nhẹ) |
| 5190 | 5241 | fx_rate: |
| 7581 | 7667 | - sample |
| 7612 | 7698 | sample: |
| 7617 | 7703 | type: string |
| 7618 | 7704 | file_name: |
| 7625 | 7711 | description: 'Hợp đồng v2 (LĐ-V2-04): mã mẫu nhập đã dùng, k (nội dung đổi nhẹ) |
| 7626 | 7712 | created_at: |
| 7670 | 7756 | - items |
| 7676 | 7762 | $ref: '#/components/schemas/ImportBatch' |
| 7842 | 7931 | alpha: |
| 7883 | 7972 | alpha_status: |
| 7924 | 8058 | alpha: '0.00504000' |
| 8420 | 8559 | enum: |
| 8454 | 8593 | reject_reason: invalid_lot_size; quantity giữ nguyên. Các lỗ (nội dung đổi nhẹ) |
| 8456 | 8595 | fill_session: |
| 8610 | 8756 | file_size: |
| 8618 | 8764 | - string |
| 8967 | 9113 | ImportCommitRequest: |
| 8979 | 9125 | AssistantSettings: |

Khoảng dòng trong mục 1 đổi theo hai đầu mút trong bảng. Ví dụ `5093–5125` nay là `5139–5176`, `7612–7617` nay là `7698–7703`.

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
- **Trợ lý AI:** chỉ có luồng tóm tắt theo mẫu. Câu miễn trừ hiển thị nguyên văn từ `04` mục 3.5 ở SCR-V2-07, 19, 20, 21. Phạm vi này mâu thuẫn với SRS UC-V2-08 và đang chờ Leader quyết định (xem [việc chờ quyết định](../t22/README.md#việc-chờ-quyết-định), mục 1).
- **Giao dịch giấy:** luôn có nhãn “Mô phỏng”, tách khỏi danh mục thật.

## 4. Điểm cần xác minh tiếp theo

| Mã | Nội dung | Ảnh hưởng | Người quyết |
|---|---|---|---|
| MT-06-04, MT-06-09, MT-06-10 | Đã đọc hợp đồng và nhánh xử lý v2 tại SHA nền. Chưa tự kiểm qua HTTP. | Kiểm ở T27/G-UI2 | TV1 · TV2 |
| MT-05-07 | Ba ca alpha có fixture xem trước | QA runtime dùng fixture chuẩn (F7-11) | TV3 |
| MT-08-06 | Bốn ca sample có fixture xem trước | QA runtime dùng fixture chuẩn (F7-12) | TV3 |
| MT-09-01 | Leader xác nhận `Asia/Ho_Chi_Minh` (UTC+07:00). Có ca UTC qua ngày trong fixture xem trước. | QA xác nhận cột thời điểm và ngày đổi đúng | QA TESTER |
| Màn 05 | Chế độ ghi: `valid_only` và `all_or_nothing` (dòng 8967–8979). Nguyên mẫu hiện `all_or_nothing` ở trạng thái không khả dụng | Không chặn | Không có |
| MT-17-06…08 | Cutoff phiên giấy (`order_time`, `timezone`, `close_time`, `cutoff_rule`, đều readOnly) có trong schema đơn lệnh giấy (dòng 8420–8456). Nguyên mẫu màn 08 đã khớp tĩnh (mục 5.3). Ca FX-6 chưa đối chiếu với SHA đóng băng; fixture `fx6_paper.json` không có phiên 27/11/2026 (chỉ 02–13/11). | Màn 08 | TV2 · TV3 |
| F5-05 | `fx6_paper.json` có `timezone` và `close_time` ở khối tài sản (dòng 29–31) nhưng danh sách phiên dừng ở 13/11. Phiên 27/11/2026 trên màn 08 là ngày chốt ASOF, chưa có trong fixture T24. | Chọn ngày phiên cho màn 08 | TV3 · Leader xác nhận |
| Màn 08 | Phí dự kiến “45.000 ₫” cho 150 VCB không khớp quy tắc phí của fixture FX-6 (`buy_rate` 0,0015). Không thuộc phiếu IMP-10, chưa sửa. | Số trên màn 08 | TV2 |
| Màn 08 | Thông báo “HTTP 422 · insufficient_cash” trên lệnh giấy chưa đối chiếu với hợp đồng. Hợp đồng dùng mã lỗi nghiệp vụ theo chuẩn chung. | Thông báo lỗi lệnh giấy | TV2 |

## 5. Phiếu IMP-10 · Sửa phát hiện QA F-01…F-07

Mục này ghi kết quả của phiếu G-UI0-IMP-10. Nguồn kiểm: `src/build.py` và `src/check.py` ở commit IMP-10. Mọi mục đều là kiểm tĩnh hoặc kiểm bằng Chrome trên nguyên mẫu. Không có kiểm API thật.

### 5.1 Màn 04 · F-01 đến F-03

- Đơn giá USD nhận tối đa 4 chữ số thập phân theo từng mã. Chấp nhận `104.125` và `104,125`. Phí tính trên giá đầy đủ độ chính xác, làm tròn khi hiển thị.
- Lỗi nhập hiện ngay cạnh ô giá hoặc ô số lượng (`#px-err`, `#qty-err`). Khi giá hoặc số lượng trống, bằng 0, âm, sai định dạng, phí và thuế hiện `—`.
- Nhập lại giá trị hợp lệ thì tính lại ngay.
- Kiểm Chrome bốn biến thể (sáng/tối × desktop/mobile): đạt.

### 5.2 Đổi tiền · F-04 (hai kết quả riêng cho MT-06-09)

| Kết quả | Phạm vi | Nội dung | Trạng thái |
|---|---|---|---|
| **A. Kiểm tĩnh trong G-UI0** | Trường dữ liệu, đơn vị phí, quy tắc làm tròn | Phí tính theo tiền nguồn (`fee` theo `fx_from`). Tiền đích làm tròn một lần ROUND_HALF_UP: USD 2 lẻ, VND 0 lẻ. Mẫu `50,00 USD` × `25400` → `1.270.000 ₫`; mẫu `1000 VND` ÷ `25400` → `0,04 USD`. Được khóa trong `check_ticket_rules()` | Đạt |
| **B. Kiểm tương tác và API** | Ca nhập liệu trong Chrome, gọi `TransactionCreateV2` thật | Không thuộc G-UI0. Chuyển sang phiếu tích hợp T27/G-UI2 | Chờ Leader xác nhận phạm vi |

### 5.3 Màn 08 · F-05 (ngày phiên và nhãn cutoff)

- Ngày phiên đổi từ thứ Bảy `28/11/2026` sang `27/11/2026` (thứ Sáu), lấy từ `fixtures/ui-preview-assets.json` (`paper_session`). `check.py` kiểm ngày trong tuần < 5 và không còn `28/11/2026`.
- Nhãn cutoff theo schema: “Phiên 27/11/2026 · close_time 14:45 (Asia/Ho_Chi_Minh)”. Ghi chú: `cutoff_rule: current_session` trước 14:45; `next_session` từ 14:45 trở đi (`openapi.yaml` readOnly).
- Đối chiếu MT-17-06…08: 14:44 → `current_session`; 14:45 và 14:46 → `next_session` (`docs/hop-dong/fx-examples-map.md`).
- Thông báo lô sai đổi theo contract: “150 cổ phần không đủ lô 100. Lệnh được lưu với trạng thái Từ chối, reject_reason = invalid_lot_size, số lượng giữ nguyên 150.” Đã bỏ “Lệnh vẫn được gửi” và “Sai lô chỉ cảnh báo”.

### 5.4 Ma trận và build · F-06 (chuỗi thông báo)

| Chuỗi | Ma trận / nguyên mẫu trước | Hợp đồng | Sau IMP-10 | Trạng thái |
|---|---|---|---|---|
| Mã trùng nhiều sàn (`ambiguous_symbol`) | Mã có ở nhiều sàn… (màn 04, dùng “Mã này có ở nhiều sàn”) | `422 ambiguous_symbol`, dòng 5133–5150 | “Mã có ở nhiều sàn, hãy chọn sàn trước.” | Đã sửa |
| Thiếu cổ phần khi bán (`insufficient_quantity`) | Chưa có banner | `409`, `currency` null (dòng 4785) | “Thiếu 10 cổ phần AAPL cho lệnh bán. Không có đơn vị tiền.” | Đã thêm |
| Thời điểm ghi chưa có (`committed_at` null) | “—” không có “Chưa ghi” | Nullable, dòng 7626 | “— Chưa ghi” | Đã sửa |
| Lệnh giấy sai lô (màn 08) | “Sai lô chỉ cảnh báo” / “Lệnh vẫn được gửi” | `201`, `status: rejected`, `reject_reason: invalid_lot_size`, số lượng giữ nguyên (dòng 8454, 3839) | Theo chuỗi mục 5.3 | Đã sửa |

### 5.5 Build · F-07 (phiên bản CSS và tính tái lập)

- Phiên bản CSS = SHA-256 của `tokens.css` + `app.css`, lấy 12 ký tự đầu. Không dùng ngày giờ build.
- Phạm vi so sánh: `build.py` sinh 46 tệp HTML (44 nguyên mẫu, `index.html`, `thanh-phan.html`); `check.py` ghi thêm 1 báo cáo (`kiem-tuong-phan.md`). Tổng 47 tệp. Hai lần build liên tiếp cho ra 47 tệp giống hệt nhau từng byte. (Số 59 ở bản IMP-10 tính cả fixture và tài liệu viết tay, không thuộc đầu ra build; đã sửa ở IMP-12.)

### 5.6 Việc còn mở

- MT-06-10: thông báo `insufficient_cash` theo `details[].field` đã đối chiếu ở mục 5.7. TV2 xác nhận hành vi backend.
- Lệnh giấy `reject_reason = insufficient_cash` trên màn 08: nguồn là fixture FX-6 (`expect.rejected`, ca A2). Hợp đồng chưa liệt kê giá trị này cho lệnh giấy (dòng 8454: “các lỗi nghiệp vụ khác giữ theo hợp đồng hiện hành”). TV2 xác nhận.
- Biểu phí lệnh giấy: màn 08 dùng biểu phí xem trước 0,001 (`ui-preview-assets.json`), còn FX-6 dùng `buy_rate` 0,0015 (`fx6_paper.json`). TV2 và TV3 xác nhận biểu phí nào áp cho lệnh giấy.
- Phiên 27/11/2026 đã bỏ khỏi màn 08 ở IMP-12. Màn 08 dùng ca A2 của FX-6 (phiên 05/11/2026).
- CI hiện không chạy kiểm g-ui0 (`.github/workflows/ci.yml`), nên CI xanh không chứng minh gói này đạt. Kiểm g-ui0 chạy tại máy QA bằng `check.py`.

### 5.7 IMP-11 · Số lượng lẻ và đối chiếu ca giao dịch giấy

**Số lượng (màn 04).** Theo `quantity` trong `openapi.yaml` (dòng 5164–5171): số dương, phần nguyên tối đa 12 chữ số, tối đa 6 chữ số thập phân. Ghi chú IMP-14: quy ước nhập là vi-VN (mục 5.9), nên `1,5` và `1.500` hợp lệ, còn `1.5` báo lỗi. Bảng dưới là kết quả IMP-11. Các giá trị sau báo lỗi cạnh ô và phí, thuế hiện `—`:

| Nhập | Thông báo | Mã lỗi hợp đồng |
|---|---|---|
| trống | Nhập số lượng | — |
| `0` | Số lượng phải lớn hơn 0 | `out_of_range` |
| `-1` | Số lượng không được âm | — |
| `abc` | Số lượng chỉ gồm chữ số và dấu thập phân | — |
| `1.0000001` | Số lượng tối đa 6 chữ số thập phân | `too_many_decimals` |
| 13 chữ số nguyên | Số lượng tối đa 12 chữ số phần nguyên | `out_of_range` |

`check.py` kiểm bộ ca trên bằng đúng mẫu hợp đồng. Chrome kiểm chức năng trong JavaScript, bốn biến thể.

**Thiếu số dư theo `details[].field` (màn 04).** Hợp đồng `openapi.yaml` dòng 820–845:
- Lệnh mua thiếu tiền: `field: quantity`, ví dụ `Thiếu 504.00 USD` (`insufficient_cash_buy`).
- Rút tiền hoặc đổi tiền thiếu tiền: `field: amount`, ví dụ `Thiếu 120.00 USD` (`insufficient_cash`).
- Thiếu `currency` (phản hồi v1): hiện thông báo chung, không đoán số tiền.

Nguyên mẫu ghi rõ ô nhận lỗi trên từng ca minh họa. Ca đổi tiền được thêm vào.

**Lệnh giấy (màn 08).** Thiếu tiền giấy hiện “Lệnh Từ chối”, `status = rejected`, `reject_reason = insufficient_cash`, số lượng giữ nguyên. Nguồn: FX-6, ca A2 (`fx6_paper.json`, `expect.rejected`). Nhãn `HTTP 422 · insufficient_cash` đã bỏ.

**Ví dụ minh họa VCB 150 cổ phần (màn 08).** Ghi nhãn “minh họa”. Phí `14.175 ₫` = 150 × 94.500 ₫ × 0,001, tối thiểu 1.000 ₫. Đầu vào lấy từ `ui-preview-assets.json`. Phiên 27/11/2026 ghi là ngày chốt của nguyên mẫu, không lấy từ FX-6.

**Kiểm chứng.** Hai lần build sạch cho 47 tệp (46 HTML của build, 1 báo cáo của check) giống hệt từng byte. `check.py` đạt. Chrome bốn biến thể 04: số lượng `1,5`, `0.000001` hợp lệ (IMP-11, quy ước cũ; IMP-14 đổi thành `1,5`, `1.500`, `0,000001`); `1.0000001`, `0`, trống, `-1`, `abc`, 13 chữ số báo lỗi; sàn đổi thì mã và phí cập nhật đúng; giá USD 4 chữ số và lỗi giá vẫn đạt. Ảnh: `anh-kiem-imp11/`.

### 5.8 IMP-12 · Đồng bộ ca FX-6 và cách nhập giá USD

**Màn 08, ca A2 trọn bộ.** Lấy từ `docs/tv3/v2/fixtures/fx6_paper.json` và lưu trong `ui-preview-assets.json` (`paper_fx6`). `check.py` đối chiếu lại với file gốc.
- Mã `ABC` trên `XSTC`, mua `200000`, đặt 05/11/2026 14:30, phiên khớp 05/11/2026 (`current_session`, `close_time` 14:45, `Asia/Ho_Chi_Minh`).
- Phí = 200.000 × 10.300 ₫ × 0,0015 = **3.090.000 ₫** (`buy_rate` FX-6, `min_fee` 0).
- Kết quả: **Từ chối**, `reject_reason = insufficient_cash`, không phát sinh khớp lệnh.
- Không dùng 21.263 ₫ làm kết quả của A2.
- Bảng lệnh giấy có đủ A1 đến A4 từ cùng fixture: A1 và A3 đã khớp, A2 từ chối, A4 đặt 15:01 chuyển sang phiên 10/11 (`next_session`). `expect.filled_counts` của A là 3.
- Ca VCB 150 cổ phần sai lô được ghi là **ca minh họa riêng**, không thuộc FX-6. Phí 14.175 ₫ lấy từ biểu phí của `ui-preview-assets.json`.

**Màn 04, giá USD · đã thay ở IMP-14.** Cách hiểu IMP-12 (`1.500` = 1,5 USD) là đề xuất của TV1, không phải chỉ đạo của Leader. Cách hiểu này bị thay bằng quy ước vi-VN LĐ-UI-08 (mục 5.9). Ảnh `anh-kiem-imp12/` ghi lại trạng thái IMP-12, không còn là kết quả đúng.

**Build và hồ sơ (hai phát hiện Low).**
- Băm CSS sau khi chuẩn hóa CRLF → LF, nên `css_version` không đổi giữa Windows và Linux.
- Đầu ra ghi bằng LF cố định (`write_lf`), không dùng `write_text` (trên Windows ghi CRLF).
- Kiểm thử: build với đầu vào CRLF và LF cho cùng 47 tệp giống hệt nhau từng byte.

### 5.9 IMP-14 · Quy ước vi-VN cho ô số (LĐ-UI-08), màn 05 và miễn trừ AI

**Quy ước.** LĐ-UI-08 là chỉ đạo của Leader, trong hồ sơ 50. Hồ sơ đó không nằm trong repo, nên nội dung dưới đây lấy từ ticket IMP-14. Dấu chấm là nhóm nghìn, dấu phẩy là phần thập phân, dùng chung cho mọi ô số. Giới hạn theo trường: giá USD tối đa 4 chữ số lẻ; số tiền USD tối đa 2 chữ số lẻ; số lượng tối đa 6 chữ số lẻ; phần nguyên tối đa 12 chữ số.

| Nhập | Giá trị hiểu | Kết quả |
|---|---|---|
| `1.500`, `1.500,00` | 1500 | hợp lệ |
| `1,5`, `1,500` | 1,5 | hợp lệ |
| `104.125` | 104125 | hợp lệ |
| `104,125` | 104,125 | hợp lệ |
| `1.500.000,25` | 1500000,25 | hợp lệ |
| `1.5` | — | lỗi cạnh ô: “Dùng dấu phẩy cho phần thập phân, ví dụ 1,5” |
| `104.12345` | — | lỗi cạnh ô: sai nhóm nghìn, cùng gợi ý |
| `104,12345` | — | lỗi cạnh ô: tối đa 4 chữ số lẻ |

**Xem trước và chuẩn hóa.** Khi rời ô hợp lệ, số được chuẩn hóa theo trường (giá USD tối thiểu 2 chữ số lẻ, số tiền USD luôn 2 chữ số lẻ). Dòng “Xem trước” ngay bên dưới hiện đúng số dùng để tính phí và thuế. Lỗi giá hoặc số lượng: phí và thuế hiện `—`.

**Gợi ý cũ bị gỡ.** Gợi ý “1.500 USD được hiểu là 1,5 USD…” của IMP-12 không còn trong nguyên mẫu. `check.py` kiểm điều này.

**Đổi tiền (màn 04).** Số tiền nguồn `50,00`, phí `0,50`, tỷ giá `25.400`; tiền đích `1.270.000 ₫` tính từ đúng các số đã hợp lệ. `50.00` báo lỗi.

**Màn 05, nhập tệp.** `413 · file_too_large` ghi giới hạn 2 MB (2.097.152 byte). `413 · payload_too_large` là ngưỡng 3 MB của Nginx, ghi riêng.

**Miễn trừ AI (màn 09, 10 và trang thành phần).** Câu miễn trừ trong nguyên mẫu khớp nguyên văn với `docs/hop-dong/openapi.yaml` và ví dụ trong `docs/hop-dong/mau/v2.json`. `v2.json` có trên nhánh `tv1/g-ui0-imp04-ung-vien-qa` nhưng không có trên `main`, nên đối chiếu dùng bản trên nhánh. Không sửa chữ nào; hợp đồng API giữ nguyên.
