# Bí mật và dữ liệu (SEC-02)

Tài liệu này là danh mục, quyền tối thiểu, runbook và chính sách dữ liệu của lượt SEC-02. Các quyết định
retention đánh dấu **CHỜ CHỦ DỰ ÁN** chưa được chốt.

## 1. Danh mục bí mật

Không ghi giá trị thật vào tài liệu, image hay log. Tên biến theo `backend/app/core/config.py` và
`deploy/.env.example`.

| Bí mật | Mục đích | Nơi lưu | Nơi dùng | Quyền tối thiểu | Xoay | Thu hồi |
|---|---|---|---|---|---|---|
| `SECRET_KEY` | Ký phiên/CSRF (HMAC) | `deploy/.env` hoặc env của orchestrator | backend, worker, maintenance, feed | Chỉ tiến trình ứng dụng; không cấp cho client | Sinh khóa mới bằng `deploy/gen-secrets`; đổi phá toàn bộ phiên (chấp nhận) | Thu hồi = thay khóa; xóa phiên cũ nếu cần |
| `POSTGRES_PASSWORD` | Mật khẩu role DB ứng dụng | `deploy/.env` | postgres, backend, worker, maintenance, migrate | Chỉ mạng compose nội bộ; không publish DB | `ALTER ROLE ... PASSWORD` + cập nhật env + recreate | Đổi mật khẩu, thu hồi phiên DB đang mở |
| `IPRM_SMTP_USER` / `IPRM_SMTP_PASSWORD` | Xác thực SMTP | env ngoài Git | backend, worker, feed | Tài khoản gửi thư riêng, hạn chế IP/quota | Nhà cung cấp SMTP | Xóa app password, tắt tài khoản gửi |
| `ANTHROPIC_API_KEY` | Gọi trợ lý AI | env ngoài Git | backend/worker | Khóa riêng môi trường, quota | Anthropic console | Revoke key |
| `TWELVE_DATA_API_KEY` | Giá cổ phiếu (V2) | env ngoài Git | backend/worker | Khóa riêng, không gửi xuống client | Twelve Data | Revoke |
| `IPRM_TWELVE_DATA_FX_API_KEY` | FX EURUSD (V3) | env ngoài Git | feed | Khóa riêng, chỉ tiến trình feed | Twelve Data | Revoke |
| `IPRM_FRED_API_KEY` | Lịch USD qua FRED | env ngoài Git | feed/worker | Khóa riêng, chỉ server | FRED | Revoke |
| `IPRM_TRADING_ECONOMICS_API_KEY` | Lịch USD qua Trading Economics | env ngoài Git | feed/worker | Khóa riêng | Nhà cung cấp | Revoke |
| `IPRM_GOOGLE_CLIENT_SECRET` | OAuth Google | env ngoài Git | backend | Client bí mật, redirect URI hẹp | Google Cloud Console | Rotate/disable client |
| Khóa riêng TLS (`key.pem`) | HTTPS biên | Volume TLS read-only, quyền 0600 | edge | Chỉ edge đọc; không vào image | CA cấp mới | Thu hồi chứng chỉ tại CA, thay volume |
| Mật khẩu `iprm_audit_reader` | Xuất audit vận hành | Ngoài Git, env của người vận hành | công cụ `app.audit_export` | **Chỉ SELECT `audit_logs`**, read-only | Đổi mật khẩu bằng DBA | `ALTER ROLE ... NOLOGIN`/đổi mật khẩu |
| Mật khẩu PostgreSQL thử | Test cục bộ | Không commit | test container | Chỉ DB thử | Bỏ container | Xóa container |

Runbook cấp/xoay/thu hồi:
1. Xác định bí mật theo bảng, ghi người yêu cầu và lý do (`request_id`/ticket) - không ghi giá trị.
2. Cấp mới ở nhà cung cấp/`deploy/gen-secrets`; lưu ngoài Git với quyền hạn chế.
3. Cập nhật env của đúng service, `docker compose up -d <service>` (không dùng `restart` vì giữ env cũ).
4. Kiểm `/api/v1/health` và luồng liên quan; đọc log đã lọc để chắc không lộ.
5. Thu hồi bí mật cũ ở nguồn; xóa khỏi mọi tệp tạm.
6. Ghi audit event liên quan (`auth.sessions_revoked`, `auth.session_revoked`, ...) và lưu biên bản.

Diễn tập trong SEC-02: dùng credential thử (DB thử, role reader thử, mật khẩu admin thử) để chạy
cấp → dùng → thu hồi/đổi → xuất audit. Không dùng bí mật nhà cung cấp thật.

## 2. Danh mục dữ liệu

| Nhóm | Bảng/vị trí | Phân loại | Nội dung | Truy cập hợp lệ |
|---|---|---|---|---|
| Tài khoản | `users` | PII | Email, tên hiển thị, hash mật khẩu, `google_sub`, trạng thái/khóa | Ứng dụng; admin qua API có kiểm quyền; DBA |
| Phiên | `sessions` | Xác thực | Hash token phiên, UA rút gọn, IP, thời hạn | Ứng dụng/người dùng sở hữu |
| Đặt lại mật khẩu | `password_reset_tokens` | Xác thực | Hash token, hạn, đã dùng | Ứng dụng |
| Đếm đăng nhập sai | `login_attempts` | Xác thực/vận hành | Email chuẩn hóa hoặc IP, số lần, khóa đến |
| Audit | `audit_logs` | Vận hành/nhạy cảm | Actor, hành động, đối tượng, thời điểm, IP, request_id, details đã lọc | Reader vận hành (SELECT); ứng dụng (ghi); admin UI theo quyền |
| Danh mục | `portfolios`, `transactions`, `assets`, `instruments`, ... | Tài chính | Danh mục, giao dịch, mã | Người dùng sở hữu; admin có kiểm quyền |
| Báo cáo | `report_jobs`, volume `iprm_reports` | Tài chính | Tệp PDF/XLSX đã tạo | Người sở hữu qua API; worker ghi |
| Nhập sao kê | bảng import + tệp tạm | Tài chính | Sao kê người dùng tải lên | Người sở hữu |
| Thị trường | `candles`, `live_quotes`, `economic_events`, ... | Công khai/nội bộ | Giá, lịch | Toàn hệ thống |
| Cá nhân hóa | `chart_drawings`, `user_scripts`, `user_prefs`, `risk_profiles` | PII/nội dung | Bản vẽ, script, tùy chọn | Người sở hữu |
| AI | lịch sử tóm tắt/usage (nếu bật) | Nội dung | Câu hỏi/trả lời | Người sở hữu; hạn mức |
| Sao lưu | `deploy/backups/*.dump`, tar báo cáo | Toàn bộ | Bản sao DB/volume | DBA/vận hành |

### 2.1 Retention

| Nhóm | Đề xuất kỹ thuật | Trạng thái |
|---|---|---|
| Phiên hết hạn/thu hồi/rảnh quá lâu | Xóa bằng `maintenance purge-sessions` (đang chạy mỗi giờ) | Đã có cơ chế |
| Đếm đăng nhập sai hết hiệu lực | Xóa bằng `purge-login-attempts` | Đã có cơ chế |
| Audit | **365 ngày** cho sự kiện vận hành thường; **730 ngày** (2 năm) cho sự kiện xác thực/credential (`auth.*`); không xóa tay để che dấu | **ĐÃ CHỐT (Quân, 2026-12-22)** |
| Báo cáo đã tạo | **90 ngày** | **ĐÃ CHỐT (Quân, 2026-12-22)** |
| Sao lưu | **30 ngày** luân phiên | **ĐÃ CHỐT (Quân, 2026-12-22)** |
| Tệp nhập sao kê | **Xóa ngay sau khi commit** lô nhập | **ĐÃ CHỐT (Quân, 2026-12-22)** |
| Dữ liệu thị trường | **Giữ theo nhu cầu tính toán lịch sử** (không tự xóa) | **ĐÃ CHỐT (Quân, 2026-12-22)** |

Chính sách retention trên đã được Chủ dự án (**Quân**) chốt ngày 2026-12-22. Khi triển khai job dọn bổ sung cho báo cáo/sao lưu theo chu kỳ này, cấu hình tương ứng với từng môi trường vận hành.

### 2.2 Truy cập, xóa và sự cố

- **Yêu cầu truy cập:** người dùng gửi yêu cầu; vận hành xác minh danh tính; xuất dữ liệu của chính người đó
  (không kèm hash mật khẩu/token) qua kênh riêng; ghi ticket và `request_id`.
- **Yêu cầu xóa:** xóa/ẩn dữ liệu cá nhân khi không vướng nghĩa vụ lưu trữ tài chính/audit; giữ audit tối thiểu
  đã lọc; xóa tệp báo cáo và bản sao liên quan; ghi biên bản. Không xóa `audit_logs` để che dấu thao tác.
- **Sự cố rò rỉ:** (1) cô lập service/bí mật, (2) thu hồi/xoay bí mật, (3) giữ log/audit của khoảng thời gian
  liên quan, (4) đánh giá phạm vi, (5) thông báo theo quy định, (6) hậu kiểm và thêm kiểm thử hồi quy.
  Không dán bí mật thật vào ticket; chỉ dùng dấu thử.
- **Phục hồi:** `deploy/backup.*` và runbook [rollback-runbook.md](rollback-runbook.md); kiểm SHA-256 và số dòng
  sau phục hồi.

## 3. Allowlist trường log

| Nguồn | Được ghi | Không được ghi |
|---|---|---|
| Edge Nginx | IP, phương thức, `$uri` (không query), mã trạng thái, request_id, thời gian | Query, Referer, User-Agent, cookie, Authorization, thân |
| Backend Uvicorn access | IP, phương thức, **đường dẫn không query**, mã trạng thái | Query, header, cookie, thân |
| Backend lỗi ứng dụng | `request_id`, loại lỗi, phương thức, đường dẫn không query | Thông điệp ngoại lệ SQL, tham số, email, hash, token |
| Frontend tĩnh | Không ghi access log (`access_log off`) | Tất cả |
| Audit | Actor, action, entity, thời điểm, IP, request_id, details allowlist | Mật khẩu/hash/token/email trong details (bị `audit.record` từ chối) |
| CI artifact | Scan/SBOM/định danh image; secret scan redacted | Nội dung `.env`, khóa, mật khẩu |

Dấu thử `SEC02MARKER123`: 0 lần trong log edge, backend, frontend và bản xuất audit. CI artifact chưa kiểm
vì chưa có CI run.
