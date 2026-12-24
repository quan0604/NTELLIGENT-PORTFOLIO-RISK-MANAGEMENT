# Thiết kế: Quên mật khẩu qua email và Đổi mật khẩu trong Hồ sơ

**Ngày:** 2026-12-20  
**Trạng thái:** Đã duyệt  
**Kích thước:** Một dự án nhỏ gọn (DB migration `0022_password_reset` + backend config/service/API/audit + frontend `v3` LoginPage, ResetPasswordPage, ProfilePage + tests)

## 1. Mục tiêu và lý do

Hiện tại nút **Quên mật khẩu** trên `frontend/src/v3/pages/LoginPage.tsx` chỉ hiển thị thông báo tĩnh `"Liên hệ quản trị viên để đặt lại mật khẩu."`, trong khi hệ thống chưa có API đặt lại mật khẩu (kể cả ở trang quản trị) và trang Hồ sơ (`#/ho-so`) cũng chưa có chức năng đổi mật khẩu cho người dùng đang đăng nhập.

Đợt này hoàn thiện cả hai luồng quản lý mật khẩu tự phục vụ:
- **Quên mật khẩu (chưa đăng nhập):** Cho phép người dùng tự khôi phục tài khoản qua liên kết dùng một lần gửi về email, tận dụng hạ tầng SMTP (`mailer.py`) và mô hình token đã dùng cho xác thực email.
- **Đổi mật khẩu (đã đăng nhập):** Cho phép người dùng có mật khẩu tự đổi mật khẩu trong trang Hồ sơ (`#/ho-so`), đồng thời thu hồi các phiên trên thiết bị khác để bảo vệ tài khoản.

## 2. Phạm vi (Goals / Non-goals / Anti-goals)

### Trong phạm vi (Goals)
- Thêm bảng `password_reset_tokens` qua migration `0022_password_reset` (tách biệt với `email_verification_tokens`).
- Thêm cấu hình TTL (mặc định 30 phút) và cooldown gửi lại (mặc định 60 giây) trong `backend/app/core/config.py` và ghi chú trong `backend/.env.example`.
- Thêm service `backend/app/services/password_reset.py` và 2 endpoint công khai:
  - `POST /api/v1/auth/forgot-password`: yêu cầu gửi email đặt lại mật khẩu.
  - `POST /api/v1/auth/reset-password`: đặt mật khẩu mới bằng token một lần, gỡ khóa tạm, thu hồi toàn bộ phiên cũ và đánh dấu email đã xác thực nếu trước đó chưa xác thực.
- Xử lý đúng 3 loại tài khoản đặc biệt trong luồng Quên mật khẩu:
  - Tài khoản `admin`: chặn đặt lại mật khẩu qua email (không gửi mail, vẫn trả phản hồi trung tính trên API).
  - Tài khoản chỉ đăng nhập bằng Google (`password_hash == '!google'`): không tạo token/không đặt mật khẩu; gửi email nhắc dùng nút **Tiếp tục với Google** (có cooldown), vẫn trả phản hồi trung tính trên API.
  - Tài khoản mật khẩu chưa xác thực email (`email_verified_at IS NULL`): khi đặt lại mật khẩu thành công thì tự đánh dấu `email_verified_at = now`.
- Thêm `change_password` trong `backend/app/services/auth.py` và endpoint `POST /api/v1/auth/change-password` (`CsrfAuth`): xác minh mật khẩu hiện tại, áp chính sách mật khẩu mới (khác mật khẩu cũ), giữ nguyên phiên hiện tại và thu hồi mọi phiên khác của tài khoản đó, đồng thời vô hiệu hóa các token đặt lại mật khẩu đang mở (nếu có).
- Mở rộng `GET /api/v1/auth/me` trả thêm `has_password: bool` để giao diện Hồ sơ biết tài khoản có dùng mật khẩu hay chỉ đăng nhập bằng Google.
- Cập nhật giao diện `v3`:
  - `LoginPage.tsx`: chuyển nút **Quên mật khẩu** sang chế độ nhập email đặt lại mật khẩu (kèm thông báo trung tính, cooldown 60 giây và nút quay lại Đăng nhập).
  - `ResetPasswordPage.tsx` + route công khai `#/dat-lai-mat-khau`: nhập mật khẩu mới + nhập lại mật khẩu, xử lý token thiếu/hết hạn/đã dùng và trạng thái thành công kèm nút **Đăng nhập**.
  - `ProfilePage.tsx`: thêm thẻ **Mật khẩu** cho phép đổi mật khẩu (khi `has_password === true`) hoặc hiển thị ghi chú tài khoản chỉ đăng nhập bằng Google (khi `has_password === false`).
- Ghi audit log cho cả 3 sự kiện mới và cập nhật đầy đủ unit test, PostgreSQL integration test, Vitest và E2E test liên quan.

### Ngoài phạm vi (Non-goals)
- Cho phép tài khoản chỉ dùng Google đặt mật khẩu mới lần đầu (cả qua Quên mật khẩu lẫn trong Hồ sơ).
- Cho phép tài khoản `admin` tự đặt lại mật khẩu qua email (quản trị viên tiếp tục dùng công cụ phía server/CLI; vẫn được đổi mật khẩu khi đã đăng nhập trong Hồ sơ).
- Chức năng quản trị viên đặt lại mật khẩu hộ người dùng trong trang Quản trị.
- Dùng mã OTP 6 số thay cho liên kết đặt lại mật khẩu.
- Gửi email HTML phức tạp (dùng plain text tiếng Việt nhất quán với `email_verification.py` và `price_alert_mail.py`).
- Giới hạn tần suất theo IP ở tầng Nginx (chỉ áp cooldown theo tài khoản ở tầng service, giống `resend-verification`).

### Điều cần tránh (Anti-goals)
- Không lưu token đặt lại mật khẩu dạng văn bản thuần (plaintext) trong database hoặc log.
- Không tiêu thụ token qua `GET` request (tránh trình quét link email làm mất hiệu lực token).
- Không để `forgot-password` làm lộ email nào đã đăng ký, là `admin`, bị vô hiệu hóa hay chỉ dùng Google (chống user enumeration).
- Không giữ kết nối DB hoặc khóa hàng (row lock) trong lúc chạy băm/xác minh Argon2id (giữ đúng quy tắc `login_slot` + `db.rollback()` trước khi hash như `auth.py`).
- Không làm vỡ luồng và bộ test của `email_verification`, `google_login` hay `auth` hiện có.

## 3. Ràng buộc từ codebase hiện tại

- Migration mới nhất là `0021_email_verification` (`backend/migrations/versions/0021_email_verification.py`). Migration mới sẽ là `0022_password_reset` với `down_revision = "0021_email_verification"`. Test `compare_metadata` yêu cầu model trong `backend/app/db/models.py` khớp hoàn toàn với migration.
- `backend/app/services/mailer.py` đã hỗ trợ Mailpit không xác thực (`smtp://127.0.0.1:1025` / `smtp://mailpit:1025`) và SMTP có `STARTTLS` + `IPRM_SMTP_USER` + `IPRM_SMTP_PASSWORD`.
- `backend/app/services/price_alert_mail.py` cung cấp `config_problem(settings)` kiểm tra cấu hình SMTP hợp lệ.
- `backend/app/core/security.py` cung cấp `hash_password`, `verify_password`, và `backend/app/api/deps.py` cung cấp `login_slot(settings)` giới hạn đồng thời Argon2id.
- Tài khoản tạo qua Google trong `backend/app/services/auth.py` (`login_with_google`) có `password_hash = "!google"`.
- `backend/app/services/audit.py` có allowlist `AUDIT_ACTIONS` và cấm lưu `password`, `password_hash`, `token`, `email` trong `details`.
- `frontend/src/api/client.ts` tự phát sự kiện `SESSION_EXPIRED_EVENT` nếu API trả `401` với mã `session_expired` hoặc `unauthenticated`; do đó lỗi sai mật khẩu hiện tại ở `change-password` dùng `400 invalid_current_password` để không làm văng phiên.
- `frontend/src/v3/router.ts` dùng hash routing và `isPublicRoute(id)`; `frontend/src/v3/App.tsx` tự chuyển hướng `signed-in` khỏi `dang-nhap` về `tong-quan`.
- Các test hiện tại đang kiểm tra thông báo cũ `"Liên hệ quản trị viên để đặt lại mật khẩu."`: `frontend/src/v3/pages/login.test.tsx` và `frontend/e2e/v3-ho-so.e2e.ts` — cần cập nhật khớp hành vi mới.

## 4. Các phương án đã cân nhắc (Approaches)

1. **Phương án 1 — Tách bảng `password_reset_tokens` và service `password_reset.py` riêng, thêm `change_password` trong `auth.py` (ĐÃ CHỌN):**
   - Tách biệt hoàn toàn token đặt lại mật khẩu và token xác thực email ở tầng DB lẫn service.
   - Không chạm vào bảng `email_verification_tokens` và bộ test xác thực email vừa hoàn thiện.
   - Đánh đổi: lặp lại khoảng vài chục dòng helper sinh/hash token và gửi mail cơ bản so với `email_verification.py`.
2. **Phương án 2 — Gộp chung bảng `auth_tokens` có cột phân loại `purpose`:**
   - Giảm lặp lại phần quản lý token, nhưng phải sửa bảng/migration của tính năng xác thực email đã xong và luôn phải kiểm tra chặt `purpose` ở mọi truy vấn để tránh nhầm lẫn token giữa hai luồng.
3. *(Đã loại)* **Token ký không trạng thái (HMAC/JWT không lưu DB):** Không bảo đảm dùng một lần (one-time use), không thu hồi được token cũ khi gửi lại hoặc khi đổi mật khẩu, và không kiểm soát được cooldown.

**Lý do chọn Phương án 1:** An toàn tuyệt đối về cách ly token, bám đúng cấu trúc hiện có của dự án và không gây xáo trộn phần xác thực email đang ổn định.

## 5. Thiết kế chi tiết

### 5.1. Database — Migration `0022_password_reset` & `backend/app/db/models.py`

Tạo bảng mới `password_reset_tokens` và model SQLAlchemy `PasswordResetToken`:
- `id`: `UUID(as_uuid=True)` PK.
- `user_id`: `UUID(as_uuid=True)` FK → `users.id` (`ON DELETE CASCADE`), `NOT NULL`.
- `token_hash`: `CHAR(64)` `NOT NULL`, `UNIQUE` (chỉ lưu hex SHA-256 của token thô).
- `expires_at`: `DateTime(timezone=True)` `NOT NULL`.
- `used_at`: `DateTime(timezone=True)` `NULL`.
- `created_at`: `DateTime(timezone=True)` `NOT NULL`, `server_default=text("now()")`.
- Index: `ix_password_reset_tokens_user_id` trên cột `user_id`.

### 5.2. Cấu hình — `backend/app/core/config.py` & `backend/.env.example`

Thêm 2 biến môi trường (quyết định của người viết thiết kế về biên giá trị hợp lệ):
- `password_reset_ttl_minutes: int = Field(default=30, ge=5, le=1440, validation_alias=AliasChoices("IPRM_PASSWORD_RESET_TTL_MINUTES", "password_reset_ttl_minutes"))`
- `password_reset_cooldown_seconds: int = Field(default=60, ge=10, le=3600, validation_alias=AliasChoices("IPRM_PASSWORD_RESET_COOLDOWN_SECONDS", "password_reset_cooldown_seconds"))`

Ghi chú hai biến trên (ở dạng comment với giá trị mặc định) trong `backend/.env.example`.

### 5.3. Quy tắc nhận diện tài khoản có mật khẩu & Audit

- Trong `backend/app/services/auth.py`, thêm helper `has_usable_password(user: User) -> bool`: trả `bool(user.password_hash and not user.password_hash.startswith("!"))` (trả `False` cho sentinel `"!google"` của tài khoản chỉ đăng nhập Google, trả `True` cho mọi hash Argon2id hợp lệ).
- Trong `backend/app/services/audit.py`, thêm 3 action vào `AUDIT_ACTIONS`:
  - `"auth.password_reset_requested"`
  - `"auth.password_reset_completed"`
  - `"auth.password_changed"`

### 5.4. Service — `backend/app/services/password_reset.py`

- **Hằng số thông báo:**
  - `FORGOT_PASSWORD_MESSAGE = "Nếu email tồn tại trong hệ thống, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Vui lòng kiểm tra hộp thư (kể cả thư rác)."`
  - `INVALID_RESET_TOKEN_MESSAGE = "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."`
  - `SMTP_NOT_CONFIGURED_MESSAGE = "Hệ thống gửi email chưa được cấu hình. Vui lòng thử lại sau."`
- **`build_reset_url(settings, raw_token) -> str`:** `{settings.public_base_url.rstrip('/')}/#/dat-lai-mat-khau?{urlencode({'token': raw_token})}`.
- **`require_smtp_ready(settings) -> None`:** Kiểm tra `settings.smtp_url.strip()` không rỗng và `config_problem(settings) is None`; nếu không đạt, ghi log cảnh báo và ném `ApiError(503, "email_provider_not_configured", SMTP_NOT_CONFIGURED_MESSAGE)`.
- **`request_reset(db, *, email, settings, now, ip_address, request_id, send=None) -> None`:**
  1. Gọi `require_smtp_ready(settings)` **trước khi truy vấn user** (quyết định của người viết thiết kế: mọi email đều nhận `503` như nhau khi server chưa cấu hình SMTP, nên vừa báo lỗi rõ cho người vận hành vừa không làm lộ email nào tồn tại).
  2. Chuẩn hóa email (`normalize_email`), truy vấn `User` kèm `WITH FOR UPDATE`.
  3. Nếu `user is None`, `not user.is_active`, hoặc `user.role == "admin"`: kết thúc im lặng (endpoint vẫn trả `200` với `FORGOT_PASSWORD_MESSAGE`).
  4. **Nhánh tài khoản chỉ dùng Google (`not has_usable_password(user)`):**
     - Kiểm tra cooldown dựa trên `AuditLog.occurred_at` gần nhất của `actor_user_id == user.id` với `action == "auth.password_reset_requested"` (quyết định của người viết thiết kế: tránh spam mail nhắc Google mà không cần thêm bảng phụ). Nếu `now - latest < cooldown`, kết thúc im lặng.
     - Gửi email plain text tiếng Việt tiêu đề `"Hướng dẫn đăng nhập tài khoản IPRM"`, nội dung thông báo tài khoản đang sử dụng đăng nhập Google và kèm đường dẫn đăng nhập `{public_base_url}/#/dang-nhap` (`max_attempts=1`).
     - Nếu `MailError`: ghi log cảnh báo, `db.rollback()`, kết thúc im lặng (không trả `503` riêng cho email tồn tại để chống dò tài khoản).
     - Ghi audit `auth.password_reset_requested` với `details={"delivery": "google_only_reminder"}`, `db.commit()`.
  5. **Nhánh tài khoản có mật khẩu (`has_usable_password(user)`):**
     - Kiểm tra cooldown dựa trên `PasswordResetToken.created_at` gần nhất của `user.id`. Nếu chưa đủ `password_reset_cooldown_seconds`, kết thúc im lặng.
     - Vô hiệu hóa các token đặt lại mật khẩu chưa dùng cũ của `user.id` (`used_at = now`).
     - Tạo token ngẫu nhiên `secrets.token_urlsafe(32)`, lưu `token_hash = sha256_hex(raw_token)` vào `password_reset_tokens` với `expires_at = now + timedelta(minutes=settings.password_reset_ttl_minutes)`, `db.flush()`.
     - Gửi email plain text tiếng Việt tiêu đề `"Đặt lại mật khẩu tài khoản IPRM"`, nội dung chứa `build_reset_url(settings, raw_token)`, thời hạn hiệu lực (tính theo phút) và lưu ý chỉ dùng một lần (`max_attempts=1`).
     - Nếu `MailError`: ghi log cảnh báo, `db.rollback()`, kết thúc im lặng.
     - Ghi audit `auth.password_reset_requested` với `details={"delivery": "reset_link"}`, `db.commit()`.
- **`invalidate_open_tokens(db, *, user_id, now) -> None`:** Đánh dấu `used_at = now` cho mọi dòng `password_reset_tokens` chưa dùng của `user_id` (dùng trong cả `request_reset`, `reset_password` và `change_password`).
- **`reset_password(db, *, raw_token, new_password, now, ip_address, request_id) -> User`:**
  1. Làm sạch `raw_token.strip()`; nếu rỗng → `400 invalid_or_expired_token`.
  2. Tra cứu sơ bộ `PasswordResetToken` theo `hash_token(cleaned)` và `User`: kiểm tra token tồn tại, `used_at is None`, `expires_at > now`, và user tồn tại, `is_active`, `role != "admin"`, `has_usable_password(user)`. Nếu không thỏa → `db.rollback()` và ném `400 invalid_or_expired_token`.
  3. Kiểm tra chính sách mật khẩu `password_policy_details(new_password, user.email)` (đổi tên trường báo lỗi sang `"new_password"`). Nếu vi phạm → `db.rollback()` và ném `422 validation_error`.
  4. `db.rollback()` trước khi gọi `hash_password(new_password)` (không giữ kết nối DB/row lock trong lúc Argon2id chạy).
  5. Mở lại giao dịch, khóa `PasswordResetToken` và `User` bằng `WITH FOR UPDATE` (theo thứ tự nhất quán `User` rồi `PasswordResetToken` để tránh deadlock; đọc `user_id` từ bước 2 trước khi khóa). Kiểm tra lại lần nữa token vẫn `used_at is None`, `expires_at > now`, user vẫn `is_active`, `role != "admin"`, `has_usable_password(user)`; nếu không thỏa → `db.rollback()` và ném `400 invalid_or_expired_token`.
  6. Cập nhật:
     - `user.password_hash = new_hash`
     - `user.failed_login_count = 0`
     - `user.locked_until = None`
     - Nếu `user.email_verified_at is None`: đặt `user.email_verified_at = now`
     - `user.updated_at = now`
     - Đặt `token_row.used_at = now` và vô hiệu hóa mọi token đặt lại mật khẩu còn mở của `user.id`.
     - Thu hồi toàn bộ phiên đang hoạt động của `user.id`: `UPDATE sessions SET revoked_at = now WHERE user_id = user.id AND revoked_at IS NULL`.
     - Ghi audit `auth.password_reset_completed`.
     - `db.commit()` và trả `user`.

### 5.5. Service & API cho Đổi mật khẩu và Auth — `backend/app/services/auth.py` & `backend/app/api/v1/auth.py`

- **`auth_service.change_password(db, *, user_id, current_session_id, current_password, new_password, now, ip_address, request_id) -> int`:**
  1. Đọc `User` theo `user_id`. Nếu không tồn tại hoặc không active → `401 session_expired`.
  2. Nếu `not has_usable_password(user)` → `db.rollback()`, ném `ApiError(400, "password_not_set", "Tài khoản này đang đăng nhập bằng Google và chưa có mật khẩu.")`.
  3. Lưu `old_hash = user.password_hash` và `user_email = user.email`, sau đó `db.rollback()` trước khi xác minh mật khẩu hiện tại bằng `verify_password(old_hash, current_password)`.
  4. Nếu sai mật khẩu hiện tại → ném `ApiError(400, "invalid_current_password", "Mật khẩu hiện tại không đúng.")`.
  5. Kiểm tra chính sách mật khẩu `password_policy_details(new_password, user_email)` (đổi tên trường lỗi sang `"new_password"`); nếu `new_password == current_password` thêm lỗi `field_detail("new_password", "same_as_current", "Mật khẩu mới phải khác mật khẩu hiện tại.")`. Nếu có lỗi → ném `422 validation_error`.
  6. Chạy `new_hash = hash_password(new_password)` ngoài giao dịch DB.
  7. Khóa `User` bằng `WITH FOR UPDATE`: kiểm tra lại `user.is_active` và `user.password_hash == old_hash` (nếu mật khẩu vừa bị thay đổi đồng thời bởi request khác, ném `400 invalid_current_password`).
  8. Cập nhật `user.password_hash = new_hash`, `user.updated_at = now`.
  9. Vô hiệu hóa các token đặt lại mật khẩu chưa dùng của `user.id` (`password_reset.invalidate_open_tokens`).
  10. Thu hồi mọi phiên khác (giữ nguyên `current_session_id`):
      `UPDATE sessions SET revoked_at = now WHERE user_id = user.id AND id != current_session_id AND revoked_at IS NULL`
      và đếm số phiên bị thu hồi (`revoked_other_sessions`).
  11. Ghi audit `auth.password_changed` với `details={"revoked_other_sessions": revoked_other_sessions}`.
  12. `db.commit()` và trả `revoked_other_sessions`.

- **Cập nhật `backend/app/schemas/auth.py` và `backend/app/api/v1/auth.py`:**
  - `AuthMeOut` thêm `has_password: bool = True`; `/auth/me` trả `has_password=auth_service.has_usable_password(auth.user)`.
  - `POST /api/v1/auth/forgot-password` (`_origin: Origin`):
    - Body `ForgotPasswordRequest`: `{ "email": EmailStr }` (`extra="forbid"`, chuẩn hóa email).
    - Response `200 ForgotPasswordResponse`: `{ "message": FORGOT_PASSWORD_MESSAGE }`.
  - `POST /api/v1/auth/reset-password` (`_origin: Origin`, bọc trong `with login_slot(settings):`):
    - Body `ResetPasswordRequest`: `{ "token": str (1..256), "new_password": str (10..128) }` (`extra="forbid"`, kiểm ký tự hợp lệ).
    - Khi thành công: xóa cookie phiên nếu đang có (`clear_session_cookie(response, settings=settings)` — quyết định của người viết thiết kế để nếu trình duyệt đang có cookie phiên cũ của chính người dùng thì lần kiểm `/auth/me` kế tiếp trả `unauthenticated` sạch sẽ thay vì báo phiên hết hạn).
    - Response `200 ResetPasswordResponse`: `{ "reset": true }`.
  - `POST /api/v1/auth/change-password` (`auth: CsrfAuth`, bọc trong `with login_slot(settings):`):
    - Body `ChangePasswordRequest`: `{ "current_password": str (1..128), "new_password": str (10..128) }` (`extra="forbid"`, kiểm ký tự hợp lệ).
    - Response `200 ChangePasswordResponse`: `{ "changed": true, "revoked_other_sessions": int }`.

### 5.6. Frontend `v3`

- **API client (`frontend/src/api/resources.ts`, `frontend/src/api/types.ts`, `frontend/src/v3/pages/profile-api.ts`):**
  - Thêm `has_password?: boolean` vào `AuthMeInfo`.
  - Thêm `requestPasswordReset(email: string)`, `resetPassword(token: string, newPassword: string)`, `changePassword(currentPassword: string, newPassword: string, csrfToken: string)`.
- **Router (`frontend/src/v3/router.ts` & `frontend/src/v3/App.tsx`):**
  - Thêm `"dat-lai-mat-khau"` vào `ROUTE_IDS` và `isPublicRoute`.
  - Trong `V3Workspace` (`frontend/src/v3/App.tsx`), xử lý `route.id === "dat-lai-mat-khau"` trước nhánh kiểm tra `session.status` (giống `"xac-thuc-email"`), render `ResetPasswordPage` với `token={route.params.get("token")}`, `onGoToLogin={() => navigate("dang-nhap")}`, `onPasswordReset={() => session.retry()}` (quyết định của người viết thiết kế: nếu người dùng đang đăng nhập ở trình duyệt đó mà mở link reset, `session.retry()` đồng bộ lại trạng thái `signed-out` sau khi cookie đã xóa để bấm "Đăng nhập" không bị redirect ngược về `#/tong-quan`).
- **`frontend/src/v3/pages/LoginPage.tsx`:**
  - Mở rộng `Mode = "login" | "register" | "forgot"`.
  - Bấm liên kết **Quên mật khẩu** ở tab Đăng nhập chuyển sang `mode = "forgot"` (giữ sẵn email nếu người dùng đã gõ ở ô Email, xóa mật khẩu/lỗi cũ).
  - Ở `mode = "forgot"`:
    - Tiêu đề `"Quên mật khẩu"`, mô tả ngắn *"Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu."*
    - Ô nhập `Email`, nút chính `"Gửi liên kết đặt lại"` (hoặc `"Gửi lại sau (Ns)"` khi đang trong cooldown 60 giây), và nút/liên kết `"Quay lại đăng nhập"`.
    - Kiểm tra email rỗng phía client; khi gửi thành công hiển thị thông báo trung tính từ server và bật đếm ngược 60 giây. Khi lỗi (ví dụ `503 email_provider_not_configured` hoặc lỗi mạng) hiển thị thông báo lỗi rõ ràng qua `messageWithRequestId`.
  - Bỏ hằng số thông báo tĩnh cũ `FORGOT_PASSWORD_NOTICE` không còn dùng.
- **`frontend/src/v3/pages/ResetPasswordPage.tsx` (component mới):**
  - Dùng cùng bố cục hai cột (`auth-wrap`, `auth-art`, `auth-card`) như `VerifyEmailPage.tsx` và `LoginPage.tsx`.
  - Nếu thiếu `token` trong URL: hiển thị ngay trạng thái lỗi `"Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."` kèm nút `"Quay lại đăng nhập"`.
  - Nếu có `token`: hiển thị form gồm **Mật khẩu mới**, **Nhập lại mật khẩu mới**, nút `"Đặt lại mật khẩu"` và nút `"Quay lại đăng nhập"`.
  - Kiểm tra phía client trước khi gửi: tối thiểu 10 ký tự, tối đa 128 ký tự, nhập lại phải khớp.
  - Khi gửi thành công: gọi `onPasswordReset?.()`, chuyển sang trạng thái thành công *"Đặt lại mật khẩu thành công. Bạn có thể đăng nhập bằng mật khẩu mới."* kèm nút chính `"Đăng nhập"`.
  - Khi API trả `invalid_or_expired_token` (400): hiển thị lỗi rõ ràng kèm nút `"Yêu cầu liên kết mới"` (đưa về `#/dang-nhap` hoặc gợi ý quay lại Đăng nhập → Quên mật khẩu). Khi API trả `422` (ví dụ `same_as_email`): hiển thị chi tiết lỗi mật khẩu từ `ApiError.details[0]?.message`.
- **`frontend/src/v3/pages/ProfilePage.tsx`:**
  - Thêm một `<section className="card">` mới có tiêu đề **`Mật khẩu`** (đặt ngay dưới thẻ **Tài khoản** hoặc trên thẻ **Phiên đăng nhập** — đề xuất đặt ngay dưới thẻ **Tài khoản**).
  - Khi `account?.has_password === false`: hiển thị dòng ghi chú ngắn *"Tài khoản này đang đăng nhập bằng Google nên không sử dụng mật khẩu riêng."* (không hiện form).
  - Khi `account?.has_password !== false` (mặc định khi có mật khẩu): hiển thị form gồm **Mật khẩu hiện tại**, **Mật khẩu mới**, **Nhập lại mật khẩu mới** và nút `"Đổi mật khẩu"`.
  - Kiểm tra phía client: đủ 3 ô, mật khẩu mới 10–128 ký tự, mật khẩu mới khác mật khẩu hiện tại, nhập lại khớp mật khẩu mới.
  - Khi thành công: xóa sạch 3 ô mật khẩu, hiện thông báo toast thành công (kèm ghi chú đã đăng xuất các thiết bị khác nếu `revoked_other_sessions > 0`).
  - Khi lỗi: hiển thị lỗi inline rõ ràng (ví dụ `"Mật khẩu hiện tại không đúng."` cho `invalid_current_password`, hoặc `details[0]?.message` cho lỗi `422`).

## 6. Kiểm thử (Testing)

- **Backend tests (PG + unit):**
  - Migration `0022_password_reset` upgrade/downgrade và `compare_metadata` pass.
  - `POST /auth/forgot-password`:
    - Thiếu/sai cấu hình SMTP → `503 email_provider_not_configured` (cho cả email tồn tại lẫn email lạ).
    - Email lạ / user không active / user `admin` → `200` trung tính, không tạo token, không gửi mail.
    - User chỉ dùng Google (`password_hash == '!google'`) → `200` trung tính, không tạo token, gửi đúng 1 email nhắc Google, tôn trọng cooldown 60s, ghi audit `auth.password_reset_requested`.
    - User có mật khẩu → `200` trung tính, lưu `token_hash` (không lưu raw token), gửi mail chứa link `#/dat-lai-mat-khau?token=...`, vô hiệu hóa token cũ khi gửi lại sau cooldown, bỏ qua im lặng trong cooldown, không trả 503 khi `send_mail` lỗi tạm (`MailError`).
  - `POST /auth/reset-password`:
    - Thành công → đổi `password_hash`, đăng nhập được bằng mật khẩu mới, mật khẩu cũ bị từ chối, đánh dấu `used_at`, thu hồi toàn bộ `sessions` cũ, reset `failed_login_count = 0` và `locked_until = None`, set `email_verified_at` nếu đang `NULL`, xóa cookie phiên, ghi audit `auth.password_reset_completed`.
    - Gọi lại lần 2 với cùng token → `400 invalid_or_expired_token`.
    - Token sai / hết hạn / user bị khóa mềm (`is_active=False`) / user `admin` → `400 invalid_or_expired_token`.
    - Mật khẩu mới vi phạm chính sách (`< 10` ký tự hoặc trùng email) → `422 validation_error`, token vẫn chưa bị tiêu thụ (người dùng sửa mật khẩu rồi bấm lại vẫn dùng được).
  - `POST /auth/change-password` & `GET /auth/me`:
    - `/auth/me` trả `has_password: true` với tài khoản mật khẩu (kể cả đã liên kết Google) và `has_password: false` với tài khoản chỉ dùng Google.
    - Đổi mật khẩu thành công (cả `user` lẫn `admin`) → mật khẩu mới đăng nhập được, **phiên hiện tại vẫn gọi `/auth/me` thành công**, các phiên khác của cùng user bị thu hồi (`revoked_at IS NOT NULL`), các `password_reset_tokens` chưa dùng bị vô hiệu hóa, ghi audit `auth.password_changed`.
    - Sai mật khẩu hiện tại → `400 invalid_current_password` (không đổi mật khẩu, không thu hồi phiên).
    - Mật khẩu mới trùng mật khẩu hiện tại hoặc trùng email → `422 validation_error`.
    - Tài khoản chỉ dùng Google gọi trực tiếp API → `400 password_not_set`.
    - Thiếu CSRF token → `403 csrf_failed`.
- **Frontend tests (`vitest` & E2E):**
  - Cập nhật `frontend/src/v3/pages/login.test.tsx`: kiểm tra bấm **Quên mật khẩu** chuyển sang form nhập email, gửi thành công hiện thông báo trung tính + cooldown, quay lại Đăng nhập.
  - Thêm `frontend/src/v3/pages/reset-password.test.tsx`: trạng thái thiếu token, kiểm tra validation form, đặt lại thành công, token hết hạn/lỗi.
  - Cập nhật/bổ sung test cho `ProfilePage.tsx`: hiển thị form Đổi mật khẩu khi `has_password !== false`, ẩn form và hiện ghi chú Google khi `has_password === false`, xử lý đổi thành công & lỗi sai mật khẩu hiện tại.
  - Cập nhật `frontend/e2e/v3-ho-so.e2e.ts`: thay assertion kiểm tra chữ `"Liên hệ quản trị viên để đặt lại mật khẩu."` bằng luồng chuyển sang form Quên mật khẩu và quay lại Đăng nhập.

## 7. Những điểm để builder tự quyết (What's left to the builder)

- Cấu trúc chi tiết các file test backend (ví dụ gom vào `backend/tests/test_v3_password_reset_pg.py` hay tách riêng unit/PG) và frontend.
- Câu chữ cụ thể trong nội dung thân email plain text tiếng Việt (miễn đủ liên kết, thời hạn hiệu lực và cảnh báo bỏ qua nếu không phải chính chủ).
- CSS inline hoặc class tái dùng trên `ResetPasswordPage.tsx` và thẻ **Mật khẩu** trong `ProfilePage.tsx` sao cho đồng bộ giao diện `v3`.
- Cách tổ chức helper chung nhỏ nếu muốn tránh lặp lại giữa `LoginPage.tsx` và `ResetPasswordPage.tsx`.
