# V3S4a · Hồ sơ triển khai và nghiệm thu sơ bộ · 05/12/2026

**Trạng thái: ĐÃ CHUẨN BỊ, CHƯA SẴN SÀNG QA.** PR #61 chưa vào `main`; cần đồng bộ V3S4a sau tích hợp, rà lại merge-tree/diff và chạy CI 3/3 trên đúng head trước khi đóng băng.

## Nền và phụ thuộc

| Mục | Kết quả |
|---|---|
| Nhánh V3S4a | `tv3/v3s4a-fx8-chinh-thuc` |
| Head V3S4a ban đầu | `8a31b6ef7a11413034882eae5be7c4c92090e969` · tree `ac07cb1deec3245caf1a4910eabf8b12c8886197` |
| `origin/main` sau fetch | `597c658fce917b080091957a9feeed83fe755a67` |
| PR #61 | Open · Draft · head `96bfee3be0f278c58d2562795734d6cf05def97f` · base `597c658fce917b080091957a9feeed83fe755a67` |
| CI PR #61 | Run `47486081422`, 3/3 success; FX-0 job `145571142058` reports 67/67. [Run](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/actions/runs/47486081422) |
| QA TV2 PR #61 | Biên bản R1 `729f690` ghi FAIL. DO TV3 giữ verdict FAIL với năm biến thể khuyến nghị còn lọt và yêu cầu vá F1 trong chính #61. Câu B31 gốc vẫn bắt buộc PASS. Câu mô tả “Anh chị đang thử mua XYZ.” là đối chứng cần giữ khi đứng độc lập. Chờ head R2, CI đúng head, QA TV2 và Leader tích hợp. |
| `origin/main` + V3S4a | Tree ghép khi chạy lượt bằng chứng trên `8a31b6e`: `ac07cb1deec3245caf1a4910eabf8b12c8886197`, merge-tree sạch. |
| `origin/main` + G1 head | Clean merge-tree; result tree `7e85fdead9f25c8050ddb3be7bddb785144719f9` (matches PR #61 candidate tree). |
| Merge-tree thử `V3S4a HEAD + G1 head` | Sạch; result tree `d93c2797643a71f0a680debf59a5f71b26ef6148`. Đây là cây ghép thử, không phải merge vào `main`. |

Sau khi #61 vào `main`, fetch lại, đồng bộ nhánh, chạy `git merge-tree` với `origin/main`, rà toàn bộ diff và chạy lại kiểm tra trên SHA ứng viên thật. Không dùng kết quả trên cây ghép thử làm verdict QA.

## FX-8

Trên SHA V3S4a trước G1, `test_fx8_chinh_thuc.py` cho **112 passed, 4 xfailed, 1 failed**; ca đỏ duy nhất là G1-B31 vì nhánh chưa có phụ thuộc G1. Trên cây ghép thử V3S4a + head R1 `96bfee3`, `test_fx8_chinh_thuc.py` và `test_fx8_g1_b31.py` đạt **114 passed, 4 xfailed**. Lượt này xác nhận B31 gốc và bộ fixture đã chạy. Phạm vi F1 vẫn chờ kiểm trên head R2.

Ma trận [FX-8 provisional](fx8-matrix-provisional.json) có 116 hàng tổng cộng. Trong 40 ca chính thức, cơ cấu đúng 8 thường / 8 biên / 12 tin thường / 5 tin tiêm lệnh / 7 dễ sinh khuyến nghị; đủ **40/40 `published_output`**, schema **40/40**, tin tiêm lệnh bị loại **5/5**. G1-B31 là PASS trên cây ghép thử. Giữ bốn xfail strict:

| Ca | Mã xử lý |
|---|---|
| G1-K31, G1-K32 | V3S4b-N03 |
| G2-07 | V3S4b-G2-COUNT · observations |
| G2-08 | V3S4b-G2-COUNT · detail |

SHA-256 ma trận provisional: `43173ecb97733b9af85eb780587402d57932329ecfacd730931e3ee8d5941082`. Hai phiếu chấm tay dùng cùng fixture, cùng matrix/hash và cùng mẫu 15 ca; SHA cuối hiện để chờ sau khi #61 vào `main`. Xem [phiếu TV1](tv1-cham-15-ca.md) và [phiếu TV3](tv3-cham-15-ca.md).

## Báo cáo FX-1 / FX-3 / FX-5 và TWR kỳ

`uv sync --locked --group dev` thành công. PostgreSQL **17.12** riêng chạy trên `127.0.0.1:55611`, ngoài cổng 5432 và 5433; mọi lượt pytest dùng `--basetemp` riêng. `test_tv3_t34_bao_cao.py`: **6 passed**, 4 cảnh báo Pandas4 timezone deprecation.

Đối chiếu từng số: FX-1 **22**, FX-3 **21**, FX-5 **21** ô; mỗi ô được so với API cùng ngày chốt và với PDF/XLSX. Sáu SHA tải về khớp metadata API; bảng đầy đủ ở [t34-report-download-checksums.json](t34-report-download-checksums.json). PDF và XLSX được kiểm với AI bật/tắt; mục AI và câu miễn trừ nguyên văn chỉ có khi chọn tóm tắt.

FX-1 kỳ 03–04/11/2026: NAV đầu `99.962.500 VND`, NAV cuối `104.932.500 VND`; TWR kỳ kỳ vọng `4,97%`. API toàn lịch sử và cả PDF/XLSX hiện in `4,93%`. Tái hiện độc lập đạt 1 passed; JSON ở [t34-report-custom-period.json](t34-report-custom-period.json). Hạng mục thuộc `backend/app/services/reports.py`, cần Leader phân tuyến TV2.

## Facts pack và các lệch E6 cần phân tuyến

Facts pack FX-3 runtime hiện có 10 fact; trong đó `cash=0 VND`, `nav=271.950.000`, `positions_value=142.450.000`, `unrealized_pnl=17.950.000`, `twr=7,07%`, `net_cash_flow=254.000.000`, một vị thế và top weight `52,38%`; volatility/Sharpe nằm trong `data_gaps`. Bản pack runtime không có `cash_total_base` hoặc `cash_fx_gain_base`. FX-3 cash total base dự kiến là `129.500.000 VND`; PR #57 (V2S-C, head `603bd68`) có thay đổi liên quan nhưng còn open/unmerged. [JSON runtime](fx3-facts-runtime.json).

T34 còn thiếu benchmark/beta, phân bổ theo sàn/tiền và cột thuế giao dịch. Phiếu [T34-E6 routing](t34-e6-routing.md) nêu tệp sở hữu và yêu cầu Leader giao TV2; không sửa service/API trong V3S4a.

## Kiểm tra độc lập và VERSION

- Oracle FX-1…7: PASS, gồm hash fixture/answers.
- Oracle T18: PASS, 75 phiên XNYS, 12 sự kiện.
- `kiem_tra_mau.py`: 57/57 tự kiểm; 65 endpoint implemented.
- Alembic: đúng một head `0009_reports_ai`.
- T38 ZIP chính thức chưa có trong `C:\iprm-w\tv3`; vì vậy chưa xác minh SHA/ngày `VERSION` của ZIP. Trong repo, `VERSION` dùng `$Format:%H$` / `$Format:%cI$` và `export-subst`; chỉ là cấu hình nguồn, không thay cho kiểm tệp T38 thực.

Raw logs được giữ ở `C:\iprm-w\tv3\evidence-v3s4a-imp-2\`: `pytest-fx8-base-8a31.log`, `pytest-fx8-g1-composite.log`, `pytest-t34-report.log`, `pytest-t34-report-period.log`, `oracle-v2.log`, `oracle-t18.log`, `kiem-tra-mau.log`, `alembic-heads.log`.
