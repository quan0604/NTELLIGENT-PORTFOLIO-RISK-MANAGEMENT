# Brief giao diện v3 · "Obsidian Terminal"

Ngày 12/12/2026. Bản minh họa: [`iprm-v3-prototype.html`](iprm-v3-prototype.html) (mở bằng trình duyệt, không cần máy chủ).

## Chủ dự án đã chốt

| Câu hỏi | Lựa chọn |
|---|---|
| Phong cách | Obsidian Terminal: nền tối sâu, số đơn cách, dày thông tin |
| Màu nền | Tối mặc định, có chế độ sáng, nhớ lựa chọn |
| Điều hướng | Thanh biểu tượng trái 64px + bảng lệnh Ctrl+K |
| Phạm vi minh họa | Toàn bộ app, kèm trạng thái đang tải, trống, lỗi |
| Cảm giác | Cuộn lướt mượt không bó cứng; bấm nút có phản hồi tức thì |

## Ai dùng app (từ bằng chứng, không bịa)

| Điều đã biết | Nguồn |
|---|---|
| Người dùng là nhóm sinh viên và người xem buổi báo cáo; app trình chiếu trên máy chiếu ở cửa sổ 1280–1440px | Trao đổi trong dự án (mục đích báo cáo, dữ liệu mô phỏng) |
| Người dùng đọc tiếng Việt; số theo kiểu Việt Nam (3.733,18) | App v1, v2 hiện có |
| Việc chính: theo dõi giá trực tiếp, đặt cảnh báo, xem danh mục và rủi ro | Yêu cầu giai đoạn 4–7 |

Giả định cần kiểm rẻ nhất: người xem buổi báo cáo hiểu nhãn tiếng Việt cho công cụ vẽ ("Đường xu hướng" thay cho "Trend line") → hỏi 2–3 bạn trong nhóm khi xem bản minh họa.

## Hệ thiết kế

| Vai trò token | Tối | Sáng |
|---|---|---|
| Nền | `#090C11` | `#F4F6F9` |
| Bề mặt 1 / 2 / 3 | `#10151D` / `#161C26` / `#1D2430` | `#FFFFFF` / `#F7F8FA` / `#EDF0F4` |
| Viền | `#222A37` | `#E1E5EB` |
| Chữ / chữ phụ / chữ mờ | `#E8ECF3` / `#B3BBCB` / `#8B95A8` | `#0D1219` / `#3A4352` / `#5B6475` |
| Tăng (và điểm nhấn) | `#2BC4A4` | `#087F68` |
| Giảm | `#F0616A` | `#D23A43` |
| Cảnh báo | `#F2B544` | `#9A6100` |

- Chữ: Inter cho giao diện, JetBrains Mono cho mọi con số (số đơn cách, cột thẳng hàng). Bản thật tự lưu font trong app vì `check:offline` cấm tải từ mạng.
- Tăng/giảm luôn kèm mũi tên ▲ ▼ và dấu +/−, không chỉ dựa vào màu.
- Bo góc 6px (điều khiển) và 10px (khung), viền 1px, không đổ bóng trừ lớp nổi (menu, hộp thoại).
- Khoảng cách theo bước 4px: 4, 8, 12, 16, 24, 32.

## Chuyển động (bản "mềm", theo góp ý 12/12)

| Loại | Đường cong và thời gian | Ghi chú |
|---|---|---|
| Nhấn nút | Xuống 70ms, nhả ra lò xo 420ms (`cubic-bezier(.34,1.56,.64,1)`) | Thu nhỏ 6% rồi nảy nhẹ về |
| Nhóm nút (khung giờ, tab) | Thanh nền trượt theo nút được chọn, lò xo 460ms | Không nhảy cứng giữa các nút |
| Menu, bảng lệnh, thông báo | Mờ 220–260ms, phóng từ 94–95% bằng lò xo 480–520ms | Menu công cụ hiện từng dòng cách nhau 40ms |
| Ngăn kéo bên phải | 520ms, đường cong kiểu tấm trượt (`cubic-bezier(.32,.72,0,1)`) | |
| Đổi trang | View Transitions: trang cũ mờ 220ms, trang mới trượt lên 460ms; thanh trái và thanh trên đứng yên; vạch chỉ trang trượt sang nút mới | Khối và dòng bảng hiện dần cách nhau 40ms |
| Cuộn danh sách, trang | Quán tính: lăn chuột đặt đích, khung trượt dần tới (14% quãng còn lại mỗi khung hình) | Chạm mép thì trả cuộn cho khung ngoài |
| Biểu đồ | Phóng to quanh con trỏ, độ rộng nến trượt dần; thả tay sau khi kéo thì trượt tiếp theo đà rồi chậm dần; nến cuối lớn dần tới giá mới | |
| Giá đổi | Nền nháy ngay rồi tắt dần 900ms | |

- Mọi vùng cuộn dùng `overscroll-behavior: contain`; thanh cuộn mảnh.
- `prefers-reduced-motion`: tắt quán tính, lò xo, chuyển trang và hiện dần; giữ phản hồi trạng thái.

## Trợ lý AI (thêm theo góp ý 12/12)

Kế thừa quy tắc trợ lý v2: không khuyến nghị mua, bán hay giữ; mỗi con số có nguồn; giới hạn 20 lượt mỗi ngày; mặc định chạy nhà cung cấp `stub`, model thật cần lệnh và duyệt chi phí riêng.

| Phần | Thiết kế |
|---|---|
| Mở | Nút "Trợ lý AI" trên thanh trên, Ctrl+J, mục "Hỏi trợ lý AI" trong bảng lệnh, "Hỏi trợ lý về <mã>" trong menu chuột phải của biểu đồ |
| Vị trí | Khung nổi bên phải, rộng 420px, trượt vào kiểu tấm; không che thanh trái; ở điện thoại phủ toàn màn hình phía trên thanh điều hướng |
| Ngữ cảnh | Hai nút bật tắt "Đang xem: <mã>" và "<danh mục>" cho biết dữ liệu nào được gửi kèm câu hỏi |
| Trả lời | Chạy chữ dần, có nút Dừng; bảng hoặc nhãn hiện sau khi chữ chạy xong; dòng nguồn (danh mục, giờ giá, "Dữ liệu minh họa"); nút Sao chép và câu hỏi tiếp theo gợi ý |
| Hành động | Trợ lý chỉ mở sẵn form (ví dụ form cảnh báo) để người dùng tự bấm tạo, không tự ghi dữ liệu |
| Trạng thái | Chưa bật: thẻ giải thích dữ liệu được dùng thế nào và nút "Bật trợ lý". Trống: lời chào và 4 câu hỏi gợi ý. Đang soạn: ba chấm nhảy. Lỗi: giữ câu hỏi, không trừ lượt, nút "Thử lại". Hết lượt: ô nhập khóa, ghi giờ mở lại |
| Câu hỏi xin khuyến nghị | Từ chối lịch sự, giải thích vì sao, đưa ba cách xem dữ liệu thay thế |

## Phân tích mã (thêm theo góp ý 12/12)

Màn riêng `#/phan-tich` cho mã đang chọn, thay cho trang Thị trường cũ (giai đoạn 1–3) theo giao diện mới. Vào từ thanh trái, nút "Phân tích chi tiết" trên Bàn biểu đồ, hoặc Ctrl+K.

| Phần | Thiết kế |
|---|---|
| Đầu trang | Mã, loại, nhãn nguồn (Trực tiếp hoặc Mô phỏng), giá chạy trực tiếp, thanh biên độ hôm nay và 52 tuần (vạch vị trí trượt bằng lò xo) |
| Tab | Tổng quan · Kỹ thuật · Mùa vụ · Tin tức; gạch chân trượt theo tab, đổi bằng phím ← →; chỉ nội dung tab đổi, đầu trang đứng yên |
| Tổng quan | Cột hiệu suất 1T đến 1N mọc lên khi mở, bảng thông tin mã, thẻ "Thử trước khi mua" |
| Kỹ thuật | Chọn khung (1 giờ đến Tháng); ba đồng hồ Dao động · Tổng hợp · Trung bình động, kim quay từ trái sang vị trí bằng lò xo; bảng 10 chỉ báo với nhãn trung tính |
| Mùa vụ | Chọn 2 · 3 · 5 năm; đường cộng dồn theo tháng tự vẽ dần; bảng nhiệt theo tháng, màu kèm dấu +/− |
| Tin tức | Thẻ tin có nguồn, giờ và tóm tắt AI; ghi chú dữ liệu minh họa, không khuyến nghị |
| Hành động | "Mở trên Bàn biểu đồ", "Hỏi trợ lý" (mở trợ lý với câu hỏi về mã) |

## Chỉ báo, script và replay trên Bàn biểu đồ (thêm theo góp ý 12/12)

| Phần | Thiết kế |
|---|---|
| Thư viện chỉ báo | Nút "Chỉ báo" (có số đang dùng) mở menu có ô tìm, nhóm Xu hướng · Dao động · Biến động · Khối lượng. Trên biểu đồ: SMA 20/50/200, EMA 20, Bollinger (20, 2), VWAP. Khung riêng: RSI 14, MACD (12, 26, 9), Stochastic (14, 3), ATR 14; tối đa 2 khung riêng, thêm khung thứ ba thì báo rõ phải gỡ khung nào |
| Nhãn chỉ báo | Góc trái biểu đồ liệt kê chỉ báo đang dùng; rê chuột hiện nút ẩn và gỡ |
| Trình soạn script | Bảng dưới biểu đồ, thu gọn được. Tô màu cú pháp, số dòng, Tab chèn 4 dấu cách, Ctrl+Enter chạy. 3 mẫu: chiến lược "Cắt MA 20/50", chỉ báo "RSI của tôi" (khung riêng), "EMA 9 và 21" |
| Ngôn ngữ | Cú pháp kiểu Pine Script v5, **chỉ một tập con**: `indicator()`, `strategy()`, `plot()`, `ta.sma/ema/rsi`, `if ta.crossover/crossunder`, `strategy.entry(…, strategy.long)`, `strategy.close()`, `input.int`, `color.*`. Không tuyên bố tương thích Pine Script (tên của TradingView); bản thật đặt tên riêng cho ngôn ngữ |
| Lỗi script | Báo đúng dòng, tô đỏ số dòng, câu giải thích tiếng Việt và cách sửa (ví dụ hàm chưa hỗ trợ, biến chưa khai báo, khối if thiếu lệnh). Script lỗi không vẽ gì, mã vẫn được giữ |
| Kiểm thử chiến lược | Lợi nhuận ròng, số lệnh, tỷ lệ thắng, hệ số lợi nhuận, sụt giảm lớn nhất; đường vốn tự vẽ dần; danh sách lệnh; dấu ▲ ▼ trên biểu đồ. Giả định ghi rõ: vốn 10.000 USD, vào toàn bộ vốn, không phí. Câu "không bảo đảm kết quả tương lai, không phải khuyến nghị" |
| Replay | Nút "Replay" → che phần bên phải con trỏ, bấm để chọn điểm bắt đầu (Esc hủy) → thanh điều khiển: về điểm đầu, phát/tạm dừng, bước tới, tốc độ 1× 3× 10×, ngày giờ nến hiện tại, thoát. Nến mới lớn dần; chỉ báo và chiến lược tính lại theo nến đang hiện; giá trực tiếp tạm dừng trên biểu đồ |

## Trạng thái bắt buộc (behave)

Mỗi màn có `loading` (khung xương, không spinner che vùng), `empty` (một câu nói vì sao và một nút làm tiếp), `error` (nói việc gì hỏng, nút "Thử lại", giữ mã yêu cầu), `ready`; `warning` ở chỗ có rủi ro (tập trung danh mục, mất kết nối nguồn giá, email cảnh báo lỗi). Thanh "Xem trạng thái" ở góc dưới bản minh họa chuyển qua cả bốn để duyệt.

## Tiêu chí chấp nhận cho bản thật

1. Cho người dùng đang ở Bàn biểu đồ, khi bấm Ctrl+K, gõ "eur" và Enter, thì biểu đồ chuyển sang EURUSD trong một khung hình, không tải lại trang.
2. Chỉ bằng bàn phím, người dùng mở bảng lệnh, chọn mã, đặt cờ yêu thích và đóng bảng mà không cần chuột.
3. Trình đọc màn hình đọc "Đã thêm cảnh báo XAUUSD tại 3.750" khi cảnh báo được tạo.
4. Nếu nguồn giá mất kết nối, biểu đồ giữ dữ liệu đã có, huy hiệu đổi sang "Mất kết nối" và có nút "Thử lại".
5. Ở 1024px, cột phải thu thành ngăn kéo; ở 375px, chỉ còn biểu đồ, giá và nút đặt cảnh báo; không cuộn ngang.
6. Ở mức phóng 200%, mọi nút vẫn bấm được và chữ không bị cắt.
