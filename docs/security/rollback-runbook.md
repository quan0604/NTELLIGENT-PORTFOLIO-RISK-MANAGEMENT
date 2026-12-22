# Rollback runbook - SEC-02

Nguyên tắc: **không xóa audit** đã ghi; rollback chỉ hoàn nguyên cấu hình/phiên bản, giữ dữ liệu để điều tra.
SEC-02 **không có migration**, DB revision giữ `0024_twelvedata_fx_source`.

## 1. Rollback nhanh khi ingress gây lỗi

Trên edge staging:

1. Tắt CSP chặn (giữ header Report-Only để thu vi phạm):
   ```powershell
   $env:IPRM_STAGING_CSP_MODE = 'report'
   docker compose -p iprm-sec02 -f deploy/compose.yaml -f deploy/compose.v3.yaml -f deploy/compose.v3.staging.yaml up -d edge
   ```
   Nếu Report-Only cũng gây nhiễu, đặt `off`.
2. Tắt HSTS ngay:
   ```powershell
   $env:IPRM_STAGING_HSTS_MAX_AGE = '0'
   docker compose ... up -d edge
   ```
   Lưu ý HSTS đã được trình duyệt ghi nhớ thì không gỡ được từ server; dùng `max-age` ngắn (mức thử 300) và
   chờ hết hạn. Không bật HSTS dài cho `localhost`.
3. Kiểm lại:
   ```powershell
   backend\.venv\Scripts\python.exe deploy\qa\sec02_ingress_check.py --base-url https://localhost:19622 --ca-file <tls>\ca.pem --skip-limits
   ```
4. Nếu vẫn lỗi, quay image edge/backend trước đó (theo digest đã ghi trong hồ sơ staging) và `up -d`.

## 2. Rollback backend

- Không có migration nên chỉ cần chạy image backend trước đó:
  ```powershell
  docker compose ... -f <overlay-image-cu> up -d backend worker maintenance feed
  ```
- Nếu chỉ cần tắt tương tác correlation ID: đặt `IPRM_TRUST_REQUEST_ID_HEADER=false` rồi recreate backend
  (không `restart`).
- Kiểm `/api/v1/health`, đăng nhập, một trang V3 và audit gần nhất.

## 3. Rollback cấu hình log

- Edge: chuyển `EDGE_CSP_MODE=off`, `EDGE_HSTS_MAX_AGE=0`; access log allowlist vẫn giữ vì không ảnh hưởng chức năng.
- Không đổi `log_format` về combined để tránh lộ query; nếu cần chẩn đoán, `error_log` vẫn có.

## 4. Rollback dữ liệu/audit

- Không có migration nên không cần `alembic downgrade`.
- Nếu dữ liệu hỏng: phục hồi vào **DB sao** trước, đối chiếu SHA-256/số dòng, rồi mới quyết định phục hồi DB chính
  theo quy trình backup hiện có.
- Giữ bản xuất audit trước rollback (`python -m app.audit_export export ...`) để đối chiếu.

## 5. Kiểm sau rollback

- [ ] `/api/v1/health` 200 qua hostname + CA.
- [ ] Không có header CSP chặn hoặc HSTS ngoài hostname đã duyệt.
- [ ] Đăng nhập/đăng xuất và một luồng đọc chính chạy.
- [ ] Audit vẫn ghi sự kiện mới; bản xuất trước/sau khớp phần không đổi.
- [ ] Không thay đổi stack 8443/9443/19472/19543.

## 6. Ghi chú

- **Diễn tập rollback edge cục bộ (Task 4, 2026-12-22):** Đã diễn tập trên stack cô lập `sec02-t4-stg` (`1a468a4`): chuyển `EDGE_CSP_MODE=report` + `EDGE_HSTS_MAX_AGE=0` (`14:24:59.94 → 14:25:14.96+07:00`, ~15 s) → `/api/v1/health` 200, `CSP-RO=True`, `CSP-Enf=False`, `HSTS=False`; khôi phục lại `enforce` + `HSTS 300` thành công.
- **Rollback theo registry image digest nền:** Vẫn **BLOCKED** (chưa có registry đích/digest ổn định từ registry để diễn tập quay image theo digest).
