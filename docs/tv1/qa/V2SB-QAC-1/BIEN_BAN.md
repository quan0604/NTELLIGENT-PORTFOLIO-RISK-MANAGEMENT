# Biên bản QA chéo V2SB-QAC-1 — PR #56

- **Người QA:** QA_TESTER độc lập (thay TV1), chạy bởi agent Claude; không phải người viết PR.
- **Ngày chạy local:** 2026-12-04, 22:48–22:51 (UTC+7). Các lần chạy local đều sau khi CI hoàn tất (CI kết thúc 21:55 UTC+7).
- **Đối tượng:** PR [#56](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/56) "V2S-B: CI kiểm build v2 và test bền trên Windows", nhánh `tv2/v2s-b-ci-test`.
- **SHA đóng băng:** `0f23d309af539f7fc0e727fd4bf2567f1594e3fb`
- **Nền PR:** `60343686d43a4b484e78bc46a4ff409c8a407334`
- **main lúc kiểm:** `c4f0d722aa0050d71c9c967bcb1d79da63a7cb66` (PR #55)
- **Phạm vi đổi:** `.github/workflows/ci.yml` (+12, job Frontend thêm 4 bước) và `backend/tests/test_reports_pg.py` (+1/-1, `write_text(..., encoding="utf-8")`).
- **Môi trường local:** Windows 11; Node v24.14.0; npm 11.9.0; uv 0.11.13; Docker 29.9.3; PostgreSQL 17.12 (image `postgres:17`).
- **Checkout sạch:** `C:\iprm-w\qa\v2sb`, detached tại SHA đóng băng. Không sửa mã sản phẩm; không merge; không đổi trạng thái PR; không push vào nhánh PR.

## Kết luận

**PASS** cho PR #56 tại SHA `0f23d309af539f7fc0e727fd4bf2567f1594e3fb` — 6/6 tiêu chí đạt.

Quyết định merge thuộc Leader; biên bản này không merge và không đổi trạng thái PR.

## Kết quả theo tiêu chí

| # | Tiêu chí | Verdict | Bằng chứng |
|---|----------|---------|------------|
| 1 | Diff đúng hai tệp; ghép thử với main hiện tại sạch | PASS | `git diff --stat origin/main...0f23d30`: `ci.yml` 12 dòng thêm, `test_reports_pg.py` 1+/1-. `git merge-tree --write-tree origin/main 0f23d30` → exit 0 (không xung đột). `gh pr view 56`: `mergeStateStatus=CLEAN`, `mergeable=MERGEABLE`. |
| 2 | CI 3/3 SUCCESS trên đúng SHA; log job Frontend xác nhận 4 bước chạy; tên 3 job không đổi | PASS | Run [47356759435](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47356759435): `headSha=0f23d309…`, `event=pull_request`, `conclusion=success`. Job "Backend, hợp đồng và FX-0 tĩnh" success (12m41s); "FX-0 · demo-flow 67/67" success (1m34s); "Frontend" success (25s). Log Frontend: bước "Test frontend" 15 file / 149 test pass; "Build frontend (v1)", "Build frontend (v2)", "Kiểm offline (dist và dist-v2)", "Kiểm kiểu E2E" đều `success`; log có `Tham chiếu URL ngoài trong HTML/CSS (cấm): 0`. Tên job khớp diff (diff chỉ thêm bước, không đổi tên job). Lưu ý: GitHub chạy workflow trên ref merge `refs/pull/56/merge`, không phải trực tiếp trên SHA PR. |
| 3 | Checkout sạch: `npm ci`, `npm test`, bốn lệnh mới | PASS | Trong `C:\iprm-w\qa\v2sb\frontend` tại `0f23d30`: `npm ci` exit 0; `npm test` exit 0 (15 file, 149 test pass); `npm run build` exit 0; `npm run build:v2` exit 0; `npm run check:offline` exit 0 (0 tham chiếu URL ngoài trong HTML/CSS; chỉ có 1 URL chú thích CSS và 5 chuỗi URL trong JS, không phải yêu cầu lúc chạy); `npm run test:e2e:typecheck` exit 0. |
| 4 | Ca âm trên bản tạm không commit: bước tương ứng phải fail | PASS | (a) Thêm lỗi kiểu `export const __qac_loi_kieu: number = "khong-phai-so";` vào `frontend/src/v2/format/vi-number.ts`: `npm run build:v2` exit 2 (`TS2322` tại dòng 114); `npm run build` exit 2 cùng lỗi. `npm run test:e2e:typecheck` vẫn exit 0 (tsconfig E2E không bao `src/v2`; lỗi này bị bắt bởi bước build:v2 trong cùng job). (b) Thêm `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter" />` vào `frontend/index.html`: `npm run build` exit 0; `npm run check:offline` exit 1, báo `Tham chiếu URL ngoài trong HTML/CSS (cấm): 1` tại `dist\index.html`. Sau đó `git checkout --` hoàn nguyên; `git status` sạch. |
| 5 | `uv run --locked pytest -q tests/test_reports_pg.py -k build_failure_marks` không đặt `PYTHONUTF8`: pass trên nhánh, fail trên main | PASS | PostgreSQL 17 riêng: container `iprm-v2sb-qac-pg17`, map `127.0.0.1:55601`, trống (không dùng 5432, 5433, 55432 của lượt khác). Biến `SECRET_KEY`, `DATABASE_URL`, `DATABASE_URL_TEST` trỏ tới cổng này, cùng tên biến với CI. Trên PR (`0f23d30`): `1 passed`, exit 0, `--basetemp` riêng `C:\iprm-w\qa\bt-v2sb-pr`. Trên main (`c4f0d72`, worktree tạm): `1 failed`, exit 1, `UnicodeEncodeError: 'charmap' codec can't encode '\u1eb7'` do codec cp1258 của locale Windows tiếng Việt; `--basetemp` riêng `C:\iprm-w\qa\bt-v2sb-main`. |
| 6 | Ghép thử với PR #50 (`origin/tv1/g-ui1-danh-muc-l3`) trên cây tạm: bốn lệnh mới exit 0 | PASS | PR #50 đang OPEN, head `69eeacfe4171fa45c2c0ee6a8d99912bc4c9ba2b`, base main. Cây tạm (detached, không push) = PR #50 + merge `0f23d30`: strategy `ort`, không xung đột, 3 tệp đổi. Trong `frontend` của cây tạm: `npm ci` exit 0; `npm test` exit 0 (17 file, 178 test pass); cả bốn lệnh mới exit 0. |

## Ghi chú

- Không có lỗi sản phẩm nào được tìm thấy trong phạm vi tiêu chí.
- Ca âm 4(a) cho thấy `test:e2e:typecheck` không bắt lỗi kiểu trong `src/v2`. Việc này không làm PR fail (lỗi vẫn bị chặn bởi `build:v2` trong CI), nhưng là điểm để cân nhắc về sau.
- Ngoài phạm vi biên bản này: chạy đầy đủ `pytest` backend, bước FX-8 và worker smoke không được kiểm lại local; các bước đó đã pass trên CI (run 47356759435).
- Không có tiêu chí nào để trống "CHƯA KIỂM".
