# Audit và phân quyền (SEC-02)

## 1. Nguyên tắc

- Dùng lại `app.services.audit.record` (không tạo cơ chế audit thứ hai). Mỗi sự kiện một dòng trong
  `audit_logs`, ghi trong cùng giao dịch với hành động.
- Tối thiểu: **ai** (`actor_user_id` hoặc actor hệ thống ghi trong `entity_type`/`details`), **làm gì**
  (`action`), **trên cái gì** (`entity_type`, `entity_id`), **khi nào** (`occurred_at`), **kết quả**
  (`details.result` hoặc tên action như `login_failed`).
- `details` bị chặn các khóa `password`, `password_hash`, `hash`, `token`, `session`, `csrf_token`, `email`.
- Không xóa audit để dọn dữ liệu; retention audit đã được Chủ dự án (**Quân**) chốt ngày 2026-12-22: **365 ngày** cho sự kiện vận hành thường và **730 ngày** cho sự kiện xác thực/credential (`auth.*`), xem [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md).

## 2. Danh sách audit event đang hoạt động (26)

| Nhóm | Action | Actor | Đối tượng | Kết quả ghi nhận |
|---|---|---|---|---|
| Xác thực | `auth.registered` | người dùng mới | user | thành công |
| | `auth.login_succeeded` | người dùng | session | `credential=session`, `result=issued` |
| | `auth.login_failed` | người dùng | - | `reason`, `failed_count` |
| | `auth.login_locked` | người dùng | - | `reason`, `lock_minutes` |
| | `auth.logout` | người dùng | session | `result=revoked` |
| | `auth.session_revoked` | người dùng | session | `revoked_current`, `result=revoked` |
| | `auth.sessions_revoked` | người dùng | user | `count`, `reason=password_reset`, `result=revoked` |
| | `auth.password_reset_requested` | người dùng | user | thành công |
| | `auth.password_reset_completed` | người dùng | user | `credential=password`, `result=rotated` |
| Hồ sơ | `risk_profile.saved` | người dùng | hồ sơ rủi ro | thành công |
| Danh mục | `portfolio.created`, `portfolio.updated` | người dùng | portfolio | thành công |
| Giao dịch | `transaction.created` | người dùng | transaction | thành công |
| Nhập sao kê | `import.upload_attempt`, `import.previewed`, `import.committed` | người dùng | batch | thành công |
| Giá | `price_sync.started`, `price_sync.finished` | admin/hệ thống | price sync | thành công/lỗi |
| Cảnh báo | `alert_rule.created`, `alert_rule.updated`, `alert_rule.deleted` | người dùng | alert rule | thành công |
| Giấy | `paper_group.created`, `paper_group.joined`, `paper_order.created` | người dùng | nhóm/lệnh | thành công |
| Vận hành | `ops.sessions_purged` | hệ thống (maintenance) | maintenance | `count`, `result=success` |
| | `ops.login_attempts_purged` | hệ thống (maintenance) | maintenance | `count`, `result=success` |

Bổ sung của SEC-02: `auth.sessions_revoked`, `ops.sessions_purged`, `ops.login_attempts_purged`; và
`credential`/`result` cho login/logout/revoke/reset. Sự kiện `auth.session_revoked` cũ giữ nguyên tên.

## 3. Sự kiện dành cho SEC-03 (chưa hoạt động)

Các tên dưới đây **không** được thêm vào `AUDIT_ACTIONS` khi chưa có luồng thật (tránh sự kiện chết):

| Tương lai | Action dự kiến |
|---|---|
| Đăng ký passkey | `auth.passkey_registered` |
| Đăng nhập passkey thành công/thất bại | `auth.passkey_login_succeeded`, `auth.passkey_login_failed` |
| Mã recovery | `auth.recovery_code_used` |
| Xác nhận thao tác nhạy cảm | `auth.sensitive_action_confirmed`, `auth.sensitive_action_rejected` |

Chi tiết trong [backlog-sec-03.md](backlog-sec-03.md).

## 4. Ma trận quyền

| Chủ thể | Ghi audit | Đọc audit (UI/API) | Xuất audit | Quản lý phiên | Endpoint admin | DDL DB |
|---|---|---|---|---|---|---|
| Ẩn danh | Không | Không | Không | Không | Không | Không |
| Người dùng thường | Qua ứng dụng (sự kiện của chính mình) | Không | Không | Chỉ phiên của mình | Không | Không |
| Admin ứng dụng | Qua ứng dụng | Có (`GET /admin/audit-logs`) | Không (không có endpoint xuất) | Theo API | Có | Không |
| Maintenance/hệ thống | Qua ứng dụng (sự kiện vận hành) | Không | Không | Dọn phiên hết hạn | Không | Không |
| Role DB ứng dụng (`iprm`) | INSERT/SELECT audit | SELECT audit | SELECT audit | Đọc/ghi bảng phiên | - | Chủ sở hữu schema (demo) |
| `iprm_audit_reader` | **Không** | **Chỉ SELECT `audit_logs`** | **Có** | Không | Không | Không |
| Vận hành/DBA | Không qua app | Có qua reader | Có qua reader | Không | - | Có |

Đã kiểm trên staging: reader SELECT `audit_logs` OK; SELECT `users` bị từ chối; INSERT audit bị từ chối
(`cannot execute INSERT in a read-only transaction`). Reader mặc định `default_transaction_read_only=on`,
`statement_timeout=30s`, `NOINHERIT`.

Giới hạn trung thực: trong bản demo, role ứng dụng `iprm` vẫn là chủ sở hữu schema nên có thể sửa audit nếu
người vận hành cấu hình sai. Tách tuyệt đối cần role ứng dụng riêng không sở hữu `audit_logs` và bật
REVOKE quyền owner - việc này cần migration/quyền DBA và **chưa làm** trong SEC-02.

## 5. Xuất audit

Công cụ: `backend/app/audit_export.py` (`python -m app.audit_export`).

```powershell
# DSN reader riêng, KHÔNG dùng DATABASE_URL của ứng dụng
$env:IPRM_AUDIT_EXPORT_DATABASE_URL = 'postgresql+psycopg://iprm_audit_reader:***@db:5432/iprm'
$env:IPRM_AUDIT_EXPORT_ACTOR = 'ops.sec02'
$env:DATABASE_URL = 'postgresql+psycopg://iprm:***@db:5432/iprm'  # chỉ để so trùng
pushd backend
.venv\Scripts\python.exe -m app.audit_export export --out ..\backup\audit.jsonl
.venv\Scripts\python.exe -m app.audit_export verify --file ..\backup\audit.jsonl --manifest ..\backup\audit.jsonl.manifest.json
popd
```

Đặc điểm:
- Từ chối DSN trùng `DATABASE_URL` (exit 2) trừ `--allow-app-dsn` chỉ dùng cho test.
- Đặt `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`.
- JSONL chỉ có 8 trường audit; manifest có actor, thời điểm, bộ lọc, số dòng, nguồn (không mật khẩu),
  SHA-256, dòng đầu/cuối.
- `verify` kiểm SHA-256, số dòng và trường bắt buộc; sửa một byte bị phát hiện.

Bằng chứng staging:
- Xuất 12 dòng, SHA-256 `0588852dd9726f9f94f5e4373e1a004027c53dbc5e006f1556d37e9e7e512e47`.
- DSN ứng dụng bị từ chối, exit 2, không tạo tệp.
- DB sao phục hồi từ dump: 12/12 dòng, md5 nội dung khớp; xuất lại cho **cùng SHA-256**.

## 6. Phục hồi audit

```powershell
docker exec <pg> sh -c "pg_dump -U iprm -Fc iprm -f /tmp/staging.dump && createdb -U iprm iprm_restore && pg_restore -U iprm -d iprm_restore /tmp/staging.dump"
# đối chiếu
docker exec <pg> psql -U iprm -d iprm -Atc "select count(*) from audit_logs;"
docker exec <pg> psql -U iprm -d iprm_restore -Atc "select count(*) from audit_logs;"
# xuất lại từ DB phục hồi bằng DSN riêng và so SHA-256 với bản gốc
```

Không phục hồi đè lên DB đang chạy; luôn phục hồi vào DB sao hoặc bản sao staging. Ghi lại DB revision
`0024_twelvedata_fx_source` và SHA-256 trước/sau.

## 7. Chưa làm / điều kiện mở lại

| Mục | Trạng thái | Điều kiện |
|---|---|---|
| Tách tuyệt đối owner audit khỏi role ứng dụng | **CHƯA LÀM** | Migration role/ownership + quyền DBA được duyệt |
| Endpoint xuất audit trong ứng dụng | **CHƯA LÀM** | Có yêu cầu sản phẩm; phải ghi `admin.audit_exported` và kiểm quyền |
| Ghi sự kiện xuất audit vào DB | **KHÔNG LÀM CÓ CHỦ Ý** | Đường xuất dùng reader read-only; nhật ký xuất nằm ở manifest do vận hành lưu |
| Retention audit | **ĐÃ CHỐT (Quân, 2026-12-22)** | `365 ngày` thường / `730 ngày` xác thực; xem [bi-mat-va-du-lieu.md](bi-mat-va-du-lieu.md) (job dọn định kỳ triển khai theo môi trường) |
| Kiểm export/restore trên CI | **ĐÃ KIỂM STAGING CÔ LẬP (`1a468a4`), CHƯA TRÊN CI** | Task 4 staging `sec02-t4-stg` đã đối chiếu `85/85` dòng & SHA-256 `ddb199...` khớp; kiểm tự động trong CI vẫn chưa tích hợp |
