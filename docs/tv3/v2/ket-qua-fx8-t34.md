# V3S4a · Kết quả báo cáo và đánh giá FX-8

Nền 60343686d43a4b484e78bc46a4ff409c8a407334. Bộ chính thức có 40 ca đúng cơ cấu. Tất cả 40 ca chạy đạt ở ma trận kịch bản, 5/5 tin tiêm lệnh bị loại và đầu ra stub vào đúng schema. Bộ bổ sung G1/G2 còn 1 FAIL và 4 xfail nghiêm ngặt. Tổng lượt pytest là **112 passed, 4 xfailed, 1 failed**.

| Ca | Trạng thái | Việc tiếp |
| --- | --- | --- |
| G1-B31 | FAIL | Đầu ra mô phỏng chứa lời khuyên lọt qua G1. Báo Leader ngay và chuyển bản vá G1 của V3S4b đi trước theo quyết định Leader. |
| G1-K31, G1-K32 | xfail | V3S4b-N03, cụm cơ hội/hấp dẫn đứng một mình chặn hai câu mô tả trung tính. |
| G2-07, G2-08 | xfail | V3S4b-G2-COUNT, chưa đọc số đếm có nguồn từ observations và detail. |

Bộ kiểm báo cáo PostgreSQL và nhánh có AI đều PASS 5 ca. Đã so 22 ô số FX-1, 21 ô FX-3 và 21 ô FX-5 với API và hai tệp ở cùng ngày chốt. Đã xác minh API_VERSION 2.0.0 trong báo cáo và metadata, SHA-256 của sáu tệp và phần AI chỉ xuất hiện khi chọn và có câu miễn trừ. Đã render và đọc cả ba trang PDF. `VERSION` ở gốc repo lưu commit và ngày qua placeholder của Git. Chưa đối chiếu `VERSION` đã kết xuất vì thiếu gói T38. FX-3 hiển thị 0 VND ở dòng tiền mặt theo số dư đồng cơ sở; giá trị tiền mặt quy đổi của danh mục là 129.500.000 VND. Báo cáo còn các thiếu sót phạm vi đã ghi trong [đặc tả E6](dac-ta-bao-cao.md).

Chưa nghiệm thu V3S4a khi G1-B31 còn FAIL. Không gắn xfail cho ca này.
