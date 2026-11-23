# Bàn giao T22-IMP-7 · Khép điểm chờ, bảng 51 dòng chờ và bộ bằng chứng

**Task:** T22-IMP-7 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-6 (giữ nguyên phần kỹ thuật đã kiểm) | `53fc811966a0d46e532f2d18eb6e0d49aa137bce` · cây `9ce888d420d5f7cf05f7c6b83651efc25cc8ec67` |
| Ứng viên nội dung IMP-7 | xem `git log` — commit kế tiếp sau IMP-6; cây Git ghi ở mục 6 |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 đang dùng | `afa70aabdd80c3c0b4309c508d3b8e14a5274a75` — **chờ DO TV2 xác nhận** |
| T24 đang dùng | `52f90f02b0f536a9b25aac1990217f2888685570` — **chờ DO TV3 xác nhận** |

## 1. Rà 75 dòng chờ

Đã rà từng dòng theo OpenAPI/ví dụ/fixture của hai SHA trên. Kết quả:

| Trạng thái | Trước IMP-7 | Sau IMP-7 |
| --- | --- | --- |
| `đã khớp` | 39 | **62** |
| `khớp sơ bộ` | 0 | **1** (MT-19-05) |
| `chờ` | 75 | **51** |
| `v1` / `sửa` | 28 / 3 | 28 / 3 |

24 dòng chốt thêm nhờ T23-IMP-3: ví dụ **VND** (`createPortfolio` VND, `getValuation`/`getHoldings` đa tiền tệ),
ví dụ **FX** (`listFxRates`, `listFeeSchedules` với `buy_fee_rate/sell_fee_rate/min_fee/sell_tax_rate`),
position (`currency`, `fx_rate`, `market_value_base`, `unrealized_*_gain_base`), `AiUsage`, `ImportTemplate`,
`Benchmark`, `AlertRule` (kind/threshold/channels), `Notification` (`read_at`), `ReportJob` (kỳ/định dạng/trạng thái).
Leaderboard đã khớp từ IMP-6.

**Bảng 51 dòng còn chờ:** [`kiem-tra/danh-sach-dong-cho.md`](kiem-tra/danh-sach-dong-cho.md) — mỗi dòng ghi
ID, màn hình, operation, JSON path, kiểu/đơn vị/nullable, nguồn cần, ảnh hưởng UI, DO và điều kiện chặn.

## 2. Ưu tiên FX-6 và các điểm T23 còn mở

| Mã | Nội dung | DO |
| --- | --- | --- |
| F7-07 | T24 FX-6 vẫn **thiếu `timezone`/`close_time`**; 8 dòng lệnh/nhóm giấy còn chờ quy tắc “sau giờ đóng cửa” | TV3 |
| F7-01 | `Position` không có `exchange` → cột **Sàn** ở chi tiết danh mục chưa có nguồn | TV2 |
| F7-03 | `dimension` allocation chỉ có `symbol/asset_type/sector` → chưa có tab theo **sàn** và **tiền** | TV2 |
| F7-02 | `Position` không có `settlement_date` (T+2) | TV2 |
| F7-04 | `ReportJob` thiếu `file_sha256` (chỉ có trong ví dụ), `file_size`, `failure_reason` | TV2 |
| F7-05 | `AiSummary.output` ví dụ chỉ có `headline`; chưa có `statements/facts/data_gaps` | TV2 · TV3 |
| F7-06 | `AiNews.items[]` không có `summary` | TV2 |
| F7-08 | **Bằng chứng demo-flow T24 chưa có tệp log** (README ghi 67/67 trên stack `t24imp3`, candidate `e0dfe2d`) | TV3 |
| F7-09 | FX-8 thuộc T34/V5 | TV3 |
| F7-10 | `base_currency_locked` mới ở hợp đồng, runtime v1 chưa chặn | TV2 |

## 3. Đối chiếu response gốc

- `ca-v2-holdings-thieu-fx-dung.json` và `ca-v2-risk-thieu-du-lieu.json` vẫn giữ **nguyên response**
  T23-IMP-3 (`afa70aa`); response không đổi so với IMP-6 nên fixture giữ nguyên.
- `check_holdings_openapi.py` trên OpenAPI cùng SHA: **33 mục PASS**.
- `check_t22.py` trên hai fixture: **PASS**; ca số dư thực `0.00` PASS; ca thiếu FX trả tổng `0.00` **FAIL 1 lỗi**.

## 4. SHA xác nhận

Hai SHA `afa70aa` (T23-IMP-3) và `52f90f0` (T24-IMP-3) **chưa có xác nhận chính thức** của DO TV2/TV3 tại thời
điểm bàn giao. Vì vậy:

- Giữ **mốc IMP-6** cho phần kỹ thuật đã kiểm (OpenAPI validation, fixture gốc, checker).
- Các dòng mới chốt ở IMP-7 ghi nguồn `T23 afa70aa`; khi có SHA chốt, so diff `afa70aa..<SHA chốt>` và cập nhật
  các dòng bị ảnh hưởng.
- Không đổi trạng thái `đã khớp` nào sang `chờ` trừ MT-19-05 (schema `ReportJob` thiếu trường → `khớp sơ bộ`).

## 5. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **53 mục PASS, 0 lỗi** |
| `check_holdings_openapi.py --openapi <afa70aa>` | 0 | **33 mục PASS** |
| 4 ca đúng (holdings thiếu FX, risk no_data, số dư 0, risk v1) | 0 | PASS |
| 3 ca sai (tổng 0.00, null/status ok, thiếu reason) | 1 | 1 / 4 / 1 lỗi |
| `git diff --check 53fc811..<ứng viên>` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 17 tệp kỹ thuật (SRS, wireframe, ma trận, 6 script/hướng dẫn, 8 tệp ca, danh sách dòng chờ),
không gồm `ban-giao-*.md` và chính manifest.

## 6. Bàn giao

- Nhánh `tv1/t22-luong-wireframe-v2`, nền IMP-6 `53fc811…`; SHA/cây của ứng viên lấy bằng
  `git log -1 --format='%H %T'` sau commit bàn giao (chưa push).
- DO TV1 rà SHA + bằng chứng; FX-0 đầy đủ chạy CI trên PR trước merge; sau đó Leader giao TV3 T22-QAC-1.
