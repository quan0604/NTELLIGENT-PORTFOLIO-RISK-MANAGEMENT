# Thiết kế: Hoàn thiện đăng nhập Google (local + production) và liên kết tài khoản trong Hồ sơ

**Ngày:** 2026-12-20  
**Trạng thái:** Chờ duyệt  
**Kích thước:** Một dự án nhỏ gọn (backend OAuth + audit + frontend `v3` LoginPage & ProfilePage + tests; không cần migration DB)

## 1. Mục tiêu và lý do

Dự án đã có nền tảng Google OAuth (`/api/v1/auth/providers`, `/google/start`, `/google/callback`, cột `users.google_sub` và `users.email_verified_at`), nhưng hiện chưa dùng trọn vẹn được trên `v3` và môi trường local vì:
1. `_google_enabled` bắt buộc `PUBLIC_BASE_URL` phải dùng `https` ngay cả khi chạy local (`COOKIE_SECURE=false`), và cookie `ipr_google_flow` ép cứng `secure=True`.
2. Callback thành công đang chuyển hướng về `/v2/#/bieu-do` thay vì giao diện `v3` (`/#/tong-quan`).
3. Callback lỗi trả JSON `401` thô ra trình duyệt thay vì quay về màn hình đăng nhập kèm thông báo tiếng Việt.
4. Nút **Tiếp tục với Google** chưa hiện ở tab Đăng ký của `LoginPage.tsx`, và người dùng đã đăng ký bằng mật khẩu chưa có cách chủ động liên kết Google trong trang Hồ sơ.

## 2. Phạm vi (Goals / Non-goals / Anti-goals)

### Trong phạm vi (Goals)
- Cho phép bật Google OAuth trên **local HTTP** (`http://localhost...` hoặc `http://127.0.0.1...`) khi `COOKIE_SECURE=false`, đồng thời giữ nguyên bắt buộc **HTTPS** khi `COOKIE_SECURE=true` (production).
- Đặt thuộc tính `secure=settings.cookie_secure` trên cookie `ipr_google_flow` (cả lúc set và lúc delete).
- Chuyển hướng sau đăng nhập Google thành công về `/#/tong-quan`.
- Chuyển hướng khi đăng nhập Google lỗi/hủy về `/#/dang-nhap?google_error=<mã>` để `LoginPage` hiển thị thông báo tiếng Việt rõ ràng và xóa tham số khỏi URL sau khi đọc.
- Hiển thị nút **Tiếp tục với Google** ở cả tab **Đăng nhập** lẫn tab **Đăng ký** trên `v3` `LoginPage.tsx`, đồng thời bỏ câu nhắc cũ về `v2`.
- Giữ nguyên quy tắc **không tự động liên kết** khi đăng nhập Google trùng email với tài khoản mật khẩu; báo mã lỗi riêng (`email_registered_with_password`) để người dùng biết đăng nhập bằng mật khẩu (hoặc vào Hồ sơ để liên kết).
- Thêm luồng **Liên kết Google chủ động** trong trang Hồ sơ (`ProfilePage.tsx`):
  - Endpoint `GET /api/v1/auth/google/link/start` (yêu cầu đã đăng nhập, không áp dụng cho `admin`, chưa liên kết Google).
  - Bắt buộc email Google trả về **trùng email** của tài khoản IPRM hiện tại (`normalize_email(identity.email) == user.email`).
  - Xác nhận phiên đang đăng nhập lúc callback về đúng là user đã khởi tạo flow (`link_user_id`), gắn `user.google_sub = identity.sub` (và set `email_verified_at = now` nếu đang `NULL`), ghi audit `auth.google_linked`, chuyển hướng về `/#/ho-so?google_linked=1` (hoặc `/#/ho-so?google_error=<mã>` khi lỗi).
- Tài liệu hóa `IPRM_GOOGLE_CLIENT_ID`, `IPRM_GOOGLE_CLIENT_SECRET`, `IPRM_PUBLIC_BASE_URL` trong `backend/.env.example`.

### Ngoài phạm vi (Non-goals)
- Hủy liên kết Google (unlink) hoặc đặt mật khẩu mới cho tài khoản chỉ có Google.
- Cho phép tài khoản `admin` đăng nhập hoặc liên kết Google (vẫn chặn `admin` như thiết kế hiện có).
- Cho phép liên kết một tài khoản Google có email khác với email IPRM.
- Thay đổi cấu trúc bảng `users` (không cần migration mới vì `google_sub` và `email_verified_at` đã có sẵn).

### Điều cần tránh (Anti-goals)
- Không nới lỏng yêu cầu `https` khi `COOKIE_SECURE=true` (production) hoặc cho phép `http://` tới domain ngoài không phải loopback (`localhost` / `127.0.0.1`).
- Không cho phép tự động liên kết tài khoản trong luồng đăng nhập (`login_with_google`).
- Không lộ chi tiết kỹ thuật (stack trace, token, client secret) trong query param `google_error` hoặc thông báo UI.
- Không bỏ qua kiểm tra phiên hiện tại trong luồng `link` (tránh tấn công login-CSRF / gắn nhầm Google của người khác vào phiên đang mở).

## 3. Ràng buộc từ codebase hiện tại

- `backend/app/api/v1/auth.py`: chứa `_google_enabled`, `/providers`, `/google/start`, `/google/callback/`, `/google/callback`.
- `backend/app/services/google_oauth.py`: chứa `FlowState`, `sign_flow`, `read_flow`, `authorize_url`, `exchange_code`, `validate_claims`, `callback_uri`.
- `backend/app/services/auth.py`: chứa `login_with_google` (đã set `email_verified_at=now` ở đợt trước).
- `backend/app/services/audit.py`: có allowlist `AUDIT_ACTIONS` — cần thêm `"auth.google_linked"`.
- `frontend/src/v3/pages/LoginPage.tsx`: hiện chỉ render nút Google khi `googleEnabled && mode === "login"`.
- `frontend/src/v3/pages/ProfilePage.tsx`: đã có badge `<GoogleMark /> Đã liên kết Google` khi `account?.google_linked === true`.
- `backend/tests/test_v3_google_login_pg.py`: có các test PG hiện kiểm tra `/v2/#/bieu-do` và trả JSON `401` khi callback lỗi — cần cập nhật khớp hành vi redirect mới của `v3`, trong khi vẫn giữ nguyên test `test_insecure_or_invalid_public_base_disables_google` (vì mặc định `COOKIE_SECURE=True`).

## 4. Các phương án đã cân nhắc (Approaches)

1. **Phương án 1 + Liên kết chủ động trong Hồ sơ (ĐÃ CHỌN):**
   - Giữ nguyên không tự liên kết lúc đăng nhập (tránh rủi ro chiếm tài khoản cũ vốn được backfill `email_verified_at` ở migration `0021`), báo lỗi rõ ràng trên `LoginPage`, và cho phép người dùng đã đăng nhập bằng mật khẩu tự bấm **Liên kết Google** trong `ProfilePage` (bắt buộc trùng email).
2. **Phương án 2 — Tự động liên kết lúc đăng nhập nếu `email_verified_at IS NOT NULL`:**
   - Tiện hơn một bước cho người dùng hay quên, nhưng rủi ro bảo mật với tài khoản cũ đã được backfill `email_verified_at` mà chưa từng bấm link xác thực email.

**Lý do chọn:** An toàn tuyệt đối với tài khoản cũ, tách bạch rõ ràng luồng đăng nhập và liên kết, đồng thời vẫn đáp ứng trọn vẹn nhu cầu gắn Google cho tài khoản mật khẩu qua trang Hồ sơ.

## 5. Thiết kế chi tiết

### 5.1. Điều kiện bật Google (`_google_enabled` trong `backend/app/api/v1/auth.py`)

- Yêu cầu `settings.google_client_id.strip()` và `settings.google_client_secret.get_secret_value()` đều không rỗng.
- Parse `settings.public_base_url` bằng `urlsplit`:
  - Luôn yêu cầu: có `hostname`, `port != 0`, `username is None`, `password is None`, `path in ('', '/')`, không có `query` và `fragment`.
  - Nếu `settings.cookie_secure` là `True`: bắt buộc `base.scheme == "https"`.
  - Nếu `settings.cookie_secure` là `False`: chấp nhận `base.scheme == "https"`, HOẶC `base.scheme == "http"` với `base.hostname in ("localhost", "127.0.0.1")`.
- Cookie `ipr_google_flow` dùng `secure=settings.cookie_secure` ở cả `set_cookie` và `delete_cookie`.

### 5.2. Mở rộng `FlowState` trong `backend/app/services/google_oauth.py`

- Mở rộng `FlowState` thêm:
  - `intent: Literal["login", "link"] = "login"`
  - `link_user_id: str | None = None`
- `new_flow(intent="login", link_user_id=None) -> FlowState`.
- `sign_flow` / `read_flow`: lưu và kiểm tra `intent` (`"login"` hoặc `"link"`) và `link_user_id` (bắt buộc là chuỗi không rỗng khi `intent == "link"`, phải là `None` khi `intent == "login"`). Vẫn giữ tương thích payload cũ nếu chỉ có `state`, `nonce`, `verifier` (mặc định `intent="login"`, `link_user_id=None`).

### 5.3. Luồng đăng nhập và liên kết trong `backend/app/services/auth.py` & `backend/app/api/v1/auth.py`

- **Mã lỗi redirect thống nhất (cố định, không rò rỉ nội bộ):**
  - `cancelled`: Google trả `?error=access_denied` (người dùng bấm Hủy trên màn hình Google).
  - `email_registered_with_password`: đăng nhập Google gặp email đã có tài khoản mật khẩu chưa liên kết Google.
  - `email_mismatch`: (luồng `link`) email Google không trùng email tài khoản IPRM đang đăng nhập.
  - `google_already_used`: (luồng `link`) tài khoản Google này đã được liên kết với một tài khoản khác (hoặc user hiện tại đã liên kết Google khác).
  - `failed`: mọi lỗi còn lại (state/cookie sai, hết hạn, token lỗi, tài khoản bị khóa/vô hiệu hóa/admin).
- **Cập nhật `login_with_google`:**
  - Nếu không tìm thấy theo `google_sub`, trước khi/sau khi `on_conflict_do_nothing()` không tạo được dòng mới: nếu tồn tại user trùng email (`func.lower(User.email) == email`) có `google_sub IS NULL` và `role != 'admin'`, ném `ApiError(409, "google_email_conflict", ...)` để callback biết mà redirect với `google_error=email_registered_with_password`; mọi trường hợp bị chặn khác (`admin`, `inactive`, `locked`, `different_sub`) vẫn ném `google_login_failed` (`failed`).
- **Thêm `link_google_account(db, *, user_id, identity, now, ip_address, request_id) -> User`:**
  - Khóa dòng `User` theo `user_id` (`with_for_update()`).
  - Kiểm tra user tồn tại, `is_active`, `role != "admin"`, không bị khóa (`locked_until`).
  - Kiểm tra `normalize_email(identity.email) == user.email`: nếu khác → ném `ApiError(400, "google_email_mismatch", ...)`.
  - Nếu `user.google_sub is not None`: nếu trùng `identity.sub` thì idempotent thành công; nếu khác → ném `ApiError(409, "google_already_used", ...)`.
  - Kiểm tra có user khác đang giữ `google_sub == identity.sub` không (và bắt `IntegrityError` unique index `uq_users_google_sub`) → nếu có, ném `ApiError(409, "google_already_used", ...)`.
  - Gắn `user.google_sub = identity.sub`; nếu `user.email_verified_at is None`, đặt `user.email_verified_at = now`; cập nhật `user.updated_at = now`.
  - Ghi audit `auth.google_linked` (thêm vào `AUDIT_ACTIONS` trong `audit.py`), commit và trả `user`.
- **Endpoint mới `GET /api/v1/auth/google/link/start`:**
  - Yêu cầu `CurrentAuth`.
  - Nếu `not _google_enabled(settings)` → `404 not_found`.
  - Nếu `auth.user.role == "admin"` hoặc `auth.user.google_sub is not None` → redirect về `/#/ho-so?google_error=failed` (hoặc `google_already_used`).
  - Tạo `flow = google_oauth.new_flow(intent="link", link_user_id=str(auth.user.id))`, set cookie `ipr_google_flow` (`secure=settings.cookie_secure`), redirect `302` tới `authorize_url(settings, flow)` với `Cache-Control: no-store`.
- **Cập nhật `GET /api/v1/auth/google/callback`:**
  - Hàm helper `_google_error_redirect(settings, *, target_route, code)` luôn xóa cookie `ipr_google_flow` (`secure=settings.cookie_secure`), set `Cache-Control: no-store` và trả `302` tới `/#/{target_route}?google_error={code}`.
  - Trước tiên đọc cookie `ipr_google_flow` (nếu đọc được thì biết `target_route = "ho-so"` khi `intent == "link"`, ngược lại `"dang-nhap"`).
  - Nếu query có `error=access_denied` → redirect về `target_route` với `google_error=cancelled`.
  - Nếu thiếu/sai `state` hoặc `code`, hoặc `exchange_code` / `validate_claims` lỗi → redirect về `target_route` với `google_error=failed` (không tạo phiên, không gọi `exchange_code` khi `state`/cookie hỏng).
  - Nếu `flow.intent == "link"`:
    - Xác thực phiên hiện tại từ cookie `ipr_session` (dùng `resolve_session`); nếu thiếu phiên hoặc `str(resolved.user.id) != flow.link_user_id` → redirect về `dang-nhap` với `google_error=failed`.
    - Gọi `auth_service.link_google_account(...)` → thành công redirect `302` về `/#/ho-so?google_linked=1`, xóa cookie `ipr_google_flow`; lỗi map sang `email_mismatch` / `google_already_used` / `failed` về `/#/ho-so?google_error=...`.
  - Nếu `flow.intent == "login"`:
    - Gọi `auth_service.login_with_google(...)` → thành công đặt session cookie, xóa cookie `ipr_google_flow`, redirect `302` về `/#/tong-quan`; lỗi map sang `email_registered_with_password` hoặc `failed` về `/#/dang-nhap?google_error=...`.
  - Giữ nguyên `/google/callback/` trả `404` không redirect.

### 5.4. Frontend `v3`

- `frontend/src/v3/pages/LoginPage.tsx`:
  - Render nút **Tiếp tục với Google** (`#gLogin`) ở **cả `mode === "login"` lẫn `mode === "register"`** khi `googleEnabled === true`.
  - Cập nhật subtitle tab Đăng nhập thành `"Chào mừng trở lại. Đăng nhập để theo dõi danh mục và rủi ro của bạn."` (bỏ chữ cũ về `v2`).
  - Nhận prop `googleError?: string | null` (hoặc đọc từ `route.params.get("google_error")` truyền từ `App.tsx`) và ánh xạ sang thông báo tiếng Việt:
    - `cancelled` → `"Bạn đã hủy đăng nhập bằng Google."`
    - `email_registered_with_password` → `"Email này đã được đăng ký bằng mật khẩu. Vui lòng đăng nhập bằng email và mật khẩu, sau đó có thể liên kết Google trong trang Hồ sơ."`
    - mặc định / `failed` → `"Không thể đăng nhập bằng Google. Vui lòng thử lại."`
  - Sau khi nhận `googleError`, dọn tham số khỏi hash URL (`navigate("dang-nhap")`) để reload trang không lặp lại thông báo cũ.
- `frontend/src/v3/pages/ProfilePage.tsx`:
  - Kiểm tra `/auth/providers` (nhận prop `initialGoogleEnabled?: boolean` cho test) để biết Google OAuth đang bật.
  - Khi `!googleLinked && googleEnabled && role !== "admin"`: hiển thị nút **Liên kết Google** ngay vị trí badge (dẫn trình duyệt tới `/api/v1/auth/google/link/start`).
  - Nhận `googleNotice` / `googleError` từ query param `#/ho-so?google_linked=1` hoặc `#/ho-so?google_error=...`, hiển thị thông báo tiếng Việt tương ứng (`"Đã liên kết tài khoản Google thành công."`, `"Email Google phải trùng với email tài khoản IPRM hiện tại."`, `"Tài khoản Google này đã được liên kết với tài khoản khác."`, `"Không thể liên kết tài khoản Google. Vui lòng thử lại."`) và dọn query param khỏi hash.
- `frontend/src/v3/App.tsx`:
  - Truyền `googleError` từ `route.params.get("google_error")` vào `LoginPage` và `googleLinkedNotice` / `googleError` vào `ProfilePage`.

### 5.5. Tài liệu cấu hình — `backend/.env.example`

Ghi chú rõ các biến cấu hình cho local và production:
- `IPRM_GOOGLE_CLIENT_ID=`
- `IPRM_GOOGLE_CLIENT_SECRET=`
- `IPRM_PUBLIC_BASE_URL=http://127.0.0.1:5173` (local khi `COOKIE_SECURE=false`; production dùng `https://ten-mien-cua-ban`, và cấu hình Authorized redirect URI tương ứng `{IPRM_PUBLIC_BASE_URL}/api/v1/auth/google/callback` trên Google Cloud Console).

## 6. Kiểm thử (Testing)

- **Backend unit tests (`test_v3_google_oauth.py` + mới):**
  - `_google_enabled`: `COOKIE_SECURE=true` chặn `http://localhost`; `COOKIE_SECURE=false` cho phép `http://localhost:5173` & `http://127.0.0.1:5173` nhưng vẫn chặn `http://evil.example` và URL có path/query/userinfo.
  - `sign_flow` / `read_flow`: round-trip cho cả `intent="login"` và `intent="link"` + `link_user_id`; từ chối `intent="link"` thiếu `link_user_id` hoặc `intent` lạ.
  - `AUDIT_ACTIONS` có `"auth.google_linked"`.
- **Backend PG tests (`test_v3_google_login_pg.py`):**
  - Cập nhật redirect thành công → `/#/tong-quan`, redirect lỗi → `/#/dang-nhap?google_error=...` (kèm xóa cookie `ipr_google_flow` và không tạo phiên).
  - Test `cancelled` (`?error=access_denied`) không gọi `exchange_code`.
  - Test `email_registered_with_password` trả `google_error=email_registered_with_password` và không tự liên kết.
  - Test luồng liên kết `/google/link/start` → `/google/callback`: thành công khi trùng email (set `google_sub` + `email_verified_at`), từ chối khi khác email (`email_mismatch`), từ chối khi `google_sub` đã dùng cho tài khoản khác (`google_already_used`), từ chối khi phiên thay đổi/đăng xuất giữa chừng, từ chối `admin`.
- **Frontend tests (`vitest`):**
  - `LoginPage`: nút Google hiện ở cả tab Đăng nhập lẫn tab Đăng ký khi `googleEnabled`; hiển thị đúng thông báo tiếng Việt cho từng mã `google_error`.
  - `ProfilePage`: hiện nút **Liên kết Google** khi `googleEnabled && !googleLinked && role !== "admin"`, ẩn với `admin` hoặc khi đã liên kết; hiển thị đúng thông báo thành công/lỗi liên kết.

## 7. Những điểm để builder tự quyết (What's left to the builder)

- Tên helper map `google_error` → thông báo tiếng Việt và vị trí đặt helper (trong `LoginPage.tsx` / `ProfilePage.tsx` hoặc file dùng chung nhỏ trong `frontend/src/v3/pages/`).
- Cách sắp xếp các test case mới trong `test_v3_google_oauth.py` và `test_v3_google_login_pg.py`.
