# Bàn giao T22-IMP-14 · Đối chiếu 10 dòng T24, T23-04 BLOCKED

**Task:** T22-IMP-14 (IPRM v2) · **Vai:** TV1 · **Nhánh:** `tv1/t22-luong-wireframe-v2`

| Mục | Giá trị |
| --- | --- |
| Mốc IMP-13 | `4d5b8eda3c8b31e6afe2c03c926287e1abaeeab9` · cây `02efc0ff26c7136cd13018a96a38acbe41dd464d` |
| Ứng viên nội dung IMP-14 | `6ea066a2e3cdf706fe61b2fa5f05e77570fa9cd3` · cây `0e065da1371fcf2c54aa8a2295f81800e98c9e99` |
| Commit bàn giao | commit chứa tệp này + `manifest-sha256.txt`; SHA 40 lấy bằng `git log -1 --format=%H` |
| T23 dùng | `9c0d3acfb5f0357f4011205ba794d740230fe4c6` · cây `28013869b25beb679700e67247e870a0282803cd` |
| T24 dùng | `86d91ded1c52284bed045ec0f67e831124d7627a` · cây `04d9a4948f7673713cb72555c98cb54dfc01ad2f` |
| `origin/tv1/t22…` | **không có** — nhánh chưa push; DO TV1 xác minh ref sau khi có ủy quyền |

## 1. Đối chiếu 10 dòng T24

Bảng đầy đủ: [`kiem-tra/t24-10-doi-chieu.md`](kiem-tra/t24-10-doi-chieu.md).

| ID | Operation · JSON path | Fixture | Nội dung | Chặn |
| --- | --- | --- | --- | --- |
| MT-05-06 | `getBenchmarkAnalytics.beta` | FX-5: 1.20000000; flat null | đủ | T23-04 |
| MT-05-07 | `getBenchmarkAnalytics.alpha` | FX-5: 0.00504000; flat/19 cặp null | đủ | T23-04 |
| MT-08-02 | `uploadImport.id` (TV3 CSV ghi `batch_id`) | FX-4 | đủ — **đã sửa path** | T23-04 |
| MT-08-03 | `uploadImport.status` | FX-4: preview/committed/failed | đủ | T23-04 |
| MT-08-06 | `uploadImport.sample` | FX-4: 30 dòng, 25/5 | đủ | T23-04 |
| MT-16-01 | `createPaperGroup.name/start_cash/currency` | FX-6: 100000000 VND | đủ | T23-04 |
| MT-16-02 | `createPaperGroup.start_date/end_date` | FX-6: 02–13/11 | đủ | T23-04 |
| MT-16-03 | `createPaperGroup/joinPaperGroup.join_code` | FX-6: 3 tài khoản | đủ | T23-04 |
| MT-16-04 | `joinPaperGroup.portfolio_id` | `PaperGroup` chỉ có `id`, không có `portfolio_id` | **thiếu mapping** | **DO TV2** |
| MT-17-05 | `createPaperOrder` (không có `invalid_lot_size`) | FX-6: B2 150 | **thiếu mapping** | **DO TV2** |

**T23-04 hiện BLOCKED** theo `C:\QA\qa-t22\BAO-CAO-T23-QAC-4-CI.md`: chưa push `9c0d3ac`, chưa có nhánh remote/PR,
`gh api runs?head_sha=9c0d3ac` trả 0 run. Vì vậy **10 dòng giữ `chờ`**; khi QA_TESTER TV1 xác nhận T23-04 PASS,
8 dòng đủ nội dung chuyển `đã khớp` (91 → 99), 2 dòng chờ DO TV2.

## 2. Ma trận và planned v2

- Số dòng giữ nguyên: 148 — `đã khớp` **91**, `chờ` **26**, `v1` 28, `sửa` 3; danh sách 26 dòng khớp từng ID.
- `MT-04-13/14` giữ **planned v2**, ẩn ở runtime v1; giao dịch giấy **planned T32**; cutoff FX-6 giữ nguyên.
- Leader chốt `MT-06-04/09/10`, `MT-09-01` (ma trận mục 10).

## 3. Kiểm tra

| Lệnh | Exit | Kết quả |
| --- | --- | --- |
| `check_t22.py` | 0 | **61 mục PASS** (thêm bảng 10 dòng, T23-04 BLOCKED) |
| `check_fx6_cutoff.py` (T24 86d91de + T23 9c0d3ac) | 0 | **33 mục PASS** |
| `check_holdings_openapi.py` | 0 | **33 mục PASS** |
| 4 ca đúng / 3 ca sai | 0 / 1 | PASS / FAIL đúng |
| `git diff --check 4d5b8ed..6ea066a` | 0 | sạch |
| `verify_manifest.py --mode both` | 0 | khớp byte gốc Git (worktree WARN EOL) |

**Manifest:** 21 tệp kỹ thuật, không gồm `ban-giao-*.md` và chính manifest.

## 4. Disclaimer PDF v2/AI

Bằng chứng QA `retest-f06-disclaimer.json`: câu nguyên văn có trong SRS, wireframe (4 vị trí) và 1 ví dụ OpenAPI;
**không có PDF v2/AI** (`pdf_ai_sample: null`), các PDF hiện có là hồ sơ T19. Tiêu chí T22 hiện kiểm câu chữ trong
hồ sơ/ví dụ, chưa yêu cầu xuất PDF AI; nếu V5/V6 yêu cầu, phải chụp từ app v2.

## 5. Gỡ chặn và QA

- Chủ dự án/người được ủy quyền push `9c0d3ac` thành nhánh `tv2/t23-kien-truc-api-ci-v2`, mở PR vào `main`;
  QA_TESTER TV1 ghi URL run, xác minh backend/frontend/worker/FX-0 rồi chuyển T23-04 PASS.
- Sau đó TV1 cập nhật 8 dòng, chạy lại checker, đóng băng SHA T22 và giao **T22-QAC-1** cho TV3.
- Push/PR T22 theo ủy quyền; chưa push trong lượt này.
