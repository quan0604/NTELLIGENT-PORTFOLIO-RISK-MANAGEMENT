# V3S4b · Kết quả bản vá thử

Bản vá L1 G1 được lưu thành commit riêng để Leader có thể xếp trước V3S4a. Bài kiểm cho ca lọt đã đỏ trên nền và xanh sau bản vá. Câu mô tả nghiệp vụ đi cùng được giữ. Phần tiếp theo của nhánh cập nhật gói dữ kiện, guard số đếm và hai cụm mô tả trung tính của N-03.

Gói nội bộ có phiên bản, nhãn trung tính, tiền cơ sở, kỳ và danh sách mã. Dữ kiện null mang trạng thái và lý do. Các mã theo phân bổ dùng tối đa 30 mục. Phiên bản prompt đổi sang v2 vì đầu vào thay đổi, timeout 60 giây theo 04. Phản hồi chỉ công bố hình dữ kiện đã dùng ở API hiện hành. Tóm tắt và báo cáo giữ câu miễn trừ hiện hành.

Ca FX-3 lấy tiền mặt quy đổi 129.500.000 VND. Tổng FX giữ trạng thái thiếu khi API valuation chưa có lãi FX tiền mặt. Sau khi CA-T24-01 bổ sung trường, dữ kiện tổng bằng 5.000.000. Kết quả FX-8 trên bản vá thử là **269 passed, 1 skipped** khi chạy cùng bộ cũ bằng `--runxfail`. Gỡ bốn dấu xfail đã qua trong fixture chính thức sau khi nhánh V3S4a vào nền theo thứ tự Leader. Bộ API trên PostgreSQL qua 54 ca.

Bản thử chỉ dùng stub và dữ liệu mô phỏng.

## Tái kiểm 05/12/2026

Cây kết hợp nền `597c658fce917b080091957a9feeed83fe755a67` với cả V3S4a và V3S4b sạch khi ghép. G1-B31 đạt. Đã bỏ đánh dấu xfail G1-K31/K32 (N03) và G2-07/08 (G2-COUNT) sau khi bốn ca chạy đạt. Lượt hồi quy báo cáo, assistant và FX-8 trên PostgreSQL 17 đạt 388 ca, 1 ca skip. Sau cập nhật ma trận, lượt FX-8 tập trung đạt 118 ca, 1 ca skip. Ma trận chứa 40/40 ca chính thức, 63 ca G1, 13 ca G2 đều PASS, trong đó 5/5 ca tin tiêm lệnh bị loại. Chấm tay TV1/TV3 còn chờ ứng viên đã đóng băng.

Gói FX-3 D2 trên cây ghép với #57 tại `94f3dce57b794acfe02b9dbd08f9a1af87b36ede` trả `fx_gain=5000000`, đơn vị VND, `status=ok`, `source=fixture`. Trên nền chưa có #57, gói ghi rõ `no_data/cash_fx_gain_unavailable`. Kết quả D2 của #57 chưa đóng ca `missing_prices` có đủ tỷ giá tiền mặt. TV2 xử lý ca đó theo quyết định DO TV3 ở #57. Dùng thứ tự bản vá G1 tối thiểu, V3S4a, rồi V3S4b đầy đủ.
