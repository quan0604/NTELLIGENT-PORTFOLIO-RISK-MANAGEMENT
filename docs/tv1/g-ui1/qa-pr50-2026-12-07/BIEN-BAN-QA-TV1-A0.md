# Biên bản QA tích hợp · TV1-A0 · PR #50 · 07/12/2026

**Verdict: PASS** trên đúng ứng viên tích hợp bên dưới. Không có FAIL, không có SKIP ở Playwright; CI 6/6 xanh.

- Phiếu gốc: `qa-pr50-2026-12-07/PHIEU-QA-TICH-HOP.md`
- PR: [#50](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/50) (base `main`, head `tv1/g-ui1-danh-muc-l3`)
- Nhánh biên bản: `tv1/qa-pr50-20261207` (chỉ thêm tài liệu, không đổi mã app)
- Thời điểm QA (UTC): bắt đầu 03:09, kết thúc 03:28 ngày 2026-12-07

## 1. Ứng viên đã kiểm

| Mốc | SHA / tree | Xác minh |
|---|---|---|
| Head #50 | `1e6e0fa16309385119495178d768a06590e87f04` | `git rev-parse HEAD`; trùng `refs/heads/tv1/g-ui1-danh-muc-l3` và `refs/pull/50/head` |
| Base main sau #75 | `730d4d10468934f6fc0d00819097bc287e20cb1c` | `git fetch origin main`; `origin/main` chưa đổi |
| Tree head | `6c5cf47d45271594d495ddd3d83759b2b3543491` | `git rev-parse HEAD^{tree}` |
| `git merge-tree --write-tree origin/main HEAD` | `6c5cf47d45271594d495ddd3d83759b2b3543491` | **mã thoát 0**, cây ghép trùng cây head, không xung đột |
| Commit ghép tạm GitHub | `67269ae94309a396617d5948b00bddf35df7b942` | `refs/pull/50/merge`; parent `730d4d1` + `1e6e0fa`; tree `6c5cf47…` |

Kết luận mốc: head và base đúng phiếu, cây tích hợp không đổi, không cần chạy lại vì lý do base/head. `#76` vẫn **OPEN**, chưa vào `main`, nên không làm đổi ứng viên.

`git diff` giữa head đã kiểm vòng trước `37bc652…` và head này trong `frontend/**` là rỗng; phần thay đổi mới đến từ backend và hồ sơ kế thừa qua #71–#75, khớp phiếu.

PR #50 sau khi CI xong: `mergeable = MERGEABLE`, `mergeStateStatus = CLEAN`.

## 2. Playwright v1 · 14/14

[Run 47740400898](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47740400898) · workflow `Leader QA - PR 50 Playwright v1`.

Mỗi job in `checkout=1e6e0fa… tree=6c5cf47…`, tức đã chạy trên đúng cây ứng viên.

| Nhóm | Kết quả (pass/fail/skip/flaky) | Ca |
|---|---|---|
| risk | 8 / 0 / 0 / 0 | `frontend/e2e/risk.e2e.ts`, các dòng 75, 96, 114, 130, 146, 201, 216, 241 |
| portfolio | 4 / 0 / 0 / 0 | `frontend/e2e/portfolio.e2e.ts`, các dòng 19, 119, 171, 205 |
| access | 2 / 0 / 0 / 0 | `frontend/e2e/access.e2e.ts`, các dòng 6, 24 |
| **Tổng v1** | **14 / 0 / 0 / 0** | |

Kiểm riêng theo yêu cầu:

- **T13 thiếu giá** (`risk.e2e.ts:146`) PASS: ca đối chiếu `data_status = missing_prices`, `missing_prices` chứa đúng cặp mã/phiên, MDD hiển thị "—" kèm lý do, dòng chi tiết hiện `SYMBOL · phiên`.
- **Chọn Sàn / Tiền tệ** (`portfolio.e2e.ts:19`, vòng lặp dòng 81–97) PASS: chuyển nhóm phân bổ `Sàn` (`exchange` → `NASDAQ`) và `Tiền tệ` (`currency` → `USD`), tỷ trọng và tiền mặt khớp API.
- Các ca còn lại của T13 (mở từ chi tiết, mở từ Dashboard, đủ 20 quan sát, lịch sử ngắn, NAV 0, 21 mã, lỗi 404) đều PASS.

## 3. Playwright v2 · L3 · 4/4

Cùng run, job `v2-selection`, `frontend/e2e/v2-danh-muc-giu-lua-chon.e2e.ts`.

- Kết quả: **4 / 0 / 0 / 0** (desktop 1280×720 và mobile 390×844, mỗi cỡ ở sáng và tối).
- Nội dung: giữ danh mục T17 không đứng đầu khi đi qua Khung và trạng thái rồi quay lại Danh mục; số liệu và liên kết vẫn trỏ T17.
- **Đây là kiểm L3.** Bộ 14 ca tương đương v1 chạy trên giao diện v2 **chưa** thuộc phiên này; theo phiếu, việc đó thuộc điểm kiểm sau L4–L6.

## 4. CI thường · 6/6

[Run 47740369942](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47740369942) · workflow `ci` · kết luận **success** lúc 03:26:03Z.

| Job | Kết quả | Ghi chú |
|---|---|---|
| Backend, hợp đồng và FX-0 tĩnh | success | pytest **2512 passed, 1 skipped**; FX-1…7 22 passed; FX-8 GAP-01 307 passed; worker smoke và `job_runs` đạt |
| Frontend | success | test + build v1/v2 + kiểm offline + typecheck E2E |
| FX-0 · demo-flow 67/67 | success | log ghi `Tổng hợp: 67/67 bước PASS`, đếm 67 dòng PASS, 0 FAIL |
| Demo v2 · E1–E9 | success | hai vòng seed, backup/khôi phục |
| Windows PowerShell 5.1 | success | cú pháp `deploy/**/*.ps1` |
| Gói nộp | success | `make-package.sh` + `SHA256SUMS` |

SHA/tree checkout: cả sáu job dùng `actions/checkout` trên `refs/pull/50/merge` = `67269ae`, log ghi `HEAD is now at 67269ae Merge 1e6e0fa… into 730d4d1…`. Tree của `67269ae` = `6c5cf47…`, **trùng tree đã chạy Playwright**.

- Lượt chạy này lúc QA bắt đầu còn `in_progress`; QA đã chờ đến khi đủ 6/6 job và đọc kết luận cuối.
- 1 ca pytest skipped là **có sẵn**, không do #50: run `main` ở `730d4d1` (run 47662689126) cũng `2512 passed, 1 skipped`.

## 5. PR #7

[PR #7](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/7) đã **CLOSED** lúc 03:09Z ngày 2026-12-07 (không merge qua PR). Head T07 `ea253475fd16f53cfbd529d02daaf075dd662b29` đã nằm trong `main`: `merge-base --is-ancestor` thoát 0, `rev-list origin/main..head` = 0. Ghi nhận đúng như phiếu.

## 6. Mục còn mở (không chặn verdict)

1. **Hợp đồng MIC cho DO TV2:** lược đồ và migration dùng MIC `XNAS`; `NASDAQ` chỉ còn là placeholder kế thừa (`is_legacy_placeholder = true`). Ca Playwright lại khẳng định nhóm Sàn hiển thị `NASDAQ`. Cần TV2 chốt cách hiển thị/ánh xạ MIC để tránh lệch hợp đồng; **không** phải lỗi chặn #50.
2. **Phạm vi v2:** chỉ mới L3 (4 ca giữ danh mục). Bộ 14 ca v1 trên giao diện v2 thuộc điểm kiểm sau L4–L6.
3. **#76:** đang OPEN. Nếu #76 vào `main` trước khi merge #50, phải tính lại `merge-tree` và chạy lại CI/Playwright trên cây mới.
4. Bằng chứng gắn với `head 1e6e0fa` / `tree 6c5cf47`; nếu head hoặc base đổi, verdict này hết hiệu lực và phải kiểm lại.

## 7. Kết luận

- CI: **6/6 success** (gồm FX-0 67/67).
- Playwright v1: **14/14** (Access 2/2, Portfolio 4/4, Risk 8/8).
- Playwright v2 L3: **4/4**.
- Bằng chứng khớp đúng cây tích hợp `6c5cf47…`; merge-tree sạch (exit 0); không xung đột.

**Verdict TV1-A0: PASS.** Đủ điều kiện để Leader trình Chủ dự án duyệt merge #50. A1 chỉ bắt đầu sau khi #50 vào `main` và CI `main` xanh.
