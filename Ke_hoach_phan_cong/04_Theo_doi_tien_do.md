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
| [T03](./03_TV3_Du_lieu_Phan_tich.md#t03) | Đặc tả thuật toán và bộ dữ liệu nhỏ có đáp án tính tay. | TV3 | TV2 | 2 | — | Hoàn thành | Hợp nhất vào main bằng PR #1 (9b04959, đầu 5c6d226). DO TV2 nghiệm thu. |
| [T04](./01_TV1_Giao_dien.md#t04) | Màn hình tài khoản, hồ sơ rủi ro và danh mục kết nối API thật. | TV1 | TV3 | 4 | T01, T02, T05 | Hoàn thành | TV3 QA độc lập đạt tại frontend `f8c9c1d` với API T05 `2cd449f`. Decision Owner xác nhận và hợp nhất tại [PR #5](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/5#issuecomment-6936198482). |
| [T05](./02_TV2_Backend_Tich_hop.md#t05) | API tài khoản, hồ sơ và danh mục cùng migration và kiểm thử quyền truy cập. | TV2 | TV1 | 4 | T01, T02 | Hoàn thành | Đã đạt kiểm tra kỹ thuật độc lập (QA vòng 4, tiêu chí 1–6, `2cd449f`, 373 test) và TV1 xác nhận 37/37 kiểm tra tại `76fd444` ([PR #4](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/4)). Chi tiết ở [bàn giao T05](../docs/tv2/ban-giao-t05.md) và [thử API](../docs/tv2/thu-api-t05.md). Hợp nhất vào `main` ở `2f304a6`. T01 đã được nghiệm thu tại PR #2. |
| [T06](./03_TV3_Du_lieu_Phan_tich.md#t06) | Danh mục mã tài sản, bộ nhập CSV và bộ giá lịch sử dùng cho demo. | TV3 | TV2 | 4 | T02, T03 | Hoàn thành | Dòng nhập giá nằm trong adapter T12, hợp nhất bằng PR #15 (e98258e, đầu 44939be). T06-QAC-1 PASS; DO TV2 và DO TV3 chốt QĐ-2 chọn dòng trong 44939be. |
| [T07](./01_TV1_Giao_dien.md#t07) | Form và lịch sử giao dịch cùng bảng số dư, số lượng nắm giữ. | TV1 | TV3 | 6 | T04, T08 | Hoàn thành | Hợp nhất trong bản ghép T07/T10, PR #19 (b7877ac, đầu 6329d61). T07T10-QAC-2 PASS; DO TV1 nghiệm thu. PR #7 do DO TV1 đóng. |
| [T08](./02_TV2_Backend_Tich_hop.md#t08) | API giao dịch và nắm giữ nối Accounting Engine, kèm kiểm thử tích hợp. | TV2 | TV1 | 6 | T05, T06, T09 | Hoàn thành | Hợp nhất bằng PR #17 (37c4643, đầu e99a269; SHA nghiệm thu cdf95d1). Hợp đồng ở PR #8. QA độc lập đạt; DO TV2 nghiệm thu. |
| [T09](./03_TV3_Du_lieu_Phan_tich.md#t09) | Accounting Engine độc lập với cơ sở dữ liệu, tài liệu đầu vào/đầu ra và kiểm thử từng loại giao dịch. | TV3 | TV2 | 6 | T02, T03 | Hoàn thành | Hợp nhất bằng PR #13 (8dd05c8, đầu 21705bc). DO TV2 nghiệm thu (bình luận trên PR #1). |
| [T10](./01_TV1_Giao_dien.md#t10) | Dashboard hiệu suất và phân bổ đọc API thật. | TV1 | TV3 | 8 | T07, T11 | Hoàn thành | Như T07 (PR #19). PR #12 do DO TV1 đóng. |
| [T11](./02_TV2_Backend_Tich_hop.md#t11) | API định giá, hiệu suất và phân bổ cùng trạng thái đồng bộ giá. | TV2 | TV1 | 8 | T06, T08, T12 | Hoàn thành | Hợp nhất bằng PR #18 (9417403, đầu 93468f4; SHA nghiệm thu 80dc6d1). Hợp đồng ở PR #9 và #10. DO TV2 nghiệm thu; QA độc lập đạt. |
| [T12](./03_TV3_Du_lieu_Phan_tich.md#t12) | Module định giá/TWR, adapter giá và ca kiểm thử cho nạp/rút, phiên thiếu giá và lỗi đồng bộ. | TV3 | TV2 | 8 | T06, T09 | Hoàn thành | Hợp nhất bằng PR #14 (155f603, đầu 28119ca) và PR #15. T12-QAC-1 PASS; DO TV2 kiểm vi sai 0 sai khác trên 2693 ca ngẫu nhiên; DO TV3 nghiệm thu. Còn mở T12-R1: 500 giao dịch × 1260 phiên mất khoảng 19 giây. |
| [T13](./01_TV1_Giao_dien.md#t13) | Màn hình rủi ro và heatmap tương quan kết nối API thật. | TV1 | TV3 | 10 | T10, T14 | Chưa bắt đầu |  |
| [T14](./02_TV2_Backend_Tich_hop.md#t14) | API rủi ro, màn hình quản trị cơ bản và kiểm thử quyền truy cập. | TV2 | TV1 | 10 | T11, T15 | Hoàn thành | Hợp nhất bằng PR #20 (b7bff7f, đầu 98b5d57; SHA nghiệm thu d11e2b9). T14-QAC-3b 12/12; DO TV2 nghiệm thu; hợp đồng 2cfaf26 nằm trong PR. Lưu ý: DO TV1 chưa ghi nhận chấp nhận bốn tệp dùng chung (App.tsx, App.shell.test.tsx, api/resources.ts, api/types.ts); Chủ dự án quyết định hợp nhất. |
| [T15](./03_TV3_Du_lieu_Phan_tich.md#t15) | Risk Analytics Engine độc lập, mô tả công thức, dữ liệu đối chiếu và ca kiểm thử. | TV3 | TV2 | 10 | T03, T12 | Hoàn thành | Hợp nhất bằng PR #16 (491c0c6, đầu 0c6c39a). T15-QAC-2 PASS; DO TV3 nghiệm thu. |
| [T16](./01_TV1_Giao_dien.md#t16) | Kết quả Playwright, hướng dẫn sử dụng và bản giao diện đã xử lý lỗi luồng chính. | TV1 | TV3 | 12 | T07, T10, T13 | Chưa bắt đầu |  |
| [T17](./02_TV2_Backend_Tich_hop.md#t17) | Bản cốt lõi chạy bằng Docker Compose, README cài đặt và kết quả kiểm thử bảo mật. | TV2 | TV1 | 12 | T08, T11, T14 | Chờ kiểm tra | Nhánh tv2/t17-dong-goi đầu 92c41ab (SHA nghiệm thu a920150), PR #21 mở, chưa hợp nhất. Còn chờ: hồ sơ DO TV1 chấp nhận T17-QAC-3, tiêu chí 13 qua T16 và T18 PASS (cổng G4). |
| [T18](./03_TV3_Du_lieu_Phan_tich.md#t18) | Bộ dữ liệu demo, bảng đối chiếu số liệu, kết quả xử lý lỗi nguồn giá và số đo thời gian phản hồi. | TV3 | TV2 | 12 | T09, T12, T15, T16, T17 | Chưa bắt đầu |  |
| [T19](./01_TV1_Giao_dien.md#t19) | Báo cáo, slide, bộ sơ đồ và kịch bản bảo vệ đã diễn tập. | TV1 | TV3 | 14 | T16, T18, T20, T21 | Chưa bắt đầu |  |
| [T20](./02_TV2_Backend_Tich_hop.md#t20) | Gói bản nộp, tài liệu cài đặt, kiến trúc, ERD, API và sơ đồ kỹ thuật. | TV2 | TV1 | 14 | T17, T18 | Chưa bắt đầu |  |
| [T21](./03_TV3_Du_lieu_Phan_tich.md#t21) | Tài liệu thuật toán, kết quả kiểm thử, bảng đối chiếu mẫu và cảnh báo nếu được đưa vào phạm vi bản nộp. | TV3 | TV2 | 14 | T18 | Chưa bắt đầu |  |
