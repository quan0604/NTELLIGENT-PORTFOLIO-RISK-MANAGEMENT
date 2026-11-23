# Bàn giao T22-IMP-9 · Đồng bộ T23-IMP-4 / T24-IMP-4

**Task:** T22-IMP-9 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-8 | `98347534fd7af26d458463da5ac2b23168ecc811` · cây `1072ab39d44eeeab39c8a8151261afeada229c83` |
| Ứng viên nội dung IMP-9 | `2d5ea14d65cd6a91d505d3974ada27d51ae155bc` · cây `09c93597a978905c6d65594466902ccb14d3e12f` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 dùng để rà | `796f4dc6030fbd76c3b3c17d6ef6eb44003e14a0` (T23-IMP-4) — **chờ DO TV2 xác nhận** |
| T24 dùng để rà | `1117aa60f74bda3733d65076c94ecb87a343a25d` (T24-IMP-4) — **chờ DO TV3 xác nhận** |

## 1. Thay đổi đã rà (diff từ `afa70aa` / `52f90f0`)

| Nguồn | Thay đổi chính | Dòng bị ảnh hưởng |
| --- | --- | --- |
| T23-IMP-4 | `MoneyV2`/`VNDMoney`: VND 0 chữ số thập phân, USD 2; `null` khi thiếu FX. 78 ví dụ (thêm FX-1…FX-7, MIC/board VN, `updatePortfolio` khóa tiền cơ sở, `getAllocation · dimension exchange`, `getValuation · thiếu FX`, paper order đủ trường) | `MT-03-*`, `MT-04-*`, `MT-06-08`, `MT-08-*`, `MT-13-05`, `MT-17-01…04` |
| T24-IMP-4 | `fx6_paper.json` thêm `paper_order_lot`; thêm **bằng chứng demo-flow** `demo-flow-67-bf58294.txt` + `demo-flow-evidence.md` (67/67 PASS, SHA chạy `bf58294`, SHA-256 log `76b3469d…`) | F7-07, **F7-08 (đóng)** |

## 2. Ma trận và danh sách chờ

| Trạng thái | IMP-8 | IMP-9 |
| --- | --- | --- |
| `đã khớp` | 63 | **72** |
| `chờ` | 51 | **42** |
| `v1` / `sửa` | 28 / 3 | 28 / 3 |

Dòng đóng thêm ở IMP-9: `MT-04-13` (allocation theo sàn), `MT-08-05` (lỗi FX-4: `row/external_id/code`),
`MT-08-07` (`mode`), `MT-08-08` (`created/existing`), `MT-13-05` (FX-7), `MT-17-01…04` (`side/quantity`,
`status`, `fill_session/fill_price`, `reject_reason`). `MT-02-04` đã khớp từ IMP-6.

Danh sách 42 dòng chờ: [`kiem-tra/danh-sach-dong-cho.md`](kiem-tra/danh-sach-dong-cho.md) — khớp 1-1 với ma trận
(checker kiểm).

## 3. F7 cập nhật

| Mã | Trạng thái |
| --- | --- |
| F7-08 | **Đã đóng** — log `docs/tv3/v2/demo-flow-67-bf58294.txt`, SHA chạy `bf58294`, 67/67 PASS, SHA-256 `76b3469d…` |
| F7-04 | Giữ `file_size`, `failure_reason` (đã xác minh tiếp: schema `ReportJob` không có hai trường) |
| F7-07 | Giữ: FX-6 thêm `paper_order_lot` nhưng **vẫn thiếu `timezone`/`close_time`** |
| F7-03 | Cập nhật: ví dụ `getAllocation · dimension exchange` có, nhưng enum `dimension` vẫn chỉ `symbol/asset_type/sector` |
| F7-01/02/05/06/09/10 | Không đổi |

## 4. Fixture và kiểm

- `ca-v2-holdings-thieu-fx-dung.json`, `ca-v2-risk-thieu-du-lieu.json`, `ca-v2-holdings-so-du-0.json` lấy lại
  **nguyên response T23-IMP-4** (`796f4dc`); Holdings thiếu FX nay có `cash="0"` (VND 0 chữ số thập phân).
- `check_holdings_openapi.py` nhận `MoneyV2`/`VNDMoney` (USD 2dp **hoặc** VND 0dp) và `null` hợp lệ cho
  `MoneyOrNull`/`MoneyV2OrNull`.
- Ca hồi quy giữ nguyên: số dư thực `0.00` PASS; thiếu FX trả tổng `0.00` **FAIL 1 lỗi**.

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **54 mục PASS** |
| `check_holdings_openapi.py --openapi <796f4dc>` | 0 | **33 mục PASS** |
| 4 ca đúng | 0 | PASS |
| 3 ca sai | 1 | 1 / 4 / 1 lỗi |
| `git diff --check 9834753..2d5ea14` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 17 tệp kỹ thuật (SRS, wireframe, ma trận, 6 script/hướng dẫn, 8 tệp ca, danh sách dòng chờ).

## 5. Còn chờ

- DO TV2/TV3 xác nhận SHA T23-IMP-4 (`796f4dc`) và T24-IMP-4 (`1117aa6`).
- F7-01/02/03/04/05/06/07/09/10 (chi tiết trong ma trận mục 7).
- FX-0 đầy đủ chạy CI trên PR trước merge; T22-QAC-1 chờ bộ SHA.
