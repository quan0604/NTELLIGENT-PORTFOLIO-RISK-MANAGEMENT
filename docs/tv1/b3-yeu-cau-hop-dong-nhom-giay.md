# Yêu cầu DO TV2: khôi phục nhóm giấy sau tải lại

**Trạng thái:** đề xuất để Leader chuyển DO TV2; chưa có quyết định hợp đồng.

Nền kiểm tra: `f0fc70e9972fc8955db34ed23c06124f2649a79d`. `POST /api/v1/paper-groups` và `POST /api/v1/paper-groups/join` trả `id` nhóm cùng `portfolio_id` thuộc chính người gọi. Hai trường phải được dùng như một cặp; danh mục mới nhất không thay thế được quan hệ này.

Hợp đồng hiện không có `GET /api/v1/paper-groups` liệt kê nhóm của người dùng. Tái hiện: tạo hoặc tham gia một nhóm, tải lại ứng dụng; trạng thái nhóm được giữ trong bộ nhớ bị mất. UI hướng dẫn tham gia lại bằng mã. Đây là giới hạn khôi phục, không có nghĩa người dùng đã rời nhóm. Chưa khẳng định mã trạng thái hoặc nội dung response của endpoint chưa được đặc tả.

Đề nghị bổ sung API liệt kê các nhóm mà phiên hiện tại là thành viên; tối thiểu mỗi phần tử có `id`, `name` và `portfolio_id` của chính người gọi. Cần quy định quyền, phân trang và trạng thái nhóm khi thiết kế hợp đồng. Quyền xem hay tiết lộ `join_code` cần được quyết định riêng; không mặc định đưa mã vào phản hồi danh sách. Leader quyết định liệu giới hạn reload hiện tại có được chấp nhận khi nghiệm thu B3.
