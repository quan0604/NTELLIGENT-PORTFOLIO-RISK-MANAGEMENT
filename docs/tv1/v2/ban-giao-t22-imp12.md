# Bàn giao T22-IMP-12 · Đồng bộ cutoff FX-6 và bộ SHA nghiệm thu V1

**Task:** T22-IMP-12 (IPRM v2, đợt 1) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-10 | `92a3218776955553d184f27285340451e28d38f9` · cây `01c80de84bb60f08878fa6b2b095dfdf13b72c16` |
| Ứng viên nội dung IMP-12 | commit kế tiếp sau IMP-10 (xem `git log`); cây Git ghi trong báo cáo gửi DO |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt` |
| T23 nền | `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201` · cây `bf4adc90007561a8cac1d573559b9f0d20ba1cec` (đã PASS T23-01) |
| Bản vá T23-IMP-7 | `T23-IMP-7-contract.patch`, SHA-256 `fb28a950adc54ea0680f8dfcd0a0e6390b5f5df46e0a079580d551c2f0fd1d2` — **chưa có SHA đóng băng** |
| T24 | `86d91ded1c52284bed045ec0f67e831124d7627a` · cây `04d9a4948f7673713cb72555c98cb54dfc01ad2f` |

## 1. Đồng bộ cutoff FX-6

- **SRS mục UC-V2-06:** `createPaperOrder` ghi `order_time` do **máy chủ** tạo khi chấp nhận lệnh (ISO 8601 có
  offset), `order_date` là ngày địa phương; `timezone`/`close_time` lấy từ lịch sàn (XSTC mô phỏng:
  `Asia/Ho_Chi_Minh`, `14:45`); `cutoff_rule` = `current_session`/`next_session`. Hợp đồng **planned T32**,
  runtime v1 chưa có lệnh giấy.
- **Wireframe SCR-V2-17:** hiện giờ chấp nhận, múi giờ, cutoff và nhãn trước/sau cutoff.
- **Ma trận:** thêm `MT-17-06` (`order_time`), `MT-17-07` (`timezone`·`close_time`), `MT-17-08` (`cutoff_rule`);
  `MT-17-03/04` giữ nguồn fill/reject và dẫn chiếu cutoff.
- **Ba ca 03/11/2026 (XSTC, `Asia/Ho_Chi_Minh`, cutoff 14:45):** 14:44 → phiên 03/11 giá **10100**
  (`current_session`); 14:45 và 14:46 → phiên 04/11 giá **10200** (`next_session`). Khớp `boundary_cases` của
  T24 `86d91de` và ví dụ `createPaperOrder` trong bản vá T23-IMP-7.

## 2. Ma trận theo nguồn

- Gắn căn cứ T24 `86d91de` cho **10 dòng**: `MT-05-06/07` (FX-5), `MT-08-02/03/06` (FX-4), `MT-16-01…04` và
  `MT-17-05` (FX-6).
- Rà theo bản vá T23-IMP-7: `MT-01-04` (`kind=real/paper`, mặc định `real` chỉ cho dữ liệu v1 thiếu trường);
  `MT-11-01` (`symbol`·`name`), `MT-11-02` (`exchange`·`asset_type`·`sector` nullable), `MT-11-03`
  (`close`·`change_pct`, map `price→close`, `change_percent→change_pct`).
- `MT-04-13/14` (Sàn/Tiền) giữ **planned v2**, ẩn ở runtime v1; vẫn `chờ` F7-03.
- **Bốn điểm cần Leader chốt** (ma trận mục 10): `MT-06-04` (định danh tài sản khi trùng mã nhiều sàn),
  `MT-06-09` (`fx_exchange`: tên trường, chiều tỷ giá, phí), `MT-06-10` (`shortfall`/`currency`),
  `MT-09-01` (`file_name`/`created_at` lịch sử nhập).

**Số dòng:** 148 dòng — `đã khớp` **71**, `khớp sơ bộ` **0**, `chờ` **46**, `v1` 28, `sửa` 3. Danh sách 46 dòng
chờ khớp từng ID với ma trận.

## 3. Tái kiểm T23-02 và T23-04

- **T23-02 (Allocation tham số)** — tái kiểm độc lập trên ứng viên T23-IMP-7:
  - Bộ chuẩn: **PASS**, exit 0 (enum query `symbol/asset_type/sector/exchange/currency`, cả hai ví dụ có
    `tham_so.dimension` khớp response).
  - Ca âm: `tham_so={}` → exit 1; `dimension` lệch query/response → exit 1; `dimension` ngoài enum → exit 1.
  - Chi tiết: [`kiem-tra/t23-02-tv1-retest.md`](kiem-tra/t23-02-tv1-retest.md).
- **T23-04: BLOCKED** — chưa có SHA đóng băng T23-IMP-7, chưa có run CI/FX-0 đúng head; cần ủy quyền
  push/PR để lấy run. Ghi BLOCKED theo phiếu.

## 4. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **57 mục PASS, 0 lỗi** |
| `check_holdings_openapi.py --openapi <cacef6d>` | 0 | **33 mục PASS** |
| 4 ca đúng (Holdings thiếu FX, Risk `no_data`, số dư 0, risk v1) | 0 | PASS |
| 3 ca sai (tổng `0.00`, null/status ok, thiếu reason) | 1 | 1 / 4 / 1 lỗi |
| `check_t23_allocation.py` (chuẩn + 3 ca âm) | 0 / 1 | PASS + 3 FAIL đúng |
| `git diff --check 92a3218..<ứng viên>` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

## 5. Bộ SHA và bàn giao TV3

- T22 ứng viên: commit/tree lấy bằng `git log -1 --format='%H %T'` sau commit bàn giao (chưa push).
- Đầu vào: T23 `5b8a9ec` (+ bản vá IMP-7 chưa SHA), T24 `86d91de`; hồ sơ TV1 21, TV2 29/30, TV3 30/31.
- Manifest: các tệp kỹ thuật T22, không gồm `ban-giao-*.md` và chính manifest.
- **T22-QAC-1** chỉ mở khi DO TV1 rà xong và T23-IMP-7 có SHA/tree + CI/FX-0 đúng head.

## 6. Còn chờ

- SHA đóng băng T23-IMP-7 + run CI/FX-0 (T23-04 BLOCKED).
- Leader chốt bốn điểm mục 10; F7-01/02/03/04/05/06/09/10 giữ nguyên.
- Push/PR theo ủy quyền; FX-0 đầy đủ trên CI trước merge.
