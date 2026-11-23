# Bàn giao T22-IMP-13 · Khôi phục 20 dòng F12-01

**Task:** T22-IMP-13 (IPRM v2) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-12 | `7cb36678ef94cd73b98d4706aea11f3199171f41` · cây `bba408134b9a4d78780032094bd650b76b628452` |
| Ứng viên nội dung IMP-13 | `ab36cdc6d5ec6846b887f41cbad676a146066b3b` · cây `29563f9899e69ffc92397f6a29efa0fcc45c4083` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 nền | `5b8a9ec683cc1ecda3b6d224071d90f5eecf2201` (bản vá T23-IMP-7 chưa có SHA) |
| T24 FX-6 | `86d91ded1c52284bed045ec0f67e831124d7627a` |

## 1. Bảng đối chiếu 20/20 mã F12-01

Đủ căn cứ trong T23 `5b8a9ec` (schema + ví dụ), nên **cả 20 dòng trở lại `đã khớp`**:

| ID | JSON path | Nguồn (SHA/schema) | Trạng thái |
| --- | --- | --- | --- |
| MT-01-03 | `items[].base_currency` | T23 5b8a9ec · Portfolio.base_currency (listPortfolios/createPortfolio) | đã khớp |
| MT-03-07 | `positions[].exchange` | T23 5b8a9ec · Position.exchange | đã khớp |
| MT-03-18 | `settlement_date` (T+2) | T23 5b8a9ec · Position.settlement_date (T+2) | đã khớp |
| MT-09-02 | `items[].status` | T23 5b8a9ec · ImportBatch.status (listImports) | đã khớp |
| MT-09-03 | `items[].rows_ok` · `.rows_error` | T23 5b8a9ec · ImportBatch.rows_ok/rows_error | đã khớp |
| MT-10-01 | `items[].id` · `.name` | T23 5b8a9ec · Watchlist.id/name | đã khớp |
| MT-11-04 | `page` · `page_size` · `total` | T23 5b8a9ec · Screener.page/page_size/total | đã khớp |
| MT-15-01 | `unread_count` | T23 5b8a9ec · NotificationList.unread_count | đã khớp |
| MT-19-03 | `include_ai_summary` | T23 5b8a9ec · createReport.include_ai_summary | đã khớp |
| MT-19-06 | `file_size` | T23 5b8a9ec · ReportJob.file_size | đã khớp |
| MT-19-07 | `failure_reason` | T23 5b8a9ec · ReportJob.failure_reason | đã khớp |
| MT-20-01 | `headline` | T23 5b8a9ec · AiSummaryOutput.headline | đã khớp |
| MT-20-02 | `statements[].text` | T23 5b8a9ec · AiSummaryOutput.statements[].text | đã khớp |
| MT-20-03 | `statements[].fact_ids[]` | T23 5b8a9ec · AiSummaryOutput.statements[].fact_ids | đã khớp |
| MT-20-04 | `facts[].id` · `.value` · `.unit` · `.source` · `.as_of` | T23 5b8a9ec · AiSummaryOutput.facts[].id/value/unit/source/as_of | đã khớp |
| MT-20-05 | `data_gaps[].text` | T23 5b8a9ec · AiSummaryOutput.data_gaps[].text | đã khớp |
| MT-20-07 | `cached` | T23 5b8a9ec · AiSummary.cached | đã khớp |
| MT-20-09 | `is_simulated` | T23 5b8a9ec · AiSummary.is_simulated | đã khớp |
| MT-20-11 | `rating` · `reason` | T23 5b8a9ec · AiFeedbackRequest/AiFeedback.rating/reason | đã khớp |
| MT-21-01 | `items[].title` · `.summary` | T23 5b8a9ec · AiNewsItem.title/summary | đã khớp |

## 2. Số dòng

| Trạng thái | Sau IMP-12 | Sau IMP-13 |
| --- | --- | --- |
| `đã khớp` | 71 | **91** |
| `khớp sơ bộ` | 0 | 0 |
| `chờ` | 46 | **26** |
| `v1` / `sửa` | 28 / 3 | 28 / 3 |
| Tổng | 148 | **148** |

Danh sách 26 dòng chờ khớp từng ID với ma trận (checker kiểm nhờ ràng buộc F12-01 và danh sách chờ).

## 3. Planned v2 và cutoff FX-6

- `MT-04-13/14` (Sàn/Tiền) giữ **planned v2**, ẩn ở runtime v1.
- Giao dịch giấy giữ **planned T32**; `MT-17-06/07/08` (order_time/timezone·close_time/cutoff_rule) vẫn `chờ` SHA
  T23-IMP-7 đóng băng.
- **Kiểm ba ca cutoff** bằng `check_fx6_cutoff.py` trên T24 `86d91de` + ví dụ T23-IMP-7:
  14:44 → 03/11 @ 10100 (`current_session`); 14:45 và 14:46 → 04/11 @ 10200 (`next_session`);
  `order_time` có offset `+07:00`, `timezone=Asia/Ho_Chi_Minh`, `close_time=14:45` — **33 mục PASS**.
- Bốn điểm Leader chốt (`MT-06-04/09/10`, `MT-09-01`) giữ ở ma trận mục 10.

## 4. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **59 mục PASS** (thêm ràng buộc 20 dòng F12-01 và planned v2) |
| `check_holdings_openapi.py --openapi <cacef6d>` | 0 | **33 mục PASS** |
| `check_fx6_cutoff.py` (T24 86d91de + T23-IMP-7) | 0 | **33 mục PASS** |
| 4 ca đúng | 0 | PASS |
| 3 ca sai | 1 | 1 / 4 / 1 lỗi |
| `git diff --check 7cb3667..ab36cdc` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp **byte gốc Git** (worktree chỉ WARN EOL) |

**Manifest:** 20 tệp kỹ thuật (SRS, wireframe, ma trận, 7 script/hướng dẫn, 8 tệp ca, danh sách dòng chờ,
bằng chứng tái kiểm T23-02).

## 5. Bàn giao và QA

- T22 ứng viên: SHA/cây lấy bằng `git log -1 --format='%H %T'` sau commit bàn giao (chưa push).
- **QA_TESTER TV1** tái kiểm T23-02/04 trên SHA T23 cuối; DO TV1 giao **T22-QAC-1** cho TV3 khi T22 được
  duyệt và có bộ SHA + CI/FX-0 đúng head.
- Còn chờ: SHA đóng băng T23-IMP-7 và CI/FX-0 (T23-04 BLOCKED); Leader chốt bốn điểm mục 10; F7-01/02/03/04/05/06/09/10.
