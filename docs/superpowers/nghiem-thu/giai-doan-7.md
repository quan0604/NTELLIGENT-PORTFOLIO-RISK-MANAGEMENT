# Biên bản nghiệm thu Giai đoạn 7 · Nền giao diện v3

Chủ dự án xác nhận chốt Giai đoạn 7 ngày 13/12/2026. Mốc mã sản phẩm được kiểm là `480c59509e5f977986f3a5f6e1ebd25f1a515a76` trên nhánh `v3/thi-truong`. Commit chứa biên bản kế tiếp mốc này và chỉ thêm tài liệu.

## Phạm vi và kết quả

| Hạng mục | Commit | Bằng chứng |
| --- | --- | --- |
| Task 33 · Hệ thiết kế và điểm vào | `7d1a07d`, `78036f0` | Extractor cho kết quả lặp lại. Kiểm bản build v1, v2, v3 và bộ lọc Playwright theo phiên bản. |
| Task 34 · Khung và điều hướng | `b3fa182`, `d0fad3d` | E2E kiểm điều hướng, Ctrl+K, focus, đổi tài khoản và phản hồi gắn cờ đến muộn của phiên cũ. |
| Task 35A · Tùy chọn người dùng | `93acbb6` | PostgreSQL thử kiểm tùy chọn thông báo, thông tin phiên và downgrade/upgrade. Kiểm hợp đồng đạt. |
| Task 35 · Đăng nhập và Hồ sơ | `cd07554` | Kiểm lỗi đăng nhập, Google bật/tắt bằng fixture, lưu tùy chọn sau reload, đổi nền/mật độ, đăng xuất và cách ly phản hồi hồ sơ. |
| Task 36A · VaR, beta và chuỗi sụt giảm | `245dc04` | Chạy lại độc lập 84 test, 0 bỏ qua. Kiểm hai nhánh `getRisk` USD/VND, dữ liệu thiếu và giới hạn 260 điểm. Validator đạt 89 thao tác và 57/57 ca tự kiểm. Alembic có một head `0019_user_prefs`. |
| Task 36 · Tổng quan | `b1d2276`, `8975d0b` | E2E xác nhận VaR, đổi kỳ và danh mục, thử lại khi lỗi, lợi suất ngày đúng đơn vị, lịch lọc theo ngày Việt Nam và trạng thái thiếu dữ liệu sparkline. |
| Task 37 · Danh mục và Giao dịch | `69ee66a`, `cc7afc3` | E2E kiểm 409 giữ form, What-if không gọi ghi sổ, payload số lượng `0.125`, giá từ định giá và đơn vị niêm yết/cơ sở đúng trong danh mục USD/VND. |
| Task 38 · Rủi ro, Cảnh báo, Báo cáo | `5c55048`, `2c1efe7`, `acd987c` | E2E kiểm ma trận tương quan, quote đúng mã/nguồn, giữ giá đang nhập khi SSE cập nhật, tùy chọn kênh theo Hồ sơ, báo cáo chuyển đến `done`, tải đúng tệp và phản hồi POST của danh mục A không lọt vào danh mục B. |
| Task 39 · Sáu màn kế thừa | `8167a02`, `480c595` | E2E kiểm đủ sáu màn, hai lối vào, giữ danh mục, phân quyền Quản trị, đổi tài khoản và viền ô nhập Nhóm giấy trên hai nền. |

Task 27 (`9930840`, `317b839`) có trong lịch sử nhánh từ lượt bàn giao trước. Biên bản này ghi nghiệm thu giao diện Giai đoạn 7 theo plan chi tiết, gồm Task 33–39 và hai bước 35A, 36A.

## Kiểm trình duyệt và lần timeout

Các lượt kiểm dùng bản build v3 tĩnh và fixture API trên origin thử HTTPS `127.0.0.1:9444`. Tại mốc `8167a02`, bộ E2E sáu màn được chạy lại độc lập và đạt 4/4. Phép đo bổ sung phát hiện ô nhập Nhóm giấy có viền `0px none` trên cả nền sáng và tối, dẫn đến commit sửa `480c595`.

Tại mốc `480c595`, lượt kiểm độc lập đầu tiên của `v3-ke-thua.e2e.ts` đạt **4/5**. Ca mở sáu màn bằng Ctrl+K timeout sau 45 giây khi ô tìm kiếm còn `inert`. Ca kiểm viền đạt ngay trong lượt đó. Chạy lại **cùng bundle và cùng bộ test**, không đổi mã, đạt **5/5**. Hai assertion đo viền ô nhập đạt `1px solid rgb(46, 55, 70)` trên nền tối và `1px solid rgb(205, 211, 220)` trên nền sáng. Nguyên nhân lần Ctrl+K timeout chưa được xác định.

Quản trị chỉ được mount cho tài khoản admin. Tài khoản thường truy cập thẳng `#/quan-tri` được đưa về Tổng quan và phát 0 request tới `/api/v1/admin/**`. Khi đổi tài khoản, lựa chọn nhóm giấy của tài khoản trước biến mất. Origin thử đã đóng sau kiểm.

## CI và phạm vi triển khai

Lượt CI của biên bản được kích hoạt khi push `v3/thi-truong`. Cổng CI là 8/8 job thành công trên đúng SHA được push. Workflow nhánh gồm backend, frontend, FX-0, demo v2, PowerShell 5.1, Playwright v1, Playwright v2 và gói nộp. Suite E2E v3 ở trên được kiểm riêng tại máy. [Lịch sử CI của nhánh](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/workflows/ci.yml?query=branch%3Av3%2Fthi-truong)

Phạm vi nghiệm thu trình duyệt của đợt này là bundle v3 với fixture API. Triển khai bundle mới, migration website trên cổng 9443 và kiểm trình duyệt với API thật là các mục chưa thực hiện trong lượt chốt này. Stack v2 cổng 8443 và stack v3 cổng 9443 được giữ nguyên. Biên bản Giai đoạn 6 giữ ngoài index. Không merge `main`, gắn tag hay bắt đầu Task 40.
