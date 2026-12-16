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

1. Nút **Tiếp tục với Google** chỉ hiện khi `GET /api/v1/auth/providers` trả `google: true` và giao diện đang ở chế độ đăng nhập. Lỗi hoặc phản hồi không hợp lệ sẽ ẩn nút, còn đăng nhập mật khẩu vẫn dùng được.
2. Nút bắt đầu một lần `GET /api/v1/auth/google/start?ui=v3`. Backend tạo state ký, cookie flow Secure/HttpOnly và chuyển hướng tới Google.
3. Backend xác minh state trước khi xử lý callback. Với flow V3 hợp lệ bị hủy hoặc lỗi, backend chuyển về `/#/dang-nhap?google_error=...` bằng mã allowlist như `cancelled`, `email_conflict`, `provider_error` hoặc `login_failed`, đồng thời xóa cookie flow. Giao diện đổi mã thành thông báo tiếng Việt an toàn rồi tiêu thụ tham số khỏi hash URL.
4. Recovery khi state hợp lệ nhưng cookie flow thiếu, hỏng hoặc hết hạn chỉ điều hướng tới lỗi cố định; backend phát `Set-Cookie` xóa cookie `ipr_google_flow`, nhưng không đổi code lấy token và không tạo session. Callback V2 giữ JSON 401 `google_login_failed` và giao diện V3 giữ redirect nội bộ theo contract F03.
5. Callback có state sai/thiếu/hết hạn, tham số mơ hồ hoặc flow khác vẫn trả JSON 401 chung theo contract F03. Trường hợp này không xóa cookie flow hiện hữu và không tạo phiên. Giao diện không diễn giải hay hiển thị nội dung query tùy ý.

## Giới hạn và xác minh

Liên kết tự động tài khoản mật khẩu theo email chưa được cho phép. Khi email Google đã thuộc tài khoản chưa liên kết, đăng nhập bị từ chối; người dùng cần dùng phương thức đăng nhập đã đăng ký hoặc liên hệ quản trị viên.

Liên kết **Quên mật khẩu** hiện chỉ hướng dẫn liên hệ quản trị viên. Sản phẩm chưa có luồng tự đặt lại mật khẩu; không coi thao tác này là reset password.

Cookie flow yêu cầu HTTPS. Chứng chỉ localhost tự ký có thể không được hệ điều hành hoặc trình duyệt tin cậy; cờ bỏ qua TLS trong E2E chỉ dùng cho loopback thử nghiệm và không chứng minh TLS trust. Staging/production cần chứng chỉ được client tin cậy.

E2E có thể mock provider/API để kiểm nút, route, thông báo và hành vi giao diện. OAuth Google thật, trao đổi token qua Google và callback localhost:9443 chưa được nghiệm thu trong task F04.
