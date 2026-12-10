# T22 · SRS v2

Mốc nguồn: xem [hồ sơ T22](README.md). Mã màn trong [wireframe](wireframe-v2.md) và [ma trận](ma-tran-truong-ui-api.md) ánh xạ sang các màn nguyên mẫu G-UI0.

## Phạm vi và quy tắc chung

- Nhà đầu tư đăng nhập để đọc và sửa dữ liệu trong phạm vi tài khoản. Vào màn cần danh mục khi chưa có lựa chọn thì hướng dẫn tạo/chọn danh mục. Đăng xuất hoặc đổi tài khoản phải bỏ lựa chọn và dữ liệu của phiên trước.
- Quản trị chỉ thấy các tuyến theo vai trò. API quyết định quyền trên từng tài nguyên, kể cả khi nhập URL hoặc mã tài nguyên trực tiếp. Hồ sơ rủi ro và bật/tắt trợ lý là hai cài đặt riêng.
- Tiền VND hiển thị 0 lẻ, USD 2 lẻ và kèm đơn vị. Thẻ và bảng dùng giá trị `0` đúng nghĩa. Giá trị thiếu hiện “—” và lý do theo dữ liệu. Đổi tỷ lệ sang phần trăm đúng một lần theo đơn vị trường.
- Ghi `as_of` do API trả trên số liệu phân tích. Mặc định lấy phiên XNYS gần nhất không sau mốc nhỏ hơn giữa phiên có giá mới nhất toàn kho và ngày hiện tại New York. Khi kho giá trống dùng phiên XNYS gần nhất tới hôm nay New York. Ngày chỉ định ngoài phiên XNYS lùi về phiên trước, ngày tương lai trả `422 in_future`. `holdings` dùng ngày dương lịch. Phiên khớp lệnh giấy theo lịch sàn, tách khỏi `as_of` phân tích.
- Hiện “Dữ liệu mô phỏng” theo trường `is_simulated` của dữ liệu. Lệnh và nhóm giấy luôn có nhãn “Mô phỏng”.
- QA AI dùng `IPRM_AI_PROVIDER=stub`. Hệ thống chỉ hỗ trợ tóm tắt mô tả và tin tức tổng hợp. Tài khoản mới mặc định tắt. Model thật giữ tắt do guard còn lọt. Cấu hình v2 hiện qua cờ `VITE_UI_V2`, cắt chuyển theo quyết định Chủ dự án.

## Use case và tiêu chí nghiệm thu

| Use case | Luồng chính | Ngoại lệ và tiêu chí nghiệm thu | Màn |
| --- | --- | --- | --- |
| UC-V2-01 · Tạo danh mục VND/USD | Mở Danh mục → tạo tên/mô tả và chọn tiền cơ sở → mở chi tiết. Xem Dashboard, nắm giữ, hiệu suất, phân bổ, rủi ro. Chọn danh mục rồi chuyển tab. Mở Giao dịch để nạp/rút, mua/bán hoặc đổi tiền. | Danh mục mới phản ánh đúng tiền cơ sở. Hai mã trùng ở hai sàn được phân biệt bằng khóa tài sản. Kho có giá XSTC sang ngày mới trước New York vẫn trả ngày chốt dùng lại được. Thiếu FX chỉ để trống tổng cần quy đổi, giữ số dư từng tiền. Giao dịch bị từ chối gắn lỗi vào ô theo `error.details[].field`. | 01–06 |
| UC-V2-02 · Nhập sao kê | Chọn danh mục và mẫu → tải CSV/XLSX → xem trước số dòng, mẫu và lỗi → chọn Chỉ dòng hợp lệ hoặc Tất cả hoặc không → xem kết quả và lịch sử. | Dòng lỗi có mã giao dịch nếu API trả `external_id`. Với Tất cả hoặc không, một dòng sai làm lô Ghi thất bại và không ghi giao dịch. Một mảng mẫu rỗng có trạng thái rỗng riêng. Lịch sử hiện tên tệp đã làm sạch và giờ Việt Nam. | 08–09 |
| UC-V2-03 · So sánh chỉ số | Chọn danh mục, mã chỉ số, ngày chốt và kỳ → đọc biểu đồ và các thẻ thống kê. | Chỉ số khác tiền cơ sở có ghi chú quy đổi. Chỉ số phẳng và dưới 20 cặp được diễn giải từ lý do từng chỉ số. Alpha `0.00504000` hiện `0,50%`, `0` hiện `0,00%`, thiếu hiện “—” kèm lý do. | 12 |
| UC-V2-04 · Theo dõi và lọc mã | Tạo danh sách, chọn sàn rồi thêm/bỏ mã. Xem giá gần nhất. Chọn bộ lọc thị trường và xem bảng kết quả. | Danh sách thuộc tài khoản. Cùng mã trên hai sàn dùng khóa riêng. Giá thiếu vẫn giữ dòng và ngày chốt nếu có. Giới hạn danh sách và số mã có thông báo theo API. Bộ lọc hiển thị dữ liệu mô tả. | 10–11 |
| UC-V2-05 · Cảnh báo và thông báo | Chọn kiểu, đối tượng, ngưỡng và kênh → lưu → xem lịch sử kích hoạt → mở chuông và đánh dấu đã đọc. | Khi tạo, giao diện gửi thời gian chờ 24 giờ. Quy tắc lỗi có thông báo. Hiển thị trạng thái chưa đọc từ phản hồi. Kênh email QA dùng MailHog. Kiểm quyền với đối tượng thuộc tài khoản khác. | 13–15 |
| UC-V2-06 · Nhóm giấy, lệnh và xếp hạng | Tạo/tham gia nhóm bằng mã mời → chọn tài sản, bên mua/bán, số lượng → xem phí/phiên dự kiến → gửi → xem trạng thái/phiên khớp → mở xếp hạng. | Theo T31, kiểm phiên thường XSTC. Lúc 14:45 giờ Việt Nam trở đi chuyển phiên sau. Sai lô giữ số lượng gốc và lưu trạng thái từ chối, không sinh giao dịch. HNX, UPCoM, biên độ ±20% và lô lẻ ngoài phạm vi nghiệm thu T31. Bảng hạng hiện hạng, tên, TWR, MDD, số giao dịch. Công khai NAV theo phiên của thành viên chờ Chủ dự án. | 16–18 |
| UC-V2-07 · Báo cáo | Chọn danh mục, loại kỳ/thời gian, PDF hoặc XLSX và tùy chọn kèm AI → tạo → theo dõi hàng đợi → tải khi Hoàn tất. | Báo cáo thường chạy khi trợ lý tắt. Tệp ra có ngày chốt, tiền cơ sở, nguồn giá và dấu hiệu mô phỏng theo dữ liệu. Lỗi tạo và tải có thông báo, hạn mức tạo báo cáo có thời gian chờ khi API cung cấp. Đối chiếu dữ liệu thiếu/đủ với bằng chứng FX-3. | 19 |
| UC-V2-08 · Bật trợ lý, tóm tắt và tin | Hồ sơ rủi ro → quyền riêng tư → lưu Bật/Tắt → tải lại kiểm trạng thái. Vào Danh mục → Tóm tắt AI → kiểm ngày chốt, kỳ và hạn mức → tạo tóm tắt → xem dữ kiện, khoảng trống và phản hồi → xem Tin tức. | Trạng thái lấy từ máy chủ theo tài khoản. Hạn mức dùng số API trả. `429 ai_quota_exceeded` có thông báo. Đầu ra bị guard từ chối có báo lỗi. Khi có tóm tắt và tin, câu miễn trừ ở vị trí trong wireframe. Sau khi đổi kỳ/danh mục/tài khoản phải loại bỏ kết quả cũ. | 07, 20–21 |

Đối chiếu các kết quả tính và báo cáo theo [hồ sơ T39](../../tv3/v2/nghiem-thu/t39-backend-chot/README.md). Nghiệm thu runtime cần gắn với SHA và fixture thực tế.
