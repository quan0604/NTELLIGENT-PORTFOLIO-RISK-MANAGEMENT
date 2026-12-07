# T39 backend · chốt (đợt chốt, sau đợt 1b)

Tiếp nối `../t39-backend-dot1b/` (không ghi đè). Sinh bằng `docs/tv3/v2/xuat_hang_t39.py` và `doi_chieu_t39.py --backend`.

## Nguồn và môi trường

- Bản dựng: `7d17760ba5e726a42fc9f811439ff038be815424` (nhánh `tv2/v2-t39-chot`, nền `origin/main` 266874d). Gói là `git archive` của SHA đó, SHA-256 gói `309aec5f41b856652652d7e460266e41d4e1ca78df22c07d9ffabdcea5672f2a` (không nằm trong repo).
- PostgreSQL 17 riêng (`127.0.0.1`, container tạm `iprm-t39chot-pg17`, mật khẩu ngẫu nhiên không ghi vào Git). Mỗi ca một schema bằng migration thật. Container xóa sau khi đo.
- Kỳ vọng: `fixtures/answers_v2.json`. Fixture và số liệu mô phỏng không đổi.
- SHA-256 tính trên nội dung LF như lưu trong Git (`SHA256SUMS`).

## Số liệu cuối (388 hàng)

| Lớp | Đạt | Lệch | Chưa đo |
|---|---|---|---|
| Engine | 367 | 1 | 20 |
| API | 247 | 1 | 140 |
| Cả hai (đạt) | 231 | 1 | 156 |

Đợt 1b: engine 365/1/22, API 233/1/154, cả hai 220/1/167.

So với đợt 1b: API đạt thêm 14 hàng (5 FX-4 `external_id`, 9 FX-5 `*_reason`); FX-6 trở lại như đợt 1b sau khi có giá tham chiếu. Số hàng API chưa đo giảm từ 154 xuống 140.

**Lần chạy này (sau khi thêm giá tham chiếu cho bộ đo API)**: lệch còn 1 hàng, đúng hàng FX-4 đã phân loại ở đợt 1b.

## Hàng lệch (1)

- `FX-4 valid_sample[2].quantity` (S001, bán 100): **lệch ngữ nghĩa trường, không phải lỗi API.** Đáp án ghi số dư sau dòng (0), hai lớp đo số lượng của chính dòng (100). Ghi nguyên trạng, không sửa đáp án.

## Nguyên nhân lệch FX-6 A1/A3 (đã xác minh, không còn "chưa xác minh")

Lần chạy trước (bản chốt đầu, không thêm giá tham chiếu) API từ chối hai lệnh. `diagnostico-fx6-truoc.json` ghi lý do thật của API:

| Lệnh | Phiên mục tiêu | API `reject_reason` (trước) | Kiểm tay (T31, ABC/XSTC, ±7%, lô 100, bước 10/50/100 theo mức giá) |
|---|---|---|---|
| A1 mua 100 | 02/11 (phiên đầu fixture) | **`missing_reference_price`** | Thiếu giá phiên liền trước (30/10 không có trong fixture). Nếu có giá tham chiếu 10 000: bước 50 (10 000 chia hết), sàn 9 300, trần 10 700; giá 10 000 hợp lệ. |
| A3 bán 100 | 06/11 | `insufficient_quantity` | Thứ tự (nguyên nhân gốc là A1): A1 không khớp nên A không nắm 100 cp để bán. Nếu có position, giá 10 400 (tham chiếu 10 300, bước 50, sàn 9 580, trần 11 000) hợp lệ. |

- **Không phải `invalid_price_tick` hay `price_out_of_band`**: với giá tham chiếu hợp lệ, cả A1 và A3 đều nằm trong bước và biên độ. Nên đây không phải chênh lệch quy tắc giá.
- A2 (mua 200 000 ngày 05/11) bị `insufficient_cash` cả trong API lẫn đáp án, nên không liên quan.
- Engine không chạy kiểm T31 (không truyền `price_rules` trong script), nên engine vẫn khớp fixture. Hàng engine FX-6 "khớp" không chứng minh được tuân thủ T31.

**Cách khắc phục trong bộ đo (không đổi fixture, đáp án, hay mã ứng dụng)**: `fx6_api_world` thêm giá phiên trước 20/10–01/11 bằng giá phiên đầu của fixture (10 000), giống `backend/tests/test_paper_fx6_pg.py` (`PRIOR_REFERENCE_DAYS`). Các dòng này chỉ có trong schema của bộ đo API.

Kết quả sau khắc phục (`diagnostico-fx6.json`): A1 `filled` 02/11 giá 10 000, A3 `filled` 06/11 giá 10 400, A2 vẫn `rejected insufficient_cash`. Toàn bộ 8 hàng FX-6 (A1/A3 trạng thái, phiên, giá; `filled_count`; `A.twr_display`; và phí/thuế A1/A3) khớp lại đáp án.

**Lưu ý về đáp án FX-6 gốc**: đáp án trong `answers_v2.json` ngầm giả định không cần giá tham chiếu cho phiên đầu (và giá phiên trước không có trong fixture). Theo QĐ 22 Điều 33 khoản 2, T31 yêu cầu giá phiên liền trước. Vì vậy đáp án FX-6 chỉ khớp với API khi bộ đo thêm giá tham chiếu. Đây là giả định của đáp án, không phải lỗi API. Chủ dự án cần ghi nhận giả định này vào đáp án nếu muốn giữ nguyên fixture.

## Phân loại 154 hàng API chưa đo (đợt 1b)

Chọn một trong ba: (1) thêm trường API tương thích ngược; (2) đo bằng cách khác trong cùng schema, nêu rõ lớp đo; (3) không áp dụng cho API, giữ "đo ở engine".

| Nhóm | Số hàng | Quyết định | Lý do |
|---|---|---|---|
| FX-5 `*_reason` (beta, IR, TE) | 9 | (1), **đã làm** | `getBenchmarkAnalytics` thêm `beta_reason`, `alpha_reason`, `tracking_error_reason`, `information_ratio_reason`, `excess_return_reason` lấy từ `metrics.reasons`. Chỉ thêm khóa mới. Đạt 9/9. |
| FX-4 `errors[].external_id` | 5 | (1), **đã làm** | `errors[]` của xem trước và ghi có `external_id` khi dòng có mã (kể cả lỗi nghiệp vụ gắn theo dòng). Lỗi không có mã giữ bốn khóa cũ. Đạt 5/5. |
| FX-3 `rate_date`, `age_days` | 4 | (1), **chưa làm** | Có giá trị cho người dùng (cảnh báo tỷ giá cũ). Cần thêm qua pipeline `multicurrency`, không nhỏ, để đợt sau. Vẫn `chua_do`. |
| FX-3 `calendar_primary` | 1 | (2), **chưa làm** | Dựng dữ liệu lịch sàn như `test_tv3_t25` trong cùng schema. Không làm trong đợt này. |
| FX-7 `alert_events` không kích hoạt (78) và `observed_value` văn bản/bool (3) | 81 | (3) | Cần lưu sự kiện bị chặn (mô hình dữ liệu mới) hoặc đổi kiểu cột. Đếm theo lý do đã có ở `tong.suppressed_reasons` và đạt. |
| FX-6 NAV theo phiên | 30 | (3) | API sẽ phải trả NAV của từng thành viên trong bảng xếp hạng. Đây là quyết định công khai dữ liệu của nhóm, không phải kỹ thuật. Chủ dự án cần quyết. |
| FX-6 TWR/MDD 8 chữ số | 6 | (3) | Bảng xếp hạng là phần trăm 2 chữ số theo đặc tả. Chi tiết làm tròn của engine không cần cho người dùng cuối. |
| FX-3 `twr_d2` (8 chữ số) | 1 | (3) | Cùng lý do với FX-6; API trả `twr_d2_display` đã đạt. |
| FX-1 tiền gộp/thuần/giá vốn/lãi theo lệnh | 5 | (3) | Chi tiết sổ lot nội bộ theo từng lệnh bán. API chỉ có giao dịch đã chuẩn hóa và lãi/lỗ lũy kế. Nếu cần, là (1) ở transaction, đợt sau. |
| FX-2 sau cổ tức và sau bán (theo lệnh) | 9 | (3) | API chỉ trả số theo ngày (ngày 11-04 gồm cả lệnh bán). Trạng thái riêng sau cổ tức cần snapshot theo sự kiện. |
| FX-4 số dư lũy kế theo dòng sao kê | 3 | (3) | Mẫu không có số dư lũy kế theo dòng; thêm là đổi mẫu sample. |
| **Tổng** | **154** | (1) đã làm 14, (1) chưa làm 4, (2) chưa làm 1, (3) 135 | |

Tổng đối chiếu: 14 + 4 + 1 + 135 = 154.

## 20 hàng engine chưa đo (sau đợt chốt)

Hai hàng `FX-4 errors[3]` (E029) và `errors[4]` (D001) nay đo được ở engine vì `RowError` có `external_id`. Còn lại:

- 18 hàng FX-4 cần DB (`_validate`, lịch phiên, tài sản, số dư, nhập lại, số dư vị thế): `rows_ok`, `rows_error`, `errors[0..2]` (lỗi nghiệp vụ dòng 26–28), `commit.final_cash`, `commit.errors_count`, `valid_sample[*].cash`, `reimport.reimport_new`, `final_quantity.ABC`. **Phân loại (2)**: đo bằng `services.imports` trong cùng schema PG. Chưa làm trong đợt này.
- 1 hàng FX-6 `boundary_group_names` (nhóm mốc cutoff là khái niệm DB). **(2)**, chưa làm.
- 1 hàng FX-3 `calendar_primary`. **(2)**, chưa làm.

## Chưa làm / hạn chế

- FX-3 `rate_date`/`age_days` (1, để đợt sau); `calendar_primary` và 18 hàng engine FX-4 cần DB (2, để đợt sau).
- Giả định của đáp án FX-6 gốc: không cần giá tham chiếu phiên đầu. Bộ đo API thêm giá phiên trước để khớp T31 (xem trên). Đây là khác biệt giữa fixture và quy tắc đã merge, cần chủ dự án ghi nhận.
- Engine FX-6 không kiểm T31 (không truyền `price_rules`); khớp engine không chứng minh tuân thủ T31.
- 36 hàng FX-6 API `chua_do` còn lại là NAV theo phiên (30) và TWR/MDD 8 chữ số (6), thuộc nhóm (3).
- Không chạy bộ pytest đầy đủ (chỉ nhóm liên quan; xem bên dưới).

## Lệnh đã chạy

- `git archive 7d17760ba5e726a42fc9f811439ff038be815424` ra `GOI.zip` ngoài repo; SHA-256 gói `309aec5f…2f2a`. Mã ứng dụng không đổi từ `7d17760`. Script xuất có thêm giá tham chiếu và chẩn đoán FX-6 (commit này).
- `uv run python ../docs/tv3/v2/xuat_hang_t39.py --package GOI.zip --sha 7d17760ba5e726a42fc9f811439ff038be815424 --out hang-doi-chieu.json` với `DATABASE_URL_TEST` trỏ tới container tạm. Ghi kèm `diagnostico-fx6.json`.
- `python docs/tv3/v2/doi_chieu_t39.py --rows hang-doi-chieu.json --package GOI.zip --sha 7d17760… --out docs/tv3/v2/nghiem-thu/t39-backend-chot --backend`.
- Lượt trước (không giá tham chiếu, `diagnostico-fx6-truoc.json`): 219 đạt, 9 lệch, 160 chưa đo.
- Nhóm test trên PG17 (386 passed, ở bản `7d17760`, chạy trước khi sửa script): `tests/test_imports*.py`, `test_benchmark*.py`, `test_alert*.py`, `test_paper*.py`, `test_report*.py`, `test_contract_pg.py`, `test_health.py`, `test_deploy_config.py`.
- `uv run python ../docs/hop-dong/kiem_tra_mau.py`: 57/57 ca tự kiểm, hợp đồng và JSON mẫu khớp.
