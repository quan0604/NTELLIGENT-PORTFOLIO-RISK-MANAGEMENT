# 05 · Phát hiện và trạng thái nghiệm thu T23

| Mã | Phát hiện | Quyết định DO và bước xử lý | Trạng thái |
|---|---|---|---|
| T23-F01 | Hợp đồng v1 `Holdings.cash` là Decimal dạng chuỗi, không có `cash_amount`. `PortfolioTransactions.tsx:218` đưa `holdings.cash` trực tiếp vào `formatMoney`. Tài liệu 03 mục 1 đổi `cash` thành mảng, gọi `cash_amount` là trường cũ. Việc thêm `cash_amount` chưa duy trì kiểu trường client hiện tại đọc. | Đề xuất giữ `cash` dạng chuỗi ở phản hồi tương thích v1, thêm mảng `cash_by_currency` và `cash_total_base`. Nếu bắt buộc giữ mảng dưới tên `cash`, cần hợp đồng opt-in rõ ràng và kiểu mặc định tương thích v1. Leader chốt với TV1 trước khi khóa hợp đồng. QA kiểm cả schema và client cũ. | Mở · cần Leader chốt |
| T23-F02 | Phiếu T23 yêu cầu khung worker và bảng `job_runs`. Tệp 01 mục 3.3 và phiếu T32 gán migration sản phẩm tạo bảng cho 0008. | Giữ quyền sở hữu migration ở T32. Đề xuất khai báo schema đích và dựng bảng trên DB QA qua thiết lập kiểm thử để CLI thực sự ghi được lượt chạy ở T23. Nếu cần chạy trên DB sau migration v1 trực tiếp, trình Leader chốt cách cấp schema trước. | Mở · phương án đề xuất |
| T23-F03 | Tài liệu và hồ sơ Leader nêu mặc định VND cho tài khoản mới và danh mục v1 giữ USD. Hành vi khi tài khoản đã tồn tại tạo danh mục mới mà bỏ `base_currency` cần nêu rõ trong schema, ví dụ và ma trận. | Ràng buộc tài khoản mới và dữ liệu v1 theo D-V2-01. Yêu cầu IMPLEMENT ghi bảng tương thích gồm tài khoản cũ/mới và request thiếu/có `base_currency`. Nếu hành vi cho tài khoản cũ cần thêm quyết định nghiệp vụ, chuyển Leader trước khi đóng băng. | Mở |
| T23-F04 | Phiên này chưa có ma trận T22, bộ FX-1…7 T24 và SHA bàn giao của các DO. | Chuẩn bị song song. Xác nhận đầu vào trước khi chốt verdict. Chờ Leader làm rõ cấp môi trường QA runtime TV1/TV3 như hồ sơ đang theo dõi. | Chờ đầu vào |

## Trạng thái nghiệm thu

**T23-IMP-1 sẵn sàng triển khai. T23 chưa nghiệm thu.** Chưa có ứng viên, CI theo SHA, verdict QAC hoặc bộ SHA phụ thuộc. Mốc nền chỉ dùng khởi động, không đại diện kết quả T23.

Hồ sơ ký nghiệm thu cần điền sau khi có kết quả thật:

- Ứng viên và tree, SHA nền, SHA ma trận T22, SHA fixture T24.
- Danh mục đầu ra, CA đã đóng và căn cứ xử lý các phát hiện mở.
- Bằng chứng trình kiểm mẫu exit 0, CLI worker, CI backend/frontend, FX-0 gồm demo-flow 67/67.
- Verdict TV1 độc lập trên đúng ứng viên, bằng chứng đối chiếu TV3 cho các ví dụ và manifest SHA-256.
- Quyết định DO và ngày ký, link hồ sơ QA và PR. Chỉ trình merge commit khi đủ cổng và có ủy quyền.
