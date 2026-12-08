# Bàn giao T37 · Playwright v2 và che bí mật trace

- Phiếu: **TV1-C1 / T37** · Nhánh: `tv1/t37-playwright-v2`
- Draft PR: **#87** — https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/87
- Người thực hiện: agent IMPLEMENT TV1 · Ngày: 2026-12-08

## 1. Git và SHA

| Mục | Giá trị |
|---|---|
| SHA nền (`origin/main` đầu lượt) | `eb8b4bda717b9d9a524f617f81929b125f352fd5` |
| Head B4 ghép vào (theo chốt Leader) | `1009e328980f6de6371f507c19e7b52ad882a00c` (`tv1/g-ui5-bao-cao-ai`) |
| Merge B4 vào nhánh | `0200562e49d2d6a056f0a75b9fcf2b506dc6cb22` · tree `40b47977d4f0b6084117a5522299d0972fc7cf09` |
| **SHA head đã kiểm (CI)** | `33b0280d905e1576977f12fcf49a7b43dd4ad2ed` |
| **Tree đã kiểm** | `791265c52e377051f91c4a3715947ec28c110676` |
| Commit code đầu tiên | `4c0c8d2810194f659e4a7e57dad41f115298ae0e` · tree `98136255279e370b19924220d0a157f0d6a5254b` (head trên chỉ khác một dòng chú thích trong `sanitize-traces.ps1`; test che đã chạy lại 147 PASS sau thay đổi) |
| Commit hồ sơ (tệp này) | commit ngay sau `33b0280`, chỉ thêm mục 3b/cập nhật kết quả CI trong `docs/tv1/t37/` |

`origin/main` đã là tổ tiên của nhánh sau khi ghép B4 (`git merge origin/main` → “Already up to date”). Không đụng stack/tệp của phiên khác trong worktree.

## 2. Phạm vi đã làm

- Giữ nguyên **14 ca v1** (`access`, `portfolio`, `risk`) và bộ **v2 45→46 ca / 13 tệp**.
- 16 kịch bản T37: **15 kịch bản dùng ca kế thừa B1–B4**, **1 kịch bản mới** (#13, `v2-b4-ai-toggle.e2e.ts`). Bảng chi tiết: `docs/tv1/t37/inventory-va-mapping.md`.
- Mapping 14 ca v1→v2 (giữ fixture/kỳ vọng nghiệp vụ): cùng tệp trên, mục 3.
- `sanitize-traces.ps1`: che cookie dạng mảng JSON (mảng chuỗi, `value` trước `name`, chỉ dừng ở `]` ngoài chuỗi) và khóa `sk-ant-`; giữ cookie đối chứng và các kiểu đã che. Bằng chứng: `docs/tv1/t37/che-bi-mat-trace.md`.
- `sanitize-traces.test.ps1`: thêm tổ hợp LF/CRLF × rời/ZIP, kiểm `.network` cookies, bước chẩn đoán, idempotent; tùy chọn `-LegacySanitizer` để chứng minh bản cũ còn sót.
- Không sửa mã ứng dụng (đúng phạm vi `frontend/e2e/**`).

## 3. Lệnh đã chạy và kết quả

Chạy trong `frontend/` (máy Windows; đường dẫn repo có `&` nên dùng CLI Playwright qua `node`).

| Lệnh | Kết quả |
|---|---|
| `npm ci` | 82 gói, 0 lỗ hổng |
| `npm test` | **38 tệp / 344 test PASS** |
| `npm run build` | PASS (dist) |
| `npm run build:v2` | PASS (dist-v2) |
| `npm run check:offline` | 0 URL ngoài bị cấm; chỉ chú thích/JS literal |
| `npm run test:e2e:typecheck` | PASS |
| `playwright test --list` (v1) | **14 ca / 3 tệp** |
| `IPRM_E2E_V2=on playwright test --list` | **46 ca / 13 tệp** |
| `sanitize-traces.test.ps1` (PowerShell 5.1) | **147 PASS / 0 FAIL** |
| `sanitize-traces.test.ps1 -LegacySanitizer <bản nền>` | PASS: bản cũ sót 4 giá trị giả, bản sửa loại hết, giữ bước `Frame.goto` |
| Playwright live trên stack HTTPS | **CHƯA KIỂM** — xem mục 4 (máy ~0.97 GB RAM trống) |
| CI trên PR #87, run `48073194674` @ `33b0280` | **6/6 job PASS**: Backend/hợp đồng/FX-0 tĩnh; Frontend; Windows PowerShell 5.1; Demo v2 (2 vòng); FX-0 demo-flow 67/67; Gói nộp |

### 3b. Gói, cờ build, fixture và số ca

- Phiên bản frontend: `0.1.0` (`frontend/package.json`); Playwright `1.65.0`.
- Dựng: `npm run build` (v1 → `dist`) và `npm run build:v2` (`vite build --mode v2 --outDir dist-v2 --emptyOutDir`).
- Stack khi chạy E2E: `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, backend `IPRM_AI_PROVIDER=stub`.
- Fixture theo kịch bản: xem cột “Fixture” trong `docs/tv1/t37/inventory-va-mapping.md` (FX-1…FX-8, `fx4_import.csv`, `fx5_benchmark.json`, `fx6_paper.json`, `fx7_alerts.json`, `answers_v2.json`).
- Số ca: v1 **14**; v2 **46** (15 kịch bản kế thừa B1–B4 + 1 ca mới #13). Local: unit **344 PASS**; che trace **147 PASS / 0 FAIL / 0 SKIP**. Live E2E: **0 PASS / 0 FAIL / 0 SKIP — CHƯA KIỂM** (chưa chạy).

## 4. Mục còn chờ (CHƯA KIỂM / cần Leader)

1. **Lượt Playwright live trên đúng gói ứng viên.** Máy chỉ còn ~0.97 GB RAM trống; các stack đang chạy thuộc phiên khác nên không dùng/không dừng. Cần máy/CI đủ RAM. Trình tự:
   - `deploy/demo-seed.sh` dựng stack HTTPS; `VITE_UI_V2=true`; backend `IPRM_AI_PROVIDER=stub`.
   - Phục vụ **đúng** `dist`/`dist-v2` của head `33b0280` (kiểm dấu v1/v2 sau khi dựng).
   - Biến: `IPRM_E2E_BASE_URL=https://localhost:8443`, `IPRM_E2E_V2=on`, `IPRM_E2E_ADMIN_EMAIL/PASSWORD`, `IPRM_E2E_PROVISION_VIA=host`, `IPRM_E2E_COMPOSE_PROJECT=<project cô lập>`, `IPRM_E2E_COMPOSE_FILE=deploy/compose.yaml`, `IPRM_E2E_REPO_ROOT=<repo>`; tùy chọn `IPRM_E2E_TRACE=on`.
   - Chạy **theo tệp** (edge giới hạn đăng nhập 5/phút mỗi IP; khởi động lại edge giữa các tệp), v1 14 ca + v2 46 ca.
   - Trace: chạy `sanitize-traces.ps1 -Root <kết quả>` rồi rà lại ZIP trước khi lưu/upload.
2. **CI:** PR #87 đã chạy `ci` trên `33b0280` và **PASS 6/6** (Backend, Frontend, FX-0, Demo v2, Windows PowerShell, Gói nộp). CI **không có job Playwright**; job `ps1-windows` chỉ quét `deploy/**/*.ps1`. Đề xuất Leader cho thêm bước chạy `frontend/e2e/sanitize-traces.test.ps1` (PowerShell 5.1) vào CI — ngoài phạm vi T37 nên chưa sửa workflow.
3. **Tích hợp B4:** B4 FE (báo cáo/trợ lý AI/tin tức) chưa nằm trên `main`; nhánh T37 ghép `1009e32` để dựng ứng viên. Leader quyết định PR/merge chính thức cho B4.
4. **Quan sát UI (không chặn):** thẻ “Trợ lý AI” ở Hồ sơ không nạp lại trạng thái đã lưu sau khi tải lại (hiện “Trạng thái đã lưu chưa được tải từ máy chủ”); máy chủ đã có `GET /api/v1/profile` trả `assistant_enabled`. Ca T37 đối chiếu trạng thái qua `GET /profile` + hành vi tóm tắt (200/403), không dựa vào radio. Nếu QA yêu cầu radio hiển thị lại lựa chọn, chuyển chủ B4 UI (ngoài phạm vi T37).

## 5. Bằng chứng kèm theo

- `docs/tv1/t37/inventory-va-mapping.md` — bảng 16 kịch bản, số ca kế thừa/mới, mapping 14 v1→v2.
- `docs/tv1/t37/che-bi-mat-trace.md` — lỗ hổng, lệnh, kết quả 147 PASS/0 FAIL, chứng minh legacy sót/bản sửa loại, quy tắc lưu trace.
- Không có bí mật/PII thật trong hồ sơ; mọi secret trong test là giá trị giả.
