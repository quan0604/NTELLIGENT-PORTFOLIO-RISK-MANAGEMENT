# T34 · Đặc tả báo cáo định kỳ

PDF và XLSX lấy từ cùng tài liệu trung gian và cùng `as_of`. Lệnh tạo báo cáo trả tác vụ, worker dựng tệp, và API tải về kiểm SHA-256 của đúng byte đã lưu. Phiên bản IPRM xuất hiện trong nội dung và trong metadata của tác vụ. Khi phát hành theo T38, kiểm riêng commit/ngày của `VERSION` trong gói so với SHA bản dựng. Hash của tệp hoàn chỉnh nằm ở `file_sha256` trong metadata; nếu cần in hash, dùng bản kê tách rời để giữ phép kiểm trên đúng byte đã tải.

| Mục | Nguồn số |
| --- | --- |
| Ngày chốt, kỳ, tiền cơ sở | Tham số tác vụ và định giá danh mục tại ngày chốt |
| NAV đầu, NAV cuối và dòng tiền ròng | Định giá tại hai mốc, dòng tiền từ API hiệu suất cho kỳ báo cáo |
| TWR và so sánh với chỉ số | API hiệu suất và API benchmark cùng ngày chốt, cùng khoảng kỳ và cùng tiền cơ sở |
| Phân bổ | API allocation theo mã, ngành, sàn và tiền |
| Biến động, Sharpe, MDD, beta | API rủi ro và benchmark |
| Lãi đã thực hiện trong kỳ | Chênh lệch lãi lũy kế ngày cuối kỳ và tại mốc gốc của kỳ |
| Giao dịch | Các dòng giao dịch trong kỳ, giữ mã, ngày, thứ tự, lượng, giá, tiền, phí và thuế theo API |
| Phần AI | Chỉ khi người dùng đã bật trợ lý và chọn kèm tóm tắt trong tác vụ, luôn kèm câu miễn trừ ở 04 §3.5 |

Trường số thiếu phải giữ trạng thái dữ liệu thiếu theo API. Đối chiếu theo mã trường và vị trí ô, đồng thời kiểm hash và phiên bản. Sai một số hoặc một trạng thái là ca không đạt.

## Kết quả kiểm trên nền V3S4a

Bản hiện hành có dữ liệu hiệu suất từ đầu danh mục, phân bổ theo mã và ngành, volatility, Sharpe và MDD. Ghi chú này đo trên nhánh V3S4a, trước khi các mục E2 và E6 vào `main`. Trạng thái trên `main` sau #68 nằm ở mục ngay sau đây; mục đó thay thế các câu "chưa có" của đoạn này.

## Trạng thái trên main sau #68 · 06/12/2026

Đo trên `origin/main` `26b455d`, PostgreSQL 17.12, dữ liệu mô phỏng. Nhóm test báo cáo, chỉ số và phân bổ: **127 passed** (`docs/tv2/qa/dot3-don-nho.md`). Mã đã đọc để xác nhận từng dòng dưới đây.

Đã có trong PDF/XLSX:

- **Phân bổ theo sàn và theo tiền tệ niêm yết**: hai bảng riêng, cùng nguồn với API allocation (`exchange`, `currency`), E2-A `8a28140`, merge `28acf1f`.
- **So sánh chỉ số** đặt ngay sau "Rủi ro": TWR danh mục, lợi suất chỉ số, lợi suất vượt kỳ, beta, alpha, sai số theo dõi, tỷ lệ thông tin. Chỉ số mặc định theo tiền cơ sở: VNINDEX cho VND, SPX cho USD (E6 đợt 2, `b5d0144`, merge `a747e6c`; PR #68 là `26b455d`).
- **Cột Thuế** trong bảng giao dịch, lấy từ API v2 (`2ef4743`).
- **Tiền mặt quy đổi** theo tiền cơ sở và số dư từng đồng tiền. Thiếu tỷ giá thì ghi "chưa đủ dữ liệu: thiếu tỷ giá", không ghi số (`test_tv2_report_cash_base_pg.py`).
- **TWR và rủi ro theo kỳ đã chọn** (`2ef4743`). FX-1 03–04/11/2026 cho 4,97%, khớp đáp án trong `test_tv2_report_period_pg.py`.
- Nhãn "TWR trong kỳ" và "Dòng tiền ròng trong kỳ" đã đúng với giá trị theo kỳ.

Còn thiếu hoặc khác với đặc tả, ghi trung thực:

- **Cột Thuế trên danh mục USD thường (đường v1)** luôn trống: `TransactionOut` v1 không có trường `tax`, đọc từ mã. Chưa có test cho ca này.
- **Chỉ số chuẩn cố định**: chỉ VNINDEX và SPX mặc định. Người dùng không chọn được chỉ số khác. Tiền cơ sở khác không có chỉ số mặc định thì báo thông điệp, không đoán.
- **Ô thiếu dữ liệu** vẫn là chuỗi cố định "chưa đủ dữ liệu", không mang `data_status` hay lý do của API. Đã ghi ở mục 6 của `t34-tich-hop/README.md`.
- **Đối chiếu từng ô số** FX-1/FX-3/FX-5 (22/21/21 ô) chỉ đo trên V3S4a. Trên `main` chưa đo lại.
- **Bố cục PDF** của hai khối mới: xem biên bản `dot3-don-nho.md`, mục việc 3.
- **ZIP T38 chính thức** chưa có, nên SHA và ngày trong `VERSION` chưa kiểm.

## Tái kiểm 05/12/2026

PostgreSQL 17, dữ liệu mô phỏng. Đối chiếu thành công 22 ô FX-1, 21 ô FX-3 và 21 ô FX-5 trên mỗi định dạng. Sáu checksum PDF/XLSX khớp metadata. Bật trợ lý rồi tạo báo cáo có và không chọn tóm tắt: cả PDF lẫn XLSX chỉ có mục AI và câu miễn trừ nguyên văn khi chọn kèm. Phiên bản in trong tệp thử là 2.0.0. Kiểm SHA và ngày trong `VERSION` của ZIP chính thức ở T38.

Ca tái hiện T34-E6-KY: FX-1, báo cáo kỳ tùy chọn 03–04/11/2026. NAV đầu kỳ 99.962.500 và cuối kỳ 104.932.500 VND, không có dòng tiền ngoài sau mốc gốc. Đáp án TWR của kỳ là `4,97%`. PDF và XLSX hiện in `4,93%` từ toàn bộ lịch sử tới 04/11. `build_document` gọi hiệu suất và rủi ro với ngày chốt nhưng bỏ mốc đầu kỳ. Leader phân tuyến TV2 cho `backend/app/services/reports.py` và hàm phân tích dùng chung nếu cần. T34 còn chờ bản sửa kỳ, các mục benchmark/beta, phân bổ theo sàn/tiền, và thuế giao dịch.

## Kiểm lại V3S4a · 05/12/2026

Trên nhánh V3S4a tại mốc `8a31b6ef7a11413034882eae5be7c4c92090e969`, PostgreSQL 17.12 cổng 55611, `uv sync --locked --group dev`, test `backend/tests/test_tv3_t34_bao_cao.py` đạt **6 passed**. Đối chiếu 22 ô FX-1, 21 ô FX-3, 21 ô FX-5; từng ô được so API cùng `as_of`, PDF và XLSX. Sáu SHA tải về khớp `file_sha256` trong metadata. AI bật/tắt được kiểm ở cả hai định dạng; tiêu đề AI và câu miễn trừ nguyên văn chỉ hiện khi tác vụ chọn kèm tóm tắt. Chi tiết: [hồ sơ V3S4a](nghiem-thu/v3s4a-2026-12-05/README.md), [SHA sáu tệp](nghiem-thu/v3s4a-2026-12-05/t34-report-download-checksums.json).

Tái hiện FX-1 kỳ 03–04/11/2026: NAV đầu `99.962.500 VND`, NAV cuối `104.932.500 VND`; TWR kỳ `4,97%`. API toàn lịch sử và PDF/XLSX đều cho `4,93%`. Chủ sở hữu sai lệch là `backend/app/services/reports.py`; chờ Leader phân tuyến TV2. [JSON tái hiện](nghiem-thu/v3s4a-2026-12-05/t34-report-custom-period.json).

ZIP T38 chính thức chưa có trong hồ sơ chạy. Chưa xác minh SHA/ngày trong `VERSION` của ZIP; `VERSION` trong cây nguồn có `export-subst` nhưng không thay cho việc kiểm gói đã phát hành.

## Mục so sánh chỉ số (V2 đợt 2 · E6)

Mục "So sánh chỉ số" nằm ngay sau "Rủi ro" trong cả PDF và XLSX, lấy từ cùng `ReportDoc`. Chỉ số chuẩn mặc định theo tiền cơ sở: VNINDEX cho VND, SPX cho USD (`benchmark.DEFAULT_CODE_BY_BASE`). Tiền cơ sở khác thì ghi "không có chỉ số chuẩn mặc định", không đoán.

- Kỳ của báo cáo `period_start`..`period_end`, chốt tại `period_end`, dựng bằng `analytics_v2._core(..., since=period_start)` như mục Hiệu suất.
- Các hàm tính gọi lại đúng `compute_metrics`, `_format_metrics`, `_bench_returns`, `_benchmark_levels` của `benchmark.py`. Công thức không đổi. Luồng ghép cặp được lặp lại trong `backend/app/services/report_benchmark.py` vì API `getBenchmarkAnalytics` chưa có tham số mốc đầu kỳ tùy chọn; khi kỳ báo cáo bắt đầu từ ngày đầu danh mục, kết quả trùng API `period=ALL`.
- Mỗi số ghi nguyên văn chuỗi API (tỷ lệ thập phân, không phải phần trăm): số cặp quan sát, TWR danh mục, lợi suất chỉ số, lợi suất vượt kỳ, beta, alpha, sai số theo dõi, tỷ lệ thông tin.
- Ô không tính được ghi `không tính được (<trạng thái>, <lý do>)`, không có số trong sổ đối chiếu. Dưới 20 cặp thì trạng thái là `insufficient_data`, đúng với API.
- Mã trường trong sổ: `benchmark.observations`, `benchmark.twr_portfolio`, `benchmark.twr_benchmark`, `benchmark.excess_return`, `benchmark.beta`, `benchmark.alpha`, `benchmark.tracking_error`, `benchmark.information_ratio`.

Kiểm: `backend/tests/test_tv2_report_benchmark_pg.py` (5 test PostgreSQL: VND/VNINDEX, USD/SPX, chưa đủ cặp, danh mục trống, tiền cơ sở không có chỉ số chuẩn). Đo lại 06/12/2026 trên `main` cùng nhóm báo cáo: 127 passed, gồm 5 ca này. Phân bổ theo sàn/tiền và cột thuế nằm ở mục "Trạng thái trên main sau #68" phía trên.
