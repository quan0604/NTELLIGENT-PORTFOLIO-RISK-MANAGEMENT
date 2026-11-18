# Bàn giao T14 · Hợp đồng API rủi ro và quản trị

Lượt: T14-IMP-1 và T14-IMP-2 · Nhánh: `tv2/hop-dong-t14` · Người kiểm tra chéo: TV1 · DO: TV2.
Nền IMP-1: `4c7498d`. Nền IMP-2: `2b5b449765a365a01343126c195d760aac096a5f` (worktree `C:\iprm-t14-impl-2b5b449`, nhánh cục bộ `tv2/hop-dong-t14-imp2`).

**Trạng thái:** IMP-2 hoàn tất theo tiêu chí 1–7. Còn mở: L2 (DO hoãn, chờ T11) và các điểm ở mục 9 cần TV2 và TV3 chốt khi T15 được nghiệm thu.

## 1. Danh sách 14 quyết định: không nằm trong repo

Danh sách "14 quyết định" không có trong repo. Đã tìm ở message của `4c7498d` và `07990ae`, `docs/tv2/`, `Ke_hoach_phan_cong/` (kể cả mục T14 của `02_TV2_Backend_Tich_hop.md`), bàn giao T05, lịch sử mọi nhánh remote, và `Ban_giao_Leader_2026-11-18/`.

DO xác nhận: tiêu chí 2 của T14-IMP-1 được tính theo Q1–Q12 (mục 3) và B2/B3 của T03 (mục 5). Không cần thêm danh sách.

## 2. Đã làm

| Việc | Kết quả |
|---|---|
| Nhánh và worktree (IMP-1) | `origin/tv2/hop-dong-t14` tạo tại `4c7498d` theo QĐ-6. `eae0460` hoàn nguyên tracker về `ce72222` (QĐ-3). `2b5b449` thêm hợp đồng, script, fixture và bàn giao. |
| Nhánh và worktree (IMP-2) | Worktree mới `C:\iprm-t14-impl-2b5b449`, nhánh cục bộ `tv2/hop-dong-t14-imp2` theo dõi `origin/tv2/hop-dong-t14`. |
| L1: ví dụ "Chỉ có tiền mặt" | Volatility và Sharpe có 1 quan sát, `insufficient_data`/`insufficient_observations`. MDD `0,00` `ok` với 2 điểm chỉ số. Tỷ trọng tiền mặt 100,00. Vị thế lớn nhất và ma trận `no_data`/`no_positions`. Script tính lại ví dụ này, không còn ngoại lệ. |
| L3: hai ví dụ getRisk mới | "MDD 25,00%: TWR 100 → 120 → 90" và "Giá đứng yên kèm nạp và rút: TWR 0,00%". Sổ giả định nằm trong `ghi_chu`. |
| Mô tả `getRisk` (mục C) | Bốn quy tắc: mốc NAV bằng 0, phương sai bằng 0, chọn tối đa 20 mã, số quan sát của MDD khi chưa có giao dịch. Công thức không đổi. |
| L4: ví dụ "Hơn 20 mã" | Ghi `minh họa, không kiểm bằng fixture`. |
| Mục 8 (đối chiếu T15) | Bảng đối chiếu từng trường với T15 @ `c4d5e05`, thay bảng cũ chưa đối chiếu. |
| Script | `kiem_tra_rui_ro_t14.py`: bỏ ngoại lệ cũ, thêm `KICH_BAN` và `MINH_HOA`. `tinh_lai_rui_ro_t03.py`: thêm ba kịch bản và mục 5. |
| Sửa trong script | Nạp và rút ngoài lịch XNYS trước đây bị bỏ qua. Nay ghi vào phiên kế tiếp, đúng T03 mục 3, khoản 1. Các fixture cũ đều có sự kiện trong phiên, nên số đã có không đổi. |

## 3. Bảng đối chiếu quy ước

Cột "Vị trí" trỏ vào `openapi.yaml` (đường dẫn schema hoặc operation) hoặc `mau/rui-ro.json`.

| # | Quy ước | Vị trí | Kết quả |
|---|---|---|---|
| Q1 | Volatility = độ lệch chuẩn mẫu × √252, cần ≥ 20 lợi suất | `getRisk` (mô tả, công thức), `Metric`, ví dụ "Đủ mẫu" | Khớp. Công thức có trong mô tả `getRisk` (IMP-1). |
| Q2 | Sharpe dùng 252, lãi suất phi rủi ro 0% | `getRisk.parameters`, mô tả | Khớp. |
| Q3 | MDD lấy từ chỉ số TWR; 100 → 120 → 90 cho 25% | `getRisk`, ví dụ "MDD 25,00%: TWR 100 → 120 → 90" | Khớp. Ví dụ 25% có trong hợp đồng từ IMP-2. |
| Q4 | Pearson ≥ 20 cặp cùng phiên; phương sai 0 → `undefined/zero_variance` | `CorrelationCell`, ví dụ "Cặp đứng yên" | Khớp. Ô tương quan có `pair` (IMP-1). Mô tả đã làm rõ Volatility (S8). |
| Q5 | Tập trung vốn tính theo NAV; tiền mặt trình bày riêng | `getRisk.concentration`, `largest_position`, `cash_weight` | Khớp. Mô tả ghi rõ "theo NAV". |
| Q6 | TWR cuối phiên; NAV gốc không dương → `no_nav_baseline`; giá đứng yên kèm nạp/rút → TWR 0% | `getRisk`; ví dụ "Giá đứng yên kèm nạp và rút" | Khớp. MDD 0,00 `ok` có trong ví dụ. TWR 0,00% được script kiểm từ fixture, vì `getRisk` không trả TWR. |
| Q7 | `as_of` lùi về phiên **có giá** | `AsOf` (dùng chung với T11), `getRisk` | Lệch L2, DO hoãn. `AsOf` là hợp đồng T11 đã vào main. |
| Q8 | Làm tròn một lần ở API, ROUND_HALF_UP | `Metric.value`; `getRisk` | Khớp. |
| Q9 | Danh mục của người khác trả 404 | `getRisk` | Khớp. |
| Q10 | Không phải quản trị viên trả 403 | `adminListUsers`, `adminListAuditLogs` | Khớp. |
| Q11 | Ghi dưới `/admin/*` cần CSRF | `adminStartPriceSync` (POST, T11). `adminListUsers` là GET, không cần CSRF | Khớp. |
| Q12 | Decimal; không làm tròn trung gian (T03) | `Metric`, `getRisk` | Khớp. |
| Q13 | `observations` của MDD là số điểm chỉ số, gồm mốc; `0` khi chưa có giao dịch | `getRisk` (mô tả MDD); ví dụ "Danh mục chưa có giao dịch", "as_of trước giao dịch đầu" | Khớp sau IMP-2. Nguồn: T11 `/performance` dùng `twr.observations: 0` khi `no_transactions` (`openapi.yaml` dòng 1198, 1310–1311). T15 mục 4 cũng nêu T12 đếm 0. |

Quy ước bổ sung của T03 mục 4 (B2, B3) cũng được kiểm: thiếu giá dưới 20 mẫu → `insufficient_data`; đủ 20 mẫu và thiếu giá → vẫn tính, kèm `missing_prices` (ví dụ "Thiếu một giá" và "Cặp có 19").

### Sửa lệch khác (không nằm trong Q1–Q13)

| # | Sửa | Lý do |
|---|---|---|
| S1 | `RiskMetric`: mỗi chỉ số có `as_of` và `period` (7 trường). Áp cho volatility, sharpe, max_drawdown, largest_position, cash_weight. | Yêu cầu mục PHẠM VI. `Metric` giữ nguyên vì T11 dùng. |
| S2 | `CorrelationCell`: thêm `pair`, `as_of`, `period`. | Yêu cầu của T03 mục 4 và PHẠM VI. |
| S3 | `RiskAnalytics.data_reason`: bỏ `no_positions`. | `no_data` nghĩa là chưa có giao dịch đến `as_of`, nên lý do đúng là `no_transactions`. Cấp chỉ số vẫn có `no_positions`. |
| S4 | `adminListUsers`: thứ tự `created_at`, rồi `id`. | Phân trang cần thứ tự xác định. |
| S5 | Bỏ `rho_raw` khỏi ví dụ. | Trường không có trong hợp đồng. |
| S6 | Ví dụ "Hệ số 0,80": ghi chú nêu giả định sổ 1 AAA + 1 BBB, nạp 200, và kết quả tính lại (21,85; −0,01; 3,13). | Fixture `pearson_nonunit_correlation_20` không có sổ giao dịch. |
| S7 | MDD khi chưa có giao dịch: `observations` là `0`, không còn `null`. | Q13. Áp cho "Danh mục chưa có giao dịch" và "as_of trước giao dịch đầu". |
| S8 | Phương sai bằng 0 đủ mẫu: Volatility `0,00` `ok`; Sharpe và ô tương quan `undefined/zero_variance`. | Theo T03 B2 và T15 mục 3. Trước đây mô tả ghi chung là `undefined`. |
| S9 | Chọn tối đa 20 mã khi có vị thế thiếu giá: mã có giá xếp trước theo giá trị giảm dần, hòa theo mã; mã chưa định giá xếp sau theo mã và vẫn nằm trong `missing_prices`. | Quy tắc DO TV2 chốt (IMP-2). Giải quyết T15 mục 5. |
| S10 | Mốc NAV bằng 0: chuỗi chỉ đứt ở kỳ bao trùm cả đoạn trước và sau cấp vốn lại; kỳ nằm hoàn toàn sau cấp vốn lại tính từ lợi suất hợp lệ đầu tiên. | Theo T03 B4. Giải quyết T15 mục 2. |

## 4. Quyết định của DO trên L1–L6

| # | Chỗ | Quyết định | Kết quả trong IMP-2 |
|---|---|---|---|
| L1 | Ví dụ "Chỉ có tiền mặt" | Sửa | Đã sửa theo T03 B4 (mục 2). |
| L2 | `AsOf`: "lùi về phiên XNYS gần nhất" so với "phiên có giá" | Hoãn, chờ T11 | Không đổi. Ca `as_of` thứ Bảy (QAC-1 mục 7) vẫn chờ. |
| L3 | Hai ví dụ: MDD 25% và giá đứng yên kèm nạp/rút | Sửa | Đã thêm. Sổ giả định ghi trong `ghi_chu`. |
| L4 | Ví dụ "Hơn 20 mã nắm giữ" | Chấp nhận | Ghi `minh họa, không kiểm bằng fixture`. Số 4,76 là tỷ trọng vị thế lớn nhất (1/21), không phải MDD. Số này trùng với MDD 4,76% của fixture T15 `risk_drawdown_recovered_close.json`, nhưng khác chỉ số và bối cảnh. Không chép fixture T15. |
| L5 | `as_of`/`period` lặp trong mỗi chỉ số (S1, S2) | Chấp nhận | Giữ. |
| L6 | Bỏ `no_positions` khỏi `data_reason` (S3) | Chấp nhận | Giữ. |

## 5. Hợp đồng sau sửa, theo tiêu chí

- `getRisk` và `RiskAnalytics`: `x-status: planned`, không đổi.
- `RiskMetric` và `CorrelationCell`: bắt buộc `as_of` và `period`. `CorrelationCell` bắt buộc `pair`.
- Mọi chỉ số trong `mau/rui-ro.json` có đủ `value`, `unit`, `as_of`, `period`, `observations`, `status`, `reason`. `as_of` và `period` của mỗi chỉ số bằng cấp phản hồi.
- Mọi ô tương quan có `value`, `unit`, `as_of`, `period`, `observations`, `status`, `reason`, `missing_prices`, `pair`. `pair` bằng `[symbols[i], symbols[j]]`.
- MDD có `observations` là `0` khi `no_data/no_transactions`.

## 6. Kết quả tính lại độc lập từ fixture và kịch bản (tiêu chí 2–4)

Lệnh: `uv run --locked python ../docs/hop-dong/tinh_lai_rui_ro_t03.py` (chạy từ `backend/`). Thoát 0.

### 6.1 Bốn số chính (IMP-1, tiêu chí 4)

| Số | Fixture | Tính lại (không làm tròn) | ROUND_HALF_UP | Trong hợp đồng | Sai lệch tuyệt đối |
|---|---|---|---|---|---|
| Volatility (%) | `risk_sharpe_nonzero_mean_20` | 12,2151760657 | 12,22 | 12,22 | 0,004824 |
| Sharpe | `risk_sharpe_nonzero_mean_20` | 5,1575187833 | 5,16 | 5,16 | 0,002481 |
| ρ (AAA–BBB) | `pearson_nonunit_correlation_20` | 0,8 | 0,80 | 0,80 | 0,000000 |
| MDD (%), 100 → 120 → 90 | `max_drawdown` | 25,0 | 25,00 | 25,00 | 0,000000 |

Sai lệch đều dưới 0,005 và là sai số làm tròn hai chữ số thập phân. Không có số nào lệch về công thức.

### 6.2 Ví dụ mới và tiền mặt (IMP-2, tiêu chí 2–3)

| Ví dụ | Số | Tính lại (không làm tròn) | Làm tròn | Trong hợp đồng | Sai lệch |
|---|---|---|---|---|---|
| Chỉ có tiền mặt | Số lợi suất hợp lệ (Volatility, Sharpe) | 1 | — | 1 | 0 |
| Chỉ có tiền mặt | MDD (%) | 0,0000 | 0,00 | 0,00 `ok` | 0,000000 |
| Chỉ có tiền mặt | Điểm chỉ số của MDD | 2 | — | 2 | 0 |
| Chỉ có tiền mặt | Tỷ trọng tiền mặt (%) | 100,0000 | 100,00 | 100,00 | 0,000000 |
| MDD 25,00% | Chỉ số TWR | 100 / 120 / 90 | — | khớp `max_drawdown.json` | 0 |
| MDD 25,00% | MDD (%) | 25,0000 | 25,00 | 25,00 | 0,000000 |
| MDD 25,00% | Điểm chỉ số của MDD | 3 | — | 3 | 0 |
| Giá đứng yên kèm nạp/rút | TWR (%) | 0,0000 | 0,00 | 0,00 (4 quan sát, khớp `twr_flat_price.json`) | 0,000000 |
| Giá đứng yên kèm nạp/rút | Lợi suất hợp lệ | 4 | — | 4 | 0 |
| Giá đứng yên kèm nạp/rút | MDD (%) và điểm chỉ số | 0,0000, 5 điểm | 0,00 | 0,00, 5 | 0,000000 |
| Giá đứng yên kèm nạp/rút | Vị thế lớn nhất / tiền mặt, 19/10 (%) | 47,6190 / 52,3810 | 47,62 / 52,38 | 47,62 / 52,38 | 0,000952 / 0,000952 |

NAV theo phiên của kịch bản giá đứng yên (1.000, 1.000, 1.200, 1.200, 1.050) khớp `twr_flat_price.json`. Chỉ số TWR của kịch bản MDD 25% khớp `max_drawdown.json`.

### 6.3 Ví dụ theo trạng thái (tiêu chí 5)

| Trạng thái | Ví dụ trong `mau/rui-ro.json` | Fixture hoặc kịch bản | Kết quả tính lại |
|---|---|---|---|
| Đủ mẫu, ok | Đủ mẫu, chỉ số ok | `risk_sharpe_nonzero_mean_20` | 12,22 / 5,16 / 0,50 (21 điểm) |
| Lịch sử ngắn (`insufficient_observations`) | Tiền mặt (1 quan sát); NAV bằng 0 sau khi rút hết; Kỳ bắc qua | `period_boundary_recapitalization`; kịch bản tiền mặt | Volatility và Sharpe `insufficient_data`, đúng số quan sát |
| Phương sai bằng 0 | Phương sai bằng 0 với đủ 20 quan sát | `risk_metrics_missing_gap_20` | Volatility 0,00 `ok`; Sharpe `undefined/zero_variance` |
| Thiếu giá, Volatility 16,29% | Thiếu một giá làm `data_status` là `missing_prices` | `risk_metrics_missing_gap_20_positive_variance` | Volatility 16,29; Sharpe 0,00; MDD `missing_prices` |
| Cặp 19 quan sát | Cặp có 19 quan sát chưa đủ ngưỡng | `pearson_missing_gap_19` | `insufficient_data/insufficient_observations/19` |
| Phương sai bằng 0 (Pearson) | Cặp đứng yên đủ 20 quan sát | `pearson_missing_gap_20_stationary` | `undefined/zero_variance`, 20 quan sát |
| `no_nav_baseline` | Kỳ bắc qua cấp vốn lại | `period_boundary_recapitalization` | MDD `no_data/no_nav_baseline` |
| `no_transactions` | Danh mục chưa có giao dịch | `portfolio_no_transactions` | Mọi chỉ số `no_data`/`no_transactions`, MDD observations 0 |

## 7. Kiểm tự động

| Script | Lệnh | Kết quả |
|---|---|---|
| `kiem_tra_mau.py` (tiêu chí 1) | `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` (từ `backend/`) | Thoát 0. "24 thao tác, 146 ví dụ nhúng, 104 ví dụ trong mau/, 11 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau." |
| `kiem_tra_rui_ro_t14.py` (tiêu chí 1, 3, 5) | `uv run --locked python ../docs/hop-dong/kiem_tra_rui_ro_t14.py` | Thoát 0. 14 ví dụ getRisk 200; 70 chỉ số; 417 ô; 84 mục tính lại. Bỏ qua 1 ví dụ có lý do: "Hơn 20 mã nắm giữ" (minh họa, L4). Phủ đủ 13 trạng thái. Tự kiểm: schema báo lỗi khi thiếu `as_of` trên một chỉ số. |
| `tinh_lai_rui_ro_t03.py` (tiêu chí 1, 2–4) | `uv run --locked python ../docs/hop-dong/tinh_lai_rui_ro_t03.py` | Thoát 0. "Mọi số tính lại khớp kỳ vọng." Gồm mục 5: ba kịch bản. |
| `pytest` (backend) | Không chạy lại trong IMP-2 vì không đổi backend. | IMP-1: 145 passed, 228 skipped, 0 failed. Ca skip cần PostgreSQL, không dùng. |

Ghi chú về lệnh: pyproject không có extra `test` (`uv sync --locked --extra test` báo "Extra `test` is not defined"). Dùng `uv sync --locked`. Nhóm `dev` mặc định đã có pytest, pyyaml, jsonschema, openapi-spec-validator. Lệnh chạy lấy từ `docs/tv2/huong-dan-chay-dev.md` mục 125, vì `docs/hop-dong/README.md` không ghi lệnh.

## 8. Đối chiếu với T15 thật @ c4d5e05

Nguồn: `docs/tv3/t15-risk-engine.md` và `backend/app/analytics/risk.py` tại `c4d5e05` (nhánh `tv3/t15-risk-engine`, chưa QA, chưa nghiệm thu). Đọc bằng `git show`, không sao chép mã hay fixture.

### 8.1 Quy ước chung

- **Đơn vị và làm tròn.** T15 giữ `Decimal` đầy đủ. T14 nhân 100 với `unit = percent`, rồi làm tròn `ROUND_HALF_UP` đúng một lần ở biên API. Với `unit = ratio`, T14 làm tròn trực tiếp. Không làm tròn trung gian (T03 B5; T15 mục "Trường để TV2 ánh xạ sang T14").
- **Kỳ.** T15 dùng `period_start` và `period_end` (biên bao gồm) cho chỉ số và tỷ trọng. T14 dùng `period {type, start, end}` ở cấp phản hồi và lặp lại trong từng chỉ số, cùng `as_of` (L5 chấp nhận). T15 không có `as_of` cho chỉ số. T14 đặt `as_of` là ngày chốt đã lùi (Q7; L2 hoãn).
- **Trường T14 không có ở T15**, T14 tự tính: `as_of`, `data_status`, `data_reason`, `price_source`, `is_simulated`, `symbols`, `symbols_total`, `missing_prices_total`, cắt 200 mục, chọn 20 mã (S9).

### 8.2 Bảng đối chiếu từng trường

Cột "Ai quyết": `—` là đã khớp, không cần quyết.

| Trường T15 | Thuộc | Trường T14 | Kết quả | Ai quyết | Ghi chú |
|---|---|---|---|---|---|
| `value` | `RiskMetric` | `metrics.*.value`; `concentration.*.value` | Khớp | — | ×100 khi `percent`, làm tròn một lần. |
| `unit` | `RiskMetric` | `unit` | Khớp | — | `percent` hoặc `ratio`. Enum của T14: `usd`, `percent`, `ratio`, `count`. |
| `period_start` | `RiskMetric` | `period.start` | Khớp (khác cấu trúc) | — | T14 lặp `period` ở từng chỉ số (L5). |
| `period_end` | `RiskMetric` | `period.end` | Khớp (khác cấu trúc) | — | Như trên. |
| `observations` | `RiskMetric` | `observations` | Khớp, trừ `no_nav_baseline` | TV3 xác nhận T12; DO TV2 quyết | MDD là số điểm chỉ số gồm mốc. `no_transactions` là 0 (S7). `no_nav_baseline`: T14 dùng `null` theo `period_boundary_recapitalization.json`; T11 dùng `0` cho twr; T15 không nêu. Mục 9. |
| `status` | `RiskMetric` | `status` | Khớp | — | Cùng enum: `ok`, `insufficient_data`, `undefined`, `missing_prices`, `no_data`. |
| `reason` | `RiskMetric` | `reason` | Khớp | — | Cùng enum. |
| `missing_prices` | `RiskMetric` | Không có ở chỉ số. Có ở cấp phản hồi và ở từng ô | Lệch về vị trí | DO TV2 | T15 gắn danh sách vào từng chỉ số. T14 gom ở cấp phản hồi, chỉ số chỉ mang `status` và `reason`. Mục 9. |
| `symbol` | `MissingPrice` | `missing_prices[].symbol` | Khớp | — | — |
| `date` | `MissingPrice` | `missing_prices[].date` | Khớp | — | `YYYY-MM-DD`. Sắp theo ngày rồi theo mã, bỏ trùng (T15 mục 3). |
| `symbols` | `PearsonCell` | `correlation.matrix[i][j].pair` | Khớp | — | Thứ tự hàng rồi cột. Đường chéo có `pair` `[a, a]`. |
| `value`, `unit`, `period_*`, `observations`, `status`, `reason`, `missing_prices` | `PearsonCell` (kế thừa `RiskMetric`) | Các trường tương ứng của ô | Khớp | — | `missing_prices` của ô là hợp hai danh sách của hai mã (T03 B3). |
| Phạm vi thiếu giá của ma trận | `PearsonCell` | `missing_prices` cấp phản hồi | Lệch về phạm vi | DO TV2 và TV3 | T15 kiểm giá của mọi mã trong ma trận ở mọi phiên của kỳ. T14 cấp phản hồi chỉ tính mã đang nắm giữ (mô tả `data_status`). Mã mua giữa kỳ có thể bị T15 đánh dấu thiếu giá trước ngày mua. Mục 9. |
| `largest_position_symbol` | `Concentration` | Không có | Thiếu ở T14 | DO TV2 | Thêm vào `concentration` hoặc bỏ. Hỏi DO. |
| `largest_position` | `Concentration` | `concentration.largest_position` | Khớp | — | T15 chọn theo giá trị USD, hòa theo mã. T14 chỉ mang tỷ trọng. |
| `cash_weight` | `Concentration` | `concentration.cash_weight` | Khớp | — | Chỉ có tiền mặt thì 100. NAV bằng 0 thì `null` với `no_positions` (T15 mục 2 và mô tả T14). |
| `by_symbol` | `Concentration` | Không có | Thiếu ở T14 | DO TV2 | Hỏi DO có cần tỷ trọng từng mã không. |
| `by_sector` | `Concentration` | Không có | Thiếu ở T14 | DO TV2 | Hỏi DO. T15 dùng khóa `unclassified` cho nhóm ngành trống; T14 chưa có quy định. |
| `period_start`, `period_end` của tỷ trọng | `Concentration` | `period` của phản hồi | Lệch | DO TV2 | T15 đặt cả hai bằng `as_of`. T14 dùng kỳ của phản hồi và `as_of` riêng. Mặc định giữ T14 cho đến khi DO TV2 chốt. |
| `volatility`, `sharpe`, `max_drawdown` | `RiskMetrics` | `metrics.volatility`, `metrics.sharpe`, `metrics.max_drawdown` | Khớp | — | Chỉ khác tên. |

### 8.3 Điểm T15 nêu cần TV2 và TV3 chốt (mục "Đối chiếu cần DO TV3 chốt")

| Mục T15 | Nội dung | Trạng thái trong IMP-2 |
|---|---|---|
| 1 | Danh mục chỉ có tiền mặt: 1 quan sát, MDD 0 với 2 điểm | Đã sửa L1. Script tính lại. |
| 2 | NAV bằng 0 và kỳ cấp vốn lại | S10. Ví dụ "NAV bằng 0 sau khi rút hết" giữ nguyên. |
| 3 | Phương sai bằng 0: Volatility 0 `ok`, Sharpe `undefined` | S8. |
| 4 | MDD chưa có giao dịch: T12 đếm 0 | S7. T14 nay dùng 0. |
| 5 | Tiền mặt dương với NAV 0; chọn 20 mã khi có vị thế thiếu giá | Mô tả `getRisk` (`cash_weight`) và S9. |

Các dòng "Lệch" và "Thiếu ở T14" cần DO TV2 quyết. Các dòng cần TV3 xác nhận nằm ở mục 9. Bảng này dựa trên T15 @ `c4d5e05`. Nếu T15 đổi sau khi QA, cần đối chiếu lại.

## 9. Điểm còn mở

1. **Vị trí `missing_prices`** (mục 8.2): T15 gắn vào từng chỉ số; T14 gom ở cấp phản hồi. DO TV2 chốt, TV3 xác nhận khi T15 nghiệm thu.
2. **Phạm vi thiếu giá của ma trận** (mục 8.2): T15 kiểm mọi mã trong ma trận ở mọi phiên; T14 chỉ tính mã đang nắm giữ. DO TV2 và TV3 chốt.
3. **Kỳ của tỷ trọng**: T15 đặt bằng `as_of`; T14 dùng kỳ của phản hồi. DO TV2 chốt.
4. **Trường T15 mà T14 thiếu**: `largest_position_symbol`, `by_symbol`, `by_sector`. DO TV2 quyết thêm hay bỏ.
5. **MDD khi `no_nav_baseline`**: T14 dùng `null`, theo fixture `period_boundary_recapitalization.json`. T11 dùng `0` cho twr cùng trạng thái. T12 chưa nêu. TV3 xác nhận, DO TV2 quyết.
6. **L2 (`AsOf`)**: DO hoãn, chờ T11.
7. **Giá giả định trong ví dụ**: kịch bản MDD 25% dùng DEMO 100 → 120 → 90. Kịch bản giá đứng yên thêm DEMO 100 ngày 13/10. Cả hai ghi rõ trong `ghi_chu`. Nếu DO muốn có ví dụ thiếu giá, cần một ví dụ riêng.
8. **Tiêu chí 6 và diff**: `git diff --stat` có một dòng tracker, do hoàn nguyên về `ce72222` theo QĐ-3 (IMP-1). Tracker giống hệt `ce72222`.
9. **SHA bàn giao**: tệp này nằm trong commit là đầu nhánh, nên không ghi được SHA của chính nó. Xác nhận bằng `git ls-remote origin refs/heads/tv2/hop-dong-t14`.
10. **Không có PostgreSQL**: IMP-2 không đổi backend và không cần DB. Ca skip của pytest vẫn chưa chạy.

## 10. Ca đề xuất cho T14-QAC-1 (TV1)

1. `getRisk` 1M, 20 lợi suất xen kẽ +1,00% và −0,50% (`risk_sharpe_nonzero_mean_20`): Volatility 12,22; Sharpe 5,16; MDD 0,50; `observations` 20, 20, 21.
2. `getRisk` hai mã, ρ = 0,80 (`pearson_nonunit_correlation_20`): ô `pair` đúng thứ tự `symbols`; đường chéo 1,00.
3. `getRisk` có giá thiếu một ngày (`risk_metrics_missing_gap_20_positive_variance`): `data_status` `missing_prices`; `missing_prices` có (AAA, 2026-11-02); Volatility vẫn 16,29.
4. Phương sai bằng 0 với đủ 20 quan sát (`risk_metrics_missing_gap_20`): Volatility 0,00 `ok`; Sharpe `undefined/zero_variance`.
5. Cặp 19 quan sát (`pearson_missing_gap_19`): ρ `insufficient_data/insufficient_observations/19`.
6. Kỳ bắc qua cấp vốn lại: MDD `no_data/no_nav_baseline`; `concentration.cash_weight` 100,00.
7. `as_of` là thứ Bảy (ví dụ `2026-10-17`): phản hồi ghi `as_of` là `2026-10-16`. Ca này chờ DO quyết L2.
8. `as_of` sau hôm nay: 422 `validation_error` với chi tiết `in_future`. `as_of` trước 2015-01-01: 422 `out_of_range`.
9. Danh mục của người khác: 404 `not_found`, không 403.
10. `GET /admin/users` và `GET /admin/audit-logs` bằng tài khoản thường: 403 `forbidden`. Bằng quản trị viên: `limit=101` trả 422 `out_of_range`; lọc `is_active=yes` trả 422 `invalid_format`.
11. `GET /admin/users` phân trang: hai trang liên tiếp không trùng `id` khi `created_at` bằng nhau.
12. Ghi dưới `/admin/*` (ví dụ `POST /admin/price-sync`) không có `X-CSRF-Token`: 403 `csrf_failed`.
13. **Mới.** Danh mục chỉ có tiền mặt, 13–14/10, nạp 250 ngày 13/10: Volatility và Sharpe có 1 quan sát, `insufficient_data`; MDD `0,00` `ok` với 2 điểm; `cash_weight` 100,00; `largest_position` `null` với `no_positions`; ma trận `no_data`/`no_positions`.
14. **Mới.** Chỉ số TWR 100 → 120 → 90 (kịch bản DEMO của mục 9.7): MDD 25,00 `ok` với 3 điểm; `largest_position` 100,00.
15. **Mới.** Giá đứng yên kèm nạp và rút, 13–19/10: MDD 0,00 `ok` với 5 điểm; Volatility `insufficient_data` với 4 quan sát; `largest_position` 47,62; `cash_weight` 52,38.
16. **Mới.** Danh mục chưa có giao dịch: MDD `no_data`/`no_transactions` với `observations` 0.
17. **Mới.** Hơn 20 mã, có mã thiếu giá ở `as_of`: 20 mã giữ lại xếp mã có giá trước theo giá trị giảm dần, mã chưa định giá xếp sau theo mã và vẫn nằm trong `missing_prices` (S9). Cần dữ liệu fixture riêng.
