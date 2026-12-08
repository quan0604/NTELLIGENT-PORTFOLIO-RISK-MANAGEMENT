# Bàn giao T37 / C1 · Playwright v2, 15 ca lỗi–quyền–thiếu–lặp và che bí mật trace

- Phiếu: **TV1-C1 / T37** · Nhánh: `tv1/t37-playwright-v2`
- Draft PR: **#87** — https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/87
- Người thực hiện: agent IMPLEMENT TV1 · Cập nhật: 2026-12-08

## 1. Git và SHA

| Mục | Giá trị |
|---|---|
| SHA nền (`origin/main` đầu lượt) | `eb8b4bda717b9d9a524f617f81929b125f352fd5` |
| Head B4 ghép vào (theo chốt Leader) | `1009e328980f6de6371f507c19e7b52ad882a00c` (`tv1/g-ui5-bao-cao-ai`, vẫn là head #85) |
| Merge B4 vào nhánh | `0200562e49d2d6a056f0a75b9fcf2b506dc6cb22` · tree `40b47977d4f0b6084117a5522299d0972fc7cf09` |
| Head T37 trước C1 | `33b0280d905e1576977f12fcf49a7b43dd4ad2ed` · tree `791265c52e377051f91c4a3715947ec28c110676` |
| **SHA head đã kiểm (C1)** | `78e0e238617d5b05fbc76aa33d9e5c23afe4db87` |
| **Tree đã kiểm (C1)** | `f8bcf48d09234644d8d5901bb4cba8a50243165e` |
| Commit hồ sơ (tệp này) | commit ngay sau `78e0e23`, chỉ thêm/cập nhật `docs/tv1/t37/` |

- `git diff --stat 33b0280..78e0e23` chỉ có 7 tệp: 6 tệp `frontend/e2e/**` + 1 tệp `docs/tv1/t37/inventory-va-mapping.md`; không sửa mã ứng dụng.
- **Chưa thể resync sang main mới:** #85 (B4 UI) vẫn OPEN draft, head `1009e32`, chưa qua QA/merge; `origin/main` vẫn `eb8b4bd` (đã gồm #86). Khi #85 vào main và CI main xanh, chỉ cần `git merge origin/main` và lặp lại `git diff` để xác nhận chỉ còn thay đổi C1.

## 2. Phạm vi đã làm

- Giữ nguyên **14 ca v1** (`access`, `portfolio`, `risk`).
- Bộ v2: **62 ca / 15 tệp** = 45 ca kế thừa B1–B4 + 1 ca T37 (kịch bản 13) + **15 ca C1** + 1 ca công tắc Hồ sơ chờ B4.
- 15 ca C1 ưu tiên lỗi/quyền/thiếu dữ liệu/lặp, trải trên B1, B2, giao dịch giấy, cảnh báo/thông báo và B4; bảng đầy đủ ở mục 4 của `docs/tv1/t37/inventory-va-mapping.md`.
- Ca công tắc Hồ sơ (`v2-b4-ai-toggle.e2e.ts`): kiểm radio Bật/Tắt trực tiếp sau reload và sau đổi tài khoản; hiện **SKIP có lý do** nếu UI chưa nạp `GET /profile`; tự bật khi #85 sửa xong.
- Giữ nguyên phần sửa sanitizer và bằng chứng 147 PASS: `sanitize-traces.ps1` che cookie mảng JSON (mảng chuỗi, `value` trước `name`, chỉ dừng ở `]` ngoài chuỗi) và khóa `sk-ant-`.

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
| `IPRM_E2E_V2=on playwright test --list` | **62 ca / 15 tệp** |
| `sanitize-traces.test.ps1` (PowerShell 5.1) | **147 PASS / 0 FAIL / 0 SKIP** |
| `sanitize-traces.test.ps1 -LegacySanitizer <bản nền>` | PASS: bản cũ sót 4 giá trị giả, bản sửa loại hết, giữ bước `Frame.goto` |
| Playwright live (v1, v2, đối chiếu) | **CHƯA KIỂM** — chờ slot CI/máy đủ RAM (mục 4) |
| CI trên PR #87 | chạy lại khi push head `78e0e23`; kết quả ở PR #87 (CI không có job Playwright) |

### 3b. Gói, cờ build, fixture và số ca

- Phiên bản frontend: `0.1.0` (`frontend/package.json`); Playwright `1.65.0`.
- Dựng: `npm run build` (v1 → `dist`) và `npm run build:v2` (`vite build --mode v2 --outDir dist-v2 --emptyOutDir`).
- Stack khi chạy E2E: `VITE_UI_V2=true`, `IPRM_E2E_V2=on`, backend `IPRM_AI_PROVIDER=stub`.
- Fixture theo kịch bản: xem cột “Fixture” trong `docs/tv1/t37/inventory-va-mapping.md` (FX-1…FX-8, `fx4_import.csv`, `fx5_benchmark.json`, `fx6_paper.json`, `fx7_alerts.json`, `answers_v2.json`).
- Số ca: v1 **14**; v2 **62** (45 kế thừa B1–B4 + 1 T37 + 15 C1 + 1 chờ B4). Tĩnh: unit **344 PASS**; che trace **147 PASS / 0 FAIL / 0 SKIP**. Live E2E: **CHƯA KIỂM** (mục 4).

## 4. Lượt nghiệm thu live — CHƯA KIỂM (chờ slot CI/máy đủ RAM)

Máy hiện còn ~1.0 GB RAM trống; 4 stack đang chạy thuộc phiên khác nên không dựng/không dừng. Theo chốt: **chờ Leader/QA cấp slot CI hoặc máy đủ RAM**. Ghi riêng từng lượt:

| Lượt | PASS | FAIL | SKIP | Trạng thái |
|---|---|---|---|---|
| v1 · 14 ca trên `dist` | — | — | — | **CHƯA KIỂM** |
| v2 · 62 ca trên `dist-v2` | — | — | — | **CHƯA KIỂM** |
| Đối chiếu 14 kịch bản v1→v2 (cùng fixture) | — | — | — | **CHƯA KIỂM** |
| `sanitize-traces.test.ps1` | 147 | 0 | 0 | PASS (local, PowerShell 5.1) |

Trình tự chạy (dùng đúng `dist`/`dist-v2` của head `78e0e23`; kiểm dấu v1/v2 sau khi dựng):

```bash
# 1) Stack HTTPS + seed; backend IPRM_AI_PROVIDER=stub
cd deploy && sh demo-seed.sh -p <project> <admin-email>
# 2) v1: chạy THEO TỆP, restart edge giữa các tệp (login 5/phút/IP)
cd ../frontend
export IPRM_E2E_BASE_URL=https://localhost:8443
for f in access portfolio risk; do
  node ./node_modules/@playwright/test/cli.js test e2e/$f.e2e.ts || exit 1
  docker compose -p <project> -f ../deploy/compose.yaml restart edge
done
# 3) v2 đầy đủ (62 ca)
IPRM_E2E_V2=on IPRM_E2E_ADMIN_EMAIL=<email> IPRM_E2E_ADMIN_PASSWORD=<pass> \
IPRM_E2E_PROVISION_VIA=host IPRM_E2E_COMPOSE_PROJECT=<project> \
IPRM_E2E_COMPOSE_FILE=../deploy/compose.yaml IPRM_E2E_REPO_ROOT=.. \
IPRM_E2E_TRACE=on node ./node_modules/@playwright/test/cli.js test
# 4) Chỉ lưu/upload trace SAU khi che và rà lại
powershell -NoProfile -ExecutionPolicy Bypass -File e2e/sanitize-traces.ps1 -Root <kết-quả>
```

Lưu ý khi ghi kết quả:
- Ca `C1-16` (công tắc Hồ sơ) dự kiến **SKIP có lý do** cho tới khi #85 sửa xong; ghi SKIP riêng, không tính FAIL.
- Không dùng stack sẵn có làm nghiệm thu nếu bundle không phải `78e0e23` (stack B4 hiện tại trả `GET /profile` = 405, tức thiếu bản main).
- Chỉ đính kèm trace đã che; bí mật/PII thật không vào hồ sơ.

## 5. Mục còn chờ / cần Leader

1. **Slot chạy live** cho 4 lượt ở mục 4 (CI hoặc máy đủ RAM).
2. **Resync #87 với main** sau khi #85 qua QA, vào main và CI main xanh; sau đó xác nhận diff chỉ còn `frontend/e2e/**` + `docs/tv1/t37/**`.
3. **CI:** chưa có job Playwright; job `ps1-windows` chỉ quét `deploy/**`. Đề xuất thêm bước chạy `frontend/e2e/sanitize-traces.test.ps1` (ngoài phạm vi C1, cần Leader duyệt).
4. **B4 UI:** thẻ Hồ sơ chưa nạp trạng thái từ `GET /profile`; `C1-16` sẽ tự kiểm radio khi #85 sửa. Nếu QA yêu cầu radio hiển thị lại ngay, chuyển chủ B4 UI.

## 6. Bằng chứng kèm theo

- `docs/tv1/t37/inventory-va-mapping.md` — 16 kịch bản, mapping 14 v1→v2, bảng 15 ca C1 + ca công tắc, số ca kế thừa/bổ sung.
- `docs/tv1/t37/che-bi-mat-trace.md` — lỗ hổng, lệnh, 147 PASS/0 FAIL, chứng minh legacy sót/bản sửa loại, quy tắc lưu trace.
- Không có bí mật/PII thật trong hồ sơ; mọi secret trong test là giá trị giả.
