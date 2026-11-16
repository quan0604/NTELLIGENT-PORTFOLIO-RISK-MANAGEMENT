# Bàn giao T03 · Quy ước tính và dữ liệu đối chiếu

| Mục | Chi tiết |
|---|---|
| Task và phiên bản | T03 · TV3 · v2 · 2026-11-16 |
| Cơ sở triển khai | SHA đã được QA kiểm tra trước khi sửa: `fd420c1e1cafb68caae0a1369d115948ee3eb5ce`. |
| Trạng thái | **Chờ kiểm tra**. Bản này đã bổ sung quyết định B1–B4 và fixture; TV2 thực hiện QA độc lập trên SHA của PR. |
| Đặc tả | [Quy ước tính](quy-uoc-tinh.md) |
| GitHub | Nhánh `tv3/t03-quy-uoc-tinh`, [PR #1](https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT/pull/1). |
| Phạm vi | Chỉ tài liệu T03 và fixture JSON. Không đổi OpenAPI, engine hoặc Dashboard. |

## Cách tái hiện

Từ thư mục `backend/`, mở từng fixture trong `tests/fixtures/`. Trước hết lấy các trường input (`events`, `sessions`, `prices`, `period` hoặc `twr_index`), tính lại bằng `Decimal` và quy tắc trong đặc tả; sau đó mới so với `expected` và `calculation`. Các ngày giá và phiên trong fixture là dữ liệu mô phỏng. Với các chuỗi đủ mẫu, dùng chỉ các giá ở hai phiên XNYS liền nhau và không bắc cầu qua ngày thiếu.

Chạy kiểm thử nền riêng bằng `uv run --locked pytest` từ `backend/`. Lệnh này chỉ kiểm tra health endpoint hiện có; fixture số liệu T03 được tái tính độc lập, không được chạy bởi pytest.

## Năm ca gốc đã tính lại

| Fixture | Input chính | Kết quả kỳ vọng và phép tính đối chiếu | Kết quả |
|---|---|---|---|
| [accounting_basic.json](../../backend/tests/fixtures/accounting_basic.json) | Nạp 1.000 USD; mua 5 × 100 USD phí 2; bán 2 × 120 USD phí 1; close DEMO 100 rồi 120 USD. | Sau mua: tiền mặt `1000−(5×100+2)=498`, giá vốn `5×100+2=502`. Sau bán: thu ròng `239`; giá vốn xuất `2×(502/5)=200,80`; lãi bán `38,20`; còn 3 cổ phần, giá vốn `301,20`, tiền mặt `737`, NAV `737+3×120=1.097`, UPL `58,80`. | **PASS** |
| [twr_flat_price.json](../../backend/tests/fixtures/twr_flat_price.json) | Giá 100 USD; nạp 200 USD 15/10; rút 150 USD ngày nghỉ 17/10, quy về phiên 19/10. | Các NAV: 1.000, 1.000, 1.200, 1.200, 1.050 USD. Lợi suất nạp `(1200−200)/1000−1=0%`; lợi suất rút `(1050−(−150))/1200−1=0%`. Bốn lợi suất hợp lệ đều 0%; TWR 0%. | **PASS** |
| [cash_dividend_and_fee.json](../../backend/tests/fixtures/cash_dividend_and_fee.json) | Nạp 100 USD; mua 2 × 20 USD; cổ tức 6; phí riêng 2. | Tiền mặt `60→66→64`; giá trị vị thế 40; NAV 104; dòng vốn ngoài 0; lợi suất phiên và TWR 4%. | **PASS** |
| [max_drawdown.json](../../backend/tests/fixtures/max_drawdown.json) | Chỉ số TWR 100 → 120 → 90. | Đỉnh 100, 120, 120; drawdown 0%, 0%, 25%; MDD 25%, 3 điểm chỉ số. | **PASS** |
| [missing_close.json](../../backend/tests/fixtures/missing_close.json) | Nắm 5 DEMO, thiếu close 15/10, close 110 USD ngày 16/10. | Ngày thiếu giá: cash 500, qty 5, basis 500 vẫn biết; NAV/market value/UPL/weight null. Ngày 16/10 NAV `500+5×110=1.050`; daily return null do NAV phiên trước thiếu. Còn 1 lợi suất hợp lệ, TWR/MDD bị ngắt bởi missing price. | **PASS** |

## Fixture bổ sung cho B1–B4

| Quyết định | Fixture và input | Kết quả kỳ vọng; phép tính đối chiếu | Kết quả |
|---|---|---|---|
| **B1 · Ngoài phiên** | [off_session_events.json](../../backend/tests/fixtures/off_session_events.json): mua/bán thử vào thứ Bảy 17/10; phí riêng 2 USD và cổ tức 6 USD cùng ngày gốc; giá 100 USD; phiên kế tiếp 19/10. | Mua/bán ngoài XNYS bị từ chối. Phí/cổ tức giữ `date=2026-10-17`, `sequence` 3/4, không tạo dòng vốn ngoài; được đưa vào NAV phiên 19/10. Cash `500−2+6=504`, NAV `504+5×100=1.004`; `daily_return="0.40"`, `return_unit="percent"` tức 0,40% (tỷ lệ engine `0.004`). | **PASS** |
| **B2 · Volatility/Sharpe, đủ mẫu và phương sai 0** | [risk_metrics_missing_gap_20.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20.json): giá DEMO 100 USD trên 23 phiên XNYS, thiếu close 02/11; kỳ 14/10–12/11, có NAV phiên trước kỳ. | Thiếu close 02/11 loại lợi suất 02/11 và 03/11; không nối close 30/10 sang 03/11. Còn đúng 20 return bằng 0: Volatility 0%, Sharpe null/`undefined/zero_variance`; observations 20 và missing price `DEMO/2026-11-02`. | **PASS** |
| **B2 · Volatility/Sharpe, đủ mẫu và phương sai dương** | [risk_metrics_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/risk_metrics_missing_gap_20_positive_variance.json): 10 return +1%, 10 return −1%, thiếu close 02/11. | Hai return quanh gap bị loại; còn đúng 20. `s=0.01×sqrt(20/19)`; Volatility năm hóa `s×sqrt(252)=16.29%`, Sharpe `0.00`; observations 20, missing `AAA/2026-11-02`. | **PASS** |
| **B3 · Pearson với 19 cặp đứng yên** | [pearson_missing_gap_19.json](../../backend/tests/fixtures/pearson_missing_gap_19.json): hai mã giá phẳng 100 USD; AAA thiếu close 02/11; 21 ngày lợi suất trong kỳ. | Bỏ cặp lợi suất 02/11 và 03/11, còn 19 cặp. Kiểm tra ngưỡng trước phương sai: trả `null / insufficient_data / insufficient_observations`, observations 19, dù hai chuỗi đứng yên. | **PASS** |
| **B3 · Pearson với 20 cặp đứng yên** | [pearson_missing_gap_20_stationary.json](../../backend/tests/fixtures/pearson_missing_gap_20_stationary.json): cùng thiết kế, kỳ dài thêm một phiên. | Cùng khoảng trống loại 2 cặp, còn 20. Đạt ngưỡng rồi kiểm tra phương sai: trả `null / undefined / zero_variance`, observations 20. | **PASS** |
| **B3 · Pearson với 20 cặp, phương sai dương** | [pearson_missing_gap_20_positive_variance.json](../../backend/tests/fixtures/pearson_missing_gap_20_positive_variance.json): AAA có lợi suất ±1%, BBB có lợi suất tương ứng ±2%; AAA thiếu close 02/11. | Còn 20 cặp sau khi bỏ 02/11–03/11. Cả hai phương sai dương và `BBB=2×AAA`, nên `rho=+1.00`, status `ok`, observations 20; ghi missing `AAA/2026-11-02`. | **PASS** |
| **B4 · Biên kỳ và cấp vốn lại** | [period_boundary_recapitalization.json](../../backend/tests/fixtures/period_boundary_recapitalization.json): NAV 1.000 ở phiên trước kỳ; tăng lên 1.100; bán và rút để NAV về 0; nạp lại 500; giai đoạn sau giá tiền mặt đứng yên. | Kỳ bắt đầu 14/10 dùng NAV phiên trước 13/10 làm mốc: return `1100/1000−1=10%`. Ngày NAV về 0 có return 0% vì NAV trước dương. Phiên cấp vốn lại từ NAV 0 trả null/`no_nav_baseline`. Kỳ bao trùm điểm ngắt có TWR và MDD `{value: null, status: no_data, reason: no_nav_baseline}`; kỳ sau cấp vốn có một return hợp lệ 0%, TWR 0%, MDD 0%. Ca thiếu giá tiếp tục trả `{value: null, status: missing_prices, reason: missing_prices}`. | **PASS** |
| **Kiểm tra bổ sung · Thiếu tiền cùng ngày** | [insufficient_cash_same_day.json](../../backend/tests/fixtures/insufficient_cash_same_day.json): số dư đầu 0; sequence 1 mua 5 × 100 USD phí 2; sequence 2 nạp 1.000 USD cùng ngày. | Phát lại `(date, sequence)`: ngay tại giao dịch đầu, cash `0−(5×100+2)=−502`. Lỗi engine `insufficient_cash` chỉ rõ `date=2026-10-14`, `sequence=1`; khoản nạp sequence 2 không che giao dịch đầu tiên gây âm. | **PASS** |

## Bảng B1–B4 → quy tắc → fixture → kết quả

| Quyết định | Quy tắc đã ghi trong đặc tả | Fixture xác nhận | Kết quả tính lại |
|---|---|---|---|
| B1 | Mua/bán phải ở phiên XNYS; từ chối ngày ngoài phiên. Phí/cổ tức giữ ngày gốc, vào NAV phiên kế tiếp theo thứ tự sổ, dòng vốn ngoài bằng 0. | `off_session_events.json`; `twr_flat_price.json` | **PASS** — weekend trades bị từ chối; phí/cổ tức làm NAV +4 USD, `daily_return="0.40"` với `return_unit="percent"` (engine ratio `0.004`); rút cuối tuần giữ TWR 0%. |
| B2 | Chỉ lợi suất giữa hai phiên liên tiếp. Từ 20 quan sát tính trên phần còn hợp lệ; dưới 20 là insufficient; zero variance cho Volatility 0 và Sharpe undefined. | `risk_metrics_missing_gap_20_positive_variance.json`; `risk_metrics_missing_gap_20.json`; `missing_close.json` | **PASS** — đủ 20 mẫu cho Volatility 16,29%/Sharpe 0 và cho Volatility 0%/Sharpe `zero_variance`; ca thiếu close gốc còn 1 mẫu. |
| B3 | Pearson ghép theo ngày chung, đếm riêng từng cặp, không bắc cầu gap; kiểm tra ngưỡng 20 trước variance. | `pearson_missing_gap_19.json`; `pearson_missing_gap_20_stationary.json`; `pearson_missing_gap_20_positive_variance.json` | **PASS** — 19 trả insufficient; 20 đứng yên trả undefined/zero_variance; 20 cặp có phương sai dương trả Pearson +1.00. |
| B4 | Dùng NAV phiên XNYS trước kỳ làm mốc nếu dương; ngày NAV về 0 tính được nếu NAV trước dương; lần nạp lại từ NAV 0 là null; toàn kỳ qua điểm ngắt TWR/MDD `{value:null,status:no_data,reason:no_nav_baseline}`; kỳ sau tính từ return hợp lệ đầu tiên. | `period_boundary_recapitalization.json`; `missing_close.json` | **PASS** — baseline biên kỳ cho +10%; recap null/no_nav_baseline; TWR/MDD toàn kỳ có status `no_data`; kỳ sau 0%; missing-price gap có `status=missing_prices`, `reason=missing_prices`. |

## TV2 · Các điểm B5/B6 cần xác nhận

### B5 · Đơn vị và làm tròn tại ranh giới API

T03 giữ `Decimal` đầy đủ trong tính toán và chỉ làm tròn ở bước trình bày theo `ROUND_HALF_UP` đến hai chữ số. Đề nghị API dùng số thập phân dạng chuỗi; `usd` cho tiền, `percent` cho điểm phần trăm (`"25.00"` nghĩa 25%), `ratio` cho Sharpe/Pearson và `count` cho số quan sát. **TV2 xác nhận:** API có trả đủ độ chính xác thập phân và để UI làm tròn, hay serialize hai chữ số tại biên API? Tránh làm tròn ở cả API lẫn UI.

### B6 · Trường định danh trong lỗi 409

Khi phát lại sổ, giao dịch làm số dư âm đầu tiên được nhận diện bằng `date` và `sequence`; fixture `insufficient_cash_same_day.json` yêu cầu engine trả đúng cặp này. OpenAPI T02 hiện mô tả `ErrorDetail.field` là tên trường trong request và ví dụ lỗi 409 mới nêu `field`, `code`, `message`. **TV2 xác nhận** lỗi 409 khi phát hiện giao dịch trong lịch sử sẽ định danh giao dịch bằng `trade_date`/`date` và `sequence`, hay bằng `transaction_id`; nếu dùng `field`, cần giữ riêng trường body gây lỗi. Task này không thay OpenAPI.

## Tự kiểm tra và trạng thái QA

Tính lại fixture bằng Python `Decimal` từ input rồi so `expected`. Kết quả tính lại: **5 ca gốc PASS và 8 fixture bổ sung PASS**. Cập nhật lần này chỉ thêm metadata `return_unit` cho B1 và làm rõ trạng thái/lý do B4; không đổi input hoặc các giá trị số kỳ vọng, nên bằng chứng **13/13 fixture** vẫn áp dụng. Kiểm tra lại JSON cho cả 13 fixture và xác nhận giá trị số trong `off_session_events.json` trùng với SHA nền sau khi bỏ trường metadata mới. Chạy `uv run --locked pytest` từ `backend/`: **1 passed** (`tests/test_health.py::test_health_endpoint`). Đây là kiểm thử nền của sườn API, không phải kiểm thử engine hay fixture T03.

Đây là bàn giao của Agent Implement; chưa phải QA độc lập. Giữ T03 ở trạng thái **Chờ kiểm tra** để Decision Owner giao TV2 `QA TESTER` riêng trên SHA mới. T06 là task TV3 tiếp theo sau khi T02 và T03 được nghiệm thu.
