# Biên bản nghiệm thu Giai đoạn 6 · Cảnh báo giá, email và Google

**Chốt nghiệm thu ngày 12/12/2026** cho Task 23–26 trên nhánh `v3/thi-truong`, commit triển khai `50224bb45d99a9353514df9270d262c63e6ba904`. Phạm vi Google được nghiệm thu bằng OAuth giả. Nhà cung cấp Google thật và liên kết tài khoản mật khẩu cũ được ghi riêng ở mục 4.

## 1. Commit và CI

| Hạng mục | Commit | Kết quả |
| --- | --- | --- |
| Task 23 · Engine và API cảnh báo | `0fe2291`, `3c9752a`, `d28a15a` | 137 test PostgreSQL đạt. Kiểm tách nguồn, tuổi quote Binance, sửa ngưỡng đồng thời, một thông báo cho một lần kích hoạt và chu trình migration `0016`. |
| Task 24 · SMTP và Mailpit | `47d76b4`, `1253221` | Kiểm độc lập 47 test mailer và PostgreSQL đạt. SMTP `454` thử lại, `535` dừng ngay. Một thư Mailpit trên DB thử và một ca riêng trên v3 ở mục 3. |
| Task 25 · Giao diện cảnh báo | `0a35dd6` | Fixture trình duyệt kiểm đặt, sửa, hủy, đổi mã, giữ zoom, toast, nhật ký và chuông. Lượt kiểm thật qua `9443` ở mục 3. |
| Task 26 · Google OAuth | `5fd0a1d`, `021fc57` | OAuth giả kiểm tạo tài khoản và phiên, đăng nhập theo `sub`, từ chối trùng tài khoản mật khẩu, admin và tài khoản bị khóa. 169 test hồi quy sau sửa callback đạt, hợp đồng 87 endpoint và 57/57 ca tự kiểm. |
| Sửa test CI Nginx | `50224bb` | Kiểm cục bộ 87 test đạt, 11 ca script bỏ qua trên Windows vì thiếu `sh`. CI Linux và Windows đạt. |

GitHub Actions kết luận `success`, **8/8 job** trên đúng SHA triển khai, gồm Backend, Frontend, Playwright v1/v2, Demo v2, PowerShell 5.1, FX-0 (67/67) và Gói nộp. [Lượt CI 48995693047](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/48995693047)

## 2. Triển khai v3

- Trước khi nâng DB, tạo bản sao PostgreSQL định dạng custom và kiểm đọc danh mục bằng `pg_restore -l`. Bản sao nằm ngoài repo.
- Dựng lại `iprm-v3` từ `deploy/` bằng `compose.yaml`, `compose.mail.yaml`, `compose.v3.yaml` và `compose.v3.mail.yaml` với `up -d --build --wait`. Migration hoàn tất với mã thoát `0`, từ `0015_live_quotes` lên `0017_google_login`. Đối chiếu thấy bảng `price_alerts` và 16 mã.
- `https://localhost:9443/api/v1/health` trả `ok`. Feed chạy `live`, gửi SMTP tới Mailpit nội bộ và không dùng thông tin xác thực SMTP bên ngoài. Kiểm log gần thời điểm nghiệm thu không thấy `ProgrammingError` cũ.
- V2 `iprm-nghiemthu` cổng `8443` trả health `ok`. Bảy container v2 có cùng ID trước và sau. Remote `main` vẫn ở `d093ed1`, còn `v3/thi-truong` ở `50224bb`.

## 3. Cảnh báo → chuông → nhật ký → Mailpit trên 9443

**Đạt.** Kiểm bằng trình duyệt trên stack thật, qua tài khoản thử và API thật. Feed giữ chế độ `live`. EURUSD lấy tick từ nguồn `simulated` của chính mã.

| Bước | Bằng chứng |
| --- | --- |
| Đặt cảnh báo | Mở Bàn biểu đồ EURUSD khung `5m`, dùng `Alt+A` để đặt mức `1.06727294`. API trả `201`, cảnh báo ID `1`, nguồn `simulated`, hướng `cross_up`. |
| Kích hoạt | Tick giá `1.06739286` kích hoạt lúc `16:50:17 UTC` ngày 12/12/2026. DB ghi `triggered`. |
| Chuông | Giao diện hiện `Thông báo, 1 chưa đọc` và đúng một mục EURUSD. API thông báo và truy vấn DB đối chiếu cùng số lượng. |
| Nhật ký | Dòng EURUSD hiện giờ UTC, mức đích, nguồn `Mô phỏng` và `Đã gửi email`. API nhật ký trả `sent`, DB ghi `email_attempts=1`. |
| Mailpit `9025` | Đúng một thư cho địa chỉ thử. Tiêu đề `EURUSD đã chạm 1.06727294`, thân thư có nhãn mô phỏng và giá kích hoạt `1.06739286`. Đếm lại sau 12 giây vẫn đúng một thư, cùng ID thư. |

Tài khoản giả và dữ liệu của lượt thử được giữ lại trên v3 để đối chiếu. Lượt thử gửi thư vào Mailpit.

## 4. Phạm vi còn mở

- Google thật chưa cấu hình trên stack này. `/api/v1/auth/providers` trả `{"google":false}`. OAuth giả đã kiểm trên môi trường cô lập, gồm callback HTTPS chuẩn và các biến thể HTTP hoặc dấu `/` cuối. Chính sách từ chối tự liên kết theo email đang áp dụng. Luồng liên kết tài khoản cũ sau xác thực lại bằng mật khẩu chờ quyết định riêng.
- SMTP xác thực được kiểm bằng máy chủ giả. Nghiệm thu gửi thư dùng Mailpit. SMTP có thể gửi lại nếu máy chủ đã nhận thư và tiến trình dừng trước khi commit `sent`.
- Task 25 còn các ca riêng chưa chạy với fixture gồm đổi nguồn hoặc đổi phiên khi yêu cầu đang chờ và bấm lặp trong lúc lưu. Chuột phải trên trục giá đã kiểm bằng fixture. Lượt trên `9443` dùng `Alt+A`.
- Dừng tại Giai đoạn 6. Chưa làm Task 27.
