# Thiết kế · Màn hình Thị trường (bản mở rộng v3)

Ngày: 11/12/2026 · Chủ dự án đã chốt phạm vi trong hội thoại cùng ngày.

## 1. Vì sao làm

IPRM v2.0 quản lý danh mục và rủi ro tốt nhưng không cho người dùng **nhìn** thị trường: không có biểu đồ nến, không có chỉ báo, không có lịch sự kiện. Bản mở rộng thêm một màn hình cho từng mã theo phong cách TradingView (thiết kế riêng, không sao chép), và nối nó với danh mục của người dùng, là thứ TradingView không có.

Mục đích: **trình bày đồ án**. Dữ liệu nạp sẵn, mô phỏng, không tốn phí; cấu trúc cho phép sau này nạp dữ liệu thật bằng CSV.

## 2. Phạm vi

| # | Chức năng | Người dùng thấy gì |
|---|---|---|
| 1 | Trang mã | Giá, biểu đồ nến hoặc đường, khối lượng, MA20, đổi khoảng thời gian, hiệu suất 1 tuần đến 1 năm, bảng thông tin mã, danh sách theo dõi |
| 2 | Kỹ thuật | Ba đồng hồ (dao động, đường trung bình, tổng hợp) theo ngày, tuần, tháng; bảng chỉ báo; tỷ lệ khối lượng phiên tăng và phiên giảm |
| 3 | Mùa vụ | Đường % biến động từ đầu năm của ba năm chồng lên nhau; bảng thay đổi từng tháng; số năm tăng của mỗi tháng |
| 4 | Lịch kinh tế và tin | Sự kiện với kỳ trước, dự báo, thực tế (chỉ hiện sau giờ công bố); tin theo mã |
| 5 | Giao dịch trên biểu đồ | Dấu mua, bán của người dùng trên nến và đường giá vốn trung bình |
| 6 | Thử trước khi mua | Nhập lệnh giả định, thấy tỷ trọng mã, tỷ trọng ngành, tiền mặt, độ biến động trước và sau; không ghi sổ |
| 7 | Cảnh báo theo chỉ báo | Giá trên hoặc dưới đường trung bình N phiên; RSI trên hoặc dưới một mức |

## 3. Không làm (đợt này)

- Giá thời gian thực hoặc nến trong ngày.
- Bộ công cụ vẽ trên biểu đồ.
- Cộng đồng, bình luận.
- AI diễn giải biểu đồ, so sánh nhiều mã, đặt lệnh giấy từ biểu đồ (để sau).

## 4. Điều làm hỏng sản phẩm dù chạy được

- Hiện chữ khuyến nghị "Mua", "Bán" như một kết luận. Dự án đã chốt không khuyến nghị: nhãn chỉ mô tả xu hướng.
- Hiện số bịa khi thiếu dữ liệu. Thiếu thì ghi rõ "Chưa đủ dữ liệu".
- Làm đổi kết quả của v2 đã nghiệm thu.

## 5. Ràng buộc: v2 là bản dự phòng

- Toàn bộ công việc nằm trên **một nhánh** `v3/thi-truong`, tạo từ tag `v2.0`.
- Không merge vào `main`, không di chuyển tag `v2.0`, cho tới khi Chủ dự án ra lệnh.
- v3 chạy bằng container, cổng, ảnh và database riêng. Website v2 và dữ liệu của nó không bị đụng.

## 6. Cách làm đã cân nhắc

**Biểu đồ.** (a) Thư viện `lightweight-charts` của TradingView, mã nguồn mở Apache-2.0: có sẵn nến, khối lượng, dấu giao dịch, đường giá; phải giữ ghi công. (b) Tự vẽ SVG: không thêm phụ thuộc nhưng tốn công làm lại tương tác. **Chọn (a).**

**Dữ liệu.** (a) Sinh dữ liệu mô phỏng cố định theo hạt giống: không phí, không vướng bản quyền, đưa lên repo công khai được; nhược điểm là mùa vụ không phản ánh thị trường thật. (b) Lấy dữ liệu thật qua Twelve Data: cần khóa, giới hạn lượt, không được phát hành lại. **Chọn (a)**, và cho trình nhập CSV nhận thêm giá mở, cao, thấp, khối lượng để dùng (b) sau này.

**Nơi tính chỉ báo.** (a) Backend: một nơi tính, dùng chung cho màn hình và cảnh báo, kiểm thử bằng số cố định. (b) Trình duyệt: ít API hơn nhưng cảnh báo phải tính lại lần hai. **Chọn (a).**

## 7. Quyết định về số liệu

- Chỉ báo bỏ phiếu: SMA và EMA 10, 20, 50, 100, 200 (giá trên đường là tăng, dưới là giảm); RSI 14 và Stochastic %K 14 (từ 55 trở lên là tăng, từ 45 trở xuống là giảm); MACD 12-26-9 (trên đường tín hiệu là tăng); Momentum 10 (dương là tăng). Tổng 14 chỉ báo.
- Điểm = (số tăng − số giảm) / số chỉ báo tính được. Dưới −0,5 "Giảm mạnh"; dưới −0,1 "Nghiêng giảm"; đến 0,1 "Trung tính"; đến 0,5 "Nghiêng tăng"; trên 0,5 "Tăng mạnh". Nhóm tính được dưới 3 chỉ báo thì không có nhãn.
- Mùa vụ: mốc 0% của một năm là giá đóng cuối năm trước; không có thì lấy giá đóng đầu tiên của năm.
- Lịch kinh tế: số thực tế lưu sẵn nhưng máy chủ chỉ trả ra khi đã qua giờ công bố.
- Thử trước khi mua: độ biến động = độ lệch chuẩn lợi suất ngày của tổ hợp theo tỷ trọng, 60 phiên gần nhất, nhân √252; tính cùng một cách cho "trước" và "sau"; dưới 20 phiên thì không có số.

## 8. Để người làm tự quyết

Bố cục chi tiết, màu và khoảng cách (theo token giao diện v2 đang có), tên lớp CSS, cách chia nhỏ component.
