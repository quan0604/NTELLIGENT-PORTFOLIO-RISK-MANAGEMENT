# Đăng nhập Google (v3)

## Thiết lập OAuth Web client

Trong Google Cloud, tạo OAuth client loại **Web application**, cấu hình màn hình đồng ý và thêm tài khoản thử khi client còn ở chế độ thử nghiệm. Đăng ký **Authorized redirect URI** chính xác theo môi trường. Callback localhost hiện dùng là:

`https://localhost:9443/api/v1/auth/google/callback`

Chỉ đặt các biến sau ở môi trường server của backend:

- `IPRM_GOOGLE_CLIENT_ID`
- `IPRM_GOOGLE_CLIENT_SECRET`
- `IPRM_PUBLIC_BASE_URL`

`IPRM_PUBLIC_BASE_URL` là origin HTTPS công khai của môi trường, không gồm path. Backend ghép origin này với `/api/v1/auth/google/callback`. Không đưa client secret vào frontend, Git, log, ảnh chụp hoặc chat.

| Môi trường | `IPRM_PUBLIC_BASE_URL` | Redirect URI đăng ký ở OAuth client |
|---|---|---|
| Local | `https://localhost:9443` | `https://localhost:9443/api/v1/auth/google/callback` |
| Staging | Origin HTTPS riêng của staging | Origin staging + `/api/v1/auth/google/callback` |
| Production | Origin HTTPS riêng của production | Origin production + `/api/v1/auth/google/callback` |

Tạo OAuth client riêng cho staging và production; không dùng client secret local ở hai môi trường đó. Cấu hình biến và thay container chỉ theo quy trình triển khai đã được duyệt.

## Giao thức F03/F04

1. Nút **Tiếp tục với Google** chỉ hiện khi `GET /api/v1/auth/providers` trả `google: true` và giao diện đang ở chế độ đăng nhập hoặc đăng ký (ẩn ở quên/đặt lại mật khẩu). Lỗi hoặc phản hồi không hợp lệ sẽ ẩn nút, còn đăng nhập mật khẩu vẫn dùng được.
2. Nút bắt đầu một lần `GET /api/v1/auth/google/start?ui=v3`. Backend tạo state ký, cookie flow Secure/HttpOnly và chuyển hướng tới Google.
3. Backend xác minh state trước khi xử lý callback. Với flow V3 hợp lệ bị hủy hoặc lỗi, backend chuyển về `/#/dang-nhap?google_error=...` bằng mã allowlist như `cancelled`, `email_conflict`, `provider_error` hoặc `login_failed`, đồng thời xóa cookie flow. Giao diện đổi mã thành thông báo tiếng Việt an toàn rồi tiêu thụ tham số khỏi hash URL.
4. Recovery khi state hợp lệ nhưng cookie flow thiếu, hỏng hoặc hết hạn chỉ điều hướng tới lỗi cố định; backend phát `Set-Cookie` xóa cookie `ipr_google_flow`, nhưng không đổi code lấy token và không tạo session. Callback V2 giữ JSON 401 `google_login_failed` và giao diện V3 giữ redirect nội bộ theo contract F03.
5. Callback có state sai/thiếu/hết hạn, tham số mơ hồ hoặc flow khác vẫn trả JSON 401 chung theo contract F03. Trường hợp này không xóa cookie flow hiện hữu và không tạo phiên. Giao diện không diễn giải hay hiển thị nội dung query tùy ý.

## Giới hạn và xác minh

Liên kết tự động tài khoản mật khẩu theo email chưa được cho phép. Khi email Google đã thuộc tài khoản chưa liên kết, đăng nhập bị từ chối với mã `email_conflict`; người dùng cần dùng phương thức đăng nhập đã đăng ký hoặc liên hệ quản trị viên.

Liên kết **Quên mật khẩu** hiện chỉ hướng dẫn liên hệ quản trị viên. Sản phẩm chưa có luồng tự đặt lại mật khẩu; không coi thao tác này là reset password.

Cookie flow yêu cầu HTTPS. Chứng chỉ localhost tự ký có thể không được hệ điều hành hoặc trình duyệt tin cậy; cờ bỏ qua TLS trong E2E chỉ dùng cho loopback thử nghiệm và không chứng minh TLS trust. Staging/production cần chứng chỉ được client tin cậy.

E2E có thể mock provider/API để kiểm nút, route, thông báo và hành vi giao diện. OAuth Google thật, trao đổi token qua Google và callback thật không được thay bằng mock.

## Chính sách liên kết tài khoản và kiểm thử F05

- **Mốc mã kiểm tra:** nhánh `v3/thi-truong`, SHA gốc `a4ed0daf3b9edff3f3eb82da5d6d3161b2950dca` (cha `0281436925894c34cddd9859242186d94a7ad406`).
- **Quyết định chính sách (mặc định):** Giữ **từ chối tự liên kết theo email**; chưa bổ sung luồng liên kết/hủy liên kết thủ công trong Hồ sơ (`/#/ho-so`) do chưa có duyệt riêng; không thay đổi code sản phẩm và giữ nguyên schema DB của `0017_google_login` (head hiện tại `0020_user_scripts`). Nếu sau này duyệt liên kết thủ công trong Hồ sơ, phải lập phạm vi con trước khi code cho `ProfilePage.tsx`, `profile-api.ts`, auth service/router/schema, hợp đồng OpenAPI, test PG và `v3-ho-so.e2e.ts`, yêu cầu xác thực lại mật khẩu, CSRF, flow buộc đúng phiên, `google_sub` duy nhất, chống callback muộn sau đổi người dùng và chỉ cho phép hủy liên kết khi còn mật khẩu.
- **Giới hạn vận hành hiện hành:**
  - Tài khoản đăng ký bằng email + mật khẩu trùng email Google không tự liên kết và bị từ chối khi đăng nhập Google (`/#/dang-nhap?google_error=email_conflict`), `google_sub` giữ `NULL`.
  - Tài khoản tạo từ Google (`password_hash = '!google'`) không có mật khẩu nội bộ; Hồ sơ chỉ hiển thị nhãn **Đã liên kết Google** theo `google_linked` từ `/api/v1/auth/me`.
  - Tính năng **Quên mật khẩu** chỉ hiện hướng dẫn liên hệ quản trị viên.

### Bằng chứng kiểm tự động tại F05 (mock/PG thử, chưa phải Google thật)

| Thành phần | Môi trường / Phạm vi | Kết quả | Nội dung đã xác minh |
|---|---|---|---|
| Backend OAuth & PG | PostgreSQL thử `iprm-v3-pgtest` (`127.0.0.1:5439`, schema riêng từng ca), mock khóa & token endpoint Google | `alembic heads`: 1 head (`0020_user_scripts`); `kiem_tra_mau.py`: 57/57 đạt (97 endpoint); `pytest tests/test_v3_google_oauth.py tests/test_v3_google_login_pg.py`: **72 passed** | Tạo tài khoản Google mới, đăng nhập lại cùng `sub` không tạo trùng, từ chối `email_conflict` giữ nguyên `google_sub = NULL`, điều hướng đúng `/#/tong-quan` (v3) và `/#/dang-nhap?google_error=...`, xóa cookie `ipr_google_flow`, đăng xuất thu hồi phiên, lọc log Uvicorn |
| Cấu hình Nginx & Deploy | Kiểm tĩnh `deploy/nginx/default.conf.template` và cấu hình Compose | `pytest tests/test_deploy_config.py`: **47 passed, 11 skipped** (thiếu `sh` trên Windows cho script shell) | `test_nginx_google_callback_locations_on_http_and_https` đạt (`access_log off; error_log /dev/null crit;` trên cả cổng 80 và 443) |
| Frontend Unit & E2E | Bundle `VITE_UI=v3` trên HTTPS loopback thử `https://127.0.0.1:19481` (dừng listener ngay sau khi chạy), mock `/api/v1/**` | `login.test.tsx`: **5 passed**; `build` v3 + `test:e2e:typecheck`: đạt; `v3-ho-so.e2e.ts`: **8 passed** | Nút Google chỉ hiện khi bật, đi `/api/v1/auth/google/start?ui=v3` một lần, tiêu thụ `google_error` khỏi hash URL an toàn, giữ form mật khẩu khi provider lỗi, chống phản hồi muộn khi đổi tài khoản, đăng xuất về `/#/dang-nhap` |

### Kiểm tra môi trường, log sạch và lỗi đã khử bí mật

- **Trạng thái môi trường đang chạy (chỉ đọc, không ghi bí mật):**
  - `deploy/.env` hiện chưa khai báo `IPRM_GOOGLE_CLIENT_ID`, `IPRM_GOOGLE_CLIENT_SECRET`, `IPRM_PUBLIC_BASE_URL` (`NOT_SET`).
  - Container `iprm-v3-backend-1` (`https://localhost:9443`, `0017_google_login`) và `iprm-view-0281436-backend-1` (`https://127.0.0.1:19472`, `0020_user_scripts`) đều chưa có `IPRM_GOOGLE_CLIENT_ID`/`IPRM_GOOGLE_CLIENT_SECRET`; `GET /api/v1/auth/providers` (với `-k`) trả `{"google":false}`.
  - Kiểm tra TLS nghiêm ngặt (`curl.exe -sS`, không dùng `-k`) tới `https://localhost:9443/api/v1/auth/providers` và `https://127.0.0.1:19472/api/v1/auth/providers` đều thất bại với lỗi `exit=60 (SEC_E_UNTRUSTED_ROOT)` do chứng chỉ tự ký `CN=localhost` chưa được tin cậy trên máy kiểm.
- **Xác nhận cơ chế lọc log Nginx/Uvicorn:**
  - Trong runtime `iprm-v3-edge-1` và `iprm-view-0281436-edge-1`, `/etc/nginx/conf.d/default.conf` đã áp dụng `access_log off; error_log /dev/null crit;` cho cả `/api/v1/auth/google/callback` và `/api/v1/auth/google/callback/`.
  - Trong runtime `iprm-v3-backend-1` và `iprm-view-0281436-backend-1`, logger `uvicorn.access` đã gắn `GoogleCallbackAccessFilter` để bỏ query string của 2 đường dẫn callback; log lỗi `app.auth.google` chỉ ghi `request_id` và `exception_type`.
- **Quy trình kiểm log bằng dấu giả (bắt buộc chạy trước khi mở OAuth thật trên stack thử được duyệt):**
  1. Gửi request tới `<origin>/api/v1/auth/google/callback?code=fake-check-code&state=fake-check-state` và `<origin>/api/v1/auth/google/callback/?code=fake-slash-code&state=fake-slash-state`.
  2. Kiểm tra log của `edge` (Nginx) và `backend` (Uvicorn) để xác nhận không xuất hiện các chuỗi dấu giả, `code=`, `state=`, `ipr_session`, `ipr_google_flow` hay `client_secret`.

### Kiểm Google thật (8 kịch bản) · Trạng thái: BỊ CHẶN

Phần kiểm Google OAuth thật tại F05 được đánh dấu **`BỊ CHẶN`** do chưa đủ 4 điều kiện tiên quyết dưới đây (có thể thực hiện lại khi Chủ dự án cấp đủ điều kiện, hoặc chuyển lần kiểm thật đầu tiên sang staging **F11** nếu Chủ dự án duyệt bằng văn bản). Không ký nghiệm thu trước khi kiểm thật đạt.

**Điều kiện còn thiếu:**
1. Chưa có môi trường thử HTTPS với chứng chỉ được hệ điều hành/trình duyệt tin cậy (không dùng `--ignore-certificate-errors` / `-k`) và `IPRM_PUBLIC_BASE_URL` khớp origin thử.
2. Chưa cấu hình `IPRM_GOOGLE_CLIENT_ID` và `IPRM_GOOGLE_CLIENT_SECRET` trên stack thử (`GET /api/v1/auth/providers` đang trả `{"google": false}`).
3. Chưa chốt người quản lý Google Cloud OAuth Web client thử, chưa xác nhận Authorized redirect URI `<IPRM_PUBLIC_BASE_URL>/api/v1/auth/google/callback` và danh sách Test users.
4. Chưa có Chủ dự án (hoặc người được ủy quyền dùng tài khoản Google thử) trực tiếp nhập thông tin đăng nhập Google trên trình duyệt.

**Ma trận 8 kịch bản cần kiểm khi mở khóa (F05 bổ sung hoặc staging F11):**

| STT | Kịch bản | Điều hướng & kết quả kỳ vọng | Trạng thái F05 |
|---|---|---|---|
| 1 | Đăng nhập lần đầu | Google đồng ý → về `/#/tong-quan`, tạo đúng 1 user, `/auth/me` trả `google_linked: true` | `BỊ CHẶN` |
| 2 | Đăng nhập lần hai | Đăng xuất rồi đăng nhập lại cùng tài khoản Google → về `/#/tong-quan`, giữ nguyên `user.id` | `BỊ CHẶN` |
| 3 | Hủy ở Google | Bấm Cancel/Hủy → về `/#/dang-nhap`, hiện lỗi `cancelled` an toàn, xóa param khỏi hash URL, không có `ipr_session`/`ipr_google_flow` | `BỊ CHẶN` |
| 4 | Trùng email | Tài khoản mật khẩu có sẵn trùng email → về `/#/dang-nhap`, hiện lỗi `email_conflict`, không tự liên kết (`google_sub` vẫn `NULL`) | `BỊ CHẶN` |
| 5 | Hết hạn flow | Quá 600 giây hoặc xóa `ipr_google_flow` trước callback → về `/#/dang-nhap`, hiện lỗi an toàn, xóa `ipr_google_flow`, không tạo phiên | `BỊ CHẶN` |
| 6 | Đăng xuất | Bấm Đăng xuất ở `/#/ho-so` → về `/#/dang-nhap`, thu hồi phiên, reload vẫn ở màn đăng nhập | `BỊ CHẶN` |
| 7 | Đổi tài khoản | Đăng nhập tài khoản khác (mật khẩu hoặc tài khoản Google thứ hai) → dữ liệu đúng tài khoản mới, không rò dữ liệu cũ | `BỊ CHẶN` |
| 8 | Quay về v3 + sạch log | Mọi kết thúc thành công/lỗi đều ở shell v3 (`/#/tong-quan`, `/#/dang-nhap`, `/#/ho-so`), không đẩy sang `/v2/#/bieu-do`; log, trace, ảnh chụp không chứa `code`, `state`, cookie, token hoặc `client_secret` | `BỊ CHẶN` |

**Quyết định chuyển thứ tự (17/12/2026):** Chủ dự án đã xác nhận Google Auth Platform (trạng thái `Testing / External`, 2 Test users) từ chối Redirect URI dạng `https://localhost:<port>` trong khi backend bắt buộc `https://`, nên **duyệt chuyển lần kiểm Google OAuth thật đầu tiên sang staging F11** (sử dụng domain HTTPS và chứng chỉ hợp lệ). Không dùng mock thay bằng chứng thật và không ký nghiệm thu trước khi kiểm thật đạt tại F11.
