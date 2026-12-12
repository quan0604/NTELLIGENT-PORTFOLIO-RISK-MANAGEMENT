# Đăng nhập Google (v3)

Đăng nhập Google dành cho người dùng mới hoặc tài khoản đã gắn đúng Google `sub`. Nếu email đã thuộc tài khoản mật khẩu nhưng chưa liên kết, hệ thống từ chối; việc liên kết sau khi xác thực lại bằng mật khẩu cần Chủ dự án duyệt riêng.

Tạo OAuth client loại Web application trong Google Cloud; cấu hình màn hình đồng ý và tài khoản thử nếu ứng dụng ở chế độ thử nghiệm. Đăng ký URI callback đúng bằng `IPRM_PUBLIC_BASE_URL` cộng `/api/v1/auth/google/callback`, ví dụ `https://localhost:9443/api/v1/auth/google/callback`.

Đặt `IPRM_GOOGLE_CLIENT_ID`, `IPRM_GOOGLE_CLIENT_SECRET` và `IPRM_PUBLIC_BASE_URL` trong môi trường server, không đưa giá trị vào chat, Git, log hay ảnh chụp. Cookie flow luôn Secure nên cần HTTPS. Chưa xác minh Google thật hay callback localhost:9443. Không dùng OAuth thật trước khi kiểm sạch query callback trong log Nginx và Uvicorn.

Compose v3 khai báo ba biến tại `services.backend.environment` trong `deploy/compose.v3.yaml`; đặt giá trị ở môi trường triển khai phía server trước khi tạo lại container theo quy trình vận hành được duyệt. Stack 9443 hiện chưa được nâng cấp trong lượt này.
