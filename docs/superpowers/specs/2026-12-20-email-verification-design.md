# Thiết kế: Xác thực email khi đăng ký (sẵn sàng cho Google login)

**Ngày:** 2026-12-20  
**Trạng thái:** Chờ duyệt  
**Kích thước:** Một dự án nhỏ gọn (DB migration + backend config/service/API + frontend v3 + tests)

## 1. Mục tiêu và lý do

Khi người dùng đăng ký tài khoản mới bằng email và mật khẩu, hệ thống cần xác nhận họ thực sự sở hữu email đó trước khi cho phép đăng nhập (khi bật xác thực email ở môi trường tương ứng).

Việc này giải quyết hai việc cùng lúc:
- Chặn tài khoản giả mạo email khi đăng ký bằng mật khẩu.
- Tạo sẵn cột chuẩn `users.email_verified_at` để phiên tiếp theo hoàn thiện **Google login** (local + production) có thể dựa trên cùng một khái niệm xác thực email, kể cả khi quyết định có liên kết tài khoản email đã xác thực với Google hay không.

## 2. Phạm vi (Goals / Non-goals / Anti-goals)

### Trong phạm vi (Goals)
- Thêm cột `users.email_verified_at` và bảng `email_verification_tokens`.
- Gửi email chứa link xác thực qua `app/services/mailer.py` có sẵn (dùng được với Mailpit trên local và SMTP có STARTTLS trên production).
- Chặn đăng nhập đối với tài khoản chưa xác thực khi cờ `IPRM_EMAIL_VERIFICATION_REQUIRED=true`.
- Cung cấp API xác thực token (`POST /api/v1/auth/verify-email`) và gửi lại email xác thực (`POST /api/v1/auth/resend-verification`).
- Cập nhật `v3` `LoginPage.tsx` và route mới `#/xac-thuc-email` để hiển thị trọn vẹn luồng đăng ký → chờ xác thực → bấm link → đăng nhập / gửi lại email.
- Đặt `email_verified_at = now` khi tạo tài khoản mới qua `login_with_google` (thay đổi tối thiểu để tương thích schema, không mở rộng thêm luồng Google trong phiên này).

### Ngoài phạm vi (Non-goals)
- Sửa điều kiện `_google_enabled`, cookie `secure`, redirect `/v2/#/bieu-do`, hoặc UI nút Google — dành cho phiên tiếp theo.
- Tự động liên kết tài khoản Google với tài khoản mật khẩu trùng email — dành cho phiên tiếp theo.
- Quên mật khẩu / đặt lại mật khẩu qua email.
- Gửi email dạng HTML phức tạp (dùng plain text tiếng Việt giống `price_alert_mail.py`).
- Đổi email tài khoản sau khi đã đăng ký.

### Điều cần tránh (Anti-goals)
- Không làm vỡ các test hiện có (`test_auth_pg.py`, `register_and_login`, ...) khi chạy không có SMTP/không bật cờ.
- Không lưu token xác thực dạng văn bản thuần (plaintext) trong database hoặc log.
- Không tiêu thụ token qua `GET` request (tránh trình quét link/antivirus trong email tự bấm mất hiệu lực token).
- Không để `resend-verification` làm lộ email nào đã đăng ký hay chưa (chống user enumeration).

## 3. Ràng buộc từ codebase hiện tại

- Migration mới nhất hiện tại là `0020_user_scripts` (`down_revision = "0019_user_prefs"`). Migration mới sẽ là `0021_email_verification` với `down_revision = "0020_user_scripts"`.
- `backend/app/services/mailer.py` đã hỗ trợ cả Mailpit không xác thực (`smtp://mailpit:1025`) và SMTP có `STARTTLS` + `IPRM_SMTP_USER` + `IPRM_SMTP_PASSWORD`.
- `backend/app/services/price_alert_mail.py` đã có hàm `config_problem(settings)` kiểm tra cấu hình SMTP hợp lệ.
- `backend/app/core/config.py` đã có `public_base_url` (`IPRM_PUBLIC_BASE_URL`, mặc định `https://localhost:9443`).
- `backend/app/services/auth.py` hiện có `register_user`, `login`, `login_with_google`.
- `frontend/src/v3/router.ts` định nghĩa `RouteId` dạng hash (`#/dang-nhap`, `#/tong-quan`, ...).
- `frontend/src/v3/pages/LoginPage.tsx` hiển thị form đăng nhập/đăng ký bằng tiếng Việt và `frontend/src/v3/App.tsx` chặn người dùng chưa đăng nhập vào `LoginPage`.

## 4. Các phương án đã cân nhắc (Approaches)

1. **Phương án 1 — Link xác thực + cột `email_verified_at` + cờ `IPRM_EMAIL_VERIFICATION_REQUIRED` (ĐÃ CHỌN):**
   - Dùng lại `mailer.py` và `config_problem()`.
   - Tắt cờ mặc định để toàn bộ test cũ không cần SMTP vẫn pass; bật `IPRM_EMAIL_VERIFICATION_REQUIRED=true` trên local (khi test với Mailpit) và trên production.
   - Đánh đổi: cần nhớ bật biến môi trường trên production/staging.
2. **Phương án 2 — Bắt buộc xác thực email cứng ở mọi môi trường (không có cờ tắt):**
   - Không lo quên bật cờ trên production, nhưng buộc phải sửa hàng loạt test cũ (`test_auth_pg.py`, `register_and_login`...) và local bắt buộc chạy Mailpit mới đăng ký được.

**Lý do chọn Phương án 1:** An toàn cho bảo mật, giữ nguyên test cũ, dễ kiểm thử toàn luồng thật với Mailpit trên local và SMTP thật trên production, đồng thời tạo nền tảng sạch (`users.email_verified_at`) cho phiên làm Google login tiếp theo.

## 5. Thiết kế chi tiết

### 5.1. Database — Migration `0021_email_verification`

1. Thêm cột trên bảng `users`:
   - `email_verified_at: timestamptz NULL`.
   - Backfill trong `upgrade()`: `UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL;` (mọi tài khoản cũ và tài khoản Google hiện có được coi như đã xác thực để không bị khóa).
2. Tạo bảng mới `email_verification_tokens`:
   - `id`: `UUID` PK.
   - `user_id`: `UUID` FK → `users.id` (`ON DELETE CASCADE`), `NOT NULL`, có index.
   - `token_hash`: `CHAR(64)` `NOT NULL`, `UNIQUE` (chỉ lưu hex SHA-256 của token gốc).
   - `expires_at`: `timestamptz` `NOT NULL`.
   - `used_at`: `timestamptz` `NULL`.
   - `created_at`: `timestamptz` `NOT NULL`, `server_default=now()`.

### 5.2. Cấu hình — `backend/app/core/config.py`

Thêm các biến môi trường mới:
- `email_verification_required: bool = Field(default=False, validation_alias=AliasChoices("IPRM_EMAIL_VERIFICATION_REQUIRED", "email_verification_required"))`
- `email_verification_ttl_hours: int = Field(default=24, ge=1, le=168, validation_alias=AliasChoices("IPRM_EMAIL_VERIFICATION_TTL_HOURS", "email_verification_ttl_hours"))`
- `email_verification_resend_cooldown_seconds: int = Field(default=60, ge=10, le=3600, validation_alias=AliasChoices("IPRM_EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", "email_verification_resend_cooldown_seconds"))`

Ràng buộc lúc sử dụng:
- Khi `email_verification_required=True` và `smtp_url` trống hoặc `config_problem(settings)` trả lỗi: ghi log cảnh báo và trả lỗi `503 email_provider_not_configured` (quyết định của người viết thiết kế: từ chối gửi rõ ràng thay vì tạo tài khoản bị kẹt mà không bao giờ nhận được mail).

### 5.3. Service — `backend/app/services/email_verification.py` (tách riêng cho gọn)

- `generate_token() -> tuple[str, str]`: sinh `secrets.token_urlsafe(32)` và trả `(raw_token, sha256_hex(raw_token))`.
- `build_verification_url(settings, raw_token) -> str`: tạo `{public_base_url.rstrip('/')}/#/xac-thuc-email?token={raw_token}`.
- `issue_and_send(db, *, user, settings, now, send=send_mail, request_id=None)`:
  - Vô hiệu hóa các token cũ chưa dùng của `user` (đặt `used_at = now` hoặc xóa token chưa dùng cũ — quyết định: đặt `used_at = now` để giữ dấu vết).
  - Tạo dòng `email_verification_tokens` mới với `expires_at = now + timedelta(hours=ttl_hours)`.
  - Gửi email plain text tiếng Việt qua `mailer.send_mail` với `max_attempts=1` (quyết định của người viết thiết kế: tránh treo request vượt timeout 30s của Nginx và không giữ transaction DB mở lâu; nếu lỗi tạm, người dùng có thể bấm gửi lại), tiêu đề `"Xác thực email tài khoản IPRM"` và nội dung gồm link xác thực + thời hạn hiệu lực.
  - Không commit nếu gửi thất bại: khi gọi trong `register_user` (có cờ bật), kiểm tra cấu hình SMTP hợp lệ trước; nếu `MailError` xảy ra trong quá trình đăng ký, rollback giao dịch và trả `503 email_delivery_failed` để người dùng không bị kẹt ở trạng thái có email trong DB nhưng không có mail.
  - Thêm `auth.email_verified` và `auth.verification_email_resent` vào allowlist `AUDIT_ACTIONS` trong `backend/app/services/audit.py`.
- `verify_token(db, *, raw_token, now, ip_address, request_id) -> User`:
  - Kiểm tra `raw_token` không rỗng, băm SHA-256 và truy vấn dòng token `FOR UPDATE`.
  - Hợp lệ khi tồn tại, `used_at IS NULL`, `expires_at > now`. Ngược lại ném `ApiError(400, "invalid_or_expired_token", "Liên kết xác thực không hợp lệ hoặc đã hết hạn.")`.
  - Đặt `token.used_at = now`. Nếu `user.email_verified_at is None`, đặt `user.email_verified_at = now`, `user.updated_at = now`.
  - Vô hiệu hóa các token chưa dùng khác của cùng `user` (nếu còn).
  - Ghi audit log `auth.email_verified`.
- `resend_for_email(db, *, email, settings, now, ip_address, request_id) -> None`:
  - Chuẩn hóa email; tìm `user`. Nếu không tồn tại, không active, hoặc `email_verified_at IS NOT NULL`: trả về im lặng (cùng response `200` trung tính để không lộ trạng thái tài khoản).
  - Kiểm tra `created_at` của token gần nhất: nếu chưa đủ `cooldown_seconds`, trả về im lặng (hoặc bỏ qua việc gửi, không báo lỗi lộ email).
  - Gọi `issue_and_send` và ghi audit log `auth.verification_email_resent`.

### 5.4. Cập nhật `backend/app/services/auth.py` và `backend/app/api/v1/auth.py`

- `register_user`:
  - Khi `settings.email_verification_required` là `False`: giữ nguyên hành vi cũ (tạo user `email_verified_at = None`, không gửi mail).
  - Khi `settings.email_verification_required` là `True`: kiểm tra SMTP cấu hình trước khi insert user; sau khi tạo user thì gọi `issue_and_send(...)`. Trả về `RegisterResponse` bổ sung `verification_required: bool` (mặc định `False` để tương thích ngược schema cũ).
- `login`:
  - Sau khi kiểm tra mật khẩu đúng và tài khoản không bị khóa/vô hiệu hóa: nếu `settings.email_verification_required` là `True`, `user.role != "admin"` (quyết định của người viết thiết kế: miễn kiểm tra cho tài khoản `admin` tạo qua CLI/seed để không tự khóa quản trị viên), và `user.email_verified_at is None`, **không** tạo session mà ném `ApiError(403, "email_not_verified", "Email chưa được xác thực. Vui lòng kiểm tra hộp thư hoặc yêu cầu gửi lại email xác thực.")`.
  - Ghi chú: kiểm tra sau khi xác minh mật khẩu đúng để không làm lộ trạng thái xác thực cho người đoán sai mật khẩu.
  - Khi bật `IPRM_EMAIL_VERIFICATION_REQUIRED=true` về sau trên môi trường đã có user đăng ký lúc cờ tắt, cần chạy một bước SQL backfill `UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL;` trong hướng dẫn triển khai.
- `login_with_google`:
  - Khi tạo user mới từ Google, set thêm `email_verified_at = now` (vì Google đã đảm bảo `email_verified=True` trong `validate_claims`).
- `get_current_user` (`/auth/me`):
  - Trả thêm `email_verified: bool` (`auth.user.email_verified_at is not None`) để giao diện/phiên sau có thể dùng.
- Endpoint mới trong `backend/app/api/v1/auth.py` (đều áp `Origin = enforce_allowed_origin`):
  - `POST /api/v1/auth/verify-email` body `{ "token": string }` → `200 { "verified": true }` (hoặc `400 invalid_or_expired_token`).
  - `POST /api/v1/auth/resend-verification` body `{ "email": EmailStr }` → `200 { "message": "Nếu email tồn tại và chưa được xác thực, chúng tôi đã gửi lại liên kết xác thực." }`.
  - *(Giới hạn theo IP ở tầng Nginx cho 2 endpoint này chưa thêm trong đợt này để giữ phạm vi gọn; cooldown 60s theo email được áp ở service.)*

### 5.5. Frontend `v3`

- `frontend/src/api/resources.ts` & `frontend/src/api/types.ts`:
  - Cập nhật `RegisterResponse` thêm `verification_required?: boolean`.
  - Cập nhật `AuthMe` thêm `email_verified?: boolean`.
  - Thêm `verifyEmail(token: string)` và `resendVerification(email: string)`.
- `frontend/src/v3/router.ts`:
  - Thêm `"xac-thuc-email"` vào `RouteId`.
- `frontend/src/v3/pages/VerifyEmailPage.tsx` (component mới):
  - Đọc query param `token` từ hash route `#/xac-thuc-email?token=...`.
  - Tự gọi `POST /api/v1/auth/verify-email` một lần (dùng guard tránh gọi 2 lần trong React StrictMode làm token báo đã dùng).
  - Hiển thị 3 trạng thái rõ ràng: Đang xác thực / Thành công (kèm nút **Đăng nhập**) / Lỗi hoặc hết hạn (kèm form nhập email ngắn gọn + nút **Gửi lại email xác thực**).
- `frontend/src/v3/pages/LoginPage.tsx`:
  - Khi đăng ký thành công và `response.verification_required === true`: chuyển sang trạng thái hiển thị thông báo *"Đã gửi liên kết xác thực tới {email}. Vui lòng kiểm tra hộp thư (kể cả thư rác)."* kèm nút **Gửi lại email** (có đếm ngược cooldown 60 giây trên UI) và nút quay lại Đăng nhập.
  - Khi đăng nhập trả về lỗi `email_not_verified`: hiển thị thông báo rõ ràng + nút **Gửi lại email xác thực** ngay bên cạnh, sử dụng email người dùng vừa nhập.
- `frontend/src/v3/App.tsx`:
  - Khi `route.id === "xac-thuc-email"`, render `VerifyEmailPage` (cho cả người dùng chưa đăng nhập lẫn đã đăng nhập nếu lỡ mở lại link).

### 5.6. Điểm nối cho phiên Google login tiếp theo

- `users.email_verified_at` đã có sẵn và được set đúng cho cả đăng ký email (`verify_token`) lẫn đăng nhập Google (`login_with_google`).
- `/auth/me` trả cả `email_verified` lẫn `google_linked`.
- Trong phiên sau, khi hoàn thiện Google login (local HTTPS/HTTP + redirect `v3` + thông báo lỗi trên `LoginPage`), việc quyết định có cho tự liên kết email đã xác thực hay không sẽ cực kỳ đơn giản mà không cần đụng lại migration database.

## 6. Kiểm thử (Testing)

- **Backend unit / PG tests:**
  - Migration `0021_email_verification` upgrade/downgrade và backfill đúng `email_verified_at` cho user cũ.
  - Khi `email_verification_required=False`: toàn bộ test cũ (`test_auth_pg.py`, `test_v3_google_login_pg.py`) giữ nguyên pass.
  - Khi `email_verification_required=True`:
    - Đăng ký thiếu SMTP → `503 email_provider_not_configured`, không tạo dòng user rác.
    - Đăng ký có fake `send_mail` → tạo user `email_verified_at IS NULL`, tạo token hash (không lưu raw token), trả `verification_required: true`.
    - Đăng nhập khi chưa xác thực → `403 email_not_verified` (nhưng mật khẩu sai vẫn trả `401` chung, không lộ trạng thái).
    - `POST /verify-email` thành công → set `email_verified_at`, đánh dấu `used_at`, đăng nhập được ngay; gọi lại lần 2 → `400 invalid_or_expired_token`.
    - Token hết hạn / sai → `400 invalid_or_expired_token`.
    - `POST /resend-verification` → trung tính với email lạ / email đã xác thực, tuân thủ cooldown, vô hiệu hóa token cũ khi phát token mới.
- **Frontend tests (`vitest`):**
  - `LoginPage`: hiển thị màn chờ xác thực sau khi đăng ký khi `verification_required: true`, hiển thị nút gửi lại khi lỗi `email_not_verified`.
  - `VerifyEmailPage`: trạng thái đang kiểm tra, thành công, và hết hạn.

- **Triển khai cấu hình (quyết định của người viết thiết kế):** Đợt này chỉ thêm biến môi trường vào `config.py` (mặc định `False`) và tài liệu hóa trong `.env.example`, **chưa** bật cứng `IPRM_EMAIL_VERIFICATION_REQUIRED=true` trong các file `deploy/compose*.yaml` để tránh làm lỗi môi trường nào chưa cấu hình SMTP.

## 7. Những điểm để builder tự quyết (What's left to the builder)

- Tên cụ thể của template/CSS class trên `VerifyEmailPage` sao cho khớp style hiện có của `LoginPage`.
- Cách chia nhỏ file test (`test_v3_email_verification_pg.py` vs unit test riêng).
- Cách inject `send_mail` khi test (dùng `app.dependency_overrides` hoặc monkeypatch hàm gửi trong `email_verification.py`).
