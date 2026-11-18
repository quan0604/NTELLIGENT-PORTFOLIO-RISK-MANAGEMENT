# Bàn giao T14 · Hợp đồng API rủi ro và quản trị

Lượt: T14-IMP-1 · Nhánh: `tv2/hop-dong-t14` (nền `4c7498d`, đã đẩy lên remote theo QĐ-6) · Người kiểm tra chéo: TV1 · DO: TV2.

**Trạng thái: dừng một phần.** Phần đối chiếu từng dòng với "14 quyết định" không làm được vì danh sách đó không có trong repo (xem mục 1). Các phần còn lại đã làm xong và kiểm bằng script. Cần DO cung cấp danh sách để hoàn tất đối chiếu.

## 1. Danh sách 14 quyết định: không tìm thấy

Tìm ở: message của `4c7498d` và `07990ae`; `docs/tv2/architecture.md`; `Ke_hoach_phan_cong/` (kể cả mục T14 của `02_TV2_Backend_Tich_hop.md`); thẻ `docs/tv2/agent-tasks/` (chỉ có T02, T05); bàn giao T05; lịch sử mọi nhánh remote; `Ban_giao_Leader_2026-11-18/`.

Những danh sách quyết định có thật trong repo, và lý do không dùng được cho T14:

| Nguồn | Số mục | Phạm vi |
|---|---|---|
| `docs/tv2/agent-tasks/T05.md`, mục 3 | D1–D20 | Xác thực và danh mục (T05) |
| `docs/tv2/agent-tasks/T02.md`, mục 2 | 1–8 | Kiến trúc T02 |
| Message `9d2ba3f` và `55fb5b8` | 1–12 | Hợp đồng T11 |
| `Ke_hoach_phan_cong/00_Ke_hoach_tong.md`, "Quyết định kỹ thuật dùng chung" | 6 gạch đầu dòng | Chung cho dự án |

Không có danh sách nào mang tên "14 quyết định" cho T14. Đây là điểm dừng: **cần DO gửi danh sách 14 quyết định** (nội dung hoặc đường dẫn). Khi có, lập bảng một dòng cho mỗi mục theo mẫu ở mục 3.

## 2. Đã làm

| Việc | Kết quả |
|---|---|
| Đẩy nhánh lên remote (QĐ-6) | `origin/tv2/hop-dong-t14` tạo mới tại `4c7498d`. Remote không có nhánh này trước đó. |
| Worktree và nhánh cục bộ | `C:\iprm-t14-impl-4c7498d` ở HEAD tách rời `4c7498d`. Nhánh cục bộ `tv2/hop-dong-t14-impl` theo dõi `origin/tv2/hop-dong-t14`. |
| Hoàn nguyên tracker (QĐ-3) | Commit `eae0460`. `Ke_hoach_phan_cong/04_Theo_doi_tien_do.md` giống hệt `ce72222`. Không rewrite lịch sử. |
| Thêm 7 trường cho mỗi chỉ số và mỗi ô tương quan | Mục 5. `RiskMetric` mới (allOf `Metric` + `as_of`, `period`). `Metric` không đổi vì T11 dùng chung. |
| Sửa lệch trong hợp đồng | Mục 4. |
| Ví dụ `mau/rui-ro.json` | 12 phản hồi, 60 chỉ số, 415 ô. Mọi số có ví dụ fixture được tính lại (mục 6). |
| Script tính lại từ fixture | `docs/hop-dong/tinh_lai_rui_ro_t03.py` (Decimal, không đọc số từ tài liệu). |
| Script kiểm mẫu rủi ro | `docs/hop-dong/kiem_tra_rui_ro_t14.py`. |
| Bản sao fixture T03 (chỉ đọc) | `docs/hop-dong/fixtures-t03/`, chép nguyên văn từ `4cd79cc`. |

## 3. Bảng đối chiếu quy ước

Cột "Vị trí" trỏ vào `openapi.yaml` (đường dẫn schema hoặc operation) hoặc `mau/rui-ro.json`. "Sửa" nghĩa là đã sửa trong lượt này.

| # | Quy ước | Vị trí | Kết quả |
|---|---|---|---|
| Q1 | Volatility = độ lệch chuẩn mẫu × √252, cần ≥ 20 lợi suất | `getRisk` (mô tả, công thức), `Metric`, ví dụ "Đủ mẫu" | Khớp. **Sửa:** thêm dòng công thức vào mô tả `getRisk`. |
| Q2 | Sharpe dùng 252, lãi suất phi rủi ro 0% | `getRisk.parameters` (`annualization_days` const 252, `risk_free_rate` const "0.00") | Khớp. **Sửa:** công thức trong mô tả. |
| Q3 | MDD lấy từ chỉ số TWR; 100 → 120 → 90 cho 25% | `getRisk` (MDD), ví dụ "Đủ mẫu" (0,50%) | Khớp về quy tắc. Ví dụ 25% **không có** trong hợp đồng; chỉ tính lại (mục 6). Xem mục 7. |
| Q4 | Pearson ≥ 20 cặp cùng phiên; phương sai 0 → `undefined/zero_variance` | `CorrelationCell` (allOf), ví dụ "Cặp đứng yên" | Khớp. **Sửa:** thêm `pair` (hai mã của ô, theo T03 mục 4 "gồm hai mã"). |
| Q5 | Tập trung vốn theo NAV; tiền mặt trình bày riêng | `getRisk.concentration`, `largest_position`, `cash_weight` | Khớp về số liệu. **Sửa:** ghi rõ "theo NAV" trong mô tả. |
| Q6 | TWR: dòng tiền cuối phiên; chưa có NAV đầu kỳ dương → `no_nav_baseline`; giá đứng yên kèm nạp/rút → TWR 0% | `getRisk` (MDD, no_nav_baseline); ví dụ "NAV bằng 0", "Kỳ bắc qua" | `no_nav_baseline` khớp fixture. Quy tắc dòng tiền cuối phiên và TWR 0% do `/performance` (T11) định nghĩa, `getRisk` chỉ tham chiếu. **Thiếu:** ví dụ rủi ro cho giá đứng yên kèm nạp/rút (fixture `twr_flat_price` có ở T03). Xem mục 7. |
| Q7 | `as_of` lùi về phiên **có giá**; mặc định là phiên mới nhất có giá | `AsOf` (dùng chung với T11), `getRisk` | **Lệch, chưa sửa.** Mặc định khớp (`latest_session_date` là phiên có giá). Với ngày không phải phiên, `AsOf` viết "lùi về phiên XNYS gần nhất", khác "phiên có giá" khi phiên đó chưa có giá. `AsOf` là hợp đồng T11 đã vào main, nên không đổi. Xem mục 7. |
| Q8 | Làm tròn một lần ở API, ROUND_HALF_UP | `Metric.value` (pattern hai chữ số, mô tả); `getRisk` | Khớp. Script đối chiếu từng số đã làm tròn với fixture. |
| Q9 | Danh mục người khác trả 404 | `getRisk` responses (404 `NotFound`); ví dụ 404 | Khớp. |
| Q10 | Route quản trị: không phải admin trả 403 | `adminListUsers`, `adminListAuditLogs` (403 `Forbidden`) | Khớp. |
| Q11 | Route quản trị: ghi cần CSRF | `adminStartPriceSync` (POST, `csrfHeader`, T11). `adminListUsers` là GET, không cần CSRF. **Sửa:** ghi rõ điều này trong mô tả `adminListUsers`. | Khớp. |
| Q12 | Lợi suất và chỉ số dùng `Decimal`; kết quả thô không làm tròn trung gian (T03) | Mô tả `Metric`, `getRisk` | Khớp. |

Quy ước bổ sung của T03 mục 4 (B2, B3) cũng được kiểm: thiếu giá dưới 20 mẫu → `insufficient_data`; đủ 20 mẫu và thiếu giá → vẫn tính, kèm `missing_prices` (script mục 5, ví dụ "Thiếu một giá" và "Cặp có 19").

### Sửa lệch khác (không nằm trong Q1–Q12)

| # | Sửa | Lý do |
|---|---|---|
| S1 | `RiskMetric`: mỗi chỉ số có `as_of` và `period` (7 trường). Áp cho volatility, sharpe, max_drawdown, largest_position, cash_weight. | Yêu cầu mục PHẠM VI: mỗi chỉ số có ngày chốt và kỳ tính. `Metric` giữ nguyên vì T11 dùng. |
| S2 | `CorrelationCell`: thêm `pair`, `as_of`, `period`. | Yêu cầu của T03 mục 4 và của PHẠM VI. |
| S3 | `RiskAnalytics.data_reason`: bỏ `no_positions`. | Mô tả `no_data` là "chưa có giao dịch đến `as_of`", nên lý do đúng là `no_transactions` (cũng là cách T11 dùng). Không ví dụ nào dùng `no_positions` ở cấp này; cấp chỉ số vẫn có `no_positions`. |
| S4 | `adminListUsers`: thứ tự `created_at`, rồi `id`. | Phân trang cần thứ tự xác định, giống `adminListAuditLogs`. |
| S5 | Bỏ `rho_raw` khỏi ví dụ. | Trường không có trong hợp đồng. |
| S6 | Ví dụ "Hệ số 0,80": ghi chú nêu giả định sổ 1 AAA + 1 BBB, nạp 200, và kết quả tính lại (21,85; −0,01; 3,13). | Fixture `pearson_nonunit_correlation_20` không có sổ giao dịch. Giả định này khớp cả ba số. |

## 4. Lệch cần DO quyết

| # | Chỗ | Lệch | Đề xuất | Trạng thái |
|---|---|---|---|---|
| L1 | Ví dụ "Chỉ có tiền mặt" (sổ 250 USD, không có vị thế) | Ví dụ ghi 0 quan sát cho volatility và sharpe, `max_drawdown` là `no_data/no_positions`. Theo quy ước T03: lợi suất ngày = (250 − 0)/250 − 1 = 0, hợp lệ, nên có 1 quan sát; MDD là 0,00% `ok` với 2 điểm chỉ số. | Sửa ví dụ theo quy ước T03. Đây là lệch công thức nên không tự đổi. | **Chờ DO.** Script bỏ qua ví dụ này, có ghi lý do. |
| L2 | `AsOf` (`openapi.yaml`, tham số dùng chung) | "Lùi về phiên XNYS gần nhất" khác với "lùi về phiên có giá" trong quy ước. | Sửa `AsOf` và báo T11, hoặc giữ và ghi rõ là khác. | **Chờ DO.** |
| L3 | Hai số mẫu của `getRisk` chưa có số trong hợp đồng | Ví dụ 25% (100 → 120 → 90) và ví dụ giá đứng yên kèm nạp/rút chưa có trong `mau/rui-ro.json`. | Thêm hai ví dụ nếu DO muốn. Chưa thêm để tránh dựng dữ liệu không có trong fixture. | **Chờ DO.** |
| L4 | `Hơn 20 mã nắm giữ` (ví dụ có số 4,76 và 0 quan sát) | Không có fixture. Số không kiểm được bằng fixture. | Giữ và ghi là ví dụ minh họa. | Ghi nhận. |
| L5 | Cách lặp `as_of`/`period` trong mỗi chỉ số (S1, S2) | Đã thêm để đạt yêu cầu 7 trường. Có thể DO muốn chỉ ở cấp phản hồi. | Giữ, vì yêu cầu PHẠM VI ghi rõ từng chỉ số. | **Chờ DO xác nhận.** |
| L6 | Bỏ `no_positions` ở `data_reason` (S3) | Đổi enum đã có ở bản T14 trước. | Giữ, DO xác nhận. | **Chờ DO xác nhận.** |

## 5. Hợp đồng sau sửa, theo tiêu chí

- `getRisk` và `RiskAnalytics`: `x-status: planned`, không đổi.
- `RiskMetric` và `CorrelationCell`: bắt buộc `as_of` và `period`. `CorrelationCell` bắt buộc `pair`.
- Mọi chỉ số trong `mau/rui-ro.json` có đủ: `value`, `unit`, `as_of`, `period`, `observations`, `status`, `reason`. `as_of` và `period` của mỗi chỉ số bằng cấp phản hồi. Script kiểm mục này (mục 7, tiêu chí 3).
- Mọi ô tương quan có: `value`, `unit`, `as_of`, `period`, `observations`, `status`, `reason`, `missing_prices`, `pair`. `pair` bằng `[symbols[i], symbols[j]]`.

## 6. Kết quả tính lại độc lập từ fixture T03 (tiêu chí 4)

Lệnh: `uv run --locked python ../docs/hop-dong/tinh_lai_rui_ro_t03.py` (chạy từ `backend/`). Thoát 0.

| Số | Fixture | Tính lại (không làm tròn) | Làm tròn ROUND_HALF_UP | Số trong hợp đồng/đề bài | Sai lệch tuyệt đối |
|---|---|---|---|---|---|
| Volatility (%) | `risk_sharpe_nonzero_mean_20` | 12,2151760657 | 12,22 | 12,22 | **0,004824** |
| Sharpe | `risk_sharpe_nonzero_mean_20` | 5,1575187833 | 5,16 | 5,16 | **0,002481** |
| ρ (AAA–BBB) | `pearson_nonunit_correlation_20` | 0,8 | 0,80 | 0,80 | **0,000000** |
| MDD (%), 100 → 120 → 90 | `max_drawdown` | 25,0 | 25,00 | 25,00 | **0,000000** |

Sai lệch tuyệt đối đều dưới 0,005 và là sai số làm tròn của hai chữ số thập phân. Không có số nào lệch về công thức.

Ví dụ theo trạng thái (tiêu chí 5), tất cả khớp với fixture:

| Trạng thái | Ví dụ trong `mau/rui-ro.json` | Fixture | Kết quả tính lại |
|---|---|---|---|
| Đủ mẫu, ok | Đủ mẫu, chỉ số ok | `risk_sharpe_nonzero_mean_20` | 12,22 / 5,16 / 0,50 (21 điểm) |
| Lịch sử ngắn (`insufficient_observations`) | NAV bằng 0 sau khi rút hết (2 lợi suất); Kỳ bắc qua (3 lợi suất) | `period_boundary_recapitalization` | Volatility và sharpe `insufficient_data`, đúng số quan sát |
| Khoảng thiếu giá, vol 0,00 kèm `zero_variance` ở Sharpe | Phương sai bằng 0 với đủ 20 quan sát | `risk_metrics_missing_gap_20` | Volatility 0,00 `ok`; Sharpe `undefined/zero_variance`; MDD `missing_prices` |
| Khoảng thiếu giá, vol 16,29% | Thiếu một giá làm data_status là missing_prices | `risk_metrics_missing_gap_20_positive_variance` | Volatility 16,29 (16,2869); Sharpe 0,00; MDD `missing_prices` |
| Cặp thiếu giá, 19 quan sát | Cặp có 19 quan sát chưa đủ ngưỡng | `pearson_missing_gap_19` | ρ `insufficient_data/insufficient_observations/19` |
| Phương sai bằng 0 | Cặp đứng yên đủ 20 quan sát | `pearson_missing_gap_20_stationary` | ρ `undefined/zero_variance`, 20 quan sát |
| `no_nav_baseline` | Kỳ bắc qua cấp vốn lại | `period_boundary_recapitalization` | MDD `no_data/no_nav_baseline` |

Đủ để dựng T13 mà không cần hỏi thêm, trừ các mục L1–L6 ở mục 4.

## 7. Kiểm tự động

| Script | Lệnh | Kết quả |
|---|---|---|
| `kiem_tra_mau.py` (tiêu chí 1) | `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` (từ `backend/`) | Thoát 0. "24 thao tác, 146 ví dụ nhúng, 102 ví dụ trong mau/, 11 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau." |
| `kiem_tra_rui_ro_t14.py` (tiêu chí 3, 5 và tính lại) | `uv run --locked python ../docs/hop-dong/kiem_tra_rui_ro_t14.py` | Thoát 0. 12 ví dụ getRisk 200; 60 chỉ số; 415 ô; 67 mục tính lại từ fixture. Bỏ qua 1 ví dụ (L1), có ghi lý do. Phủ đủ 13 trạng thái. Kiểm tự thử: schema báo lỗi khi thiếu `as_of` trên một chỉ số. |
| `tinh_lai_rui_ro_t03.py` (tiêu chí 4) | xem mục 6 | Thoát 0. |
| `pytest` (backend, không đổi mã) | `uv run --locked pytest -q --basetemp <thư mục tạm>` | 145 passed, 228 skipped, 0 failed. Các ca skip cần PostgreSQL (không dùng, không tạo DB `t14_imp1_hd`). |

Ghi chú về lệnh: pyproject không có extra `test` (`uv sync --locked --extra test` báo "Extra `test` is not defined"). Dùng `uv sync --locked`, nhóm `dev` mặc định đã có pytest, pyyaml, jsonschema, openapi-spec-validator. `docs/hop-dong/README.md` không ghi lệnh chạy; lệnh lấy từ `docs/tv2/huong-dan-chay-dev.md` mục 125.

## 8. Bảng "Đầu ra T15 mà T14 cần"

**Đề xuất, chưa xác nhận. Chờ DO TV3 duyệt.** Nhánh T15 chưa có trên remote (T15-IMP-1 chưa giao). Các trường dưới đây được suy từ hợp đồng `getRisk` và quy ước T03 mục 2–4, không lấy từ đầu ra thật của TV3.

| Trường T15 | Kiểu | Đơn vị | Giá trị hoặc trạng thái | Lý do | Ghi chú |
|---|---|---|---|---|---|
| `volatility` | Decimal hoặc null | tỷ lệ năm hóa (API đổi sang %) | `ok`, `insufficient_data`, `no_data` | `null`, `insufficient_observations`, `no_transactions` | Không dùng `missing_prices`: thiếu giá chỉ loại lợi suất (B2). |
| `sharpe` | Decimal hoặc null | tỷ số | `ok`, `insufficient_data`, `undefined`, `no_data` | `null`, `insufficient_observations`, `zero_variance`, `no_transactions` | `undefined` khi s = 0. |
| `max_drawdown` | Decimal hoặc null | tỷ lệ (API đổi sang %) | `ok`, `missing_prices`, `no_data` | `null`, `missing_prices`, `no_nav_baseline`, `no_transactions` | Cần chỉ số TWR liên tục. |
| `observations` (theo chỉ số) | int hoặc null | số | — | — | Với MDD là số điểm chỉ số, kể cả mốc. |
| `correlation.cell` | pair `[a, b]`, Decimal hoặc null, int, list | tỷ số | `ok`, `insufficient_data`, `undefined` | `null`, `insufficient_observations`, `zero_variance` | Mỗi ô có danh sách `missing` (symbol, date). |
| `correlation.status` | chuỗi | — | `ok`, `insufficient_data`, `undefined`, `no_data` | `reason` theo ô | Quy tắc trong `getRisk`. |
| `largest_position` | Decimal hoặc null | tỷ lệ NAV | `ok`, `no_data`, `missing_prices` | `null`, `no_positions`, `no_transactions`, `missing_prices` | NAV = 0 hoặc không có vị thế → `no_data/no_positions`. |
| `cash_weight` | Decimal hoặc null | tỷ lệ NAV | `ok`, `no_data`, `missing_prices` | như trên | Chỉ có tiền mặt → 1 (100%). |
| `data_status` | chuỗi | — | `ok`, `missing_prices`, `no_data` | `null`, `missing_prices`, `no_transactions` | Không có `no_positions` (S3). |
| `missing_prices` và `missing_prices_total` | list (symbol, date), int | — | — | — | Tổng đếm đủ, kể cả phần vượt 200. |
| `as_of_resolved`, `period_start`, `period_end` | date | — | — | — | Phiên đã dùng sau khi lùi (quy ước `AsOf`). |
| `symbols`, `symbols_total` | list, int | — | — | — | Sắp tăng dần, tối đa 20. Chọn theo giá trị thị trường, hòa thì theo mã. |
| `price_source`, `is_simulated` | chuỗi hoặc null, bool | — | — | — | `null` khi kỳ không có giá. |

Lưu ý làm tròn: T15 trả Decimal đầy đủ, không làm tròn. T14 làm tròn `ROUND_HALF_UP` đúng một lần ở biên API.

## 9. Điểm còn mở

1. **Danh sách 14 quyết định** (mục 1). Chặn đối chiếu từng dòng; tiêu chí 2 chưa đạt.
2. **L1–L6** (mục 4). Cần DO quyết.
3. **Tiêu chí 6 và diff**: `git diff --stat 4c7498d..<SHA>` có một dòng tracker (`Ke_hoach_phan_cong/04_Theo_doi_tien_do.md`). Đây là hệ quả của việc hoàn nguyên về `ce72222` theo QĐ-3. So với `ce72222`, tracker giống hệt. Ngoài tracker, mọi thay đổi nằm dưới `docs/hop-dong/` và `docs/tv2/`.
4. **SHA bàn giao**: tệp này nằm trong commit là đầu nhánh, nên không ghi được SHA của chính nó. SHA đầu nhánh xác nhận bằng `git ls-remote origin refs/heads/tv2/hop-dong-t14`.
5. **Không có PostgreSQL**: ca skip của pytest cần DB; không ảnh hưởng tiêu chí hợp đồng.

## 10. Đề xuất ca cho TV1 khi QA hợp đồng (T14-QAC-1)

1. `getRisk` 1M, 20 lợi suất xen kẽ +1,00% và −0,50% (`risk_sharpe_nonzero_mean_20`): volatility 12,22; sharpe 5,16; MDD 0,50; `observations` 20, 20, 21.
2. `getRisk` với hai mã, ρ = 0,80 (`pearson_nonunit_correlation_20`): ô `pair` đúng thứ tự `symbols`; đường chéo 1,00.
3. `getRisk` với thiếu một giá (`risk_metrics_missing_gap_20_positive_variance`): `data_status` `missing_prices`; `missing_prices` có (AAA, 2026-11-02); volatility vẫn 16,29.
4. Phương sai bằng 0 (`risk_metrics_missing_gap_20`): volatility 0,00 `ok`; sharpe `undefined/zero_variance`.
5. Cặp 19 quan sát (`pearson_missing_gap_19`): ρ `insufficient_data/insufficient_observations/19`.
6. Kỳ bắc qua cấp vốn lại: MDD `no_data/no_nav_baseline`; `concentration.cash_weight` 100,00.
7. `as_of` là thứ Bảy (ví dụ `2026-10-17`): phản hồi ghi `as_of` là `2026-10-16`. Ca này chờ DO quyết L2.
8. `as_of` sau hôm nay: 422 `validation_error` với chi tiết `in_future`. `as_of` trước 2015-01-01: 422 `out_of_range`.
9. Danh mục của người khác: 404 `not_found`, không 403.
10. `GET /admin/users` và `GET /admin/audit-logs` bằng tài khoản thường: 403 `forbidden`. Bằng quản trị viên: `limit=101` trả 422 `out_of_range`; lọc `is_active=yes` trả 422 `invalid_format`.
11. `GET /admin/users` phân trang: hai trang liên tiếp không trùng `id` khi `created_at` bằng nhau.
12. Ghi dưới `/admin/*` (ví dụ `POST /admin/price-sync`) không có `X-CSRF-Token`: 403 `csrf_failed`.
