# Bàn giao T14 · Hợp đồng API rủi ro và quản trị

Lượt: T14-IMP-1, T14-IMP-2 và T14-IMP-3 · Nhánh: `tv2/hop-dong-t14` · Người kiểm tra chéo: TV1 · DO: TV2.
Nền IMP-1: `4c7498d`. Nền IMP-2: `2b5b449765a365a01343126c195d760aac096a5f` (worktree `C:\iprm-t14-impl-2b5b449`, nhánh cục bộ `tv2/hop-dong-t14-imp2`). Nền IMP-3: `ddd1b6aa52537968e96223243e9b6ff521599df2` (worktree `C:\iprm-t14-impl-ddd1b6a`, nhánh cục bộ `tv2/hop-dong-t14-imp3`).

**Trạng thái:** IMP-2 hoàn tất theo tiêu chí 1–7. IMP-3 hoàn tất theo mục 11: quyết định 9.1–9.5 đã chốt và áp vào hợp đồng; T15 @ `0c6c39a` đã qua T15-QAC-2 PASS. Còn mở: L2 (DO hoãn, chờ T11) và các điểm ở mục 9.2 cần DO TV3 xác nhận.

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
| `no_transactions` | Danh mục chưa có giao dịch | `portfolio_no_transactions` | Volatility và Sharpe `insufficient_data`/`insufficient_observations` với 0 quan sát; MDD `no_data`/`no_transactions` với 0 quan sát; `data_status` `no_data`, `data_reason` `no_transactions`; tỷ trọng và ma trận `no_data`/`no_transactions` (IMP-3, G) |

## 7. Kiểm tự động

| Script | Lệnh | Kết quả |
|---|---|---|
| `kiem_tra_mau.py` (tiêu chí 1) | `uv run --locked python ../docs/hop-dong/kiem_tra_mau.py` (từ `backend/`) | Thoát 0. "24 thao tác, 146 ví dụ nhúng, 104 ví dụ trong mau/, 11 endpoint implemented. Hợp đồng và JSON mẫu khớp nhau." |
| `kiem_tra_rui_ro_t14.py` (tiêu chí 1, 2, 3, 4, 5) | `uv run --locked python ../docs/hop-dong/kiem_tra_rui_ro_t14.py` | Thoát 0. "Ví dụ getRisk 200: 14; chỉ số: 70; ô tương quan: 417; có tỷ trọng: 14; mục đã tính lại: 111." Bỏ qua tính lại 1 ví dụ minh họa "Hơn 20 mã nắm giữ" (L4); tỷ trọng của ví dụ này được tính lại từ kịch bản 21 mã. Phủ đủ 13 trạng thái. Tự kiểm: thiếu `as_of` trên chỉ số hoặc thiếu `largest_position_symbol` đều bị schema báo lỗi. |
| `tinh_lai_rui_ro_t03.py` (tiêu chí 1, 2–4) | `uv run --locked python ../docs/hop-dong/tinh_lai_rui_ro_t03.py` | Thoát 0. "Mọi số tính lại khớp kỳ vọng." Gồm mục 5 (ba kịch bản) và mục 6 (kịch bản 21 mã, IMP-3). |
| `pytest` (backend) | Không chạy trong IMP-3: không đổi backend. | — |

Ghi chú về lệnh: pyproject không có extra `test`. Dùng `uv sync --locked` rồi lệnh trên. Không cần PostgreSQL.

## 8. Đối chiếu với T15 thật @ 0c6c39a

Nguồn: `docs/tv3/t15-risk-engine.md` và `backend/app/analytics/risk.py` tại `0c6c39a` (nhánh `tv3/t15-risk-engine`, đã qua T15-QAC-2 PASS). `backend/app` tại `0c6c39a` không khác `c4d5e05` (`git diff --stat c4d5e059..0c6c39a -- backend/app` rỗng). Đọc bằng `git show`, không sao chép mã hay fixture. Bảng IMP-2 dựa trên `c4d5e05`; IMP-3 đối chiếu lại trên `0c6c39a`, các trường không đổi.

### 8.1 Quy ước chung

- **Đơn vị và làm tròn.** T15 giữ `Decimal` đầy đủ. T14 nhân 100 với `unit = percent`, rồi làm tròn `ROUND_HALF_UP` đúng một lần ở biên API. Với `unit = ratio`, T14 làm tròn trực tiếp. Không làm tròn trung gian (T03 B5; T15 mục "Trường để TV2 ánh xạ sang T14").
- **Kỳ.** T15 dùng `period_start` và `period_end` (biên bao gồm) cho chỉ số và tỷ trọng. T14 dùng `period {type, start, end}` ở cấp phản hồi và lặp lại trong từng chỉ số, cùng `as_of` (L5 chấp nhận). T15 không có `as_of` cho chỉ số. T14 đặt `as_of` là ngày chốt đã lùi (Q7; L2 hoãn).
- **Trường T14 không có ở T15**, T14 tự tính: `as_of`, `data_status`, `data_reason`, `price_source`, `is_simulated`, `symbols`, `symbols_total`, `missing_prices_total`, cắt 200 mục, chọn 20 mã (S9).

### 8.2 Bảng đối chiếu từng trường

Cột "Quyết" trỏ vào mục 9. `—` là đã khớp, không cần quyết.

| Trường T15 | Thuộc | Trường T14 | Kết quả | Quyết | Ghi chú |
|---|---|---|---|---|---|
| `value` | `RiskMetric` | `metrics.*.value`; `concentration.*.value` | Khớp | — | ×100 khi `percent`, làm tròn một lần. |
| `unit` | `RiskMetric` | `unit` | Khớp | — | `percent` hoặc `ratio`. Enum của T14: `usd`, `percent`, `ratio`, `count`. |
| `period_start`, `period_end` | `RiskMetric` | `period.start`, `period.end` | Khớp (khác cấu trúc) | — | T14 lặp `period` ở từng chỉ số (L5). |
| `observations` | `RiskMetric` | `observations` | Khớp | 9.5 (đã quyết) | MDD là số điểm chỉ số gồm mốc. `no_transactions` là 0 (S7). `no_nav_baseline` theo ba nhánh (mục 11). |
| `status`, `reason` | `RiskMetric` | `status`, `reason` | Khớp | — | Cùng enum. |
| `missing_prices` | `RiskMetric` | Không có ở chỉ số; có ở cấp phản hồi và ở từng ô | Lệch về vị trí | 9.1 (đã quyết) | T15 gắn danh sách vào từng chỉ số (`risk.py` và `performance.py`). T14 giữ cấu trúc cấp phản hồi, phản hồi là hợp ba nguồn. |
| `symbol`, `date` | `MissingPrice` | `missing_prices[].symbol`, `.date` | Khớp | — | `YYYY-MM-DD`. Sắp theo ngày rồi theo mã, bỏ trùng (T15 mục 3). |
| `symbols` | `PearsonCell` | `correlation.matrix[i][j].pair` | Khớp | — | Thứ tự hàng rồi cột. Đường chéo có `pair` `[a, a]`. |
| Các trường ô | `PearsonCell` (kế thừa `RiskMetric`) | Các trường tương ứng của ô | Khớp | — | `missing_prices` của ô là hợp hai danh sách của hai mã (T03 B3). |
| Phạm vi thiếu giá của ma trận | `PearsonCell` | `missing_prices` cấp phản hồi | Lệch về phạm vi | 9.2 (đã quyết) | Gộp vào hợp ở 9.1: mã mua giữa kỳ cũng báo thiếu giá khi thiếu giá thị trường. |
| `largest_position_symbol` | `Concentration` | `concentration.largest_position_symbol` | Khớp sau IMP-3 | 9.4 (đã quyết) | Thêm, nullable. T15 `risk.py` dòng 50 và dòng 190: `max(sorted(by_symbol), key=value)`, tức lớn nhất theo giá trị, hòa thì mã tăng dần. |
| `largest_position` | `Concentration` | `concentration.largest_position` | Khớp | — | T15 chọn theo giá trị USD, hòa theo mã. |
| `cash_weight` | `Concentration` | `concentration.cash_weight` | Khớp | — | Chỉ có tiền mặt thì 100. NAV bằng 0 thì `null` với `no_positions`. |
| `by_symbol` | `Concentration` | Không có | Không thêm | 9.4 (đã quyết) | Không thêm vào T14. |
| `by_sector` | `Concentration` | Không có | Không thêm | 9.4 (đã quyết) | Không thêm vào T14. |
| `period_start`, `period_end` của tỷ trọng | `Concentration` | `period` của phản hồi, cùng `as_of` riêng | Lệch về cấu trúc, giữ | 9.3 (đã quyết) | Tỷ trọng tính tại `as_of`; `period` và `as_of` trong tỷ trọng chỉ để đủ bảy trường. |
| `volatility`, `sharpe`, `max_drawdown` | `RiskMetrics` | `metrics.volatility`, `metrics.sharpe`, `metrics.max_drawdown` | Khớp | — | Chỉ khác tên. |

### 8.3 Điểm T15 nêu cần TV2 và TV3 chốt

| Mục T15 | Nội dung | Trạng thái |
|---|---|---|
| 1 | Danh mục chỉ có tiền mặt: 1 quan sát, MDD 0 với 2 điểm | Đã sửa L1 (IMP-2). Script tính lại. |
| 2 | NAV bằng 0 và kỳ cấp vốn lại | S10 (IMP-2). Ví dụ "NAV bằng 0 sau khi rút hết" và "Kỳ bắc qua cấp vốn lại" giữ nguyên. |
| 3 | Phương sai bằng 0: Volatility 0 `ok`, Sharpe `undefined` | S8 (IMP-2). |
| 4 | MDD chưa có giao dịch: T12 đếm 0 | S7 (IMP-2). |
| 5 | Tiền mặt dương với NAV 0; chọn 20 mã khi có vị thế thiếu giá | Mô tả `getRisk` (`cash_weight`) và S9. Mã lớn nhất: 9.4 (IMP-3). |

Mọi dòng "Lệch" hoặc "Thiếu ở T14" đã có quyết định DO TV2 (mục 9). Điểm cần TV3 xác nhận nằm ở mục 9.

## 9. Quyết định và điểm còn mở

### 9.1 Bảng quyết định (đã quyết, chép từ brief T14-IMP-3)

| # | Quyết định | Trạng thái |
|---|---|---|
| 9.1 | missing_prices: giữ cấu trúc T14. Phản hồi mang hợp (bỏ trùng, sắp theo ngày rồi mã, hiển thị tối đa 200, missing_prices_total đủ) của thiếu giá do định giá, do chỉ số và do ô tương quan. Từng ô vẫn giữ danh sách riêng. | đã quyết; áp vào mô tả `getRisk` (IMP-3, C) |
| 9.2 | Phạm vi thiếu giá của ma trận: gộp vào hợp ở 9.1 (mã mua giữa kỳ cũng báo thiếu giá khi thiếu giá thị trường). | đã quyết; áp vào mô tả `getRisk` (IMP-3, C) |
| 9.3 | Kỳ của tỷ trọng: giữ kỳ phản hồi; mô tả ghi tỷ trọng tính tại as_of, period chỉ để đủ 7 trường. | đã quyết; áp vào mô tả `getRisk` (IMP-3, D) |
| 9.4 | Thêm largest_position_symbol (nullable) vào T14; KHÔNG thêm by_symbol, by_sector. | đã quyết; áp vào schema và ví dụ (IMP-3, B) |
| 9.5 | observations của MDD ở no_nav_baseline theo T12, ba nhánh: kỳ bắc qua điểm ngắt là null; không có mốc nào là 0; từ một điểm chỉ số trở xuống là số điểm đó. | đã quyết; áp vào mô tả (IMP-3, E). Cách đọc ở 9.2 dưới. |
| L2 | AsOf hoãn (chờ T11). | hoãn; không đổi AsOf |
| F1 | T15-QAC-1 F1 (sổ rỗng): giữ hợp đồng T14 và engine (Volatility, Sharpe insufficient_data/insufficient_observations với 0 quan sát; TWR, MDD, tỷ trọng no_data/no_transactions). | đã quyết; áp vào mục 6.3 và mô tả `getRisk` (IMP-3, G) |
| T14-1 | T15-QAC-2 T14-1: giữ ví dụ "Giá đứng yên kèm nạp và rút" (giá thị trường tồn tại độc lập với việc nắm giữ). | đã quyết; ghi chú ghi điều kiện (IMP-3, H) |

### 9.2 Điểm cần DO TV3 xác nhận (không chặn IMP-3)

1. **Cách đọc 9.5, nhánh "không có mốc nào là 0".** Bản này đọc là nhánh "kỳ không có lợi suất hợp lệ và không bắc cầu qua điểm cấp vốn lại → `observations` 0", theo T12 L6 (`docs/tv3/ban-giao-t12.md`, dòng 124–126 tại `0c6c39a`) và `performance.py` dòng 275–277. Nếu DO hiểu khác, cần sửa mô tả `getRisk` và mục này.
2. **Nhánh "từ một điểm chỉ số trở xuống" chưa có đường đi trong engine.** `performance.py` dòng 288–290 không bao giờ chạm tại `0c6c39a`: có ít nhất một lợi suất hợp lệ thì `_drawdown_observations` (dòng 137–164) cho số điểm ≥ 2. Nhánh này chỉ có trong mô tả, không có ví dụ. TV3 xác nhận có giữ không.
3. **Thiếu giá của phiên ngay trước kỳ (baseline).** `performance.py` dòng 244–247 gộp thiếu giá của phiên baseline vào `missing_prices` của kết quả. Mô tả T14 (9.1) nói "trong kỳ". Không ví dụ nào chạm trường hợp này (đã kiểm). DO TV2 và TV3 chốt: có gộp phiên baseline không.
4. **Script tính lại khác T12 ở một nhánh không có ví dụ.** `metrics_for_period` trong `tinh_lai_rui_ro_t03.py` trả MDD `null` cho mọi kỳ có `no_nav_baseline`. Kỳ bắt đầu sau điểm cấp vốn lại (ví dụ 16/10–19/10 trong T12) được T12 tính MDD 0 với 2 điểm, nhưng script trả `null`. Không ví dụ T14 nào rơi vào trường hợp này, nên chưa sửa script. Sửa khi có ví dụ.
5. **L2 (`AsOf`)**: DO hoãn, chờ T11.
6. **Giá giả định trong ví dụ**: kịch bản MDD 25% dùng DEMO 100 → 120 → 90. Kịch bản giá đứng yên thêm DEMO 100 ngày 13/10. Cả hai ghi rõ trong `ghi_chu`. Nếu DO muốn có ví dụ thiếu giá, cần một ví dụ riêng.
7. **Phạm vi khác, không sửa trong IMP-3**: `docs/tv1/wireframe.md` dòng 114 nhắc `concentration.largest_position/cash_weight`. Cần TV1 cập nhật nếu muốn hiển thị `largest_position_symbol`.

## 10. Ca đề xuất cho T14-QAC-1 (TV1)

1. `getRisk` 1M, 20 lợi suất xen kẽ +1,00% và −0,50% (`risk_sharpe_nonzero_mean_20`): Volatility 12,22; Sharpe 5,16; MDD 0,50; `observations` 20, 20, 21. Tỷ trọng: `largest_position_symbol` AAA.
2. `getRisk` hai mã, ρ = 0,80 (`pearson_nonunit_correlation_20`): ô `pair` đúng thứ tự `symbols`; đường chéo 1,00. Hòa 50/50 nên `largest_position_symbol` là AAA (mã tăng dần).
3. `getRisk` có giá thiếu một ngày (`risk_metrics_missing_gap_20_positive_variance`): `data_status` `missing_prices`; `missing_prices` có (AAA, 2026-11-02); Volatility vẫn 16,29.
4. Phương sai bằng 0 với đủ 20 quan sát (`risk_metrics_missing_gap_20`): Volatility 0,00 `ok`; Sharpe `undefined/zero_variance`.
5. Cặp 19 quan sát (`pearson_missing_gap_19`): ρ `insufficient_data/insufficient_observations/19`; `missing_prices` có (AAA, 2026-11-02) cho ô AAA–BBB.
6. Kỳ bắc qua cấp vốn lại (`period_boundary_recapitalization`, 13–19/10): MDD `no_data/no_nav_baseline`, `observations` null; `largest_position` `null` với `no_positions`; `cash_weight` 100,00 `ok`; `largest_position_symbol` `null`.
7. `as_of` là thứ Bảy (ví dụ `2026-10-17`): phản hồi ghi `as_of` là `2026-10-16`. Ca này chờ DO quyết L2.
8. `as_of` sau hôm nay: 422 `validation_error` với chi tiết `in_future`. `as_of` trước 2015-01-01: 422 `out_of_range`.
9. Danh mục của người khác: 404 `not_found`, không 403.
10. `GET /admin/users` và `GET /admin/audit-logs` bằng tài khoản thường: 403 `forbidden`. Bằng quản trị viên: `limit=101` trả 422 `out_of_range`; lọc `is_active=yes` trả 422 `invalid_format`.
11. `GET /admin/users` phân trang: hai trang liên tiếp không trùng `id` khi `created_at` bằng nhau.
12. Ghi dưới `/admin/*` (ví dụ `POST /admin/price-sync`) không có `X-CSRF-Token`: 403 `csrf_failed`.
13. Danh mục chỉ có tiền mặt, 13–14/10, nạp 250 ngày 13/10: Volatility và Sharpe có 1 quan sát, `insufficient_data`; MDD `0,00` `ok` với 2 điểm; `cash_weight` 100,00; `largest_position` `null` với `no_positions`, `largest_position_symbol` `null`; ma trận `no_data`/`no_positions`.
14. Chỉ số TWR 100 → 120 → 90 (kịch bản DEMO của mục 9.2.6): MDD 25,00 `ok` với 3 điểm; `largest_position` 100,00, `largest_position_symbol` DEMO.
15. Giá đứng yên kèm nạp và rút, 13–19/10: MDD 0,00 `ok` với 5 điểm; Volatility `insufficient_data` với 4 quan sát; `largest_position` 47,62, `largest_position_symbol` DEMO; `cash_weight` 52,38. Ô DEMO–DEMO: 4 quan sát và `missing_prices` rỗng khi kho giá có DEMO ngày 13/10. Nếu không có giá đó: 3 quan sát và `missing_prices` [DEMO 2026-10-13].
16. Danh mục chưa có giao dịch: Volatility và Sharpe `insufficient_data`/`insufficient_observations` với 0 quan sát; MDD `no_data`/`no_transactions` với `observations` 0; `data_status` `no_data`; tỷ trọng và ma trận `no_data`/`no_transactions`.
17. Hơn 20 mã, có mã thiếu giá ở `as_of`: 20 mã giữ lại xếp mã có giá trước theo giá trị giảm dần, mã chưa định giá xếp sau theo mã và vẫn nằm trong `missing_prices` (S9). Cần dữ liệu fixture riêng. Ví dụ minh họa hiện có: `largest_position_symbol` M01, 4,76.
18. **Mới (IMP-3).** Ba trường hợp tỷ trọng: NAV bằng 0 (ví dụ "NAV bằng 0 sau khi rút hết"): cả hai `null`, `no_positions`; NAV dương chỉ có tiền mặt (ví dụ "Chỉ có tiền mặt"): `cash_weight` 100,00, `largest_position` `null`; có vị thế (ví dụ "Đủ mẫu, chỉ số ok"): cả hai `ok`.
19. **Mới (IMP-3).** Kỳ không bắc qua điểm cấp vốn lại nhưng có NAV 0 (ví dụ "NAV bằng 0 sau khi rút hết", 13–15/10): trạng thái `ok`, MDD 0,00 với 3 điểm. Không dùng `no_nav_baseline`.
20. **Mới (IMP-3), chỉ kiểm mô tả.** Nhánh MDD `observations` 0 khi không có lợi suất hợp lệ và không bắc cầu (9.5, nhánh 2), và nhánh "một điểm trở xuống" (nhánh 3). Không có ví dụ; QAC đối chiếu với mô tả và mục 9.2.

## 11. T14-IMP-3 (vòng 3, chỉ chữ và một trường)

Nền: `ddd1b6aa52537968e96223243e9b6ff521599df2` (`git ls-remote origin refs/heads/tv2/hop-dong-t14` trước khi làm: khớp). Worktree `C:\iprm-t14-impl-ddd1b6a`, nhánh cục bộ `tv2/hop-dong-t14-imp3` theo `origin/tv2/hop-dong-t14`. Tệp bàn giao này nằm trong commit là đầu nhánh, nên không ghi được SHA của chính nó: xác nhận bằng `git ls-remote origin refs/heads/tv2/hop-dong-t14`.

### 11.1 Việc đã làm

| Việc | Kết quả |
|---|---|
| A. Mô tả concentration | Viết lại: ba trường hợp (NAV 0; NAV dương chỉ có tiền mặt; có vị thế) và sổ rỗng, mỗi trường hợp có ví dụ. Bỏ câu "Khi không có vị thế hoặc NAV bằng 0, cả hai là no_data". |
| B. `largest_position_symbol` | Thêm vào `concentration` (bắt buộc, nullable). Schema có `allOf` (`if`/`then`/`else`): `null` đúng khi `largest_position.value` là `null`. Ví dụ embed trong `openapi.yaml` có `AAA`. Trong `mau/rui-ro.json`: 14/14 ví dụ có tỷ trọng. Giá trị sinh bằng `concentration_at` của script (`apply_rui.py`, một lần, không gõ tay). |
| C. Quy tắc `missing_prices` | Mô tả `getRisk` theo 9.1 và 9.2: hợp ba nguồn, bỏ trùng, sắp, tối đa 200, `missing_prices_total` đủ. `data_status` là `missing_prices` khi và chỉ khi danh sách không rỗng. Kiểm 14 ví dụ: khớp (kiểm bằng `kiem_tra_rui_ro_t14.py`, mục 8 của script). Không có ví dụ mâu thuẫn, nên không dừng. |
| D. Tỷ trọng tính tại `as_of` | Có trong mô tả (9.3). |
| E. MDD ba nhánh | Có trong mô tả `getRisk`, kèm nguồn ở 11.2. Ví dụ "Kỳ bắc qua" khớp nhánh 1; "NAV bằng 0 sau khi rút hết" không thuộc `no_nav_baseline` (xem 11.2). Không lệch, không dừng. |
| F. Bàn giao | Mục 6.3 (dòng no_transactions), 7 (script), 8 (đối chiếu T15 @ `0c6c39a`), 9 (quyết định), 10 (ca QAC-1), 11 (mục này). |
| G. Mục 6.3 và mô tả | Dòng no_transactions của bảng 6.3 sửa theo ví dụ "Danh mục chưa có giao dịch". Mô tả `getRisk` có thêm đoạn ba điều này. |
| H. Ghi chú "Giá đứng yên" | Thêm hai câu (i) và (ii) vào `ghi_chu`. Số trong ví dụ không đổi. |

Ví dụ đã sửa (không đổi số, chỉ thêm `largest_position_symbol`): tất cả 14 ví dụ có tỷ trọng. Ghi chú đã sửa: "Giá đứng yên kèm nạp và rút: TWR 0,00%" (H), "Hơn 20 mã nắm giữ: lấy 20 mã lớn nhất, symbols_total là 21" (thêm câu mã lớn nhất M01 tính lại từ kịch bản 21 mã).

### 11.2 Nguồn ba nhánh MDD khi `no_nav_baseline` (E)

Nguồn: `backend/app/analytics/performance.py` tại `0c6c39a`:

| Nhánh | Dòng | Ghi chú |
|---|---|---|
| Kỳ bắc qua điểm cấp vốn lại → `observations` null | 271–273 (`elif recapitalized:`; MDD ở dòng 273) | `_spans_recapitalization`, dòng 110–126 |
| Không có lợi suất hợp lệ, không bắc cầu → `observations` 0 | 275–277 (`elif not valid_returns:`; MDD ở dòng 277) | Chỉ một phiên cấp vốn lại (16/10 trong T12) đi vào nhánh này |
| Từ một điểm chỉ số trở xuống → số điểm đó | 288–290 (`if drawdown_observations <= 1:`; MDD ở dòng 289) | Không chạm được tại `0c6c39a`, xem 9.2.2 |
| Đếm điểm chỉ số | 137–164 `_drawdown_observations` | Có lợi suất hợp lệ thì ≥ 2 điểm |
| Tạo kết quả `_metric` | 129–130 | Không đổi |

Đối chiếu với `docs/tv3/ban-giao-t12.md`: mục "Kỳ" (dòng 42) và "L6 và R6 trên nền `22e50b8`" (dòng 124–126): "kỳ đi qua điểm cấp vốn lại giữ MDD observations null, còn kỳ không có lợi suất hợp lệ nhưng không bắc cầu qua recap giữ observations 0." Khớp các nhánh trên.

Đối chiếu ví dụ:
- "Kỳ bắc qua cấp vốn lại: MDD không tính được vì NAV đầu kỳ bằng 0" (13–19/10): `observations` null, nhánh 1. Khớp.
- "NAV bằng 0 sau khi rút hết" (13–15/10): MDD `ok` với 3 điểm. Kỳ không đi qua điểm cấp vốn lại (đợt nạp 16/10 nằm ngoài kỳ), không có `no_nav_baseline`. Không thuộc ba nhánh; ghi trong mục 10, ca 19.
- Nhánh 2 và nhánh 3: không có ví dụ. Chỉ có trong mô tả `getRisk`.

### 11.3 Kết quả tiêu chí

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | Ba script thoát 0; ví dụ getRisk ≥ 14; bỏ qua tối đa một ví dụ minh họa | `kiem_tra_mau.py` 0; `kiem_tra_rui_ro_t14.py` 0 (14 ví dụ, 1 minh họa bỏ qua tính lại, tỷ trọng vẫn tính lại); `tinh_lai_rui_ro_t03.py` 0. |
| 2 | Ba trường hợp concentration có ví dụ khớp và script kiểm | NAV 0: "NAV bằng 0 sau khi rút hết"; NAV dương chỉ tiền mặt: "Chỉ có tiền mặt"; có vị thế: "Đủ mẫu, chỉ số ok". Script kiểm giá trị, trạng thái, lý do và mã. |
| 3 | `largest_position_symbol` trong schema; 100% ví dụ có concentration; giá trị tính lại khớp | Có trong schema và ví dụ embed. 14/14 ví dụ có tỷ trọng. Mã khớp kịch bản (`check_against_fixture`, `check_minh_hoa`). |
| 4 | Quy tắc `missing_prices` trong mô tả; ví dụ nhất quán | Có trong mô tả. Script kiểm hợp (missing_prices khớp hợp tính lại) và data_status (khớp khi và chỉ khi danh sách không rỗng). Không có mâu thuẫn. |
| 5 | Ba nhánh MDD có nguồn (hàm, dòng, SHA) | Mục 11.2, `0c6c39a`. |
| 6 | Ghi chú "Giá đứng yên" có hai câu (i), (ii); số không đổi | Có. Số không đổi (diff chỉ thêm `largest_position_symbol` và câu ghi chú). |
| 7 | Bàn giao mục 6.3, 8, 9 cập nhật; không còn "chờ DO" cho 9.1–9.5 | Có. Mục 9.1 ghi "đã quyết" cho 9.1–9.5. Kiểm bằng `grep` (xem 11.5). |
| 8 | Tracker giống `ce72222`; diff chỉ trong `docs/hop-dong` và `docs/tv2` | Xem 11.5. |
| 9 | `git ls-remote` khớp SHA bàn giao | Xem 11.5. |

### 11.4 Điểm còn mở

Xem mục 9.2 (DO TV3 xác nhận 1–4; L2 hoãn; phạm vi TV1 wireframe). Không có điểm nào chặn IMP-3.

### 11.5 Git

Commit và push: xem phần bàn giao trong tin nhắn của phiên. Kiểm tra cuối: `git diff --stat ddd1b6aa52537968e96223243e9b6ff521599df2..HEAD`, `git diff --quiet ce72222 HEAD -- Ke_hoach_phan_cong/04_Theo_doi_tien_do.md`, `git ls-remote origin refs/heads/tv2/hop-dong-t14`.
