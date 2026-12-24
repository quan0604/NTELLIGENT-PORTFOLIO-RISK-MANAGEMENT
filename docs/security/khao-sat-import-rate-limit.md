# Khảo sát full-stack giới hạn import (`imports_by_ip` vs `IMPORT_RATE_LIMIT`) — SEC-02 Task 3

- **SHA ứng viên đo:** `a2083df7287a390d4ec575d725fe9c9057164396`
- **Môi trường đo:** Stack staging cô lập `sec02-t3-survey` (`compose.yaml` + `compose.v3.yaml` + override subnet riêng `10.225.17..19.0/24`, cổng HTTPS `127.0.0.1:19722`, `IPRM_FEED_MODE=simulated`), không chạm các stack QA/staging hiện hữu. Đã dọn stack/volume/image tạm sau đo; công cụ đo và JSON thô giữ trong workspace scratch ngoài Git.
- **Trạng thái chính sách:** **ĐÃ CHỐT GIỮ BASELINE (`30r/m, burst=30`)** theo quyết định của Chủ dự án (không sửa `deploy/nginx/default.conf.template`).

## 1. Tiêu chí được Decision Owner duyệt

1. **Số user chung 1 IP:** Khảo sát mốc `1`, `3`, `5` user (`3` user làm chuẩn nghiệm thu).
2. **Tốc độ & burst kỳ vọng:** Thao tác bình thường ~`2–4` lượt/phút/user; biên thử quota `20` lượt/10 phút/user (`IMPORT_RATE_LIMIT`) và burst `42–60` request.
3. **Kích thước file thử:** CSV nhỏ (`141 B`) và CSV lớn sát trần hợp lệ (`1.876.588 B` ≈ `1.79 MiB`, `4.500` dòng < `MAX_ROWS=5000`, < `MAX_FILE_BYTES=2 MiB`).
4. **Tỷ lệ chặn hợp lệ chấp nhận được:** `0%` `429` từ Nginx khi các user chung IP thao tác bình thường chưa chạm quota ứng dụng; chặn `429` từ biên khi flood vượt ngưỡng IP.
5. **Trần tài nguyên & độ trễ:** Không OOM/kill dưới `limits` của `compose.yaml` (`edge`: `0.25 CPU / 64 MiB`, `backend`: `1.50 CPU / 1024 MiB`, `postgres`: `0.50 CPU / 256 MiB`); mục tiêu độ trễ P95 `< 500 ms` (file nhỏ), `< 5 s` (file lớn).

## 2. Kết quả đo full-stack theo từng phương án

Phân biệt 2 tầng `429`:
- **`429_edge` (Nginx `@rate_limited`):** `Retry-After: 5`, thông điệp `"Quá nhiều yêu cầu. Thử lại sau."`
- **`429_app` (FastAPI `imports.py`):** `Retry-After` theo cửa sổ trượt 10 phút (`558` s trong lần đo), thông điệp `"Bạn tải lên quá nhiều tệp nhập. Thử lại sau."`

| Kịch bản | Baseline (`30r/m, burst=30`) | Phương án A (`60r/m, burst=45`) | Phương án B (`15r/m, burst=25`) |
|---|---|---|---|
| **A: 1 user, 21 lượt tuần tự (141 B)** | `20×202`, `1×429_app` (`Retry-After: 558`), `0×429_edge` · 44.35 s · P95 `2.16 s` | `20×202`, `1×429_app` (`558`), `0×429_edge` · 44.78 s · P95 `2.29 s` | `20×202`, `1×429_app` (`558`), `0×429_edge` · 44.68 s · P95 `2.20 s` |
| **B1: 3 user chung IP, bình thường (15×141 B)** | `15×202`, `0×429_edge` · P95 `2.20 s` | `15×202`, `0×429_edge` · P95 `2.27 s` | `15×202`, `0×429_edge` · P95 `2.30 s` |
| **B2: 3 user chung IP, đồng thời (3×1.88 MB)** | `3×202`, `0×429_edge` · P50 `2.97 s`, P95 `3.05 s` | `3×202`, `0×429_edge` · P50 `3.97 s`, P95 `3.98 s` | `3×202`, `0×429_edge` · P50 `8.64 s`, P95 `8.78 s` |
| **C: 3 user chung IP, burst đồng thời 42 lượt (141 B)** | `35×202`, **`7×429_edge`** (`Retry-After: 5`, **16.7% chặn sớm**) · 10.75 s · P95 `2.42 s` | **`42×202`, `0×429_edge`** (**0% chặn sớm**) · 13.99 s · P95 `4.36 s` | `28×202`, **`14×429_edge`** (`Retry-After: 5`, **33.3% chặn sớm**) · 11.47 s · P95 `2.78 s` |
| **D: 5 user chung IP, đồng thời 30 lượt (141 B)** | `30×202`, `0×429_edge` · 7.44 s · P95 `2.60 s` | `30×202`, `0×429_edge` · 7.16 s · P95 `2.58 s` | `27×202`, **`3×429_edge`** (`Retry-After: 5`, **10.0% chặn sớm**) · 6.62 s · P95 `2.30 s` |
| **E: Flood 1 IP, 60 lượt đồng thời (5 user × 12, 141 B)** | `34×202`, **`26×429_edge`** (`Retry-After: 5`, chặn **43.3%**) · 9.38 s · P95 `2.68 s` | `53×202`, **`7×429_edge`** (`Retry-After: 5`, chặn **11.7%**) · 9.10 s · P95 `2.47 s` | `27×202`, **`33×429_edge`** (`Retry-After: 5`, chặn **55.0%**) · 9.21 s · P95 `2.70 s` |

## 3. Tài nguyên hệ thống quan sát (`docker stats`)

| Phương án | `edge` max CPU / Mem | `backend` max CPU / Mem | `postgres` max CPU / Mem | Ghi chú |
|---|---|---|---|---|
| **Baseline (`30r/m, b=30`)** | `11.09%` / `20.38 MiB` | `146.73%` / `442.2 MiB` | `27.95%` / `106.5 MiB` | Không OOM; mọi container nằm trong giới hạn Compose (`edge 64M`, `backend 1024M`, `postgres 256M`). |
| **Phương án A (`60r/m, b=45`)** | `9.71%` / `20.36 MiB` | `125.39%` / `481.8 MiB` | `23.83%` / `114.1 MiB` | Không OOM; giữ nguyên khoảng an toàn RAM/CPU trên cả 3 container. |
| **Phương án B (`15r/m, b=25`)** | `6.05%` / `21.03 MiB` | `150.92%` / `541.1 MiB` | `29.36%` / `137.4 MiB` | `backend` chạm trần `150%` (1.50 CPU) ở B2; P95 file 1.88 MB lên `8.78 s` (> ngưỡng `5 s`). |

_Lưu ý về độ trễ file nhỏ:_ trên đường đo loopback Windows Docker Desktop bằng `urllib` không tái sử dụng kết nối TLS (mỗi request bắt tay TLS mới), P95 của file nhỏ `141 B` ở cả 3 phương án đều quanh `2.16–2.78 s` (vượt mục tiêu `< 500 ms` chủ yếu do chi phí TLS handshake + giao dịch DB từng request trong môi trường dev Windows). Không dùng số đo này để kết luận P95 `< 500 ms` đạt trên staging Linux nếu chưa đo lại bằng kết nối keep-alive trên staging mục tiêu.

## 4. Đánh đổi để Chủ dự án lựa chọn

1. **Giữ Baseline (`30r/m, burst=30`):**
   - **Ưu:** Cân bằng; 0% false-429 ở tải bình thường (1–3 user) và ở mức 30 lượt đồng thời (5 user), chặn được 43.3% khi flood 60 lượt trong ~9 s; không cần sửa code/config hay chốt lại SHA sản phẩm mới cho riêng thay đổi này.
   - **Nhược:** Nếu 3 user chung 1 IP cùng burst hết phần quota còn lại (42 lượt đồng thời ở ca C), biên Nginx cắt 7/42 lượt (`16.7%`) bằng `Retry-After: 5`.
2. **Đổi sang Phương án A (`60r/m, burst=45`):**
   - **Ưu:** 0% false-429 ngay cả khi 3 user chung IP burst 42 lượt đồng thời (ca C); vẫn giữ `< api_by_ip (120r/m)` và `burst >= 25`, tài nguyên đo được vẫn dưới trần Compose.
   - **Nhược:** Chịu lọt tới 53/60 request ở ca flood ~9 s trước khi Nginx bắt đầu cắt (chỉ chặn 11.7% ở mốc 60), làm tăng lượng request đi tới `backend`/`postgres` khi bị flood một IP. Cần sửa `deploy/nginx/default.conf.template`, kiểm lại S06/S07/S19/S20 và chốt SHA mới.
3. **Không khuyến nghị Phương án B (`15r/m, burst=25`):**
   - Chặn sớm `10%` ở mức 30 lượt (5 user) và `33.3%` ở mức 42 lượt (3 user), trong khi file lớn đồng thời chạm ngưỡng P95 `8.78 s`.

**Quyết định của Decision Owner:** **Giữ Baseline (`30r/m, burst=30`)** — cân bằng tốt nhất giữa chống flood (`43.3%` bị chặn ở mức 60 request/9s) và `0%` false-429 ở tải bình thường (1–3 user) cũng như 5 user × 6 lượt; không cần thay đổi cấu hình Nginx hay tạo SHA sản phẩm mới cho Task 3.
