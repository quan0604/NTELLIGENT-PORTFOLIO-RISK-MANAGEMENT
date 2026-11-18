# Bàn giao T14 · API rủi ro, API và trang quản trị cơ bản

## 1. Nhánh và mốc

- Nhánh: `tv2/t14-api-rui-ro`, tạo từ `tv2/t11-api-phan-tich` @ `80dc6d138f3734dd003bc0df5e6ee0dcab4e949e`.
- Hợp nhất 1: merge commit `070c94e` — Risk Analytics Engine T15 @ `0c6c39a4d785ddad0637006c55bc7eabbc0005d9`.
- Hợp nhất 2: merge commit `5cb55b4` — hợp đồng T14 @ `2cfaf2617f4b83c321176a23b22676d31ccb0aa6`.
- Không xung đột ở cả hai lần hợp nhất. Không sửa nội dung của hai nhánh đó.
- SHA bàn giao (sau commit triển khai) không ghi trong tệp này vì tệp nằm trong chính commit đó; xem tin nhắn bàn giao.

## 2. Ánh xạ T15 sang T14 đã dùng

Nguồn chuẩn: `docs/hop-dong/openapi.yaml` (`getRisk`, `RiskAnalytics`, `CorrelationCell`), `docs/tv2/ban-giao-t14-hop-dong.md` mục 8, và `backend/app/analytics/risk.py` @ `0c6c39a`.

| T15 | T14 | Cách ánh xạ |
|---|---|---|
| `RiskMetrics.volatility`, `.sharpe`, `.max_drawdown` | `metrics.*` | Bảy trường; `unit = percent` nhân 100 rồi làm tròn `ROUND_HALF_UP` một lần, `unit = ratio` làm tròn trực tiếp. `as_of` và `period` của phản hồi lặp vào từng chỉ số. |
| `Concentration.largest_position`, `.cash_weight`, `.largest_position_symbol` | `concentration.*` | Số của engine, `unit = percent`. |
| `Concentration.by_symbol`, `.by_sector` | `concentration.by_symbol`, `.by_sector` | Mọi mã còn nắm (không cắt 20); ngành trống là `unclassified`. Sắp `value` giảm dần, hòa theo khóa tăng dần, `value` null xếp sau. NAV 0 hoặc không có vị thế: mảng rỗng dù engine giữ phần tử null. |
| `PearsonCell` | `correlation.matrix[i][j]` | `value` làm tròn 2 chữ số, `pair` hàng rồi cột, `observations`, `status`, `reason`, `missing_prices` của ô. |
| `symbols` | `correlation.symbols` | Chọn tối đa 20 mã: mã có giá theo giá trị thị trường giảm dần (hòa theo mã tăng dần), mã chưa định giá sau theo mã; `symbols` sắp tăng dần; `symbols_total` là tổng số mã còn nắm. |
| Không có | `missing_prices`, `missing_prices_total` | Hợp ba nguồn: định giá tại `as_of`, chỉ số (kỳ và phiên mốc), ô tương quan; bỏ trùng, sắp theo ngày rồi mã, giữ 200 phần tử, tổng đủ. |
| Không có | `price_source`, `is_simulated` | Theo các dòng giá thực sự dùng của kỳ, cùng quy tắc T11; không dùng giá nào thì `null` / `false`. |
| Không có | `data_status`, `data_reason` | `no_data` / `no_transactions` khi sổ chưa có giao dịch đến `as_of`; `missing_prices` khi danh sách khác rỗng; còn lại `ok`. `no_nav_baseline` của một kỳ không đổi `data_status`. |

Điểm vào service: `backend/app/services/risk.py::risk`. Đầu vào dựng bằng `performance_window` của T11 (đã tách từ `performance()` để dùng chung, không đổi hành vi); sau đó định giá tại `as_of`, phân bổ, rồi `calculate_risk_metrics`, `calculate_pearson`, `calculate_concentration`.

## 3. Quyết định kỹ thuật

- **Tái dùng T11.** `backend/app/services/analytics.py` chỉ thêm `PerformanceWindow`/`performance_window` và các bí danh công khai của hàm dùng chung (`sessions_through`, `symbols_of`, `asset_metadata`, `engine_prices`, `source_summary`, `limit_missing`, `engine_call`, `period_code`). Không chép logic chọn `as_of`, kỳ, đọc sổ hay đọc giá.
- **Ô tương quan và phiên mốc.** Engine cần giá phiên ngay trước kỳ để tính lợi suất đầu kỳ, nhưng hợp đồng định nghĩa thiếu giá của ô là "một phiên trong kỳ". Lớp API lọc `missing_prices` của ô theo `date >= period.start`; thiếu giá ở phiên mốc vẫn vào danh sách cấp phản hồi qua nguồn chỉ số. Nhờ vậy ô không báo thiếu giá của phiên mốc khi kho giá bắt đầu đúng phiên đầu kỳ (khớp 18/18 ví dụ về `observations` và `missing_prices`).
- **Sổ chưa có giao dịch.** `period.start` đặt bằng `as_of` như mô tả `getRisk`; các trường hợp khác dùng `start` của T11.
- **Thông điệp 422.** Route rủi ro dùng lại hàm kiểm của T11 nhưng đổi câu chữ cho khớp ví dụ hợp đồng T14 (`as_of phải có dạng YYYY-MM-DD.`, `as_of không được trước 2015-01-01.`, `Kỳ phải là 1M, 3M, 6M, YTD, 1Y hoặc ALL.`). Mã lỗi, trường và thứ tự kiểm không đổi.
- **API quản trị.** `GET /admin/users` và `GET /admin/audit-logs` dùng `require_admin` sẵn có. Tham số kiểm trong service để trả đúng `out_of_range` / `invalid_choice` / `invalid_format`. Sắp xếp `created_at` rồi `id` giảm dần (tài khoản), `occurred_at` rồi `id` giảm dần (nhật ký). `q` khớp không phân biệt hoa thường trong `email`/`display_name`, `%` và `_` là ký tự thường. Ngày của nhật ký lọc theo ngày UTC, hai đầu bao gồm. Không trả `password_hash`, mã phiên, `ip_address`, `details`.
- **Migration: không cần.** Bảng `audit_logs` đã có `ix_audit_logs_occurred_at` và `ix_audit_logs_actor_user_id` (migration `0001`), đúng hai truy vấn sắp xếp/lọc của nhật ký. Danh sách tài khoản chỉ đọc tối đa 100 dòng mỗi trang và không có truy vấn theo thời gian ngoài sắp xếp, nên không thêm chỉ mục cho `users.created_at`; thêm chỉ mục chỉ để đổi một phép sắp xếp trên bảng nhỏ là không cần thiết.
- **Frontend.** Trang mới `frontend/src/features/admin/` (AdminPage, admin.css, AdminPage.test). Liên kết và route nằm ở `App.tsx`; gọi API và kiểu dữ liệu ở `api/resources.ts`, `api/types.ts`. Không có nút ghi.

### Các dòng đã đổi trong `frontend/src/App.tsx`

1. Dòng 4: thêm `import { AdminNavLink, AdminPage } from "./features/admin/AdminPage";`.
2. Sau `const profileSelected`: thêm `const adminSelected = pathname === "/admin";`.
3. `const section = adminSelected ? "admin" : profileSelected ? "profile" : "portfolios";`.
4. Trong `<nav>`: thêm `<AdminNavLink role={auth.user.role} active={section === "admin"} onNavigate={() => navigate("/admin")} />`.
5. Trong vùng nội dung: thêm nhánh `adminSelected ? (<AdminPage />) : profileSelected ? ...`.

Không đổi chỗ khác trong `App.tsx`.

## 4. Kết quả kiểm

| Việc | Kết quả |
|---|---|
| `uv run --locked pytest` với `DATABASE_URL_TEST` (PostgreSQL 17, DB riêng `t14_impl6_4a3f616`) | **1009 passed**, 0 failed, 0 skipped, 21 cảnh báo, 293,44 s |
| Ba script hợp đồng | `kiem_tra_mau.py`: 24 thao tác, 148 ví dụ nhúng, 110 ví dụ trong `mau/`, **24 endpoint implemented**. `kiem_tra_rui_ro_t14.py`: thoát 0. `tinh_lai_rui_ro_t03.py`: thoát 0, mọi số khớp. |
| Số qua HTTP (ví dụ "Đủ mẫu, chỉ số ok") | Volatility **12.22**, Sharpe **5.16**, MDD **0.50**; ô AAA–AAA 1.00. |
| Ví dụ "Hệ số 0,80" | rho AAA–BBB **0.80**; MDD 25,00% ở ví dụ TWR 100 → 120 → 90. |
| Ví dụ getRisk 200 | **18/18 khớp toàn bộ** phản hồi runtime; chỉ thay `portfolio_id` bằng mã danh mục vừa tạo (T14-IMP-6). |
| Kiểm âm T14-IMP-6 | Đổi `max_drawdown.reason` của ví dụ "Hơn 20 mã nắm giữ" thành `insufficient_observations`: **1 failed** (đúng ca đó), 26 passed; khôi phục: **27 passed**. |
| Frontend | `npm run build` thoát 0; `npm test` **53 passed, 0 failed (8 tệp)** sau khi hợp nhất bản ghép T07/T10 (trước hợp nhất: 12 passed/3 tệp; bản ghép: 44 passed/6 tệp; 4 test mới của lớp vỏ). |
| `backend/app/analytics/**` so với `0c6c39a` | `git diff --stat` rỗng (giống từng byte). |

### 18 ví dụ getRisk 200

Mỗi ca dựng sổ bằng API thật và giá bằng SQL, rồi so toàn bộ phản hồi với ví dụ; trường duy nhất được thay là `portfolio_id` (bằng mã danh mục vừa tạo), có assert riêng. Số trường là số lá của JSON ví dụ.

| Ví dụ | Kịch bản dùng | Số trường so | Kết quả |
|---|---|---|---|
| Đủ mẫu, chỉ số ok | fixture `risk_sharpe_nonzero_mean_20` | 93 | khớp |
| Thiếu một giá làm data_status là missing_prices | fixture `risk_metrics_missing_gap_20_positive_variance` | 97 | khớp |
| Phương sai bằng 0 với đủ 20 quan sát | fixture `risk_metrics_missing_gap_20` | 97 | khớp |
| Cặp có 19 quan sát chưa đủ ngưỡng | fixture `pearson_missing_gap_19` | 145 | khớp |
| Cặp đứng yên đủ 20 quan sát, hệ số không xác định | fixture `pearson_missing_gap_20_stationary` | 145 | khớp |
| Hệ số 0,80 giữa hai mã | fixture `pearson_nonunit_correlation_20` + sổ giả định 1+1 | 137 | khớp |
| Danh mục chưa có giao dịch | fixture `portfolio_no_transactions` | 61 | khớp |
| Chỉ có tiền mặt | kịch bản tiền mặt (nạp 250) | 61 | khớp |
| MDD 25,00%: TWR 100 → 120 → 90 | kịch bản MDD 25 | 93 | khớp |
| Giá đứng yên kèm nạp và rút: TWR 0,00% | fixture `twr_flat_price` + giá DEMO 13/10 | 93 | khớp |
| NAV bằng 0 sau khi rút hết | fixture `period_boundary_recapitalization`, giá đến 15/10 | 61 | khớp |
| Hơn 20 mã nắm giữ: lấy 20 mã lớn nhất, symbols_total là 21 | kịch bản 21 mã | 4.701 | khớp |
| Kỳ bắc qua cấp vốn lại: MDD không tính được vì NAV đầu kỳ bằng 0 | fixture `period_boundary_recapitalization`, `as_of` tường minh 19/10 | 61 | khớp |
| as_of trước giao dịch đầu: sổ rỗng tại ngày chốt | fixture `portfolio_no_transactions`, `as_of` 12/10 | 61 | khớp |
| as_of bỏ trống: lấy phiên mới nhất có giá | fixture `twr_flat_price` + giá DEMO 13/10 | 93 | khớp |
| as_of 17/10 (thứ Bảy) lùi về phiên 16/10 | fixture `twr_flat_price` + giá DEMO 13/10 | 93 | khớp |
| Thiếu giá mã đang nắm tại as_of: giữ nguyên phiên 15/10 | fixture `missing_close` | 101 | khớp |
| Nhiều mã thuộc nhiều ngành | fixture `allocation_three_asset_types_missing_sector` + giá giả định | 223 | khớp |

## 5. Khác biệt với hợp đồng và điểm mở

1. **`period.start` của sáu ví dụ — đã sửa trong T14-IMP-6.** Runtime đúng, giữ nguyên. Năm ví dụ 1M dựng từ fixture T15 ghi `period.start = 2026-10-14` (kỳ 20 phiên do fixture đặt), trong khi hợp đồng dùng `Period` của T11 (lùi một tháng dương lịch rồi kẹp về ngày giao dịch đầu) nên runtime trả `2026-10-13`; ví dụ "Hơn 20 mã nắm giữ" ghi `2026-10-14` trong khi giao dịch đầu của kịch bản là `2026-11-12`. Sáu ví dụ đã được sửa để mọi trường `period.start` (cấp phản hồi, từng chỉ số, từng tỷ trọng, từng ô tương quan, `by_symbol`, `by_sector`) bằng giá trị runtime thật. Không đổi engine, `Period`, `AsOf` hay mã API.
2. **MDD của ví dụ "Hơn 20 mã nắm giữ" — đã sửa trong T14-IMP-6.** Ví dụ cũ ghi `insufficient_data` / `insufficient_observations` / 0; engine T15/T12 trả `no_data` / `no_nav_baseline` / 0 cho kỳ không có lợi suất hợp lệ và không bắc qua điểm cấp vốn lại, đúng nhánh "không có lợi suất hợp lệ" của mô tả getRisk. Ví dụ đã đổi sang `no_data` / `no_nav_baseline` / 0; Volatility và Sharpe của ví dụ giữ nguyên.
3. **`tham_so` của hai ví dụ cấp vốn lại — đã thêm trong T14-IMP-6.** Ví dụ "NAV bằng 0 sau khi rút hết" có `tham_so.as_of = 2026-10-15`, ví dụ "Kỳ bắc qua cấp vốn lại" có `tham_so.as_of = 2026-10-19`. Test lấy `as_of` từ chính `tham_so` của ví dụ, không viết cứng; nhờ vậy hai ví dụ tái hiện được mà không cần quy ước riêng trong test.
4. **Chưa chạy trình duyệt thật.** Trang quản trị mới kiểm bằng `renderToStaticMarkup` (SSR) và build; chưa bấm thử trên trình duyệt với API chạy thật. Ca đề xuất cho T14-QAC-3: mở `/admin` bằng tài khoản admin và tài khoản thường, kiểm 403, phân trang, lọc, và trạng thái giá.
5. **Không thêm endpoint đọc danh mục hay giao dịch cho admin**, đúng phạm vi.

## 6. Ca đề xuất cho T14-QAC-3

- Dựng DB PostgreSQL riêng, chạy `uv run --locked pytest` (toàn bộ) và ba script hợp đồng tại SHA bàn giao.
- HTTP: `getRisk` cho bốn trường hợp `as_of`, 422 `in_future`/`out_of_range`/`invalid_format`, 404 với người dùng khác, 401 khi chưa đăng nhập.
- Quản trị: 401/403/CSRF như mục 4; phân trang, `q`, `role`, `is_active`, bộ lọc nhật ký; tìm `password_hash`, mã phiên, `ip_address`, `details` trong thân phản hồi và đối chứng dương bằng `email`.
- Trình duyệt: admin thấy liên kết "Quản trị" và ba phần; tài khoản thường không thấy liên kết, vào thẳng `/admin` thấy thông báo không có quyền; bảng tài khoản, nhật ký và trạng thái đồng bộ tải được.

## 7. Hợp nhất bản ghép T07/T10

- Hợp nhất `tv1/t07-t10-ghep` @ `6329d612d65153dccf13546cd061bd5cf75e9bd8` vào `tv2/t14-api-rui-ro` bằng merge commit `6f28bc1900a082c6a2e751e2d4e8d6333caf33da` (hai cha `6ddcad48a9f3cc6a5fe6813fc35c301e8114f8a6` và `6329d61`).
- Chỉ ba tệp xung đột; 16 tệp còn lại của T07/T10 và `docs/tv1/ban-giao-t10.md` vào nguyên trạng từ `6329d61`.

| Tệp | Hunk | Cách giải |
|---|---|---|
| `frontend/src/App.tsx` | Khối import | Giữ cả hai: `AdminNavLink, AdminPage` (T14) và `DashboardPage` (T07/T10). |
| `frontend/src/App.tsx` | Khối biến tuyến | Giữ `adminSelected` của T14; giữ regex `/dashboard` và `dashboardSelected` của T07/T10; `section` hợp nhất thành `adminSelected ? "admin" : profileSelected ? "profile" : "portfolios"`. |
| `frontend/src/App.tsx` | Nhánh nội dung | Thứ tự: quản trị (T14) → hồ sơ → dashboard (T07/T10) → danh mục. Thêm chốt `auth.user.role === "admin"` và `AdminForbidden` cho tài khoản thường để trang `/admin` hiện đúng thông báo không có quyền ngay ở lớp vỏ (không đổi nội dung trang quản trị, tránh một lời gọi API chắc chắn 403). |
| `frontend/src/api/resources.ts` | Khối import | Gộp `apiRequestWithMetadata` (T07/T10) với các kiểu quản trị (T14); không trùng tên. |
| `frontend/src/api/resources.ts` | Cuối tệp | Giữ cả hai khối: hàm quản trị/giá của T14 trước, hàm assets/giao dịch/nắm giữ của T07/T10 sau; thêm dấu đóng ngoặc cho mỗi khối. |
| `frontend/src/api/types.ts` | Cuối tệp | Giữ cả hai khối: kiểu quản trị/giá của T14, rồi `Asset`/`Transaction*`/`Position`/`Holdings` của T07/T10; không trùng tên. |

Không có biến, hàm hay kiểu nào trùng tên giữa hai bên nên không phải đổi tên. Không sửa `frontend/src/features/admin/**`, không đổi hành vi giao dịch/dashboard.

### Kiểm thử lớp vỏ sau hợp nhất

Tệp mới `frontend/src/App.shell.test.tsx` (4 ca, SSR + `useAuth` giả): vai trò admin có mục "Quản trị" cùng "Danh mục"/"Hồ sơ rủi ro", `/admin` hiện trang quản trị, `/portfolios` và `/portfolios/:id/dashboard` vẫn hiện nội dung của T07/T10; vai trò thường không có mục "Quản trị" và `/admin` hiện "Không có quyền truy cập". Kiểm âm: bỏ tạm `<AdminNavLink />` khỏi `App.tsx` thì 2/4 ca fail (đúng các ca admin), khôi phục thì 4/4 pass.

| Mốc | Tệp test | Số test |
|---|---|---|
| `6ddcad4` (T14 trước hợp nhất) | 3 | 12 |
| `6329d61` (bản ghép T07/T10) | 6 | 44 |
| Sau hợp nhất `6f28bc1` | 8 | **53** |

Không test nào bị mất: `client.test.ts` của T14 (4 test) nằm trong 5 test của T07/T10, `health.test.ts` giống nhau (3); hợp là 5 + 3 + 5 (quản trị) + 36 (giao dịch/dashboard) + 4 (lớp vỏ) = 53. `npm run build` thoát 0. Backend không đổi: **1009 passed**, 0 failed, 0 skipped; ba script hợp đồng thoát 0.
