# Theo dõi tiến độ triển khai

Dùng bảng này trong buổi rà tiến độ cuối tuần. Thay TV1, TV2 và TV3 bằng tên thật trong bảng vai trò khi nhóm nhận việc. Chọn tuần khởi động theo lịch thực tế, sau đó giữ mốc bàn giao tương đối để đối chiếu với [kế hoạch tổng](./00_Ke_hoach_tong.md).

| Vai trò | Thành viên |
|---|---|
| [TV1 · Giao diện](./01_TV1_Giao_dien.md) |  |
| [TV2 · Backend và tích hợp](./02_TV2_Backend_Tich_hop.md) |  |
| [TV3 · Dữ liệu và phân tích](./03_TV3_Du_lieu_Phan_tich.md) |  |

**Trạng thái sử dụng** gồm `Chưa bắt đầu`, `Đang làm`, `Chờ kiểm tra`, `Bị chặn` và `Hoàn thành`. Với task bị chặn, ghi mã task liên quan, vướng mắc và bước gỡ. Khi chuyển sang hoàn thành, ghi đường dẫn đầu ra hoặc minh chứng và xác nhận của người kiểm tra.

| Mã | Đầu ra | Phụ trách | Kiểm tra | Tuần bàn giao | Phụ thuộc | Trạng thái | Minh chứng hoặc vướng mắc |
|---|---|---|---|---|---|---|---|
| [T01](./01_TV1_Giao_dien.md#t01) | Bản đầu SRS, bộ Use Case và wireframe cho luồng cốt lõi. | TV1 | TV3 | 2 | — | Hoàn thành | TV3 retest đạt tại `b1fd858`. Decision Owner xác nhận và hợp nhất tại [PR #2](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/2#issuecomment-6936197098). |
| [T02](./02_TV2_Backend_Tich_hop.md#t02) | Sơ đồ kiến trúc, ERD, OpenAPI bản đầu, JSON mẫu và hướng dẫn chạy môi trường phát triển. | TV2 | TV1 | 2 | — | Hoàn thành | TV1 xác nhận tại `0d4c9dd` (bình luận ở [PR #3](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/3)), 7 câu mở đã trả lời. Đầu ra ở `docs/tv2/` và `docs/hop-dong/`, chi tiết tại [bàn giao T02](../docs/tv2/ban-giao-t02.md). Hợp nhất vào `main` ở `5488c90`. |
| [T03](./03_TV3_Du_lieu_Phan_tich.md#t03) | Đặc tả thuật toán và bộ dữ liệu nhỏ có đáp án tính tay. | TV3 | TV2 | 2 | — | Chờ kiểm tra | Bản v3 bổ sung 12 fixture; tính lại 13/13 ca cũ và 12/12 ca mới. `main` đã đồng bộ tại `6d7d92d`; kiểm thử nền 145 passed, 228 skipped. Chờ Decision Owner giao TV2 QA trên SHA mới sau push. [Bàn giao T03](../docs/tv3/ban-giao-t03.md), [PR #1](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/1). |
| [T04](./01_TV1_Giao_dien.md#t04) | Màn hình tài khoản, hồ sơ rủi ro và danh mục kết nối API thật. | TV1 | TV3 | 4 | T01, T02, T05 | Hoàn thành | TV3 QA độc lập đạt tại frontend `f8c9c1d` với API T05 `2cd449f`. Decision Owner xác nhận và hợp nhất tại [PR #5](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/5#issuecomment-6936198482). |
| [T05](./02_TV2_Backend_Tich_hop.md#t05) | API tài khoản, hồ sơ và danh mục cùng migration và kiểm thử quyền truy cập. | TV2 | TV1 | 4 | T01, T02 | Hoàn thành | Đã đạt kiểm tra kỹ thuật độc lập (QA vòng 4, tiêu chí 1–6, `2cd449f`, 373 test) và TV1 xác nhận 37/37 kiểm tra tại `76fd444` ([PR #4](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/4)). Chi tiết ở [bàn giao T05](../docs/tv2/ban-giao-t05.md) và [thử API](../docs/tv2/thu-api-t05.md). Hợp nhất vào `main` ở `2f304a6`. T01 đã được nghiệm thu tại PR #2. |
| [T06](./03_TV3_Du_lieu_Phan_tich.md#t06) | Danh mục mã tài sản, bộ nhập CSV và bộ giá lịch sử dùng cho demo. | TV3 | TV2 | 4 | T02, T03 | Chưa bắt đầu |  |
| [T07](./01_TV1_Giao_dien.md#t07) | Form và lịch sử giao dịch cùng bảng số dư, số lượng nắm giữ. | TV1 | TV3 | 6 | T04, T08 | Chưa bắt đầu |  |
| [T08](./02_TV2_Backend_Tich_hop.md#t08) | API giao dịch và nắm giữ nối Accounting Engine, kèm kiểm thử tích hợp. | TV2 | TV1 | 6 | T05, T06, T09 | Chờ kiểm tra | Nhánh `tv2/t08-giao-dich-nam-giu`, đã qua hai vòng QA độc lập (528 test PostgreSQL, 233 không DB). Engine T09 đã hợp nhất vào nhánh bằng merge commit từ `tv3/t09-accounting-engine`. Chưa mở PR: chờ T03 và T09 vào `main`, nghiệm thu T06 và T09. Hợp đồng ở PR #8. |
| [T09](./03_TV3_Du_lieu_Phan_tich.md#t09) | Accounting Engine độc lập với cơ sở dữ liệu, tài liệu đầu vào/đầu ra và kiểm thử từng loại giao dịch. | TV3 | TV2 | 6 | T02, T03 | Chưa bắt đầu |  |
| [T10](./01_TV1_Giao_dien.md#t10) | Dashboard hiệu suất và phân bổ đọc API thật. | TV1 | TV3 | 8 | T07, T11 | Chưa bắt đầu |  |
| [T11](./02_TV2_Backend_Tich_hop.md#t11) | API định giá, hiệu suất và phân bổ cùng trạng thái đồng bộ giá. | TV2 | TV1 | 8 | T06, T08, T12 | Chờ kiểm tra | T11-1 (định giá, hiệu suất, phân bổ, trạng thái giá) trên nhánh `tv2/t11-api-phan-tich` đã cập nhật nền T06/T08 (`5dfd0ac`): 806 test PostgreSQL pass, 419 test không DB pass; chờ TV1 kiểm tra ([bàn giao T11-1](../docs/tv2/ban-giao-t11-1.md)). T11-2 (đồng bộ giá Twelve Data, lịch sử đồng bộ) đã làm trên cùng nhánh, chưa push, chưa mở PR: 455 test PostgreSQL pass, 456 test không DB pass (455 bỏ qua), 15 test đột biến. Đột biến khóa tư vấn (a2) chưa bị bắt ([bàn giao T11-2](../docs/tv2/ban-giao-t11-2.md)). `kiem_tra_mau.py`: 21 implemented, 3 planned. |
| [T12](./03_TV3_Du_lieu_Phan_tich.md#t12) | Module định giá/TWR, adapter giá và ca kiểm thử cho nạp/rút, phiên thiếu giá và lỗi đồng bộ. | TV3 | TV2 | 8 | T06, T09 | Chưa bắt đầu |  |
| [T13](./01_TV1_Giao_dien.md#t13) | Màn hình rủi ro và heatmap tương quan kết nối API thật. | TV1 | TV3 | 10 | T10, T14 | Chưa bắt đầu |  |
| [T14](./02_TV2_Backend_Tich_hop.md#t14) | API rủi ro, màn hình quản trị cơ bản và kiểm thử quyền truy cập. | TV2 | TV1 | 10 | T11, T15 | Chưa bắt đầu |  |
| [T15](./03_TV3_Du_lieu_Phan_tich.md#t15) | Risk Analytics Engine độc lập, mô tả công thức, dữ liệu đối chiếu và ca kiểm thử. | TV3 | TV2 | 10 | T03, T12 | Chưa bắt đầu |  |
| [T16](./01_TV1_Giao_dien.md#t16) | Kết quả Playwright, hướng dẫn sử dụng và bản giao diện đã xử lý lỗi luồng chính. | TV1 | TV3 | 12 | T07, T10, T13 | Chưa bắt đầu |  |
| [T17](./02_TV2_Backend_Tich_hop.md#t17) | Bản cốt lõi chạy bằng Docker Compose, README cài đặt và kết quả kiểm thử bảo mật. | TV2 | TV1 | 12 | T08, T11, T14 | Chưa bắt đầu |  |
| [T18](./03_TV3_Du_lieu_Phan_tich.md#t18) | Bộ dữ liệu demo, bảng đối chiếu số liệu, kết quả xử lý lỗi nguồn giá và số đo thời gian phản hồi. | TV3 | TV2 | 12 | T09, T12, T15, T16, T17 | Chưa bắt đầu |  |
| [T19](./01_TV1_Giao_dien.md#t19) | Báo cáo, slide, bộ sơ đồ và kịch bản bảo vệ đã diễn tập. | TV1 | TV3 | 14 | T16, T18, T20, T21 | Chưa bắt đầu |  |
| [T20](./02_TV2_Backend_Tich_hop.md#t20) | Gói bản nộp, tài liệu cài đặt, kiến trúc, ERD, API và sơ đồ kỹ thuật. | TV2 | TV1 | 14 | T17, T18 | Chưa bắt đầu |  |
| [T21](./03_TV3_Du_lieu_Phan_tich.md#t21) | Tài liệu thuật toán, kết quả kiểm thử, bảng đối chiếu mẫu và cảnh báo nếu được đưa vào phạm vi bản nộp. | TV3 | TV2 | 14 | T18 | Chưa bắt đầu |  |
