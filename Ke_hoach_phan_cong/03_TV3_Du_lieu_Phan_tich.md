# TV3 — Dữ liệu và phân tích tài chính

Phụ trách dữ liệu giá ngày, kế toán danh mục, hiệu suất và phân tích rủi ro. Bàn giao thuật toán dưới dạng module có đầu vào, đầu ra và bộ dữ liệu đối chiếu tính tay để TV2 tích hợp.

Xem [kế hoạch tổng](./00_Ke_hoach_tong.md) để đối chiếu phạm vi và công thức dùng chung. Cập nhật trạng thái và minh chứng trong [bảng tiến độ](./04_Theo_doi_tien_do.md) sau mỗi lần bàn giao. Các phụ thuộc cùng đợt là điều kiện nghiệm thu. Có thể bắt đầu từ hợp đồng API, dữ liệu mẫu hoặc tài liệu nháp.

## T03

### Đặc tả công thức và chuẩn bị dữ liệu đối chiếu

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 1 |
| Bàn giao | Cuối tuần 2 |
| Task phụ thuộc để nghiệm thu | — |
| Người kiểm tra | TV2 |

**Đầu vào.** Phạm vi tính toán trong đề cương và quy ước kỹ thuật trong kế hoạch tổng.

**Công việc**

- Mô tả giá vốn bình quân, lãi lỗ đã thực hiện và chưa thực hiện, số dư tiền, NAV, phân bổ và TWR. Ghi quy tắc làm tròn, dấu của dòng tiền và ví dụ từng bước.
- Đặc tả Volatility, Sharpe Ratio, Maximum Drawdown, tương quan Pearson và tỷ trọng tập trung. Ghi điều kiện chỉ số chưa xác định và cách xử lý ngày thiếu giá.
- Tạo bảng dữ liệu nhỏ có kết quả tính tay cho mua/bán có phí, nạp/rút khi giá đứng yên, cổ tức tiền mặt và drawdown.

**Đầu ra.** Đặc tả thuật toán và bộ dữ liệu nhỏ có đáp án tính tay.

**Cách kiểm tra.** TV2 tái tính được các số dư, giá vốn, lãi lỗ và TWR mẫu từ đầu vào, rồi xác nhận dữ liệu đủ để viết ca kiểm thử cho hai engine.

## T06

### Chuẩn hóa mã tài sản và nhập giá lịch sử

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 3 |
| Bàn giao | Cuối tuần 4 |
| Task phụ thuộc để nghiệm thu | [T02](./02_TV2_Backend_Tich_hop.md#t02), [T03](./03_TV3_Du_lieu_Phan_tich.md#t03) |
| Người kiểm tra | TV2 |

**Đầu vào.** ERD lịch sử giá, quy ước ngày phiên và ví dụ giá đóng cửa.

**Công việc**

- Lập danh mục mã cổ phiếu, ETF, ETF vàng và metadata loại tài sản, ngành, đồng tiền, nguồn giá. Xác định bộ mã và khoảng ngày dành cho demo.
- Xây bộ nhập CSV với các trường mã, ngày phiên, giá đóng cửa và nguồn. Từ chối giá không hợp lệ và ghi rõ mã/ngày bị thiếu.
- Lưu khóa duy nhất theo mã và ngày phiên. Chuẩn bị CSV mẫu có nguồn hoặc được đánh dấu là dữ liệu mô phỏng.

**Đầu ra.** Danh mục mã tài sản, bộ nhập CSV và bộ giá lịch sử dùng cho demo.

**Cách kiểm tra.** TV2 nhập cùng một bộ giá hai lần, xác nhận số bản ghi ổn định, giá chỉnh sửa được cập nhật và lỗi chỉ rõ mã/ngày liên quan.

## T09

### Xây Portfolio Accounting Engine

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 5 |
| Bàn giao | Cuối tuần 6 |
| Task phụ thuộc để nghiệm thu | [T02](./02_TV2_Backend_Tich_hop.md#t02), [T03](./03_TV3_Du_lieu_Phan_tich.md#t03) |
| Người kiểm tra | TV2 |

**Đầu vào.** Hợp đồng dữ liệu giao dịch và đặc tả giá vốn, tiền mặt và phí.

**Công việc**

- Tính số lượng, giá vốn bình quân, tiền mặt và lãi đã thực hiện từ sổ giao dịch. Tính lãi chưa thực hiện khi được cung cấp giá định giá hợp lệ.
- Tách xử lý mua, bán, nạp, rút, phí và cổ tức tiền mặt. Bảo toàn thứ tự giao dịch trong cùng ngày và trả nguyên nhân khi lịch sử tạo số dư âm.
- Bàn giao sớm cho TV2 các hàm tính vị thế và số dư, dữ liệu mẫu và đáp án kỳ vọng để ráp API trong cùng đợt.

**Đầu ra.** Accounting Engine độc lập với cơ sở dữ liệu, tài liệu đầu vào/đầu ra và kiểm thử từng loại giao dịch.

**Cách kiểm tra.** TV2 đối chiếu ca mua 5 cổ phần giá 100 USD có phí 2 USD, bán 2 cổ phần giá 120 USD có phí 1 USD, sau đó kiểm tra ca bán hết và nhập lùi ngày.

## T12

### Xây định giá theo phiên, TWR và kết nối nguồn giá

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 7 |
| Bàn giao | Cuối tuần 8 |
| Task phụ thuộc để nghiệm thu | [T06](./03_TV3_Du_lieu_Phan_tich.md#t06), [T09](./03_TV3_Du_lieu_Phan_tich.md#t09) |
| Người kiểm tra | TV2 |

**Đầu vào.** Giá đóng cửa, danh mục mã tài sản, Accounting Engine và đặc tả TWR.

**Công việc**

- Tính NAV từ tiền mặt và vị thế theo từng phiên, xác định giá trị và tỷ trọng các nhóm phân bổ, ghép lợi suất hợp lệ thành TWR theo kỳ.
- Áp dụng lịch XNYS, quy ước dòng tiền cuối phiên và xử lý lần đầu cấp vốn. Đánh dấu phiên thiếu giá hoặc mẫu số không hợp lệ.
- Làm adapter lấy giá ngày từ Twelve Data và cập nhật theo mã/ngày. Kiểm tra timeout, giới hạn yêu cầu và phản hồi lỗi bằng dữ liệu mẫu. Chạy kiểm tra nguồn thật khi có khóa và quyền sử dụng phù hợp.

**Đầu ra.** Module định giá/TWR, adapter giá và ca kiểm thử cho nạp/rút, phiên thiếu giá và lỗi đồng bộ.

**Cách kiểm tra.** TV2 xác nhận nạp/rút khi giá đứng yên cho TWR 0% nếu có NAV đầu kỳ, đồng thời kiểm tra lần đầu cấp vốn, thiếu giá và chạy lại đồng bộ.

## T15

### Xây Risk Analytics Engine

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 9 |
| Bàn giao | Cuối tuần 10 |
| Task phụ thuộc để nghiệm thu | [T03](./03_TV3_Du_lieu_Phan_tich.md#t03), [T12](./03_TV3_Du_lieu_Phan_tich.md#t12) |
| Người kiểm tra | TV2 |

**Đầu vào.** Đặc tả chỉ số, chuỗi TWR và giá đóng cửa theo lịch phiên.

**Công việc**

- Tính Volatility và Sharpe từ lợi suất danh mục, Maximum Drawdown từ chỉ số TWR và tập trung vốn theo tỷ trọng NAV.
- Tính tương quan Pearson từ lợi suất của từng cặp tài sản ở các phiên trùng nhau. Xử lý chuỗi ngắn, phiên thiếu giá và phương sai bằng 0.
- Trả kỳ tính, số quan sát và lý do chưa tính được để backend và UI trình bày.

**Đầu ra.** Risk Analytics Engine độc lập, mô tả công thức, dữ liệu đối chiếu và ca kiểm thử.

**Cách kiểm tra.** TV2 đối chiếu chuỗi 100 → 120 → 90 cho Maximum Drawdown 25%, thêm ca tương quan cao, giá đứng yên, thiếu phiên và chưa đủ mẫu.

## T18

### Đối chiếu số liệu và chuẩn bị dữ liệu nghiệm thu

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 11 |
| Bàn giao | Cuối tuần 12 |
| Task phụ thuộc để nghiệm thu | [T09](./03_TV3_Du_lieu_Phan_tich.md#t09), [T12](./03_TV3_Du_lieu_Phan_tich.md#t12), [T15](./03_TV3_Du_lieu_Phan_tich.md#t15), [T16](./01_TV1_Giao_dien.md#t16), [T17](./02_TV2_Backend_Tich_hop.md#t17) |
| Người kiểm tra | TV2 |

**Đầu vào.** Hai engine, bộ giá, bộ đáp án tính tay và bản Docker Compose.

**Công việc**

- Chạy lại các phép tính bằng bộ đầu vào độc lập. So kết quả engine, API và giao diện trên cùng dữ liệu và kỳ tính.
- Thử nhập lại CSV, lỗi API giá và thiếu phiên. Ghi lại trạng thái sau lỗi và sau khi chạy lại.
- Chuẩn bị bộ dữ liệu demo đủ mẫu cho rủi ro. Đo thời gian phản hồi khi tăng số tài sản và giao dịch, ghi kích thước mẫu và môi trường đo.

**Đầu ra.** Bộ dữ liệu demo, bảng đối chiếu số liệu, kết quả xử lý lỗi nguồn giá và số đo thời gian phản hồi.

**Cách kiểm tra.** TV2 tái hiện ca nghiệm thu từ bản dựng sạch, đối chiếu đầu ra và xác nhận các bước chạy lại đồng bộ khi có lỗi.

## T21

### Chốt tài liệu thuật toán và bằng chứng kiểm thử

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 13 |
| Bàn giao | Cuối tuần 14 |
| Task phụ thuộc để nghiệm thu | [T18](./03_TV3_Du_lieu_Phan_tich.md#t18) |
| Người kiểm tra | TV2 |

**Đầu vào.** Kết quả nghiệm thu, bộ đối chiếu số liệu và công thức đã dùng trong bản cốt lõi.

**Công việc**

- Hoàn tất tài liệu thuật toán, quy ước ngày phiên và dòng tiền, xử lý dữ liệu thiếu, giới hạn của phép đo và nguồn dữ liệu.
- Gom bộ ca kiểm thử, kết quả kỳ vọng, kết quả thực tế và hướng dẫn tái hiện. Chuẩn bị một bảng tính ngắn để giải thích trong phần bảo vệ.
- Nếu nhóm xác nhận đã đạt mốc tuần 12 và hồ sơ sẵn sàng, viết quy tắc cảnh báo tỷ trọng, TV2 nối API và TV1 hiển thị. Kiểm tra ngưỡng bằng, dưới và trên giới hạn.

**Đầu ra.** Tài liệu thuật toán, kết quả kiểm thử, bảng đối chiếu mẫu và cảnh báo nếu được đưa vào phạm vi bản nộp.

**Cách kiểm tra.** TV2 kiểm tra các công thức và kết quả từ bản nộp. Nếu có cảnh báo, TV1 kiểm tra trạng thái ở cả ba trường hợp ngưỡng.
