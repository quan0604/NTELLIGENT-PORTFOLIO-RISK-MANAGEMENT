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

Bản hiện hành có dữ liệu hiệu suất từ đầu danh mục, phân bổ theo mã và ngành, volatility, Sharpe và MDD. Báo cáo chưa có đối chiếu benchmark/beta và cột thuế giao dịch; phân bổ theo sàn và theo tiền tệ đã có trong PDF/XLSX (E2-A, đối chiếu với API trong `test_reports_alloc_exchange_currency_pg.py`). Đây là thiếu phạm vi E6 so với [đặc tả 02 §7](../../../Ke_hoach_v2/02_Dac_ta_nghiep_vu_v2.md), cần Leader phân tuyến theo vùng mã của TV2. Bộ nghiệm thu đối chiếu mọi ô số đang được xuất trong FX-1, FX-3 và FX-5 với API. Từng số đã xuất được kiểm độc lập với các mục còn thiếu.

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

Kiểm: `backend/tests/test_tv2_report_benchmark_pg.py` (5 test PostgreSQL: VND/VNINDEX, USD/SPX, chưa đủ cặp, danh mục trống, tiền cơ sở không có chỉ số chuẩn). Chạy cùng nhóm báo cáo và chỉ số trên PostgreSQL 17 (dữ liệu mô phỏng): 62 passed. Mục phân bổ theo sàn/tiền (E2-A) và cột thuế của T34 chưa thuộc phạm vi mục này.
