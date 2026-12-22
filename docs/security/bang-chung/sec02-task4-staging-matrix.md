# Ma trận kiểm staging SEC-02 (Task 4 — phần độc lập + danh sách BLOCKED)

- **SHA kiểm tra:** `1a468a4aa643ab99438086fbb9e3e403b30e027f` (kế thừa ứng viên code `a2083df7287a390d4ec575d725fe9c9057164396`; CI run gần nhất `50991186797` trên `a2083df`)
- **DB revision:** `0024_twelvedata_fx_source (head)` (`alembic heads` == `alembic current`)
- **Môi trường kiểm:** Stack staging cô lập `sec02-t4-stg` (HTTPS `https://localhost:19732`, subnet `10.226.17..19.0/24`, `IPRM_FEED_MODE=simulated`), không chạm các stack `8443`, `9443`, `19472`, `19543` hay `sec02qa-*`; đã dọn stack/volume/image tạm sau kiểm.

## 1. Ma trận từng ca (PASS / BLOCKED)

| Hạng mục | Trạng thái | Kết quả / Bằng chứng đã che | Ghi chú / Điều kiện còn thiếu |
|---|---|---|---|
| **Alembic `heads` / `current`** | **PASS** | `0024_twelvedata_fx_source (head)` khớp cả `heads` và `current` | Không migration mới cho SEC-02 |
| **TLS hostname + chuỗi tin cậy + Header ingress/backend** | **PASS (local CA)** | `deploy/qa/sec02_ingress_check.py`: **63/63 PASS** (TLS đúng host `localhost`, từ chối `wrong-host.invalid` [62], từ chối CA lạ [18], header trang/API/404/422/413/429, HSTS `max-age=300` chỉ cho `localhost`, CORS 403/422, ghi đè `X-Request-Id`) | Dùng CA tự ký cục bộ; **CA công khai / hostname thật: BLOCKED** |
| **CSP Report-Only → Enforce (V3)** | **PASS (13 route)** | `e2e/sec02-csp-probe.mjs`: Report-Only `13/13` route, `0` vi phạm; Enforce `13/13` route, `0` vi phạm (`consoleErrors: 2` đều là 404 tài nguyên, không phải lỗi CSP) | Đã đối chiếu trên cùng SHA `1a468a4` |
| **Bộ kiểm bảo mật `security-v2.py` (S01–S20)** | **PASS (20/20)** | **20/20 PASS** (S01 ẩn danh/chủ, S02 cách ly chéo, S03 CSRF, S04 report, S05 logout, S06/S07/S08 413, S09 XLSX formula, S10 news injection, S11 quota 429, S12 503/restore, S13 log scan, S14 admin 403, S15–S18 hai user/nhóm, S19/S20 rate-limit `20×202 + 429`) | Lưu ý kỹ thuật trên Windows Python 3.12: cần truyền `cafile` vào `ssl.create_default_context(cafile=...)` qua wrapper kiểm TLS đầy đủ với `edge-cert.pem` |
| **Playwright V3 smoke dưới CSP enforce + HSTS 300** | **PASS (22/22)** | `e2e/v3-chot.e2e.ts` + `e2e/v3-khung.e2e.ts`: **22 passed (1.0m)** (cô lập 2 tài khoản A/B, SSE bị thu hồi ngừng reconnect, điều hướng, Ctrl+K, F16) | Chưa chạy full matrix V1/V2/V3 toàn bộ spec và **F11 Google callback thật: BLOCKED** |
| **Dấu thử rò rỉ log & export (`SEC02T4MARKER999`)** | **PASS** | `GET /api/v1/health?secret=SEC02T4MARKER999` → HTTP 200; `edge log = 0`, `backend log = 0`, `audit export = 0` | — |
| **Tách quyền & xuất audit (`iprm_audit_reader`)** | **PASS** | `deploy/sql/audit-roles.sql`: `iprm_audit_reader` `SELECT audit_logs` = `85` dòng; `SELECT users` → `permission denied`; `INSERT audit_logs` → `cannot execute INSERT in a read-only transaction`; xuất bằng `DATABASE_URL` ứng dụng bị từ chối (`exit 2`); xuất bằng DSN reader đạt **85 dòng**, `verify` **PASS** (SHA-256 `ddb199f2af0ed3e6d7c81d754febd0c2aa9f3cf91c9b88ddca37d411bc0c04f5`) | — |
| **Backup & Restore audit trên DB sao (`iprm_restore`)** | **PASS** | `pg_dump -Fc` → `pg_restore` sang `iprm_restore`: `85/85` dòng khớp; xuất lại từ `iprm_restore` bằng `iprm_audit_reader` cho cùng SHA-256 `ddb199f2af0ed3e6d7c81d754febd0c2aa9f3cf91c9b88ddca37d411bc0c04f5` (`match=True`) | — |
| **Diễn tập rollback edge (CSP/HSTS)** | **PASS (local)** | Chuyển `EDGE_CSP_MODE=report`, `EDGE_HSTS_MAX_AGE=0` (`14:24:59.94+07:00 → 14:25:14.96+07:00`, ~15 s): `/api/v1/health` 200, `CSP-RO=True`, `CSP-Enf=False`, `HSTS=False`; khôi phục lại `enforce` + `HSTS 300` thành công | Rollback theo **registry image digest nền: BLOCKED** |
| **Registry image digest (`@sha256:...`) & `staging_preflight.py`** | **BLOCKED** | Chưa có registry đích, quyền push, hoặc digest từ registry (`security-evidence` CI `50991186797` ghi `registry_digest=BLOCKED`) | Cần registry + digest khớp SBOM/provenance |
| **Secret scan CI (`gitleaks`) & G5 (`U-011`)** | **ĐÃ DUYỆT / CHỜ CI XANH** | Chủ dự án (**Quân**) đã xác nhận G5 và duyệt `EX-G1..EX-G5` (hạn `2027-06-30`) trong `security/exceptions.json` + `.gitleaks.toml` | Chờ CI run trên SHA mới xác nhận `gitleaks` PASS; bảo toàn bằng chứng đỏ `50985000605` và `50991186797` |
| **Google OAuth F11 callback thật & CA/HSTS tên miền thật** | **BLOCKED** | Chưa có cấu hình Google OAuth F11 staging và chứng chỉ CA công khai / tên miền được duyệt | — |
| **Quyết định Retention** | **ĐÃ CHỐT (Quân, 2026-12-22)** | `docs/security/bi-mat-va-du-lieu.md` mục 2.1: Audit 365 ngày thường / 730 ngày xác thực; báo cáo 90 ngày; sao lưu 30 ngày; tệp nhập xóa ngay sau commit; dữ liệu thị trường giữ theo nhu cầu lịch sử | — |

## 2. Kết luận cổng SEC-02

- Mọi ca kỹ thuật không phụ thuộc hạ tầng ngoài (**ingress 63/63, CSP 13 route Report-Only & Enforce, security-v2 20/20, Playwright V3 smoke 22/22, tách quyền + export + restore audit SHA-256 khớp, log marker 0 rò rỉ, diễn tập rollback edge ~15 s**) đều **PASS** trên stack cô lập từ `1a468a4`.
- Quyết định **G5 (`U-011`)**, ngoại lệ **`EX-G1..EX-G5`**, chính sách **import (`30r/m burst=30`)** và **Retention** đã được Chủ dự án (**Quân**) chốt ngày 2026-12-22.
- Cổng tổng thể **SEC-02 vẫn giữ `BLOCKED`** cho phần hạ tầng ngoài chưa được cấp: **(1) Registry digest `@sha256:...`**, **(2) CA công khai / tên miền / HSTS thật & Google F11**, và chờ xác nhận CI xanh trên SHA mới sau khi áp dụng `.gitleaks.toml`.
