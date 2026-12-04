# V3S4b · Kết quả bản vá thử

Bản vá L1 G1 được lưu thành commit riêng để Leader có thể xếp trước V3S4a. Bài kiểm cho ca lọt đã đỏ trên nền và xanh sau bản vá. Câu mô tả nghiệp vụ đi cùng được giữ. Phần tiếp theo của nhánh cập nhật gói dữ kiện, guard số đếm và hai cụm mô tả trung tính của N-03.

Gói nội bộ có phiên bản, nhãn trung tính, tiền cơ sở, kỳ và danh sách mã. Dữ kiện null mang trạng thái và lý do. Các mã theo phân bổ dùng tối đa 30 mục. Phiên bản prompt đổi sang v2 vì đầu vào thay đổi, timeout 60 giây theo 04. Phản hồi chỉ công bố hình dữ kiện đã dùng ở API hiện hành. Tóm tắt và báo cáo giữ câu miễn trừ hiện hành.

Ca FX-3 lấy tiền mặt quy đổi 129.500.000 VND. Tổng FX giữ trạng thái thiếu khi API valuation chưa có lãi FX tiền mặt. Sau khi CA-T24-01 bổ sung trường, dữ kiện tổng bằng 5.000.000. Kết quả FX-8 trên bản vá thử là **269 passed, 1 skipped** khi chạy cùng bộ cũ bằng `--runxfail`. Gỡ bốn dấu xfail đã qua trong fixture chính thức sau khi nhánh V3S4a vào nền theo thứ tự Leader. Bộ API trên PostgreSQL qua 54 ca.

Bản thử chỉ dùng stub và dữ liệu mô phỏng.
