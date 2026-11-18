# Card giao việc cho agent · TV2

Mỗi card là một prompt hoàn chỉnh để giao cho một agent. Cách dùng: mở card, dán toàn bộ nội dung làm yêu cầu đầu tiên của agent trong một clone hoặc worktree riêng của TV2. Mỗi card chỉ giao khi các điều kiện "Sẵn sàng khi" đã đúng. Agent không được tự nghiệm thu: nghiệm thu thuộc người kiểm tra theo [bảng phân công](../../../Ke_hoach_phan_cong/00_Ke_hoach_tong.md).

| Thứ tự | Task | Card | Sẵn sàng khi | Người kiểm tra | Cổng quyết định trước khi giao |
|---|---|---|---|---|---|
| 1 | T02 Kiến trúc, ERD, OpenAPI | [T02.md](./T02.md) | Ngay bây giờ | TV1 | Ai tạo commit khởi tạo `main` |
| 2 | T05 Xác thực, phân quyền, API danh mục | [T05.md](./T05.md) | Có thể bắt đầu từ hợp đồng T02. Nghiệm thu cần T02 được TV1 xác nhận. Cần PostgreSQL chạy được để kiểm thử | TV1 | Đã chốt trong card (D1): SQLAlchemy 2.x, Alembic, `argon2-cffi`, `psycopg`, `pydantic-settings`, `email-validator`. Đổi `pyproject.toml` và `uv.lock` |
| 3 | T08 API giao dịch và nắm giữ | Chưa soạn | T05 xong. TV3 bàn giao T06 và T09 | TV1 | TV3 chốt giao diện engine, quy tắc ngày phiên. Sửa/xóa giao dịch có vào bản cốt lõi không |
| 4 | T11 API định giá, TWR, phân bổ | Chờ kiểm tra: T11-1 và T11-2 trên `tv2/t11-api-phan-tich` (xem [ban-giao-t11-2.md](../ban-giao-t11-2.md)) | T08 xong. TV3 bàn giao T12 | TV1 | Đơn vị phần trăm, dấu drawdown, lý do `data_status` |
| 5 | T14 API rủi ro và quản trị | Chưa soạn | T11 xong. TV3 bàn giao T15 | TV1 | Quy tắc tổng hợp `data_status` cho rủi ro |
| 6 | T17 Đóng gói, bảo mật, môi trường sạch | Chưa soạn | T08, T11, T14 xong | TV1 | Cách cấp HTTPS cho bản demo |
| 7 | T20 Chốt bản nộp và tài liệu kỹ thuật | Chưa soạn | T17 và T18 xong | TV1 | Mã phiên bản dùng khi bảo vệ |

Quy tắc chung cho mọi card, đã áp dụng ở T02:

1. Card nêu rõ phạm vi, quyết định đã chốt, tiêu chí nghiệm thu và khung báo cáo.
2. Agent dừng và báo khi gặp bước cần quyền mà card không cấp (push `main`, đổi thư viện ngoài danh sách, sửa file của TV khác).
3. Mỗi card soạn **sau** khi task trước hoàn thành, để dùng đúng kết quả thật thay vì phỏng đoán.
