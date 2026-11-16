# TV1 — Giao diện và trải nghiệm người dùng

Phụ trách luồng người dùng từ đăng ký đến xem kết quả phân tích trên Dashboard. Đối chiếu thông tin hiển thị với phản hồi API và bộ đáp án của TV3. Tổng hợp báo cáo, slide và kịch bản bảo vệ.

Xem [kế hoạch tổng](./00_Ke_hoach_tong.md) để đối chiếu phạm vi và công thức dùng chung. Cập nhật trạng thái và minh chứng trong [bảng tiến độ](./04_Theo_doi_tien_do.md) sau mỗi lần bàn giao. Các phụ thuộc cùng đợt là điều kiện nghiệm thu. Có thể bắt đầu từ hợp đồng API, dữ liệu mẫu hoặc tài liệu nháp.

## T01

### Đặc tả luồng người dùng và dựng wireframe

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 1 |
| Bàn giao | Cuối tuần 2 |
| Task phụ thuộc để nghiệm thu | — |
| Người kiểm tra | TV3 |

**Đầu vào.** Bản tóm tắt đồ án và phạm vi bản cốt lõi trong kế hoạch tổng.

**Công việc**

- Viết bản đầu của SRS và Use Case cho đăng ký, đăng nhập, hồ sơ rủi ro, tạo danh mục, nhập giao dịch và xem phân tích. Ghi luồng thành công, lỗi nhập liệu, phiên hết hạn và trường hợp chưa có giao dịch.
- Dựng wireframe cho đăng nhập, danh mục, form giao dịch và Dashboard. Phác thảo các trạng thái đang tải, danh mục trống, thiếu giá và chưa đủ dữ liệu.
- Chốt với TV2 và TV3 các trường cần hiển thị, đơn vị, ngày chốt dữ liệu và ví dụ phản hồi API.

**Đầu ra.** Bản đầu SRS, bộ Use Case và wireframe cho luồng cốt lõi.

**Cách kiểm tra.** TV3 đi qua từng bước của luồng demo và kiểm tra wireframe có vị trí cho dữ liệu giá, kỳ tính, đơn vị và trạng thái thiếu dữ liệu.

## T04

### Làm màn hình tài khoản, hồ sơ và danh mục

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 3 |
| Bàn giao | Cuối tuần 4 |
| Task phụ thuộc để nghiệm thu | [T01](./01_TV1_Giao_dien.md#t01), [T02](./02_TV2_Backend_Tich_hop.md#t02), [T05](./02_TV2_Backend_Tich_hop.md#t05) |
| Người kiểm tra | TV3 |

**Đầu vào.** Wireframe, OpenAPI và JSON mẫu. Dùng API T05 để nghiệm thu.

**Công việc**

- Xây màn hình đăng ký, đăng nhập, đăng xuất, hồ sơ rủi ro và danh sách danh mục. Cho phép tạo và sửa thông tin danh mục.
- Hiển thị lỗi trường dữ liệu và phản hồi khi phiên hết hạn. Dùng hợp đồng API để dựng giao diện trước rồi nối API thật khi TV2 bàn giao.
- Thử hai người dùng, mỗi người có hồ sơ và danh mục riêng.

**Đầu ra.** Màn hình tài khoản, hồ sơ rủi ro và danh mục kết nối API thật.

**Cách kiểm tra.** TV3 đăng ký hai tài khoản thử, lưu hồ sơ, tạo danh mục, tải lại trang và xác nhận mỗi tài khoản chỉ thấy danh mục của mình.

## T07

### Làm form giao dịch và bảng nắm giữ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 5 |
| Bàn giao | Cuối tuần 6 |
| Task phụ thuộc để nghiệm thu | [T04](./01_TV1_Giao_dien.md#t04), [T08](./02_TV2_Backend_Tich_hop.md#t08) |
| Người kiểm tra | TV3 |

**Đầu vào.** Màn hình danh mục và hợp đồng API giao dịch. Dùng phản hồi mẫu của TV2 khi API đang được tích hợp.

**Công việc**

- Làm form mua, bán, nạp, rút, phí và cổ tức tiền mặt. Chỉ hiển thị các trường phù hợp từng loại giao dịch.
- Làm lịch sử giao dịch, bảng số lượng nắm giữ và tiền mặt. Làm mới dữ liệu sau khi lưu thành công.
- Hiển thị lỗi thiếu dữ liệu, bán quá số lượng hoặc rút quá số dư theo phản hồi backend.

**Đầu ra.** Form và lịch sử giao dịch cùng bảng số dư, số lượng nắm giữ.

**Cách kiểm tra.** TV3 chạy luồng nạp, mua và bán qua giao diện, đối chiếu với bộ tính tay và xác nhận giao dịch bị từ chối giữ nguyên số dư.

## T10

### Hiển thị hiệu suất và phân bổ trên Dashboard

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 7 |
| Bàn giao | Cuối tuần 8 |
| Task phụ thuộc để nghiệm thu | [T07](./01_TV1_Giao_dien.md#t07), [T11](./02_TV2_Backend_Tich_hop.md#t11) |
| Người kiểm tra | TV3 |

**Đầu vào.** Luồng giao dịch đã chạy, hợp đồng API định giá, hiệu suất và phân bổ.

**Công việc**

- Làm thẻ NAV, nạp/rút, lãi lỗ, biểu đồ hiệu suất và lựa chọn kỳ ngày, tháng, năm. Hiển thị ngày chốt, đơn vị và nguồn giá.
- Hiển thị phân bổ theo mã, loại, ngành và tiền mặt. Làm trạng thái đang tải, danh mục trống, giá thiếu và lỗi API.
- Đối chiếu các con số trên biểu đồ và số liệu tóm tắt với cùng phản hồi API.

**Đầu ra.** Dashboard hiệu suất và phân bổ đọc API thật.

**Cách kiểm tra.** TV3 dùng danh mục mẫu có nạp thêm tiền trong phiên giá đứng yên, xác nhận NAV thay đổi theo số tiền nạp và TWR ngày hiển thị 0%.

## T13

### Hiển thị rủi ro và heatmap tương quan

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 9 |
| Bàn giao | Cuối tuần 10 |
| Task phụ thuộc để nghiệm thu | [T10](./01_TV1_Giao_dien.md#t10), [T14](./02_TV2_Backend_Tich_hop.md#t14) |
| Người kiểm tra | TV3 |

**Đầu vào.** Dashboard hiệu suất và hợp đồng API rủi ro.

**Công việc**

- Làm thẻ Volatility, Sharpe Ratio, Maximum Drawdown và tỷ trọng tập trung theo mã/ngành. Ghi rõ kỳ dùng để tính và đơn vị.
- Làm heatmap tương quan có nhãn mã, thang màu và giá trị. Hiển thị lý do khi thiếu mẫu hoặc phương sai bằng 0.
- Đối chiếu số liệu và trạng thái với API cho cả danh mục mẫu đầy đủ và danh mục có lịch sử ngắn.

**Đầu ra.** Màn hình rủi ro và heatmap tương quan kết nối API thật.

**Cách kiểm tra.** TV3 đối chiếu drawdown, tỷ trọng cao nhất và giá trị tương quan trên UI với kết quả engine. Giá trị chưa xác định hiển thị kèm lý do.

## T16

### Kiểm thử trình duyệt và viết hướng dẫn sử dụng

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 11 |
| Bàn giao | Cuối tuần 12 |
| Task phụ thuộc để nghiệm thu | [T07](./01_TV1_Giao_dien.md#t07), [T10](./01_TV1_Giao_dien.md#t10), [T13](./01_TV1_Giao_dien.md#t13) |
| Người kiểm tra | TV3 |

**Đầu vào.** Luồng giao dịch, Dashboard hiệu suất và màn hình rủi ro đã nối API.

**Công việc**

- Viết và chạy Playwright cho đăng nhập, tạo danh mục, nhập giao dịch, xem hiệu suất, phân bổ và rủi ro.
- Chạy ca danh mục trống, form lỗi, phiên hết hạn và giá thiếu. Sửa vấn đề giao diện được ghi nhận trong kiểm thử.
- Viết hướng dẫn người dùng với dữ liệu mẫu tái hiện được và ảnh màn hình từ bản tích hợp.

**Đầu ra.** Kết quả Playwright, hướng dẫn sử dụng và bản giao diện đã xử lý lỗi luồng chính.

**Cách kiểm tra.** TV3 chạy lại các ca trình duyệt trên bộ dữ liệu mẫu, xác nhận số liệu khớp và các bước trong hướng dẫn làm được.

## T19

### Hoàn thiện báo cáo, slide và kịch bản bảo vệ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 13 |
| Bàn giao | Cuối tuần 14 |
| Task phụ thuộc để nghiệm thu | [T16](./01_TV1_Giao_dien.md#t16), [T18](./03_TV3_Du_lieu_Phan_tich.md#t18), [T20](./02_TV2_Backend_Tich_hop.md#t20), [T21](./03_TV3_Du_lieu_Phan_tich.md#t21) |
| Người kiểm tra | TV3 |

**Đầu vào.** Kết quả kiểm thử trình duyệt, hình ảnh bản cốt lõi và dữ liệu demo đã đối chiếu.

**Công việc**

- Hoàn tất SRS, tổng hợp báo cáo và slide từ tài liệu của cả nhóm. Hoàn tất Use Case và Activity Diagram, ghép Sequence Diagram, Class Diagram, ERD và kiến trúc vào hồ sơ.
- Soạn kịch bản demo theo luồng người dùng, dự trù thời gian và chỉ định dữ liệu mẫu ở mỗi bước.
- Chạy thử với gói nộp T20. TV1 trình bày luồng người dùng, TV2 trình bày kiến trúc và bảo mật, TV3 giải thích một phép tính có thể đối chiếu.

**Đầu ra.** Báo cáo, slide, bộ sơ đồ và kịch bản bảo vệ đã diễn tập.

**Cách kiểm tra.** TV3 rà ví dụ số liệu với T21. Cả nhóm chạy kịch bản trên đúng bản nộp và xác nhận ảnh, thuật ngữ và số liệu trong báo cáo khớp sản phẩm.
