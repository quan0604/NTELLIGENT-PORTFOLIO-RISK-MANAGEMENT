# TV2 — Backend và tích hợp

Phụ trách cơ sở dữ liệu, xác thực, API, tích hợp hai engine và đóng gói bản chạy. Cung cấp OpenAPI và phản hồi mẫu sớm để TV1 phát triển giao diện. Kiểm tra quyền truy cập tại backend và chuẩn bị môi trường chạy chung.

Xem [kế hoạch tổng](./00_Ke_hoach_tong.md) để đối chiếu phạm vi và công thức dùng chung. Cập nhật trạng thái và minh chứng trong [bảng tiến độ](./04_Theo_doi_tien_do.md) sau mỗi lần bàn giao. Các phụ thuộc cùng đợt là điều kiện nghiệm thu. Có thể bắt đầu từ hợp đồng API, dữ liệu mẫu hoặc tài liệu nháp.

## T02

### Thiết kế kiến trúc, dữ liệu và hợp đồng API

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 1 |
| Bàn giao | Cuối tuần 2 |
| Task phụ thuộc để nghiệm thu | — |
| Người kiểm tra | TV1 |

**Đầu vào.** Phạm vi bản cốt lõi. Dùng bản nháp song song từ TV1 và TV3 để rà giao diện và quy ước số liệu.

**Công việc**

- Vẽ kiến trúc Modular Monolith và ERD cho tài khoản, phiên, hồ sơ rủi ro, danh mục, tài sản, giao dịch, lịch sử giá và nhật ký. Ghi khóa chính, khóa ngoại và quy tắc quyền sở hữu.
- Đặc tả các nhóm API xác thực, hồ sơ, danh mục, tài sản, giao dịch, giá, hiệu suất, phân bổ và rủi ro. Mỗi nhóm có ví dụ thành công và lỗi. Chốt định dạng ngày phiên, số tiền và trạng thái dữ liệu.
- Chuẩn bị cấu hình frontend, backend và PostgreSQL cho môi trường phát triển. Viết hướng dẫn chạy và cung cấp JSON mẫu cho TV1.

**Đầu ra.** Sơ đồ kiến trúc, ERD, OpenAPI bản đầu, JSON mẫu và hướng dẫn chạy môi trường phát triển.

**Cách kiểm tra.** TV1 dùng JSON mẫu dựng được màn hình danh mục. Cả nhóm đối chiếu được mã danh mục, giao dịch, ký hiệu tài sản, đơn vị thời gian và trường dữ liệu qua các lớp.

## T05

### Xây xác thực, phân quyền và API danh mục

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 3 |
| Bàn giao | Cuối tuần 4 |
| Task phụ thuộc để nghiệm thu | [T01](./01_TV1_Giao_dien.md#t01), [T02](./02_TV2_Backend_Tich_hop.md#t02) |
| Người kiểm tra | TV1 |

**Đầu vào.** ERD, OpenAPI, Use Case tài khoản và danh mục.

**Công việc**

- Tạo migration và API đăng ký, đăng nhập, đăng xuất, hồ sơ rủi ro, danh sách, tạo và cập nhật danh mục.
- Băm mật khẩu bằng Argon2id. Dùng phiên có thời hạn và cookie bảo mật, kiểm soát CSRF cho yêu cầu ghi và giới hạn đăng nhập sai.
- Kiểm tra quyền sở hữu ở lớp API và nghiệp vụ. Cấp quyền quản trị riêng cho các thao tác vận hành. Bàn giao mẫu phản hồi lỗi để TV1 tích hợp.

**Đầu ra.** API tài khoản, hồ sơ và danh mục cùng migration và kiểm thử quyền truy cập.

**Cách kiểm tra.** TV1 dùng hai tài khoản qua API hoặc giao diện để xác nhận phân tách dữ liệu, từ chối thao tác ghi không hợp lệ và vô hiệu hóa phiên sau đăng xuất.

## T08

### Xây API giao dịch và tích hợp Accounting Engine

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 5 |
| Bàn giao | Cuối tuần 6 |
| Task phụ thuộc để nghiệm thu | [T05](./02_TV2_Backend_Tich_hop.md#t05), [T06](./03_TV3_Du_lieu_Phan_tich.md#t06), [T09](./03_TV3_Du_lieu_Phan_tich.md#t09) |
| Người kiểm tra | TV1 |

**Đầu vào.** API danh mục, danh mục mã tài sản, Accounting Engine và bộ kiểm thử của TV3.

**Công việc**

- Xây API ghi và đọc lịch sử giao dịch. Kiểm tra quyền sở hữu, loại giao dịch, giá trị, mã tài sản và dữ liệu ngày.
- Kiểm tra tiền và số lượng theo thứ tự giao dịch, kể cả khi nhập lùi ngày. Thực hiện kiểm tra và ghi trong cùng giao dịch cơ sở dữ liệu, khóa theo danh mục để các yêu cầu đồng thời dùng cùng trạng thái nhất quán.
- Nối kết quả engine với API số dư, nắm giữ và lãi đã thực hiện. Trả mã lỗi ổn định để form hiển thị đúng nguyên nhân.

**Đầu ra.** API giao dịch và nắm giữ nối Accounting Engine, kèm kiểm thử tích hợp.

**Cách kiểm tra.** TV1 chạy luồng nạp–mua–bán, đối chiếu kết quả mẫu và xác nhận giao dịch sai hoặc hai yêu cầu chi vượt số dư cùng lúc không tạo trạng thái âm.

## T11

### Cung cấp API định giá, TWR và phân bổ

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 7 |
| Bàn giao | Cuối tuần 8 |
| Task phụ thuộc để nghiệm thu | [T06](./03_TV3_Du_lieu_Phan_tich.md#t06), [T08](./02_TV2_Backend_Tich_hop.md#t08), [T12](./03_TV3_Du_lieu_Phan_tich.md#t12) |
| Người kiểm tra | TV1 |

**Đầu vào.** Dữ liệu giá, sổ giao dịch và kết quả định giá/TWR từ TV3.

**Công việc**

- Tích hợp chuỗi định giá theo phiên, kết quả hiệu suất theo kỳ và các chiều phân bổ vào API. Trả ngày chốt, kỳ tính, USD hoặc phần trăm, nguồn giá và trạng thái dữ liệu.
- Nối tác vụ đồng bộ với kho giá và lưu lần chạy, số bản ghi cập nhật cùng lỗi gần nhất. Giữ cơ chế nạp CSV cho môi trường offline.
- Viết ca API có và thiếu giá, kiểm tra quyền sở hữu và đối chiếu kết quả với bộ kiểm thử.

**Đầu ra.** API định giá, hiệu suất và phân bổ cùng trạng thái đồng bộ giá.

**Cách kiểm tra.** TV1 nối Dashboard, xác nhận cùng một kỳ và danh mục trả NAV, TWR, phân bổ và trạng thái nhất quán. Ca thiếu giá chỉ rõ mã và ngày bị ảnh hưởng.

## T14

### Tích hợp Risk Engine và màn hình quản trị

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 9 |
| Bàn giao | Cuối tuần 10 |
| Task phụ thuộc để nghiệm thu | [T11](./02_TV2_Backend_Tich_hop.md#t11), [T15](./03_TV3_Du_lieu_Phan_tich.md#t15) |
| Người kiểm tra | TV1 |

**Đầu vào.** Chuỗi NAV/TWR từ API và đầu ra Risk Analytics Engine.

**Công việc**

- Cung cấp API rủi ro theo danh mục, gồm chỉ số, ma trận tương quan, kỳ tính, số quan sát và trạng thái dữ liệu.
- Kiểm tra quyền sở hữu danh mục trên endpoint phân tích. Bổ sung API và màn hình quản trị cơ bản để xem danh sách tài khoản, nhật ký vận hành và trạng thái đồng bộ.
- Kiểm thử phản hồi với lịch sử ngắn, khoảng thiếu giá và tài khoản khác quyền.

**Đầu ra.** API rủi ro, màn hình quản trị cơ bản và kiểm thử quyền truy cập.

**Cách kiểm tra.** TV1 nối giao diện rủi ro, xác nhận người dùng xem dữ liệu danh mục của mình và chỉ tài khoản quản trị truy cập được màn hình vận hành.

## T17

### Đóng gói, kiểm tra bảo mật và dựng môi trường sạch

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 11 |
| Bàn giao | Cuối tuần 12 |
| Task phụ thuộc để nghiệm thu | [T08](./02_TV2_Backend_Tich_hop.md#t08), [T11](./02_TV2_Backend_Tich_hop.md#t11), [T14](./02_TV2_Backend_Tich_hop.md#t14) |
| Người kiểm tra | TV1 |

**Đầu vào.** Frontend, API, database, hai engine và bộ dữ liệu giá đã tích hợp.

**Công việc**

- Đóng gói Docker Compose cho frontend, backend và PostgreSQL, dùng Nginx và HTTPS cho bản demo. Cung cấp mẫu cấu hình, lệnh migration, lệnh nạp dữ liệu mẫu và kiểm tra sức khỏe dịch vụ.
- Chạy ca xác thực, quyền sở hữu, CSRF, giới hạn đăng nhập sai và đăng xuất. Kiểm tra bí mật được truyền qua cấu hình môi trường.
- Thử dựng lại từ môi trường sạch và viết các bước kiểm tra khi dịch vụ, database hoặc nguồn giá gặp lỗi.

**Đầu ra.** Bản cốt lõi chạy bằng Docker Compose, README cài đặt và kết quả kiểm thử bảo mật.

**Cách kiểm tra.** TV1 làm theo README từ môi trường sạch, hoàn thành luồng demo và kiểm tra tình huống phiên đăng xuất, truy cập danh mục người khác và thiếu quyền ghi.

## T20

### Chốt bản nộp và tài liệu kỹ thuật

| Thông tin | Nội dung |
|---|---|
| Bắt đầu | Tuần 13 |
| Bàn giao | Cuối tuần 14 |
| Task phụ thuộc để nghiệm thu | [T17](./02_TV2_Backend_Tich_hop.md#t17), [T18](./03_TV3_Du_lieu_Phan_tich.md#t18) |
| Người kiểm tra | TV1 |

**Đầu vào.** Bản cốt lõi đã nghiệm thu, hướng dẫn cài đặt và bộ dữ liệu demo.

**Công việc**

- Đóng gói mã nguồn, Docker Compose, cấu hình mẫu và bộ dữ liệu hợp lệ. Ghi mã phiên bản dùng khi bảo vệ.
- Hoàn tất README, sơ đồ kiến trúc, ERD, tài liệu API và phần kỹ thuật của Sequence Diagram/Class Diagram.
- Chạy lại luồng demo từ bản đóng gói và bàn giao cho TV1 để diễn tập.

**Đầu ra.** Gói bản nộp, tài liệu cài đặt, kiến trúc, ERD, API và sơ đồ kỹ thuật.

**Cách kiểm tra.** TV1 dựng hệ thống từ đúng gói nộp, dùng tài khoản và dữ liệu demo đã chuẩn bị rồi chạy thành công kịch bản bảo vệ.
