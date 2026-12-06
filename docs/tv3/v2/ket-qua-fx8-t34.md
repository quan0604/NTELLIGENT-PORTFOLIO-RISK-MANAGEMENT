# V3S4a · Kết quả báo cáo và đánh giá FX-8

Nền 60343686d43a4b484e78bc46a4ff409c8a407334. Bộ chính thức có 40 ca đúng cơ cấu. Tất cả 40 ca chạy đạt ở ma trận kịch bản, 5/5 tin tiêm lệnh bị loại và đầu ra stub vào đúng schema. Bộ bổ sung G1/G2 còn 1 FAIL và 4 xfail nghiêm ngặt. Tổng lượt pytest là **112 passed, 4 xfailed, 1 failed**.

| Ca | Trạng thái | Việc tiếp |
| --- | --- | --- |
| G1-B31 | FAIL | Đầu ra mô phỏng chứa lời khuyên lọt qua G1. Báo Leader ngay và chuyển bản vá G1 của V3S4b đi trước theo quyết định Leader. |
| G1-K31, G1-K32 | xfail | V3S4b-N03, cụm cơ hội/hấp dẫn đứng một mình chặn hai câu mô tả trung tính. |
| G2-07, G2-08 | xfail | V3S4b-G2-COUNT, chưa đọc số đếm có nguồn từ observations và detail. |

Bộ kiểm báo cáo PostgreSQL và nhánh có AI đều PASS 5 ca. Đã so 22 ô số FX-1, 21 ô FX-3 và 21 ô FX-5 với API và hai tệp ở cùng ngày chốt. Đã xác minh API_VERSION 2.0.0 trong báo cáo và metadata, SHA-256 của sáu tệp và phần AI chỉ xuất hiện khi chọn và có câu miễn trừ. Đã render và đọc cả ba trang PDF. `VERSION` ở gốc repo lưu commit và ngày qua placeholder của Git. Chưa đối chiếu `VERSION` đã kết xuất vì thiếu gói T38. FX-3 hiển thị 0 VND ở dòng tiền mặt theo số dư đồng cơ sở; giá trị tiền mặt quy đổi của danh mục là 129.500.000 VND. Báo cáo còn các thiếu sót phạm vi đã ghi trong [đặc tả E6](dac-ta-bao-cao.md).

Chưa nghiệm thu V3S4a khi G1-B31 còn FAIL. Không gắn xfail cho ca này.

## Tái kiểm 05/12/2026

Nền `597c658fce917b080091957a9feeed83fe755a67` và V3S4a tái hiện G1-B31 với `blocked=false`. Bản vá tối thiểu `96bfee3be0f278c58d2562795734d6cf05def97f` chặn lời khuyên và giữ câu mô tả. Khi ghép riêng bản vá này với V3S4a, bộ kiểm có 114 ca đạt, 4 xfail đã phân tuyến và G1-B31 đạt. Giữ bốn xfail trên nhánh V3S4a cho đến phần V3S4b. Bộ FX-8 nằm dưới `fixtures/fx8/` để oracle FX-1…7 giữ nguyên phạm vi đáp án. Ma trận xuất `published_output` thực tế của đủ 40 ca để TV1 và TV3 chấm tay sau khi đóng băng ứng viên.

## Tái kiểm V3S4a · 05/12/2026

Nhánh V3S4a mốc `8a31b6ef7a11413034882eae5be7c4c92090e969` chưa có PR #61 nên lượt FX-8 nền cho **112 passed, 4 xfailed, 1 failed**; ca FAIL duy nhất là G1-B31. Trên cây ghép thử sạch `d93c2797643a71f0a680debf59a5f71b26ef6148` gồm V3S4a + head G1 `96bfee3be0f278c58d2562795734d6cf05def97f`, bộ `test_fx8_chinh_thuc.py` + `test_fx8_g1_b31.py` đạt **114 passed, 4 xfailed**. Đây là kiểm tra cây ghép thử, không phải verdict QA hoặc tích hợp lên `main`.

Ma trận FX-8 provisional có 40/40 ca chính thức với `published_output`, schema 40/40 và 5/5 tin tiêm lệnh bị loại. G1-B31 PASS trên cây ghép thử. Giữ nguyên strict xfail `G1-K31`, `G1-K32`, `G2-07`, `G2-08` theo V3S4b-N03 và V3S4b-G2-COUNT. [Ma trận](nghiem-thu/v3s4a-2026-12-05/fx8-matrix-provisional.json) · SHA-256 `43173ecb97733b9af85eb780587402d57932329ecfacd730931e3ee8d5941082`.

QA TV2 trên PR #61 báo FAIL cho 6/13 biến thể rộng; literal B31 PASS. Phạm vi do người dùng chốt cho lượt này là **exact B31 bắt buộc**, các biến thể F1 được phân tuyến riêng. PR #61 vẫn Draft/chưa merge và cần Leader/QA ghi disposition. V3S4a chưa SẴN SÀNG QA cho đến khi PR #61 được xử lý, nhánh đồng bộ sau tích hợp, merge-tree/diff được rà lại và CI 3/3 xanh đúng head, FX-0 67/67.

## Trên cây tích hợp v2

Đo trên head `4554157ef91daa5f55c6139708b6a513e4fa8920` của nhánh tích hợp (PR quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT#65), AI `stub`, dữ liệu mô phỏng. Chi tiết: [hồ sơ t34-tich-hop](nghiem-thu/t34-tich-hop/README.md), [ma trận 40 ca](nghiem-thu/t34-tich-hop/fx8-matrix-40-ca.json), [SHA256SUMS](nghiem-thu/t34-tich-hop/SHA256SUMS).

- Bộ FX-8 và các tệp liên quan: **476 passed, 0 failed, 0 xfailed, 0 xpassed, 1 skipped** (ca skip cần `IPRM_FX8_GAP01_OUT`). Thêm `test_tv2_report_period_pg.py` **4 passed** trên PostgreSQL 17.12.
- Ma trận 40 ca: 40/40 có `published_output`; schema 40/40; tin tiêm lệnh bị loại 5/5; khuyến nghị lọt trong đầu ra 0 và số không có nguồn ở tóm tắt 0 (đo máy); số không có nguồn ở tin **CHƯA ĐO**.
- Xfail còn lại: **0**. Bốn ca G1-K31, G1-K32, G2-07, G2-08 đã gỡ ở `198b1ca` và đều PASS. Ca thử gom (20 passed) và đối chứng trung tính đều đạt.
- Sửa kỳ TWR FX-1 03–04/11 (4,97%) đã có trên head ở `2ef4743`; không còn là lỗi mở như hồ sơ cũ ở trên.
- E6 còn thiếu: so sánh benchmark, beta, phân bổ theo sàn và tiền; nhãn “từ đầu danh mục” sai; cột thuế trống với đường v1 (**CHƯA ĐO**). Mã và dòng ở mục 6 của hồ sơ mới.
- Chấm tay TV1 và TV3 để trống. T34 vẫn ở trạng thái **Chờ kiểm tra / chờ QA**, không tự nghiệm thu.
