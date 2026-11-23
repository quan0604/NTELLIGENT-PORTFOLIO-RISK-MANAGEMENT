# Bàn giao T22-IMP-8 · MT-19-05 theo `ReportJob.file_sha256`, khép F7-04

**Task:** T22-IMP-8 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-7 | `04ed55f904bfc8089211516fbf2d07a7377af06b` · cây `0dec7b658500d5576217b290a434385d5fa33bb8` |
| Ứng viên nội dung IMP-8 | `263ed1f4f9db36939ef942c40cea66cf036561db` · cây `b702239c6c79acaba40c909e7bb774911891a3f8` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 tham chiếu | `afa70aabdd80c3c0b4309c508d3b8e14a5274a75` — **chưa có xác nhận chính thức của DO TV2** |
| T24 tham chiếu | `52f90f02b0f536a9b25aac1990217f2888685570` — **chưa có xác nhận chính thức của DO TV3** |

## 1. MT-19-05 và F7-04

Kiểm trực tiếp `openapi.yaml` tại `afa70aa`:

- `ReportJob` **có** `file_sha256` với `type: [string, 'null']` (tùy chọn, không nằm trong `required`);
  ví dụ `getReport`/`createReport` cùng SHA trả `"file_sha256": null`.
- `ReportJob.status` enum là `queued/running/done/failed` — ma trận cũ ghi `ready`, đã sửa thành `done`.
- `ReportJob` **không có** `file_size` và `failure_reason`.

Đã cập nhật:

| Dòng | Trước | Sau |
| --- | --- | --- |
| MT-19-05 | `khớp sơ bộ` — “schema chưa khai báo” | **`đã khớp`** — `T23 afa70aa · ReportJob.file_sha256 (string hoặc null, tùy chọn; ví dụ null)`; hiển thị “rút gọn `3f9a…`; null khi chưa có tệp” |
| MT-19-04 | hiển thị `queued/running/ready/failed` | `queued/running/done/failed` |
| F7-04 | gồm cả `file_sha256` | **chỉ còn** `file_size`, `failure_reason` (DO TV2) |

## 2. Số dòng và đối chiếu danh sách chờ

| Trạng thái | Số dòng |
| --- | --- |
| `đã khớp` | **63** |
| `khớp sơ bộ` | **0** |
| `chờ` | **51** |
| `v1` / `sửa` | 28 / 3 |
| Tổng | **145** |

- Đối chiếu dùng **SHA tham chiếu `afa70aa`** (chưa chốt chính thức).
- `kiem-tra/danh-sach-dong-cho.md` đã sinh lại: **51 dòng**, khớp 1-1 với ma trận.
- Checker thêm kiểm: tập ID trong danh sách chờ **phải bằng** tập dòng `chờ` của ma trận — 54 mục PASS.

## 3. Chờ SHA bàn giao chính thức

Chưa có SHA T23/T24 do DO xác nhận, nên chưa so diff `afa70aa..<SHA chốt>` và `52f90f0..<SHA chốt>`.
Khi có:

1. So diff hai chiều, rà các dòng bị ảnh hưởng (ưu tiên định dạng VND, mẫu FX, leaderboard, giờ/múi giờ FX-6).
2. Cập nhật nguồn các dòng đã xác minh; dòng còn chờ ghi ID, bằng chứng thiếu, ảnh hưởng UI, DO.
3. Nếu response gốc đổi, cập nhật fixture từ đúng SHA và kiểm với OpenAPI cùng SHA.

## 4. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **54 mục PASS, 0 lỗi** (thêm kiểm danh sách chờ ↔ ma trận) |
| `check_holdings_openapi.py --openapi <afa70aa>` | 0 | **33 mục PASS** |
| 4 ca đúng (holdings thiếu FX, risk `no_data`, số dư 0, risk v1) | 0 | PASS |
| 3 ca sai (tổng `0.00`, null/status ok, thiếu reason) | 1 | 1 / 4 / 1 lỗi |
| `git diff --check 04ed55f..263ed1f` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 17 tệp kỹ thuật (SRS, wireframe, ma trận, 6 script/hướng dẫn, 8 tệp ca, danh sách dòng chờ),
không gồm `ban-giao-*.md` và chính manifest.

## 5. Còn chờ

- Xác nhận chính thức SHA T23-IMP-3 (`afa70aa`) và T24-IMP-3 (`52f90f0`).
- F7-01/02/03/05/06/07/08/09/10 (trong ma trận mục 7): `Position.exchange`, `settlement_date`, allocation theo
  sàn/tiền, `AiSummary.output`, `AiNews.summary`, FX-6 giờ/múi giờ, log demo-flow T24, FX-8 (T34/V5),
  `base_currency_locked` runtime.
- FX-0 đầy đủ chạy CI trên PR trước merge; T22-QAC-1 chờ bộ SHA.
