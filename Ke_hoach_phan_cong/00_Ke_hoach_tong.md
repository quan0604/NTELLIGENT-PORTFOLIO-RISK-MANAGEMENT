# Kế hoạch triển khai Intelligent Portfolio & Risk Management

Nhóm gồm ba thành viên, thực hiện trong 14 tuần tính từ ngày khởi động. Mục tiêu là một ứng dụng Web cho nhà đầu tư cá nhân, chạy được từ nhập giao dịch đến xem nắm giữ, hiệu suất, phân bổ và rủi ro. Cuối tuần 12, nhóm nghiệm thu bản cốt lõi. Tuần 13–14 dành cho hồ sơ, đóng gói và bảo vệ. [Bản tóm tắt đồ án](../Tom_tat_do_an_Intelligent_Portfolio_Risk_Management.docx)

## Phạm vi bản nộp

- Tài khoản, xác thực, hồ sơ rủi ro, nhiều danh mục, danh mục mã tài sản và sổ giao dịch. Quản trị viên theo dõi tài khoản, nhật ký vận hành và đồng bộ giá. Quyền xem danh mục thuộc về chủ sở hữu.
- Kế toán danh mục gồm số lượng nắm giữ, tiền mặt, giá vốn và lãi lỗ đã thực hiện/chưa thực hiện. Dashboard hiển thị NAV, hiệu suất theo kỳ, phân bổ theo mã, loại, ngành và tiền mặt.
- Phân tích Volatility, Sharpe Ratio, Maximum Drawdown, tương quan và tập trung vốn. Hiển thị kỳ tính, đơn vị và nguyên nhân thiếu dữ liệu.
- Chọn thị trường Mỹ, USD, cổ phiếu, ETF, ETF vàng và tiền mặt. Giá đóng cửa theo phiên. Chức năng hỗ trợ quản lý và phân tích danh mục.
- Chỉ bổ sung cảnh báo tỷ trọng khi bản cốt lõi đạt nghiệm thu tuần 12 và hồ sơ đã sẵn sàng. VaR, Risk Score, Stress Testing, Rebalancing, benchmark, báo cáo PDF và AI đưa vào phần mở rộng sau bản nộp.

## Phân công và lịch bàn giao

| Vai trò | Việc phụ trách | Người kiểm tra |
|---|---|---|
| [TV1 · Giao diện](./01_TV1_Giao_dien.md) | Luồng người dùng, Dashboard, kiểm thử trình duyệt, báo cáo và demo | TV3 |
| [TV2 · Backend và tích hợp](./02_TV2_Backend_Tich_hop.md) | Dữ liệu, API, xác thực, phân quyền, tích hợp và đóng gói | TV1 |
| [TV3 · Dữ liệu và phân tích](./03_TV3_Du_lieu_Phan_tich.md) | Nguồn giá, kế toán danh mục, hiệu suất, rủi ro và dữ liệu kiểm chứng | TV2 |

| Tuần | TV1 | TV2 | TV3 | Mốc cuối đợt |
|---|---|---|---|---|
| 1–2 | [T01](./01_TV1_Giao_dien.md#t01) Đặc tả luồng người dùng và dựng wireframe | [T02](./02_TV2_Backend_Tich_hop.md#t02) Thiết kế kiến trúc, dữ liệu và hợp đồng API | [T03](./03_TV3_Du_lieu_Phan_tich.md#t03) Đặc tả công thức và chuẩn bị dữ liệu đối chiếu | Cuối tuần 2, chốt phạm vi, hợp đồng API, mẫu dữ liệu và quy ước tính. |
| 3–4 | [T04](./01_TV1_Giao_dien.md#t04) Làm màn hình tài khoản, hồ sơ và danh mục | [T05](./02_TV2_Backend_Tich_hop.md#t05) Xây xác thực, phân quyền và API danh mục | [T06](./03_TV3_Du_lieu_Phan_tich.md#t06) Chuẩn hóa mã tài sản và nhập giá lịch sử | Cuối tuần 4, hai tài khoản dùng được danh mục riêng qua giao diện thật và bộ giá mẫu đã nhập được. |
| 5–6 | [T07](./01_TV1_Giao_dien.md#t07) Làm form giao dịch và bảng nắm giữ | [T08](./02_TV2_Backend_Tich_hop.md#t08) Xây API giao dịch và tích hợp Accounting Engine | [T09](./03_TV3_Du_lieu_Phan_tich.md#t09) Xây Portfolio Accounting Engine | Cuối tuần 6, chạy tạo danh mục → nạp tiền → mua → bán → xem số dư, giá vốn và lãi lỗ đã thực hiện. |
| 7–8 | [T10](./01_TV1_Giao_dien.md#t10) Hiển thị hiệu suất và phân bổ trên Dashboard | [T11](./02_TV2_Backend_Tich_hop.md#t11) Cung cấp API định giá, TWR và phân bổ | [T12](./03_TV3_Du_lieu_Phan_tich.md#t12) Xây định giá theo phiên, TWR và kết nối nguồn giá | Cuối tuần 8, Dashboard đọc NAV, TWR và phân bổ từ API thật, hiển thị nguồn giá và ngày chốt. |
| 9–10 | [T13](./01_TV1_Giao_dien.md#t13) Hiển thị rủi ro và heatmap tương quan | [T14](./02_TV2_Backend_Tich_hop.md#t14) Tích hợp Risk Engine và màn hình quản trị | [T15](./03_TV3_Du_lieu_Phan_tich.md#t15) Xây Risk Analytics Engine | Cuối tuần 10, API và Dashboard hiển thị được các chỉ số rủi ro, heatmap và trạng thái thiếu dữ liệu. |
| 11–12 | [T16](./01_TV1_Giao_dien.md#t16) Kiểm thử trình duyệt và viết hướng dẫn sử dụng | [T17](./02_TV2_Backend_Tich_hop.md#t17) Đóng gói, kiểm tra bảo mật và dựng môi trường sạch | [T18](./03_TV3_Du_lieu_Phan_tich.md#t18) Đối chiếu số liệu và chuẩn bị dữ liệu nghiệm thu | Cuối tuần 12, dựng hệ thống từ môi trường sạch và đạt các tiêu chí nghiệm thu bản cốt lõi. |
| 13–14 | [T19](./01_TV1_Giao_dien.md#t19) Hoàn thiện báo cáo, slide và kịch bản bảo vệ | [T20](./02_TV2_Backend_Tich_hop.md#t20) Chốt bản nộp và tài liệu kỹ thuật | [T21](./03_TV3_Du_lieu_Phan_tich.md#t21) Chốt tài liệu thuật toán và bằng chứng kiểm thử | Cuối tuần 14, đóng gói hồ sơ, bàn giao sản phẩm và diễn tập trên đúng bản nộp. |

Cuối mỗi tuần, nhóm chạy thử phần đã ghép và cập nhật [bảng tiến độ](./04_Theo_doi_tien_do.md). Task hoàn thành khi có đầu ra, minh chứng kiểm tra và người kiểm tra xác nhận. Phụ thuộc trong file cá nhân là điều kiện để **nghiệm thu** task. Khi hai task cùng đợt, người nhận có thể bắt đầu từ hợp đồng hoặc dữ liệu mẫu, rồi kiểm tra lại với đầu ra thật.

Các lượt bàn giao trong cùng đợt cần giữ đúng thứ tự. Tuần 4, TV2 bàn giao API tài khoản cho TV1. Tuần 6, TV3 bàn giao engine cho TV2 nối API trước khi TV1 kiểm tra form. Tuần 8 và tuần 10, TV3 bàn giao kết quả tính, TV2 kiểm tra phản hồi API, TV1 đối chiếu Dashboard. Tuần 12, TV1 và TV2 hoàn tất kiểm thử trình duyệt và bản dựng, TV3 nghiệm thu trên bản tích hợp. Tuần 14, TV1 chốt hồ sơ và diễn tập sau khi nhận gói nộp của TV2 và tài liệu kiểm thử của TV3.

## Quyết định kỹ thuật dùng chung

- **Công nghệ.** Dùng Modular Monolith. Giao diện dùng React, TypeScript, Tailwind và Recharts. API dùng FastAPI, Pydantic, SQLAlchemy và PostgreSQL. Tách hai engine khỏi lớp lưu trữ. Dùng Docker Compose và Nginx cho bản demo, Pytest, Vitest và Playwright để kiểm thử.
- **Sổ giao dịch.** Tính tiền và số lượng bằng số thập phân. Tính giá vốn bình quân gia quyền. Phí mua cộng vào giá vốn, phí bán trừ tiền thu, phí riêng làm giảm tiền mặt và cổ tức tiền mặt nhập tay làm tăng tiền mặt. Nạp và rút là dòng tiền bên ngoài. Sắp xếp giao dịch theo ngày và thứ tự ghi. API chỉ chấp nhận lịch sử giữ được số dư tiền và số lượng từ 0 trở lên.
- **Dữ liệu giá.** Dùng giá đóng cửa gốc theo lịch XNYS. Chọn mã và khoảng thời gian đã rà soát chia tách cổ phiếu. Chuẩn bị bộ CSV có đáp án cho demo offline. Tích hợp lấy giá ngày từ Twelve Data khi có khóa và quyền phù hợp. Giá được cập nhật theo mã và ngày phiên. Ghi lần đồng bộ, nguồn và các mã/ngày bị thiếu. [Twelve Data API](https://twelvedata.com/docs), [lịch phiên XNYS](https://github.com/gerrymanoim/exchange_calendars).
- **Định giá và TWR.** NAV bằng tiền mặt cộng tổng giá trị vị thế. Theo quy ước dòng tiền cuối phiên, lợi suất ngày bằng `(NAV cuối phiên − nạp/rút ròng) / NAV phiên trước − 1`. Liên kết lợi suất hợp lệ theo lãi kép. Dòng nạp/rút ngoài lịch giao dịch được tính vào phiên kế tiếp. Sau lần cấp vốn đầu tiên, bắt đầu tính lợi suất từ phiên có NAV đầu kỳ dương. Đánh dấu kỳ thiếu dữ liệu khi có khoảng trống định giá trong chuỗi tính. [Tham chiếu CFA Institute về dòng tiền cuối ngày và ghép lợi suất](https://www.gipsstandards.org/wp-content/uploads/2023/06/asset-owners-policies-and-procedures-manual.pdf).
- **Rủi ro.** Volatility năm hóa bằng độ lệch chuẩn mẫu của lợi suất ngày nhân căn bậc hai của 252. Sharpe dùng quy đổi 252 phiên và lãi suất phi rủi ro mặc định 0% cho demo. Volatility và Sharpe cần ít nhất 20 lợi suất hợp lệ. Drawdown lấy từ chỉ số TWR, tương quan Pearson dùng ít nhất 20 cặp lợi suất cùng phiên. Chỉ số cần phương sai dương trả trạng thái chưa xác định khi mẫu có phương sai bằng 0. Tập trung vốn dựa trên tỷ trọng tài sản so với NAV, tiền mặt được trình bày riêng.
- **API và bảo mật.** Kiểm tra quyền sở hữu khi đọc và ghi danh mục, giao dịch và dữ liệu phân tích. Dùng Argon2id, phiên có thời hạn, cookie HttpOnly/Secure/SameSite, chống CSRF và giới hạn đăng nhập sai. API phân tích cung cấp giá trị, đơn vị, ngày chốt, kỳ tính, trạng thái dữ liệu và lý do khi chưa tính được.

## Tiêu chí nghiệm thu bản cốt lõi

| Hạng mục | Điều kiện đạt | Minh chứng |
|---|---|---|
| Kế toán | Nạp 1.000 USD rồi mua 5 cổ phần giá 100 USD với phí 2 USD cho tiền mặt 498 USD và giá vốn 502 USD. Sau khi bán 2 cổ phần giá 120 USD với phí 1 USD, lãi đã thực hiện là 38,20 USD và còn 3 cổ phần. Kiểm tra thêm bán hết, nạp/rút, cổ tức và giao dịch bị từ chối. | Đáp án tính tay, kết quả kiểm thử và đối chiếu API/UI. |
| Hiệu suất và rủi ro | Khi giá đứng yên và đã có NAV đầu kỳ, nạp/rút cho TWR ngày 0%. Chuỗi 100 → 120 → 90 cho drawdown tối đa 25%. Ca giá thiếu, lịch sử ngắn và chuỗi đứng yên hiển thị đúng trạng thái. | Bộ dữ liệu, đầu ra của hai engine và ảnh hoặc kết quả kiểm thử Dashboard. |
| Bảo mật | Chặn người chưa đăng nhập và tài khoản khác truy cập danh mục, giao dịch hoặc dữ liệu phân tích. Phiên hết hiệu lực sau đăng xuất. Yêu cầu ghi thiếu CSRF và đăng nhập sai nhiều lần bị xử lý theo cấu hình. | Kết quả kiểm thử API và trình duyệt. |
| Tích hợp và vận hành | Dựng lại bằng README, nạp dữ liệu mẫu và chạy luồng đăng nhập → tạo danh mục → ghi giao dịch → xem hiệu suất, phân bổ và rủi ro. Nhập lại giá giữ dữ liệu nhất quán. Lỗi đồng bộ được ghi nhận và có thể chạy lại. | Kết quả cài đặt trên môi trường sạch, luồng demo và nhật ký đồng bộ. |

## Hồ sơ và demo tuần 14

- **TV1** bàn giao SRS, Use Case, Activity Diagram, báo cáo, slide, hướng dẫn sử dụng và kịch bản demo.
- **TV2** bàn giao mã nguồn, cấu hình chạy, hướng dẫn cài đặt, tài liệu API, kiến trúc, ERD, Sequence Diagram và Class Diagram.
- **TV3** bàn giao dữ liệu mẫu, đặc tả thuật toán, ca kiểm thử và bảng đối chiếu kết quả.

Khi bảo vệ, TV1 trình bày luồng người dùng, TV2 giải thích kiến trúc và bảo mật, TV3 đối chiếu một phép tính từ giao dịch đến Dashboard.
