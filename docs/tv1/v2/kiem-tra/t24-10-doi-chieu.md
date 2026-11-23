# T22 · Đối chiếu 10 dòng T24 (IMP-14)

**Nguồn:** T22 `4d5b8ed`, T23 `9c0d3ac` (cây `28013869b25beb679700e67247e870a0282803cd`), T24 `86d91de`.
**Bảng TV3:** `retest-t24-10.csv` / `retest-t24-10-evidence.csv` (QA `C:\QA\qa-t22`).
**Trạng thái chung:** T23-04 **BLOCKED** — chưa push/PR `9c0d3ac`, chưa có GitHub Actions run; các dòng đủ nội dung
vẫn giữ `chờ` cho tới khi QA_TESTER TV1 xác nhận T23-04 PASS.

| ID | Operation | JSON path (T23 9c0d3ac) | Fixture / bằng chứng | Nội dung | Chặn / DO |
| --- | --- | --- | --- | --- | --- |
| MT-05-06 | `getBenchmarkAnalytics` | `beta` | FX-5: beta=1.20000000; flat null | đủ | T23-04 |
| MT-05-07 | `getBenchmarkAnalytics` | `alpha` | FX-5: alpha=0.00504000; flat/19 cặp null | đủ | T23-04 |
| MT-08-02 | `uploadImport` | `id` (TV3 CSV ghi `batch_id`) | FX-4: batch id | đủ (đã sửa path) | T23-04 |
| MT-08-03 | `uploadImport` | `status` | FX-4: preview/committed/failed | đủ | T23-04 |
| MT-08-06 | `uploadImport` | `sample` | FX-4: 30 dòng, 25 hợp lệ/5 lỗi | đủ | T23-04 |
| MT-16-01 | `createPaperGroup` | `name` · `start_cash` · `currency` | FX-6: start_cash 100000000, VND | đủ | T23-04 |
| MT-16-02 | `createPaperGroup` | `start_date` · `end_date` | FX-6: 10 phiên 02–13/11 | đủ | T23-04 |
| MT-16-03 | `createPaperGroup`/`joinPaperGroup` | `join_code` | FX-6: 3 tài khoản; join trả `PaperGroup` | đủ | T23-04 |
| MT-16-04 | `joinPaperGroup` | `portfolio_id` | `PaperGroup` chỉ có `id`, **không có `portfolio_id`** | thiếu mapping | **DO TV2**: chốt dùng `id` hay bổ sung `portfolio_id` |
| MT-17-05 | `createPaperOrder` | `reject_reason` (không có `invalid_lot_size`) | FX-6: B2 150 bị rejected | thiếu mapping | **DO TV2**: chốt mã lỗi lot trong `reject_reason` hay thêm trường |

**Gỡ chặn:** Chủ dự án/người được ủy quyền push `9c0d3ac` thành nhánh `tv2/t23-kien-truc-api-ci-v2` và mở PR vào
`main`; QA_TESTER TV1 ghi URL run, xác minh job backend/frontend/worker/FX-0 trước khi chuyển T23-04 PASS.
Khi đó 8 dòng đủ nội dung chuyển `đã khớp` (91 → 99), 2 dòng còn lại chờ quyết định của DO TV2.

**Disclaimer PDF v2/AI:** bằng chứng QA `retest-f06-disclaimer.json` cho thấy câu nguyên văn có trong SRS, wireframe
(4 vị trí) và 1 ví dụ OpenAPI; **không có PDF v2/AI** (`pdf_ai_sample: null`), các PDF hiện có là hồ sơ T19. Tiêu chí
T22 hiện kiểm câu chữ trong hồ sơ/ví dụ, chưa yêu cầu xuất PDF AI; nếu V5/V6 yêu cầu, phải chụp từ app v2.
